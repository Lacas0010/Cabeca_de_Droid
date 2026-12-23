import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import unittest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient

import genshin

import tests  # isola o banco real
import database
import extractor
import server
from notifications import notifier
from services import promo_codes_service, sync_service


class TestAutoRedeemSuite(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)
        database.init_db()
        with database.get_connection() as conn:
            conn.execute(
                "DELETE FROM promo_code_history WHERE code LIKE 'AUTO%' OR code LIKE 'TEST%' OR code LIKE 'STARRAIL%' OR code LIKE 'EXPIRED%' OR code LIKE 'MANUAL%'"
            )

    def test_database_code_redemptions(self):
        # 1. Salva resgates de teste
        database.save_code_redemption(
            "hsr", "700111222", "STARRAILGIFT", "success", "Código STARRAILGIFT resgatado com sucesso!"
        )
        database.save_code_redemption("hsr", "700111222", "EXPIREDCODE", "invalid", "Código expirado.")

        # 2. Verifica deduplicação (get_redeemed_codes)
        redeemed = database.get_redeemed_codes("hsr", "700111222")
        self.assertIn("STARRAILGIFT", redeemed)
        self.assertIn("EXPIREDCODE", redeemed)
        self.assertNotIn("NEWCODE123", redeemed)

        # 3. Verifica histórico
        history = database.get_code_redemption_history("hsr")
        self.assertTrue(len(history) >= 2)
        codes_in_history = [h["code"] for h in history]
        self.assertIn("STARRAILGIFT", codes_in_history)

    def test_perform_auto_promo_code_redeem(self):
        mock_accounts = [MagicMock(game_biz="hkrpg_global", uid=700999888, nickname="Trailblazer")]
        mock_active_codes = [
            {"code": "AUTOTEST1", "rewards": "100 Stellar Jade", "status": "Ativo"},
            {"code": "AUTOTEST2", "rewards": "50 Stellar Jade", "status": "Ativo"},
        ]

        with (
            patch("server.get_cookies", return_value={"ltuid_v2": "123", "ltoken_v2": "abc"}),
            patch("genshin.Client.get_game_accounts", new_callable=AsyncMock, return_value=mock_accounts),
            patch("build_calculator.fetch_active_promo_codes", return_value=mock_active_codes),
            patch("extractor.redeem_promo_code", new_callable=AsyncMock) as mock_redeem,
            patch.object(notifier, "notify_promo_codes") as mock_notify,
            patch("services.promo_codes_service._record_redeem_run"),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            mock_redeem.side_effect = [
                {"code": "AUTOTEST1", "status": "success", "message": "Resgatado com sucesso!"},
                {"code": "AUTOTEST2", "status": "claimed", "message": "Já resgatado."},
            ]

            # Executa a rotina assíncrona
            res = asyncio.run(server.perform_auto_promo_code_redeem())
            self.assertEqual(res["status"], "success")
            self.assertIn("hsr", res["redeemed"])
            self.assertEqual(len(res["redeemed"]["hsr"]), 1)
            self.assertEqual(res["redeemed"]["hsr"][0]["code"], "AUTOTEST1")

            # Verifica que a notificação foi disparada
            mock_notify.assert_called_once()

            # Segunda execução: Como ambos já estão gravados no banco, não deve tentar resgatar nada
            mock_redeem.reset_mock()
            mock_notify.reset_mock()

            res2 = asyncio.run(server.perform_auto_promo_code_redeem())
            self.assertEqual(res2["status"], "success")
            self.assertEqual(res2["redeemed"], {})
            mock_redeem.assert_not_called()
            mock_notify.assert_not_called()

    def test_codes_rest_endpoints(self):
        # 1. GET /api/codes/hsr
        with patch(
            "build_calculator.fetch_active_promo_codes",
            return_value=[{"code": "TESTCODE", "rewards": "60 Primogems", "status": "Ativo"}],
        ):
            res = self.client.get("/api/codes/hsr")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["game_id"], "hsr")
            self.assertEqual(len(data["codes"]), 1)

        # 2. GET /api/codes/history/hsr
        res_hist = self.client.get("/api/codes/history/hsr")
        self.assertEqual(res_hist.status_code, 200)
        hist_data = res_hist.json()
        self.assertIn("history", hist_data)

        # 3. POST /api/codes/redeem
        account = MagicMock(game_biz="hkrpg_global", uid=700999888)
        database.set_active_account("hsr", "700999888")
        with (
            patch("server.get_cookies", return_value={"ltuid_v2": "123", "ltoken_v2": "abc"}),
            patch("genshin.Client.get_game_accounts", new_callable=AsyncMock, return_value=[account]),
            patch(
                "extractor.redeem_promo_code",
                new_callable=AsyncMock,
                return_value={"code": "MANUALTEST", "status": "success", "message": "Resgatado!"},
            ),
            patch.object(notifier, "notify_promo_codes"),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            redeem_res = self.client.post("/api/codes/redeem", json={"game_id": "hsr", "code": "MANUALTEST"})
            self.assertEqual(redeem_res.status_code, 200)
            self.assertEqual(redeem_res.json()["results"][0]["status"], "success")

            # Confirma que foi gravado no histórico
            redeemed_set = database.get_redeemed_codes("hsr", "700999888")
            self.assertIn("MANUALTEST", redeemed_set)


class TestRedeemLoginFailure(unittest.TestCase):
    """Cookie recusado: para no primeiro código, avisa uma vez e se recupera sozinho."""

    CODES = [{"code": "AUTOA"}, {"code": "AUTOB"}]
    REFUSED = {"status": "auth_error", "message": "login recusado"}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        accounts = [MagicMock(game_biz=biz, uid=uid) for biz, uid in (("hkrpg_global", 1), ("nap_global", 2))]
        config = {"notifications_enabled": True}
        self.redeem = AsyncMock(return_value=self.REFUSED)
        self.send = MagicMock()
        for patcher in (
            patch.object(database, "DATABASE_NAME", os.path.join(tmp.name, "t.db")),
            patch.object(promo_codes_service, "_get_active_cookies", return_value={"ltuid_v2": "1"}),
            patch.object(promo_codes_service, "get_config", return_value=config),
            patch.object(sync_service.notifier, "send_notification", self.send),
            patch("genshin.Client.get_game_accounts", new_callable=AsyncMock, return_value=accounts),
            patch("build_calculator.fetch_active_promo_codes", return_value=self.CODES),
            patch("extractor.redeem_promo_code", self.redeem),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        database.init_db()

    def _run(self):
        return asyncio.run(promo_codes_service.perform_auto_promo_code_redeem())["status"]

    def test_stops_at_the_first_code_and_alerts_once(self):
        self.assertEqual([self._run(), self._run()], ["auth_error", "auth_error"])
        self.assertEqual(self.redeem.await_count, 2)
        self.assertEqual(database.get_code_redemption_history(), [])
        self.assertEqual(self.send.call_count, 1)
        self.assertIn("códigos", self.send.call_args.kwargs["title"])

    def test_recovery_rearms_the_alert(self):
        self._run()
        self.redeem.return_value = {"status": "invalid", "message": "expirado"}
        self.assertEqual(self._run(), "success")
        self.assertEqual(self.redeem.await_count, 5)
        with database.get_connection() as conn:
            conn.execute("DELETE FROM promo_code_history")
        self.redeem.return_value = self.REFUSED
        self._run()
        self.assertEqual(self.send.call_count, 2)

    def test_manual_batch_stops_and_reports_the_reason(self):
        result = asyncio.run(promo_codes_service.redeem_promo_codes_for_game("hsr"))
        self.assertEqual(result["results"], [self.REFUSED])


class TestRedeemStatusMapping(unittest.TestCase):
    def test_login_error_code_becomes_auth_error(self):
        error = genshin.InvalidCookies({"retcode": -1071, "message": "Please log in"})
        with patch("genshin.Client.redeem_code", new_callable=AsyncMock, side_effect=error):
            result = asyncio.run(extractor.redeem_promo_code({"ltuid_v2": "1"}, "hsr", "AUTOA", "1"))
        self.assertEqual(result["status"], "auth_error")
        self.assertIn("cookie_token_v2", result["message"])


if __name__ == "__main__":
    unittest.main()

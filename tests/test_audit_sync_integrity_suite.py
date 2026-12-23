import asyncio
import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import tests  # isola o banco real
import database
import extractor
from core import atomic_io
from core.atomic_io import EmptyWriteError, atomic_write_json, atomic_write_text
from core.linked_accounts import AccountNotLinkedError, select_linked_account
from services import history_service, promo_codes_service, sync_service

COOKIES = {"ltuid_v2": "1", "ltoken_v2": "x"}
HSR_A = SimpleNamespace(game_biz="hkrpg_global", uid=600000001, nickname="A", level=70)
HSR_B = SimpleNamespace(game_biz="hkrpg_global", uid=600000002, nickname="B", level=70)
GENSHIN = SimpleNamespace(game_biz="hk4e_global", uid=700000001, nickname="G", level=60)


def _char(char_id, name, level=80):
    return {
        "id": char_id,
        "name": name,
        "level": level,
        "rarity": 5,
        "rank_str": "E0",
        "element": "Gelo",
        "icon": "",
        "weapon": {"name": "Cone", "level": 80, "rank": 1, "icon": "", "rarity": 5},
        "relics": [{"name": "Elmo", "slot": "Cabeça", "main": "PV", "sub": "", "icon": ""}],
    }


class _TempDbCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        db = patch.object(database, "DATABASE_NAME", os.path.join(self.dir, "t.db"))
        db.start()
        self.addCleanup(db.stop)
        cwd = os.getcwd()
        os.chdir(self.dir)
        self.addCleanup(os.chdir, cwd)
        database.init_db()


class TestActiveAccount(_TempDbCase):
    def test_uses_selected_account_instead_of_first(self):
        database.set_active_account("hsr", "600000002")
        self.assertIs(select_linked_account([GENSHIN, HSR_A, HSR_B], "hsr"), HSR_B)

    def test_fails_when_selected_account_is_not_linked(self):
        database.set_active_account("hsr", "600000099")
        with self.assertRaises(AccountNotLinkedError):
            select_linked_account([HSR_A, HSR_B], "hsr")

    def test_without_selection_prefers_app_default_then_first(self):
        self.assertIs(select_linked_account([HSR_A, HSR_B], "hsr"), HSR_A)
        database.save_game_account("600000002", "hsr", "B", 70)
        self.assertIs(select_linked_account([HSR_A, HSR_B], "hsr"), HSR_B)
        self.assertIs(select_linked_account([HSR_A], "hsr"), HSR_A)
        self.assertIsNone(select_linked_account([GENSHIN], "hsr"))

    def test_extractor_get_account_follows_selection(self):
        database.set_active_account("hsr", "600000002")
        ext = extractor.HSRExtractor(COOKIES)
        ext.client.get_game_accounts = AsyncMock(return_value=[HSR_A, HSR_B])
        self.assertIs(asyncio.run(ext.get_account("hsr")), HSR_B)
        self.assertEqual(ext.uid, "600000002")

    def _redeem(self, accounts):
        with (
            patch.object(promo_codes_service, "_get_active_cookies", return_value=COOKIES),
            patch("genshin.Client.get_game_accounts", new_callable=AsyncMock, **accounts),
            patch("genshin.Client.redeem_code", new_callable=AsyncMock) as redeem,
            patch.object(promo_codes_service.notifier, "notify_promo_codes"),
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            try:
                return asyncio.run(promo_codes_service.redeem_promo_codes_for_game("hsr", "ABC")), redeem
            except ValueError as err:
                redeem.assert_not_called()
                return err, redeem

    def test_code_redeem_targets_active_uid(self):
        database.set_active_account("hsr", "600000002")
        result, redeem = self._redeem({"return_value": [HSR_A, HSR_B]})
        self.assertEqual(result["results"][0]["status"], "success")
        self.assertEqual(redeem.await_args.kwargs["uid"], 600000002)
        self.assertIn("ABC", database.get_redeemed_codes("hsr", "600000002"))
        self.assertEqual(database.get_redeemed_codes("hsr", "600000001"), set())

    def test_code_redeem_stops_without_a_known_account(self):
        database.set_active_account("hsr", "600000099")
        self.assertIsInstance(self._redeem({"return_value": [HSR_A]})[0], AccountNotLinkedError)
        self.assertIsInstance(self._redeem({"side_effect": RuntimeError("rede")})[0], ValueError)


class TestRosterTransaction(_TempDbCase):
    def _save(self, chars, **extra):
        extractor._save_roster(
            uid=600000001, game_id="hsr", nickname="A", level=70, active_days=1, characters=chars,
            endgame_modes=[{"mode": "moc"}], endgame_text="x", markdown="# md", filename="hsr/roster_hsr.md", **extra,
        )  # fmt: skip

    def test_failure_in_the_middle_keeps_previous_roster_and_files(self):
        self._save([_char("1", "Um", 70), _char("2", "Dois", 70)])
        real, calls = database.save_relics_batch, []

        def fail_on_second(*args, **kwargs):
            calls.append(args)
            if len(calls) == 2:
                raise sqlite3.OperationalError("disk I/O error")
            return real(*args, **kwargs)

        with patch.object(database, "save_relics_batch", side_effect=fail_on_second):
            with self.assertRaises(extractor.RosterSaveError):
                self._save([_char("1", "Um", 80), _char("2", "Dois", 80)])
        roster = database.get_roster_data("hsr", "600000001")
        self.assertEqual([c["level"] for c in roster], [70, 70])
        self.assertEqual([len(c["relics"]) for c in roster], [1, 1])
        with open("hsr/roster_data_hsr.json", encoding="utf-8") as f:
            self.assertEqual({c["level"] for c in json.load(f)}, {70})

    def test_empty_roster_is_refused(self):
        self._save([_char("1", "Um")])
        with self.assertRaises(extractor.RosterSaveError):
            self._save([])
        self.assertEqual(len(database.get_roster_data("hsr", "600000001")), 1)

    def test_nested_block_rolls_back_alone_and_state_is_released(self):
        with database.transaction():
            database.save_game_account("1", "hsr", "A", 1)
            with self.assertRaises(ValueError):
                with database.get_connection() as conn:
                    conn.execute("UPDATE game_accounts SET nickname = 'X'")
                    raise ValueError
            database.save_game_account("2", "hsr", "B", 1)
        with database.get_connection() as conn:
            rows = [tuple(r) for r in conn.execute("SELECT uid, nickname FROM game_accounts ORDER BY uid")]
        self.assertEqual(rows, [("1", "A"), ("2", "B")])
        with self.assertRaises(ValueError):
            with database.transaction():
                database.save_game_account("3", "hsr", "C", 1)
                raise ValueError
        self.assertIsNone(database._TRANSACTION_STATE.conn)
        self.assertEqual(len(database.get_all_saved_accounts()), 2)


class TestSyncResult(_TempDbCase):
    def _sync(self, *, extrair=None, guides_error=None, run_guides=True, warnings=(), chars=2, broken=0):
        ext = MagicMock(uid="600000002", warnings=list(warnings))
        ext.extrair_jogo = AsyncMock(side_effect=extrair, return_value="hsr/roster_hsr.md")
        scraper = MagicMock()
        scraper.return_value.get_character_list.side_effect = guides_error
        scraper.return_value.get_character_list.return_value = [{"name": f"C{i}", "url": ""} for i in range(chars)]
        guide_results = [RuntimeError("404")] * broken + [{}] * (chars - broken)
        scraper.return_value.scrape_character_guide.side_effect = guide_results
        saved = dict(sync_service.sync_status)
        self.addCleanup(sync_service.sync_status.update, saved)
        with (
            patch.object(sync_service, "get_cookies", return_value=COOKIES),
            patch.object(sync_service, "get_config", return_value={}),
            patch.object(sync_service, "MultiGameExtractor", return_value=ext),
            patch.object(sync_service, "PrydwenScraper", scraper),
            patch("static_data_manager.static_data_manager.sync_upstream_data", return_value={}),
            patch("build_calculator.generate_meta_json_from_markdown"),
            patch("services.team_matcher_service.load_team_archetypes"),
            patch("scrapers.equipment_effects_scraper.sync_equipment_effects"),
            patch("scrapers.gacha_catalog_scraper.sync_gacha_catalogs"),
            patch("services.ai_build_generator.AIBuildGenerator.get_or_generate_guide"),
            patch("traceback.print_exc"),
            patch("builtins.print"),
        ):
            self.assertTrue(sync_service._bg_sync_thread("hsr", True, run_guides, False))
        return sync_service.sync_status["hsr"]

    def test_save_error_is_not_reported_as_success(self):
        status = self._sync(extrair=extractor.RosterSaveError("disco cheio"), run_guides=False)
        self.assertEqual(status["result"], "ERROR")
        self.assertIn("roster falhou", status["message"])
        self.assertFalse(status["running"])
        self.assertFalse(any("concluída" in line for line in status["logs"]))

    def test_partial_when_one_step_fails_or_roster_is_incomplete(self):
        self.assertEqual(self._sync(extrair=RuntimeError("x"))["result"], "PARTIAL")
        self.assertEqual(self._sync(guides_error=RuntimeError("x"))["result"], "PARTIAL")
        self.assertEqual(self._sync(warnings=["personagem 1 não foi lido"], run_guides=False)["result"], "PARTIAL")

    def test_scraper_without_results_is_a_failure(self):
        self.assertEqual(self._sync(chars=0)["result"], "PARTIAL")
        self.assertIn("guias falhou", self._sync(chars=4, broken=4)["message"])
        self.assertIn("guias incompleto", self._sync(chars=4, broken=2)["message"])
        self.assertEqual(self._sync(chars=4, broken=1)["result"], "SUCCESS")
        run = database.get_sync_runs()["hsr"]
        self.assertEqual((run["result"], run["alert_pending"]), ("SUCCESS", 0))

    def test_success_snapshots_the_synced_uid(self):
        database.save_character(
            "600000002", "hsr", "Um", 80, 5, "E0", "Gelo", "", "Cone", 80, 1, "", "", char_id="1"
        )  # fmt: skip
        self.assertEqual(self._sync()["result"], "SUCCESS")
        with database.get_connection() as conn:
            uids = [r["uid"] for r in conn.execute("SELECT uid FROM account_snapshots")]
        self.assertEqual(uids, ["600000002"])

    def test_manual_snapshot_refuses_stale_data(self):
        for error in (AccountNotLinkedError("UID não vinculado"), extractor.RosterSaveError("falhou")):
            with (
                patch.object(history_service, "get_cookies", return_value=COOKIES),
                patch.object(extractor.MultiGameExtractor, "extrair_jogo", AsyncMock(side_effect=error)),
                patch.object(database, "save_account_snapshot") as snapshot,
            ):
                res = asyncio.run(history_service.create_manual_snapshot("hsr"))
            self.assertFalse(res["success"])
            snapshot.assert_not_called()


class TestAtomicWrite(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "sub", "a.json")
        atomic_write_json(self.path, {"ok": 1})

    def _assert_intact(self):
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"ok": 1})
        self.assertEqual(os.listdir(os.path.dirname(self.path)), ["a.json"])

    def test_refuses_empty_payloads(self):
        for payload in ({}, [], None):
            with self.assertRaises(EmptyWriteError):
                atomic_write_json(self.path, payload)
        with self.assertRaises(EmptyWriteError):
            atomic_write_text(self.path, " \n")
        self._assert_intact()

    def test_crash_before_replace_keeps_old_file(self):
        with patch.object(atomic_io.os, "replace", side_effect=OSError("queda")):
            with self.assertRaises(OSError):
                atomic_write_json(self.path, {"novo": 2})
        with self.assertRaises(TypeError):
            atomic_write_json(self.path, {"novo": object()})
        self._assert_intact()

    def test_waits_for_reader_on_windows(self):
        real, calls = os.replace, []

        def busy_once(src, dst):
            calls.append(src)
            if len(calls) == 1:
                raise PermissionError
            real(src, dst)

        with patch.object(atomic_io.os, "replace", side_effect=busy_once), patch.object(atomic_io.time, "sleep"):
            atomic_write_json(self.path, {"novo": 2})
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"novo": 2})


if __name__ == "__main__":
    unittest.main()

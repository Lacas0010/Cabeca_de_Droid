"""Controle de acesso: PIN remoto, força bruta, Origin, LAN, updater e config em texto puro."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

import tests  # isola o banco real
import core.security as core_security
import database
import security_vault
import server
import updater
from core.network import is_same_origin_request, resolve_bind_hosts
from core.pin_guard import PinAttemptGuard, pin_guard

REMOTE = ("203.0.113.9", 40000)


class _IsolatedDb(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        for patcher in (
            patch.object(database, "DATABASE_NAME", str(self.tmp / "acc.db")),
            patch.dict(os.environ, {"ALLOW_LAN": "1"}),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        database.invalidate_security_settings_cache()
        self.addCleanup(database.invalidate_security_settings_cache)
        pin_guard.reset()
        self.addCleanup(pin_guard.reset)
        core_security.revoke_all_sessions()
        self.local = TestClient(server.app)
        self.remote = TestClient(server.app, client=REMOTE)


class TestRemoteAccess(_IsolatedDb):
    def test_without_pin_remote_cannot_get_session_or_reset(self) -> None:
        with patch("routers.system.reset_all_local_data") as reset:
            self.assertEqual(self.remote.post("/api/security/pin/verify", json={"pin": "0000"}).status_code, 403)
            self.assertEqual(self.remote.post("/api/security/pin/set", json={"pin": "1234"}).status_code, 401)
            self.assertEqual(self.remote.post("/api/reset-data").status_code, 401)
        reset.assert_not_called()
        self.assertEqual(core_security.active_sessions, {})

    def test_old_session_cannot_define_first_pin_remotely(self) -> None:
        headers = {"X-Session-Token": core_security.create_session()}
        res = self.remote.post("/api/security/pin/set", json={"pin": "1234"}, headers=headers)
        self.assertEqual(res.status_code, 403)

    def test_loopback_sets_pin_and_remote_unlocks_with_it(self) -> None:
        self.assertEqual(self.local.post("/api/security/pin/set", json={"pin": "4321"}).status_code, 200)
        blocked = self.remote.post("/api/reset-data")
        self.assertEqual((blocked.status_code, blocked.headers.get("X-Pin-Required")), (401, "1"))
        self.assertEqual(self.remote.post("/api/security/pin/verify", json={"pin": "4321"}).status_code, 200)
        with patch("routers.system.reset_all_local_data") as reset:
            self.assertEqual(self.remote.post("/api/reset-data").status_code, 200)
        reset.assert_called_once()

    def test_change_and_disable_require_current_pin(self) -> None:
        self.local.post("/api/security/pin/set", json={"pin": "4321"})
        for path, body in (
            ("set", {"pin": "9999"}),
            ("set", {"pin": "9999", "current_pin": "0000"}),
            ("disable", {}),
            ("disable", {"current_pin": "0000"}),
        ):
            self.assertEqual(self.local.post(f"/api/security/pin/{path}", json=body).status_code, 401, (path, body))
        self.assertTrue(database.verify_security_pin_attempt("4321"))
        ok = self.local.post("/api/security/pin/set", json={"pin": "9999", "current_pin": "4321"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.local.post("/api/security/pin/disable", json={"current_pin": "9999"}).status_code, 200)
        self.assertEqual(core_security.active_sessions, {})

    def test_pin_brute_force_is_locked_even_with_right_pin(self) -> None:
        self.local.post("/api/security/pin/set", json={"pin": "4321"})
        codes = [
            self.remote.post("/api/security/pin/verify", json={"pin": f"{i:04d}"}).status_code for i in range(30)
        ]
        self.assertEqual(codes, [401] * 5 + [429] * 25)
        locked = self.remote.post("/api/security/pin/verify", json={"pin": "4321"})
        self.assertEqual(locked.status_code, 429)
        self.assertGreater(int(locked.headers["Retry-After"]), 0)

    def test_every_mutating_route_needs_session_on_lan(self) -> None:
        open_paths = set()
        for path, operations in server.app.openapi()["paths"].items():
            for method in {m.upper() for m in operations} - {"GET", "HEAD", "OPTIONS"}:
                if not core_security._requires_lan_session(path, method):
                    open_paths.add(path)
        self.assertEqual(
            open_paths, core_security._LAN_OPEN_WRITE_PATHS | {"/api/evaluate-stats/{game_id}/{char_id}"}
        )
        for method, path in (
            ("DELETE", "/api/gacha/tracker/hsr"),
            ("POST", "/api/gacha/tracker/import"),
            ("POST", "/api/accounts/switch"),
        ):
            self.assertEqual(self.remote.request(method, path, json={}).status_code, 401, path)


class TestPinGuard(unittest.TestCase):
    def setUp(self) -> None:
        self.now = 0.0
        self.guard = PinAttemptGuard(clock=lambda: self.now)

    def test_wait_doubles_and_is_capped(self) -> None:
        waits = []
        for _ in range(16):
            while (wait := self.guard.begin_attempt("10.0.0.1", False)) > 0:
                waits.append(wait)
                self.now += wait
        self.assertEqual([w // 30 for w in waits[:4]], [1, 2, 4, 8])
        self.assertLessEqual(max(waits), 3601)

    def test_rotating_ips_hit_global_limit_without_locking_loopback(self) -> None:
        results = [self.guard.begin_attempt(f"10.0.0.{i}", False) for i in range(1, 40)]
        self.assertEqual(sum(1 for r in results if r == 0), 20)
        self.assertEqual(self.guard.begin_attempt("127.0.0.1", True), 0)

    def test_ipv6_rotation_inside_64_counts_as_one_client(self) -> None:
        results = [self.guard.begin_attempt(f"2001:db8::{i:x}", False) for i in range(1, 8)]
        self.assertEqual(results[:5], [0] * 5)
        self.assertGreater(results[5], 0)

    def test_success_clears_failures(self) -> None:
        for _ in range(4):
            self.guard.begin_attempt("10.0.0.1", False)
        self.guard.succeeded("10.0.0.1", False)
        self.assertEqual([self.guard.begin_attempt("10.0.0.1", False) for _ in range(5)], [0] * 5)


class TestOriginAndBinding(_IsolatedDb):
    def test_foreign_site_cannot_mutate_on_loopback(self) -> None:
        with patch("routers.system.reset_all_local_data") as reset:
            for headers in (
                {"Origin": "https://evil.example"},
                {"Origin": "null"},
                {"Sec-Fetch-Site": "cross-site"},
                {"Origin": "http://evil.example:8000", "Host": "evil.example:8000"},
            ):
                res = self.local.post("/api/reset-data", headers=headers)
                self.assertEqual(res.status_code, 403, headers)
                self.assertNotIn("access-control-allow-origin", res.headers)
            reset.assert_not_called()
            own = {"Origin": "http://127.0.0.1:8000", "Host": "127.0.0.1:8000", "Sec-Fetch-Site": "same-origin"}
            self.assertEqual(self.local.post("/api/reset-data", headers=own).status_code, 200)

    def test_preflight_from_other_site_gets_no_cors(self) -> None:
        res = self.local.options(
            "/api/reset-data", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
        )
        self.assertNotIn("access-control-allow-origin", res.headers)

    def test_tailscale_and_allowed_hosts_origins(self) -> None:
        self.assertTrue(is_same_origin_request("https://vm.tail1.ts.net", None, "vm.tail1.ts.net"))
        self.assertTrue(is_same_origin_request("http://100.64.0.7:8000", "same-origin", "100.64.0.7:8000"))
        self.assertFalse(is_same_origin_request("https://droid.exemplo.com", None, "droid.exemplo.com"))
        with patch.dict(os.environ, {"ALLOWED_HOSTS": "droid.exemplo.com"}):
            self.assertTrue(is_same_origin_request("https://droid.exemplo.com", None, "droid.exemplo.com"))

    def test_bind_hosts(self) -> None:
        self.assertEqual(resolve_bind_hosts("127.0.0.1, 100.64.0.7"), ["127.0.0.1", "100.64.0.7"])
        with patch("core.network.subprocess.run", return_value=MagicMock(stdout="100.64.0.7\n")):
            self.assertEqual(resolve_bind_hosts("tailscale"), ["127.0.0.1", "100.64.0.7"])
        with patch("core.network.subprocess.run", side_effect=FileNotFoundError):
            self.assertEqual(resolve_bind_hosts("tailscale", wait_sec=0), ["127.0.0.1"])

    def test_service_units_do_not_listen_on_all_interfaces(self) -> None:
        root = Path(__file__).resolve().parent.parent
        for name in ("scripts/cabeca-de-droid.service", "scripts/setup_service.sh"):
            active = [ln for ln in (root / name).read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
            self.assertNotIn("0.0.0.0", "\n".join(active), name)


class TestUpdaterTrust(_IsolatedDb):
    URL = f"{updater.OFFICIAL_DOWNLOAD_PREFIX}v9.9.9/{updater.DEFAULT_WINDOWS_ZIP_NAME}"

    def test_client_url_is_ignored(self) -> None:
        check = {"download_url": self.URL, "latest_version": "9.9.9", "release_url": "r", "sha256": "ab" * 32}
        evil = {"download_url": "https://github.com/evil/repo/releases/download/v1/x.zip", "target_version": "1"}
        with (
            patch("updater.is_app_frozen", return_value=True),
            patch("updater.check_for_updates", AsyncMock(return_value=check)),
            patch("updater.threading.Thread") as thread,
        ):
            res = self.local.post("/api/updater/start", json=evil)
            updater._set_state(running=False, stage="idle")
        self.assertEqual(res.json()["target_version"], "9.9.9")
        self.assertEqual(thread.call_args.kwargs["args"], (self.URL, "9.9.9", "ab" * 32))

    def test_other_repository_is_refused(self) -> None:
        for url in (
            "https://github.com/evil/repo/releases/download/v1/x.zip",
            f"{updater.OFFICIAL_DOWNLOAD_PREFIX}../../../../evil/x.zip",
        ):
            with self.assertRaises(ValueError):
                updater._download_zip_with_progress(url, self.tmp / "x.zip")

    def test_sha256_must_exist_and_match(self) -> None:
        pkg = self.tmp / "p.zip"
        pkg.write_bytes(b"conteudo")
        good = hashlib.sha256(b"conteudo").hexdigest()
        updater.verify_zip_sha256(pkg, good.upper())
        for bad in (None, "", "0" * 64):
            with self.assertRaises(ValueError):
                updater.verify_zip_sha256(pkg, bad)

    def test_digest_comes_from_chosen_asset(self) -> None:
        assets = [
            {"browser_download_url": "outro", "digest": "sha256:" + "1" * 64},
            {"browser_download_url": self.URL, "digest": "sha256:" + "A" * 64},
        ]
        self.assertEqual(updater.select_asset_sha256(assets, self.URL), "a" * 64)
        self.assertIsNone(updater.select_asset_sha256([{"browser_download_url": self.URL}], self.URL))


class TestLegacyConfigPurge(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enc, self.legacy = Path(tmp.name) / "config.enc", Path(tmp.name) / "config.json"
        for name, value in (("CONFIG_ENC_FILE", str(self.enc)), ("CONFIG_LEGACY_FILE", str(self.legacy))):
            patcher = patch.object(security_vault, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_sync_date_persists_only_in_vault(self) -> None:
        security_vault.save_secure_config({"telegram_bot_token": "123:SEGREDO"})
        security_vault.update_secure_config({"last_auto_sync_date": "2026-12-23"})
        loaded = security_vault.load_secure_config()
        self.assertEqual((loaded["last_auto_sync_date"], loaded["telegram_bot_token"]), ("2026-12-23", "123:SEGREDO"))
        self.assertFalse(self.legacy.exists())
        self.assertNotIn(b"SEGREDO", self.enc.read_bytes())

    def test_purge_keeps_vault_values_and_latest_date(self) -> None:
        security_vault.save_secure_config({"telegram_bot_token": "", "last_auto_sync_date": "2026-12-01"})
        self.legacy.write_text(
            json.dumps({"telegram_bot_token": "velho", "so_no_legado": 1, "last_auto_sync_date": "2026-12-22"}),
            encoding="utf-8",
        )
        self.assertTrue(security_vault.purge_legacy_config())
        loaded = security_vault.load_secure_config()
        self.assertEqual(loaded["telegram_bot_token"], "")
        self.assertEqual((loaded["so_no_legado"], loaded["last_auto_sync_date"]), (1, "2026-12-22"))
        self.assertFalse(self.legacy.exists())

    def test_purge_migrates_when_vault_is_missing(self) -> None:
        self.legacy.write_text(json.dumps({"telegram_bot_token": "123:SEGREDO"}), encoding="utf-8")
        self.assertTrue(security_vault.purge_legacy_config())
        self.assertEqual(security_vault.load_secure_config()["telegram_bot_token"], "123:SEGREDO")
        self.assertFalse(security_vault.purge_legacy_config())

    def test_unreadable_vault_is_not_overwritten(self) -> None:
        self.enc.write_bytes(b"MKV1:" + b"\x9d" * 60)
        with self.assertRaises(ValueError):
            security_vault.update_secure_config({"last_auto_sync_date": "2026-12-23"})
        self.assertEqual(self.enc.read_bytes(), b"MKV1:" + b"\x9d" * 60)


if __name__ == "__main__":
    unittest.main()

import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

import tests  # isola o banco real
import database
import server
from services import image_proxy_service as proxy
from services import sync_service
from services.health_service import get_health

ROOT = Path(__file__).resolve().parent.parent
DEPLOY_DIR = "/home/ubuntu/Cabeca_de_Droid"
NOW = datetime(2026, 12, 21, 12, 0)


def _read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class TestDeployFiles(unittest.TestCase):
    def test_unit_matches_deploy_folder_and_venv(self):
        unit = _read("scripts/cabeca-de-droid.service")
        self.assertIn(f"WorkingDirectory={DEPLOY_DIR}\n", unit)
        self.assertIn(f"ExecStart={DEPLOY_DIR}/venv/bin/python main.py", unit)
        self.assertRegex(unit, r"(?m)^MemoryMax=")
        self.assertRegex(unit, r"(?m)^NoNewPrivileges=true$")

    def test_setup_script_uses_the_same_unit_and_no_browser(self):
        script = _read("scripts/setup_service.sh")
        self.assertIn("render_unit | sudo tee", script)
        self.assertNotIn("[Service]", script)
        self.assertNotRegex(script.lower(), r"playwright|chromium")
        self.assertIn("-m venv venv", script)

    def test_nginx_only_proxies_over_tls(self):
        conf = re.sub(r"#.*", "", _read("scripts/nginx-cabeca-de-droid.conf"))
        for stale in ("alias ", "expires ", "try_files", "Cabeca_de_Droid"):
            self.assertNotIn(stale, conf)
        self.assertIn("listen 443 ssl", conf)
        self.assertIn("proxy_set_header Host $http_host;", conf)
        self.assertIn("proxy_set_header X-Forwarded-For $remote_addr;", conf)

    def test_server_lock_is_pinned_and_has_no_desktop_packages(self):
        def names(path):
            lines = [line.split(";")[0].strip() for line in _read(path).splitlines()]
            pins = [line for line in lines if line and not line.startswith("#")]
            self.assertTrue(all("==" in pin for pin in pins), path)
            return {pin.split("==")[0].lower() for pin in pins}

        def direct(path):
            return {m.lower() for m in re.findall(r"(?m)^([A-Za-z][\w.-]*)>=", _read(path))}

        normalize = lambda items: {i.replace("_", "-") for i in items}  # noqa: E731
        server_lock, desktop_lock = names("requirements.txt"), names("requirements-desktop.txt")
        self.assertFalse(server_lock & {"playwright", "pyinstaller", "pystray"})
        self.assertLessEqual({"playwright", "pyinstaller", "pystray"}, desktop_lock)
        self.assertLessEqual(server_lock, desktop_lock)
        self.assertLessEqual(normalize(direct("requirements-server.in")), server_lock)
        self.assertLessEqual(normalize(direct("requirements-desktop.in")), desktop_lock)
        self.assertIn("requirements-desktop.txt", _read(".github/workflows/release.yml"))

    def test_login_module_loads_without_playwright(self):
        code = (
            "import sys, asyncio; sys.modules['playwright'] = None; sys.modules['playwright.async_api'] = None\n"
            "import auth\n"
            "try:\n    asyncio.run(auth.capturar_cookies_hoyolab())\n"
            "except RuntimeError as e:\n    print('requirements-desktop.txt' in str(e))\n"
        )
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(out.stdout.strip(), "True", out.stderr)


class TestImageProxyLimits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.addCleanup(proxy._cache_sizes.pop, self.dir, None)

    def test_only_known_hosts(self):
        public = MagicMock()
        public.getaddrinfo.return_value = [(2, 1, 6, "", ("93.184.216.34", 0))]
        for url in (
            "https://act-webstatic.hoyoverse.com/a.png",
            "https://enka.network/ui/a.png",
            "https://static.wikia.nocookie.net/a.png",
        ):
            self.assertEqual(proxy.validate_public_image_url(url, public), url)
        for url in (
            "https://example.com/a.png",
            "https://hoyoverse.com.evil.net/a.png",
            "https://evilhoyoverse.com/a.png",
            "https://93.184.216.34/a.png",
            "https://enka.network@evil.net/a.png",
        ):
            with self.assertRaises(HTTPException) as ctx:
                proxy.validate_public_image_url(url, public)
            self.assertEqual(ctx.exception.status_code, 400)

    def test_redirect_to_unknown_host_is_blocked(self):
        session = MagicMock()
        session.get.return_value = MagicMock(status_code=302, headers={"Location": "https://evil.net/x.png"}, url=None)
        public = MagicMock()
        public.getaddrinfo.return_value = [(2, 1, 6, "", ("93.184.216.34", 0))]
        with self.assertRaises(HTTPException) as ctx:
            proxy.fetch_remote_image_bytes("https://enka.network/a.png", public, lambda: session)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(session.get.call_count, 1)

    def test_width_and_format_fall_into_fixed_options(self):
        self.assertEqual(proxy.normalize_image_request(65, "WEBP"), (80, "webp"))
        self.assertEqual(proxy.normalize_image_request(999999, "bmp"), (1024, "webp"))
        self.assertEqual(proxy.normalize_image_request(-1, "jpg"), (None, "jpeg"))
        sizes = {proxy.normalize_image_request(w, "webp")[0] for w in range(1, 3000)}
        self.assertEqual(sizes, set(proxy.ALLOWED_IMAGE_WIDTHS))

    def test_frontend_widths_are_served_exactly(self):
        used = set()
        for path in [*(ROOT / "static/js").rglob("*.js"), *(ROOT / "services").glob("*.py")]:
            used |= {int(w) for w in re.findall(r"&w=(\d+)", path.read_text(encoding="utf-8"))}
        self.assertTrue(used)
        self.assertLessEqual(used, set(proxy.ALLOWED_IMAGE_WIDTHS))

    def _file(self, name, age_days, size=300_000):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(b"x" * size)
        stamp = time.time() - age_days * 86400
        os.utime(path, (stamp, stamp))
        return path

    def test_cache_drops_least_recently_used_over_the_cap(self):
        for i in range(5):
            self._file(f"{i}.bin", age_days=i + 2)
        keep = self._file("notas.txt", age_days=99)
        proxy.read_cached_bytes(os.path.join(self.dir, "4.bin"))  # o mais antigo acabou de ser usado
        with patch.dict(os.environ, {"IMAGE_CACHE_MAX_MB": "1"}):
            removed = proxy.enforce_cache_limit(self.dir)
            self.assertEqual(removed, 3)
            self.assertEqual(sorted(os.listdir(self.dir)), ["0.bin", "4.bin", "notas.txt"])
            self.assertTrue(os.path.exists(keep))
            # Abaixo do teto não varre a pasta de novo
            with patch.object(proxy, "_list_cache_files") as scan:
                proxy.enforce_cache_limit(self.dir, 1000)
            scan.assert_not_called()


class TestHealthAndSyncAlerts(unittest.TestCase):
    CONFIG = {"notifications_enabled": True}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        db = patch.object(database, "DATABASE_NAME", os.path.join(tmp.name, "t.db"))
        db.start()
        self.addCleanup(db.stop)
        database.init_db()

    def _all_ok(self, when=NOW):
        for game_id in ("hsr", "genshin", "zzz"):
            database.record_sync_run(game_id, "SUCCESS", now=when)

    def test_health_reports_age_and_degrades(self):
        self.assertEqual(get_health(NOW)[1]["status"], "degraded")
        self._all_ok(NOW - timedelta(hours=10))
        code, body = get_health(NOW)
        self.assertEqual((code, body["status"]), (200, "ok"))
        self.assertEqual(body["sync"]["hsr"]["last_success_age_hours"], 10.0)
        self.assertEqual(get_health(NOW + timedelta(hours=30))[1]["status"], "degraded")
        database.record_sync_run("zzz", "ERROR", "roster falhou", now=NOW)
        body = get_health(NOW)[1]
        self.assertEqual(body["status"], "degraded")
        self.assertEqual(body["sync"]["zzz"]["last_success_age_hours"], 10.0)

    def test_health_endpoint_is_503_without_database(self):
        client = TestClient(server.app)
        self.assertEqual(client.get("/healthz").status_code, 200)
        with patch.object(database, "get_sync_runs", side_effect=sqlite3.OperationalError("corrompido")):
            response = client.get("/healthz")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("corrompido", response.text)

    def test_alert_goes_out_once_per_new_failure(self):
        with patch.object(sync_service.notifier, "send_notification") as send:
            database.record_sync_run("hsr", "ERROR", "guias falhou", now=NOW)
            sync_service.dispatch_sync_alerts(self.CONFIG)
            database.record_sync_run("hsr", "ERROR", "guias falhou", now=NOW)
            sync_service.dispatch_sync_alerts(self.CONFIG)
            self.assertEqual(send.call_count, 1)
            database.record_sync_run("hsr", "PARTIAL", "roster incompleto", now=NOW)
            sync_service.dispatch_sync_alerts(self.CONFIG)
            self.assertEqual(send.call_count, 2)
            self._all_ok()
            sync_service.dispatch_sync_alerts(self.CONFIG)
            self.assertEqual(send.call_count, 2)

    def test_alert_waits_for_quiet_hours_to_end(self):
        database.record_sync_run("hsr", "ERROR", "guias falhou", now=NOW)
        with patch.object(sync_service.notifier, "send_notification") as send:
            with patch.object(sync_service.notifier, "is_in_quiet_hours", return_value=True):
                sync_service.dispatch_sync_alerts(self.CONFIG)
            send.assert_not_called()
            with patch.object(sync_service.notifier, "is_in_quiet_hours", return_value=False):
                sync_service.dispatch_sync_alerts(self.CONFIG)
            send.assert_called_once()


if __name__ == "__main__":
    unittest.main()

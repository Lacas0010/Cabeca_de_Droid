import asyncio
import json
import os
import tempfile
import threading
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

import tests  # isola o banco real
import database
import server
from core.offload import run_off_loop
from services import backup_service, checkin_service, history_service

NOW = datetime(2026, 12, 21, 12, 0)
ALERT_CONFIG = {"notifications_enabled": True, "notify_on_energy_cap": True, "energy_cap_threshold_pct": 90}


def _note(current, maximum, seconds_at_read, read_ago_sec, uid="1"):
    full_at = datetime.now(timezone.utc) + timedelta(seconds=seconds_at_read - read_ago_sec)
    return {
        "uid": uid,
        "current_energy": current,
        "max_energy": maximum,
        "recovery_time": str(seconds_at_read),
        "extra_info": {"recovery_seconds": seconds_at_read, "full_at": full_at.strftime("%Y-%m-%dT%H:%M:%SZ")},
        "updated_at": (datetime.now() - timedelta(seconds=read_ago_sec)).isoformat(),
    }


class _TempDbCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        db = patch.object(database, "DATABASE_NAME", os.path.join(tmp.name, "t.db"))
        db.start()
        self.addCleanup(db.stop)
        database.init_db()

    def _snapshot(self, created_at, chars=(), game="hsr", uid="1", score=50.0):
        body = json.dumps({"five_stars": 1, "endgame_readiness_pct": 12.5, "top_built_characters": list(chars), "all_characters": list(chars)})
        with database.get_connection() as conn:
            return conn.execute(
                "INSERT INTO account_snapshots (uid, game_id, character_count, five_star_count, average_build_score,"
                " snapshot_json, created_at) VALUES (?, ?, ?, 1, ?, ?, ?)",
                (uid, game, len(chars), score, body, created_at),
            ).lastrowid


class TestEnergyWatchdog(unittest.TestCase):
    def setUp(self):
        saved = dict(checkin_service._notes_refreshed)
        self.addCleanup(checkin_service._notes_refreshed.update, saved)
        checkin_service._notes_refreshed.update(at=0.0, key=None)

    def _normalized(self, note):
        return checkin_service._normalize_cached_notes_response({"hsr": note})["hsr"]

    def test_energy_is_projected_from_full_at(self):
        self.assertEqual(self._normalized(_note(100, 300, 72000, 36000))["current_energy"], 200)
        full = self._normalized(_note(100, 300, 72000, 90000))
        self.assertEqual((full["current_energy"], full["recovery_seconds"]), (300, 0))

    def test_projection_ignores_overcap_and_missing_data(self):
        self.assertEqual(self._normalized(_note(320, 300, 0, 500))["current_energy"], 320)
        broken = self._normalized({"current_energy": None, "max_energy": 300, "recovery_time": "x"})
        self.assertIsNone(broken["current_energy"])

    def test_watchdog_alerts_without_ui_even_when_hoyolab_is_down(self):
        with (
            patch.object(checkin_service, "get_cookies", return_value={"ltuid_v2": "1"}),
            patch.object(checkin_service, "fetch_realtime_notes", AsyncMock(side_effect=RuntimeError("rede"))),
            patch.object(checkin_service.database, "get_cached_daily_notes", side_effect=lambda: {"hsr": _note(100, 300, 72000, 70000, uid="wd")}),
            patch.object(checkin_service.notifier, "is_in_quiet_hours", return_value=False),
            patch.object(checkin_service.notifier, "send_notification") as send,
        ):  # fmt: skip
            checkin_service.run_energy_watchdog(ALERT_CONFIG)
            checkin_service.run_energy_watchdog(ALERT_CONFIG)
        send.assert_called_once()
        self.assertIn("294/300", send.call_args.kwargs["message"])
        self.assertEqual(send.call_args.kwargs["fields"][1]["value"], "33min")

    def test_watchdog_respects_disabled_alerts(self):
        with patch.object(checkin_service, "get_realtime_notes") as fetch:
            checkin_service.run_energy_watchdog({**ALERT_CONFIG, "notify_on_energy_cap": False})
            checkin_service.run_energy_watchdog({})
        fetch.assert_not_called()

    def test_notes_are_fetched_once_for_simultaneous_requests(self):
        calls, release = [], threading.Event()

        async def slow_fetch():
            calls.append(1)
            release.wait(5)
            return {"hsr": {"current_energy": 9}}

        results = []
        with (
            patch.object(checkin_service, "get_cookies", return_value={"ltuid_v2": "1"}),
            patch.object(checkin_service, "fetch_realtime_notes", slow_fetch),
            patch.object(checkin_service.database, "get_cached_daily_notes", side_effect=lambda: {"hsr": _note(300, 300, 0, 0)}),
        ):  # fmt: skip
            first = threading.Thread(target=lambda: results.append(checkin_service.get_realtime_notes()))
            first.start()
            while not calls:
                time.sleep(0.005)
            # Com uma busca em andamento, devolve o que está salvo em vez de esperar
            self.assertEqual(checkin_service.get_realtime_notes()["hsr"]["current_energy"], 300)
            release.set()
            first.join()
            checkin_service.get_realtime_notes()
            self.assertEqual(len(calls), 1)
            with patch.object(checkin_service, "get_cookies", return_value={"ltuid_v2": "2"}):
                checkin_service.get_realtime_notes()
            self.assertEqual(len(calls), 2)
        self.assertEqual(results, [{"hsr": {"current_energy": 9}}])


class TestEventLoopIsFree(unittest.TestCase):
    def test_blocking_flow_does_not_stall_other_coroutines(self):
        async def blocking():
            time.sleep(0.3)
            return "ok"

        async def scenario():
            task = asyncio.create_task(run_off_loop(blocking))
            ticks = 0
            while not task.done():
                await asyncio.sleep(0.01)
                ticks += 1
            return await task, ticks

        result, ticks = asyncio.run(scenario())
        self.assertEqual(result, "ok")
        self.assertGreater(ticks, 5)

    def test_slow_routes_run_outside_the_server_loop(self):
        seen = {}

        def record(name, value):
            async def flow(*_args, **_kwargs):
                seen[name] = threading.current_thread()
                return value

            return flow

        def notes(wait=True):
            seen["notes"] = threading.current_thread()
            return {}

        snap = {"success": True, "game_id": "hsr", "snapshot_id": 1, "message": "ok"}

        async def calls():
            transport = httpx.ASGITransport(app=server.app, client=("127.0.0.1", 1))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
                return [
                    (await client.get("/api/notes")).status_code,
                    (await client.post("/api/checkin/run")).status_code,
                    (await client.post("/api/codes/redeem", json={"game_id": "hsr"})).status_code,
                    (await client.post("/api/history/hsr/snapshot", json={})).status_code,
                    (await client.post("/api/sync/global")).status_code,
                ]

        with (
            patch("routers.checkin.get_realtime_notes", notes),
            patch("routers.checkin.perform_auto_checkin", record("checkin", [])),
            patch("routers.codes.redeem_promo_codes_for_game", record("codes", {})),
            patch.object(history_service, "create_manual_snapshot", record("snapshot", snap)),
            patch.object(history_service, "sync_global_and_snapshot", record("global", {"success": True, "message": "ok"})),
        ):  # fmt: skip
            self.assertEqual(asyncio.run(calls()), [200] * 5)
        self.assertEqual(len(seen), 5)
        self.assertNotIn(threading.current_thread(), seen.values())


class TestSnapshotListingAndRetention(_TempDbCase):
    CHARS = (
        {"id": "1", "name": "Acheron", "norm": "acheron", "level": 80, "rarity": 5, "rank_str": "E0", "score": 70.0, "grade": "S", "relics": [{"name": "x" * 500}]},
    )  # fmt: skip

    def test_listing_is_a_summary_and_characters_come_on_demand(self):
        self._snapshot("2026-12-19 10:00:00", ({**self.CHARS[0], "level": 70},))
        snap_id = self._snapshot("2026-12-20 10:00:00", self.CHARS)
        history = database.get_account_history("hsr")
        self.assertEqual(history[1]["char_diffs"][0]["level_diff"], 10)
        self.assertEqual(history[1]["details"], {"five_stars": 1, "endgame_readiness_pct": 12.5})
        self.assertNotIn("snapshot_json", history[1])
        self.assertNotIn("x" * 500, json.dumps(history))

        client = TestClient(server.app)
        body = client.get(f"/api/history/hsr/snapshots/{snap_id}").json()
        self.assertEqual([c["name"] for c in body["characters"]], ["Acheron"])
        self.assertNotIn("relics", body["characters"][0])
        self.assertEqual(client.get("/api/history/hsr/snapshots/999").status_code, 404)
        self.assertEqual(client.get(f"/api/history/zzz/snapshots/{snap_id}").status_code, 404)

    def test_retention_keeps_recent_daily_weekly_and_first(self):
        rows = [
            (1, "2026-08-10 09:00:00"),  # primeiro da conta
            (2, "2026-08-12 09:00:00"),  # mesma semana: sai
            (3, "2026-08-14 09:00:00"),  # último da semana
            (4, "2026-12-10 09:00:00"),  # mesmo dia: sai
            (5, "2026-12-10 21:00:00"),
            (6, "2026-12-11 09:00:00"),
            (7, "2026-12-21 08:00:00"),  # hoje: ficam todos
            (8, "2026-12-21 09:00:00"),
            (9, "2026-12-20 08:00:00"),
            (10, "2026-12-20 09:00:00"),
            (11, "data ruim"),
        ]
        today = date(2026, 12, 21)
        expired = database.select_expired_snapshots(rows, today)
        self.assertEqual(sorted(expired), [2, 4])
        kept = [r for r in rows if r[0] not in expired]
        self.assertEqual(database.select_expired_snapshots(kept, today), [])

    def test_prune_is_per_account_and_only_after_a_valid_backup(self):
        for uid in ("1", "2"):
            for hour in (8, 9, 10):
                self._snapshot(f"2026-12-0{uid} {hour:02d}:00:00", uid=uid)
        with patch.object(backup_service.db_backup, "create_backup", side_effect=backup_service.db_backup.BackupError):
            with self.assertRaises(backup_service.db_backup.BackupError):
                backup_service.run_daily_backup_if_due(NOW)
        self.assertEqual(database.get_account_history_count("hsr"), 6)

        self.assertTrue(backup_service.run_daily_backup_if_due(NOW))
        self.assertEqual(database.get_account_history_count("hsr", "1"), 2)
        self.assertEqual(database.get_account_history_count("hsr", "2"), 2)

    def test_prune_gives_space_back(self):
        big = ({**self.CHARS[0], "relics": ["y" * 40000]},)
        for hour in range(12):
            self._snapshot(f"2026-12-01 {hour:02d}:00:00", big)
        with patch.object(database, "_VACUUM_MIN_FREE_BYTES", 1):
            self.assertEqual(database.prune_account_snapshots(NOW), 10)
        with database.get_connection() as conn:
            self.assertEqual(conn.execute("PRAGMA freelist_count").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()

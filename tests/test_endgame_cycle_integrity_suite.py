"""Ciclos de endgame: virada de temporada, histórico sem repetição e médias por modo."""

import asyncio
import contextlib
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from genshin.models.model import parse_timestamp

import tests  # isola o banco real
import database
import endgame_extractor
from services import endgame_service

UID = "600000001"


def _iso(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _mode(mode_id="moc", begin=-30, reset=12, stars=4, **extra):
    side = {"name": "Lado 1", "characters": [{"name": "Acheron", "id": "1308", "rarity": 5}]}
    return {
        "id": mode_id,
        "name": mode_id,
        "stage": "Estágio",
        "stars": stars,
        "max_stars": 4,
        "begin_at": _iso(begin),
        "reset_at": _iso(reset),
        "teams": [side],
        **extra,
    }


class _TempDatabase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "t.db")
        for target, name, value in (
            (database, "DATABASE_NAME", self.path),
            (endgame_service, "_schedules_disk_path", lambda: os.path.join(tmp.name, "schedules.json")),
            (endgame_service, "get_cookies", lambda: {}),
            (endgame_service, "get_roster", AsyncMock(return_value=[])),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        database.init_db()
        endgame_service.invalidate_endgame_cache()
        self.addCleanup(endgame_service.invalidate_endgame_cache)

    def _rows(self, columns="game_id, uid, mode_id, schedule_id"):
        with contextlib.closing(sqlite3.connect(self.path)) as conn:
            return conn.execute(f"SELECT {columns} FROM endgame_cycle_history ORDER BY id").fetchall()


class TestCycleRollover(_TempDatabase):
    def _radar_item(self, mode_id):
        with patch.object(endgame_service, "_build_active_banner_resets", return_value=[]):
            radar = asyncio.run(endgame_service.get_unified_reset_radar())
        return next(i for i in radar["items"] if i["game_id"] == "hsr" and i["id"] == mode_id)

    def test_finished_cycle_does_not_count_as_done_in_the_new_one(self):
        database.save_endgame_data(UID, "hsr", [_mode("moc", -43, -1), _mode("pure_fiction")])
        old = self._radar_item("moc")
        self.assertEqual((old["status"], old["stars"], old["has_record"]), ("pending", None, False))
        self.assertGreater(old["seconds_remaining"], 0)
        self.assertEqual(self._radar_item("pure_fiction")["status"], "completed")

    def test_response_and_analytics_flag_the_previous_cycle(self):
        database.save_endgame_data(UID, "hsr", [_mode("moc", -43, -1), _mode("pure_fiction", stars=3)])
        modes = {m["id"]: m for m in asyncio.run(endgame_service.get_endgame("hsr"))["modes"]}
        self.assertTrue(modes["moc"]["cycle_ended"])
        self.assertFalse(modes["pure_fiction"]["cycle_ended"])
        summary = asyncio.run(endgame_service.get_endgame_analytics("hsr"))["summary"]
        self.assertEqual((summary["current_stars"], summary["current_max_stars"]), (3, 8))

    def test_live_details_never_enter_a_finished_cycle(self):
        live = AsyncMock()
        with (
            patch.object(endgame_service, "get_cookies", return_value={"ltuid_v2": "1"}),
            patch.object(endgame_extractor, "extract_endgame_tactical_meta", live),
        ):
            asyncio.run(endgame_service._enrich_endgame_tactical_meta("hsr", UID, [_mode("moc", -43, -1)]))
        live.assert_not_awaited()

    def test_theater_from_last_season_keeps_its_own_dates(self):
        now = int(datetime.now(timezone.utc).timestamp())
        day = 86400
        act = SimpleNamespace(round_id=1, characters=[SimpleNamespace(id=1, name="Nicole", level=90)], medal_obtained=True)
        stats = SimpleNamespace(medal_num=10, best_record=10, difficulty=4)
        datas = [
            SimpleNamespace(has_data=False, schedule=SimpleNamespace(id=33, start_time=now - day, end_time=now + 29 * day)),
            SimpleNamespace(
                has_data=True,
                stats=stats,
                acts=[act],
                schedule=SimpleNamespace(id=32, schedule_type=2, start_time=now - 31 * day, end_time=now - day),
            ),
        ]
        client = SimpleNamespace(
            get_genshin_spiral_abyss=AsyncMock(return_value=SimpleNamespace(floors=[])),
            get_imaginarium_theater=AsyncMock(return_value=SimpleNamespace(datas=datas)),
        )
        with patch.object(endgame_extractor, "_fetch_theater_raw_detail", AsyncMock(return_value=({}, None))):
            _, modes = asyncio.run(endgame_extractor.extrair_endgame_genshin_data(client, int(UID)))
        self.assertEqual(modes[0]["schedule_id"], "32")
        self.assertTrue(endgame_service._has_cycle_ended(modes[0], datetime.now(timezone.utc)))


class TestAbyssClock(unittest.TestCase):
    EPOCH = 1797411600  # 2026-12-16T09:00:00Z

    def test_genshin_py_local_clock_is_undone(self):
        value = parse_timestamp(self.EPOCH)
        self.assertEqual(
            endgame_extractor._unix_field_to_utc_iso(value, "genshin", UID), "2026-12-16T09:00:00Z"
        )

    def test_correct_library_value_is_left_alone(self):
        right = datetime.fromtimestamp(self.EPOCH, timezone.utc)
        with patch.object(endgame_extractor, "parse_timestamp", lambda e: datetime.fromtimestamp(e, timezone.utc)):
            self.assertEqual(
                endgame_extractor._unix_field_to_utc_iso(right, "genshin", UID), "2026-12-16T09:00:00Z"
            )


class TestCycleHistory(_TempDatabase):
    def test_official_id_replaces_the_date_key(self):
        database.save_endgame_data(UID, "hsr", [_mode(stars=3)])
        database.save_endgame_data(UID, "hsr", [_mode(stars=4, schedule_id="1037")])
        self.assertEqual(self._rows("schedule_id, stars"), [("1037", 4)])

    def test_record_without_id_joins_the_official_row(self):
        database.save_endgame_data(UID, "hsr", [_mode(schedule_id="1037")])
        database.save_endgame_data(UID, "hsr", [_mode()])
        self.assertEqual(self._rows("schedule_id"), [("1037",)])

    def test_different_cycles_and_modes_stay_apart(self):
        database.save_endgame_data(UID, "hsr", [_mode(schedule_id="1036", begin=-72, reset=-30)])
        database.save_endgame_data(UID, "hsr", [_mode(schedule_id="1037"), _mode("pure_fiction")])
        self.assertEqual(len(self._rows()), 3)

    def _insert(self, conn, game_id, uid, schedule_id, start, end, synced="2026-12-21"):
        conn.execute(
            "INSERT INTO endgame_cycle_history (game_id, uid, mode_id, schedule_id, start_time, end_time, sides_json,"
            " synced_at) VALUES (?, ?, 'moc', ?, ?, ?, '[]', ?)",
            (game_id, uid, schedule_id, start, end, synced),
        )

    def _rerun_migration(self):
        with contextlib.closing(sqlite3.connect(self.path)) as conn:
            conn.execute("PRAGMA user_version = 8")
            conn.commit()
        database.init_db()

    def test_migration_restores_swapped_rows_and_removes_repeats(self):
        december = ("2026-12-14T09:00:00Z", "2027-01-25T09:00:00Z")
        with contextlib.closing(sqlite3.connect(self.path)) as conn:
            self._insert(conn, UID, "hsr", "2026-11-02_2026-12-14", "2026-11-02T09:00:00Z", "2026-12-14T09:00:00Z")
            self._insert(conn, "hsr", UID, "2026-12-14_2027-01-25", *december)
            self._insert(conn, "hsr", UID, "h_0123456789ab", None, None, synced="2026-12-20T10:00:00")
            self._insert(conn, "hsr", UID, "1037", *december, synced="2026-12-23")
            conn.executemany(
                "INSERT INTO endgame_records (uid, game_id, modes_json, updated_at) VALUES (?, ?, ?, 'x')",
                [("hsr", UID, "velho"), (UID, "hsr", "atual"), ("genshin", UID, "só este")],
            )
            conn.commit()
        self._rerun_migration()
        expected = [("hsr", UID, "moc", "2026-11-02_2026-12-14"), ("hsr", UID, "moc", "1037")]
        self.assertEqual(self._rows(), expected)
        with contextlib.closing(sqlite3.connect(self.path)) as conn:
            records = conn.execute("SELECT game_id, uid, modes_json FROM endgame_records ORDER BY game_id").fetchall()
        self.assertEqual(records, [("genshin", UID, "só este"), ("hsr", UID, "atual")])
        self._rerun_migration()
        self.assertEqual(self._rows(), expected)


class TestModeScales(_TempDatabase):
    def test_average_is_only_shown_within_one_mode(self):
        side = {"characters": [{"name": "Acheron", "id": "1308", "rarity": 5}]}
        modes = [
            _mode("pure_fiction", schedule_id="1", teams=[{**side, "score": 40000}]),
            _mode("apocalyptic_shadow", schedule_id="2", teams=[{**side, "score": 3600}, {**side, "score": 3800}]),
        ]
        database.save_endgame_data(UID, "hsr", modes)
        mixed = asyncio.run(endgame_service.get_endgame_analytics("hsr"))["character_usage"][0]
        single = asyncio.run(endgame_service.get_endgame_analytics("hsr", mode_id="apocalyptic_shadow"))
        self.assertIsNone(mixed["avg_score"])
        self.assertEqual(single["character_usage"][0]["avg_score"], 3700.0)


if __name__ == "__main__":
    unittest.main()

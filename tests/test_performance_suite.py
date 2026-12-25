import asyncio
import gzip
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import tests  # isola o banco real
import httpx

import database
import server
from extractor import extract_zzz_agent_skills
from scrapers.guide_writer import guide_filename
from services import checkin_service, gacha_tracker_service, image_proxy_service, roster_service

ROOT_DIR = Path(__file__).resolve().parent.parent
VFX_DIR = ROOT_DIR / "static" / "vendor" / "sakuga-vfx"


class TestRosterOffTheEventLoop(unittest.TestCase):
    def setUp(self):
        roster_service.invalidate_roster_cache()
        self.addCleanup(roster_service.invalidate_roster_cache)

    def test_roster_is_built_once_and_outside_the_loop(self):
        threads = []

        def build(_game):
            threads.append(threading.current_thread())
            time.sleep(0.05)
            return [{"name": "Acheron"}]

        async def scenario():
            return await asyncio.gather(*(roster_service.get_roster("hsr") for _ in range(5)))

        with patch.object(roster_service, "_build_roster", build):
            results = asyncio.run(scenario())
        self.assertEqual(len(threads), 1)
        self.assertIsNot(threads[0], threading.current_thread())
        self.assertTrue(all(r is results[0] for r in results))

    def test_build_started_before_an_invalidation_is_not_cached(self):
        def build(_game):
            roster_service.invalidate_roster_cache("hsr")
            return [{"name": "antigo"}]

        with patch.object(roster_service, "_build_roster", build):
            asyncio.run(roster_service.get_roster("hsr"))
        with patch.object(roster_service, "_build_roster", return_value=[{"name": "novo"}]):
            self.assertEqual(asyncio.run(roster_service.get_roster("hsr")), [{"name": "novo"}])

    def test_endpoint_serves_the_same_json_with_and_without_gzip(self):
        roster = [{"name": "Lâmina", "score": 71.5, "relics": []}]

        async def calls():
            transport = httpx.ASGITransport(app=server.app, client=("127.0.0.1", 1))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
                plain = await client.get("/api/roster/hsr", headers={"accept-encoding": "identity"})
                zipped = await client.get("/api/roster/hsr", headers={"accept-encoding": "gzip"})
                return plain, zipped

        with patch.object(roster_service, "_build_roster", return_value=roster):
            plain, zipped = asyncio.run(calls())
        self.assertNotIn("content-encoding", plain.headers)
        self.assertEqual(zipped.headers["content-encoding"], "gzip")
        self.assertEqual(plain.json(), roster)
        self.assertEqual(zipped.json(), roster)
        self.assertEqual(json.loads(gzip.decompress(gzip.compress(plain.content))), roster)


class TestNotesAnswerImmediately(unittest.TestCase):
    def test_stale_notes_return_now_and_refresh_in_background(self):
        release, started = threading.Event(), threading.Event()

        async def slow_fetch():
            started.set()
            release.wait(5)
            return {}

        with (
            patch.object(checkin_service, "_notes_refreshed", {"at": -1e9, "key": None}),
            patch.object(checkin_service, "get_cookies", return_value={"ltuid_v2": "1"}),
            patch.object(checkin_service, "fetch_realtime_notes", slow_fetch),
            patch.object(checkin_service.database, "get_cached_daily_notes", return_value={"hsr": {}}),
            patch.object(checkin_service, "get_projected_notes", return_value={"hsr": {"current_energy": 7}}),
        ):  # fmt: skip
            self.assertEqual(checkin_service.get_realtime_notes(wait=False)["hsr"]["current_energy"], 7)
            self.assertTrue(started.wait(2))
            release.set()
            with checkin_service._NOTES_REFRESH_LOCK:
                pass


class TestGachaStatsCache(unittest.TestCase):
    def test_stats_are_reused_until_the_history_changes(self):
        def pull(i):
            return {
                "id": f"perf{i}",
                "name": "Seele",
                "gacha_type": "11",
                "rarity": 5,
                "time": f"2025-01-0{i} 10:00:00",
            }

        self.addCleanup(database.delete_gacha_pulls, "hsr", "990001")
        database.save_gacha_pulls("hsr", "990001", [pull(1)])
        with patch.object(gacha_tracker_service, "track_pulls", wraps=gacha_tracker_service.track_pulls) as track:
            first = gacha_tracker_service.calculate_gacha_tracker_stats("hsr", "990001")
            first.total_pulls_all_banners = 999
            again = gacha_tracker_service.calculate_gacha_tracker_stats("hsr", "990001")
            self.assertEqual(track.call_count, 1)
            self.assertEqual(again.total_pulls_all_banners, 1)
            database.save_gacha_pulls("hsr", "990001", [pull(2)])
            updated = gacha_tracker_service.calculate_gacha_tracker_stats("hsr", "990001")
        self.assertEqual(updated.total_pulls_all_banners, 2)


class TestLogRegressions(unittest.TestCase):
    def test_manifests_ignore_auxiliary_counts_from_the_static_sync(self):
        database.save_static_data_manifests(
            {
                "hsr": {"status": "success", "character_count": 96},
                "character_elements": 291,
                "character_roles": {"hsr": 96},
            }
        )
        saved = {m["game_id"] for m in database.get_static_data_manifests()}
        self.assertIn("hsr", saved)
        self.assertFalse(saved & {"character_elements", "character_roles"})

    def test_guide_filename_is_valid_on_windows(self):
        self.assertEqual(guide_filename("Anby: Soldier 0"), "anby_soldier_0.md")
        self.assertEqual(guide_filename("Ju Fufu"), "ju_fufu.md")

    def test_zzz_skill_caps_follow_the_official_types(self):
        agent = SimpleNamespace(skills=[SimpleNamespace(type=k, title=f"S{k}", level=1) for k in (0, 1, 2, 3, 5, 6)])
        caps = {s["type"]: s["max_level"] for s in extract_zzz_agent_skills(agent)}
        self.assertEqual(caps, {"0": 12, "1": 12, "2": 12, "3": 12, "5": 7, "6": 12})

    def test_migration_repairs_saved_zzz_skill_caps(self):
        saved = [
            {"name": f"S{i}", "type": k, "max_level": 6, "icon": "/assets/skills/zzz/core.png"}
            for i, k in enumerate(("", "1", "2", "3", "5", "6"))
        ]
        with database.get_connection() as conn:
            conn.execute("DELETE FROM characters WHERE uid = 'skillcap'")
            conn.execute(
                "INSERT INTO characters (uid, game_id, name, skills_json) VALUES ('skillcap', 'zzz', 'Teste', ?)",
                (json.dumps(saved),),
            )
        try:
            with database.get_connection() as conn:
                database._migrate_zzz_skill_caps(conn.cursor())
                row = conn.execute("SELECT skills_json FROM characters WHERE uid = 'skillcap'").fetchone()
            fixed = json.loads(row[0])
            self.assertEqual([s["max_level"] for s in fixed], [12, 12, 12, 12, 7, 12])
            self.assertFalse(any(s["icon"] for s in fixed))
        finally:
            with database.get_connection() as conn:
                conn.execute("DELETE FROM characters WHERE uid = 'skillcap'")

    def test_unconverted_image_is_stored_once(self):
        with (
            tempfile.TemporaryDirectory() as cache,
            patch.object(
                image_proxy_service, "fetch_remote_image_bytes", return_value=b"\x89PNG" + b"0" * 256
            ) as fetch,
        ):
            for expected in ("MISS", "HIT"):
                result = image_proxy_service.process_proxy_image("https://enka.network/ui/a.png", None, "raw", cache)
                self.assertEqual(result[2], expected)
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(len(os.listdir(cache)), 1)


class TestVfxSleepsWhenIdle(unittest.TestCase):
    def test_every_component_carries_the_same_idle_aware_core(self):
        cores = set()
        for path in VFX_DIR.glob("*.js"):
            src = path.read_text(encoding="utf-8")
            cores.add(src[src.index("// >>> sakuga core") : src.index("// <<< sakuga core")])
        self.assertEqual(len(cores), 1)
        core = cores.pop()
        self.assertIn("frames.delete(c)", core)
        self.assertIn("wake()", core)


if __name__ == "__main__":
    unittest.main()

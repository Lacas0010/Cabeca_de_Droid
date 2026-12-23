"""P2-2 (guias preliminares), P2-8 (login com prazo), P2-9 (chaves com game_id) e P2-11 (roadmap adaptativo)."""

import asyncio
import contextlib
import os
import random
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

import tests  # isola o banco real
import auth
import database
import meta_comparator
import server
from calculators.gacha_math import simulate_gacha_roadmap
from core import offload
from services import ai_build_generator, config_service

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class _TempDbCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "roster.db")
        stub = patch.object(database, "DATABASE_NAME", self.path)
        stub.start()
        self.addCleanup(stub.stop)

    @staticmethod
    def _character(uid, game, name="Ana", level=80):
        database.save_character(uid, game, name, level, 5, "E0", "Fire", "", "Arma", 80, 1, "", "")


class TestGameScopedKeys(_TempDbCase):
    UID = "700000001"

    def _two_games(self):
        for game, level in (("hsr", 70), ("genshin", 60)):
            database.save_game_account(self.UID, game, f"Nick {game}", level, 100 + level)
            self._character(self.UID, game, level=level)
            database.save_relics_batch(self.UID, game, "Ana", [{"name": f"Peça {game}", "slot": "1"}], clear_existing=True)

    def test_same_uid_and_name_live_in_two_games(self):
        database.init_db()
        self._two_games()
        self.assertEqual(len(database.get_all_saved_accounts()), 2)
        for game, level in (("hsr", 70), ("genshin", 60)):
            roster = database.get_roster_data(game, self.UID)
            self.assertEqual([c["level"] for c in roster], [level])
            self.assertEqual([r["name"] for r in roster[0]["relics"]], [f"Peça {game}"])
            database.save_game_account(self.UID, game, "Novo", level, 0)
            self.assertEqual(database.get_game_account(game, self.UID)["active_days"], 100 + level)

    def test_delete_can_target_one_game(self):
        database.init_db()
        self._two_games()
        response = TestClient(server.app).delete(f"/api/accounts/{self.UID}?game_id=hsr")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(database.get_roster_data("hsr", self.UID), [])
        self.assertEqual(len(database.get_roster_data("genshin", self.UID)[0]["relics"]), 1)
        database.delete_account_profile(self.UID)
        self.assertEqual(database.get_all_saved_accounts(), [])

    def _old_database(self):
        with patch.object(database, "MIGRATIONS", database.MIGRATIONS[:2]):
            database.init_db()
        with contextlib.closing(sqlite3.connect(self.path)) as conn:
            conn.execute("INSERT INTO game_accounts VALUES ('1','hsr','A',70,5,'2026-01-01')")
            conn.execute("INSERT INTO characters (uid, game_id, name, level, skills_json) VALUES ('1','hsr','Ana',80,'[]')")
            conn.execute("INSERT INTO character_relics (id, uid, character_name, name, slot) VALUES (42,'1','Ana','Peça','2')")
            conn.commit()

    def test_migration_preserves_rows_and_ids(self):
        self._old_database()
        database.init_db()
        with contextlib.closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], database.CURRENT_DB_VERSION)
            self.assertEqual(
                conn.execute("SELECT id, game_id, uid, character_name, name FROM character_relics").fetchall(),
                [(42, "hsr", "1", "Ana", "Peça")],
            )
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            for table, key in (("game_accounts", ["game_id", "uid"]), ("characters", ["game_id", "uid", "name"])):
                info = [r for r in conn.execute(f"PRAGMA table_info({table})") if r[5]]
                self.assertEqual([r[1] for r in sorted(info, key=lambda r: r[5])], key)
        self.assertEqual(database.get_roster_data("hsr", "1")[0]["relics"][0]["name"], "Peça")

    def test_migration_failure_keeps_the_old_tables(self):
        self._old_database()
        original = database._migrate_game_scoped_keys

        def fail_at_the_end(cursor):
            original(cursor)
            raise sqlite3.OperationalError("disco cheio")

        steps = database.MIGRATIONS[:2] + [(8, "chaves com game_id", fail_at_the_end)]
        with patch.object(database, "MIGRATIONS", steps), self.assertLogs(database.logger, "ERROR"):
            with self.assertRaises(sqlite3.OperationalError):
                database.init_db()
        with contextlib.closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 7)
            self.assertEqual(conn.execute("SELECT id FROM character_relics").fetchall(), [(42,)])
            leftovers = conn.execute("SELECT name FROM sqlite_master WHERE name LIKE '%_old'").fetchall()
            self.assertEqual(leftovers, [])


class TestPreliminaryGuides(unittest.TestCase):
    def test_reader_and_writer_share_the_data_folder(self):
        self.assertEqual(ai_build_generator.BASE_DIR, meta_comparator.BASE_DIR)

    def test_existing_guide_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "hsr", "guias")
            os.makedirs(folder)
            path = os.path.join(folder, "acheron.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# Guia de Build - Acheron\nDados extraídos do site Prydwen.gg.\n")
            with (
                patch.object(ai_build_generator, "BASE_DIR", tmp),
                patch.object(ai_build_generator, "find_best_guide_file", return_value=""),
            ):
                result = ai_build_generator.AIBuildGenerator.get_or_generate_guide("hsr", "Acheron")
            self.assertEqual(result, path)
            with open(path, encoding="utf-8") as handle:
                self.assertIn("Prydwen", handle.read())


class TestAutoLogin(unittest.TestCase):
    def test_login_gives_up_and_closes_the_browser(self):
        page = MagicMock(goto=AsyncMock(), is_closed=MagicMock(return_value=False))
        context = MagicMock(new_page=AsyncMock(return_value=page), cookies=AsyncMock(return_value=[]))
        browser = MagicMock(new_context=AsyncMock(return_value=context), close=AsyncMock())
        manager = MagicMock(__aenter__=AsyncMock(), __aexit__=AsyncMock(return_value=False))
        with (
            patch.object(auth, "async_playwright", return_value=manager),
            patch.object(auth, "_launch_login_browser", AsyncMock(return_value=browser)),
            patch.object(auth, "LOGIN_TIMEOUT_SEC", 0),
        ):
            with self.assertRaises(TimeoutError):
                asyncio.run(auth.capturar_cookies_hoyolab())
        browser.close.assert_awaited_once()

    def test_state_leaves_running_after_the_timeout(self):
        state = {"status": "running", "error": ""}
        failure = AsyncMock(side_effect=TimeoutError("Login não concluído"))
        with patch.object(config_service, "_AUTO_LOGIN_STATE", state), patch.object(
            config_service, "capturar_cookies_hoyolab", failure
        ):
            config_service.execute_auto_login_background()
        self.assertEqual(state["status"], "error")

    def test_unavailable_without_display_or_playwright(self):
        with patch.object(auth, "async_playwright", object()), patch.object(auth.sys, "platform", "linux"):
            with patch.dict(os.environ, {"DISPLAY": "", "WAYLAND_DISPLAY": ""}):
                self.assertFalse(auth.is_auto_login_available())
            with patch.dict(os.environ, {"DISPLAY": ":0"}):
                self.assertTrue(auth.is_auto_login_available())
        with patch.object(auth, "async_playwright", None):
            self.assertFalse(auth.is_auto_login_available())

    def test_headless_server_refuses_and_hides_the_button(self):
        client = TestClient(server.app)
        with (
            patch("routers.config.is_auto_login_available", return_value=False),
            patch("services.config_service.is_auto_login_available", return_value=False),
            patch("routers.config.execute_auto_login_background") as run,
        ):
            self.assertEqual(client.post("/api/login/auto").status_code, 409)
            self.assertFalse(client.get("/api/config").json()["auto_login_available"])
        run.assert_not_called()
        with open(os.path.join(ROOT, "static", "js", "modules", "config_manager.js"), encoding="utf-8") as handle:
            self.assertIn("config.auto_login_available === false", handle.read())


class TestRoadmapSimulation(unittest.TestCase):
    def test_stops_early_when_the_answer_is_clear(self):
        target = [{"banner_type": "character", "copies": 1}]
        self.assertEqual(simulate_gacha_roadmap("hsr", 2000, target)["num_simulations"], 2000)
        self.assertEqual(simulate_gacha_roadmap("hsr", 0, target)["combined_success_rate"], 0.0)

    def test_uncertain_answer_keeps_running_and_stays_accurate(self):
        random.seed(7)
        target = [{"banner_type": "character", "copies": 1}]
        adaptive = simulate_gacha_roadmap("hsr", 80, target, include_cashback=False)
        self.assertGreater(adaptive["num_simulations"], 2000)
        self.assertLess(adaptive["num_simulations"], 10000)
        with patch("calculators.gacha_math._ROADMAP_MAX_ERROR", 0.0):
            full = simulate_gacha_roadmap("hsr", 80, target, include_cashback=False, num_simulations=30000)
        self.assertEqual(full["num_simulations"], 30000)
        self.assertAlmostEqual(adaptive["combined_success_rate"], full["combined_success_rate"], delta=3.0)

    def test_only_one_heavy_simulation_at_a_time(self):
        running, peak, guard = [0], [0], threading.Lock()

        def heavy():
            with guard:
                running[0] += 1
                peak[0] = max(peak[0], running[0])
            time.sleep(0.02)
            with guard:
                running[0] -= 1
            return True

        async def burst():
            return await asyncio.gather(*(offload.run_heavy_simulation(heavy) for _ in range(4)))

        with patch.object(offload, "_HEAVY_SIMULATION_LOCK", asyncio.Lock()):
            self.assertEqual(asyncio.run(burst()), [True] * 4)
        self.assertEqual(peak[0], 1)


if __name__ == "__main__":
    unittest.main()

"""Suíte offline para Etapa 1 da aba 03 Endgame:
- Histórico permanente endgame_cycle_history + backfill idempotente + paginação
- Cálculo de team_cost (5★ limitado + constelações/eidolons + arma 5★ limitada), avg_rv_score, MVPs, núcleos, diff e benched
- Calculadora pura de Action Value (HSR) com Ciclo 0 = 150 AV, Ciclo 1 = 100 AV, Vonwacq, Águia 4p e DDD
- Upgrade do Team Matcher (afinidade de ciclo + pareamento anti-conflito)
- Endpoints FastAPI /api/endgame/{game_id}/analytics e /api/endgame/hsr/simulate-av
"""

import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import tests  # isola o banco real
import database
from calculators.action_value import (
    CYCLE_0_AV,
    NEXT_CYCLE_AV,
    simulate_hsr_action_value,
)
from server import app
from services import endgame_service, team_matcher_service


class TestEndgameCycleHistoryDB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig_db = database.DATABASE_NAME
        database.DATABASE_NAME = os.path.join(self.tmp.name, "test_endgame.db")
        database._DB_SCHEMA_READY_PATHS.clear()
        database.init_db()
        endgame_service.invalidate_endgame_cache()

    def tearDown(self):
        endgame_service.invalidate_endgame_cache()
        database.DATABASE_NAME = self.orig_db
        database._DB_SCHEMA_READY_PATHS.clear()
        self.tmp.cleanup()

    def test_multiple_schedule_ids_never_overwrite_and_paginate(self):
        uid = "600111222"
        cycle_1 = [
            {
                "id": "moc",
                "name": "Caos da Memória (MoC)",
                "schedule_id": "1001",
                "stage": "Piso 12",
                "stars": 3,
                "max_stars": 3,
                "cycles_used": 4,
                "begin_at": "2026-09-01T09:00:00Z",
                "reset_at": "2026-10-13T09:00:00Z",
                "teams": [
                    {
                        "name": "Lado 1",
                        "boss": {"name": "Boss Alpha", "icon": ""},
                        "characters": [{"name": "Acheron", "rarity": 5, "rank_str": "E0"}],
                    }
                ],
            }
        ]
        cycle_2 = [
            {
                "id": "moc",
                "name": "Caos da Memória (MoC)",
                "schedule_id": "1002",
                "stage": "Piso 12",
                "stars": 3,
                "max_stars": 3,
                "cycles_used": 2,
                "begin_at": "2026-10-13T09:00:00Z",
                "reset_at": "2026-11-24T09:00:00Z",
                "teams": [
                    {
                        "name": "Lado 1",
                        "boss": {"name": "Boss Beta", "icon": ""},
                        "characters": [{"name": "Acheron", "rarity": 5, "rank_str": "E1"}],
                    }
                ],
            }
        ]

        database.save_endgame_data(uid, "hsr", cycle_1)
        database.save_endgame_data(uid, "hsr", cycle_2)

        all_rows, total = database.get_endgame_cycle_history("hsr", uid=uid, mode_id="moc", limit=10, offset=0)
        self.assertEqual(total, 2)
        self.assertEqual(all_rows[0]["schedule_id"], "1002")
        self.assertEqual(all_rows[1]["schedule_id"], "1001")
        self.assertEqual(all_rows[0]["total_cycles"], 2)
        self.assertEqual(all_rows[1]["total_cycles"], 4)

        page2, total2 = database.get_endgame_cycle_history("hsr", uid=uid, mode_id="moc", limit=1, offset=1)
        self.assertEqual(total2, 2)
        self.assertEqual(len(page2), 1)
        self.assertEqual(page2[0]["schedule_id"], "1001")

    def test_backfill_is_idempotent(self):
        uid = "600333444"
        legacy_modes = [
            {
                "id": "spiral_abyss",
                "name": "Abismo Espiral",
                "stage": "Piso 12 (Câmaras 1–3)",
                "stars": 9,
                "max_stars": 9,
                "total_battles": 12,
                "total_wins": 12,
                "begin_at": "2026-10-16T09:00:00Z",
                "reset_at": "2026-11-16T09:00:00Z",
                "teams": [
                    {
                        "name": "Câmara 3 — 1ª Metade",
                        "characters": [{"name": "Neuvillette", "rarity": 5, "rank_str": "C0"}],
                    }
                ],
            }
        ]
        # Inserção direta em endgame_records simulando banco legado antes da migração
        with database.get_connection() as conn:
            conn.execute(
                "INSERT INTO endgame_records (uid, game_id, modes_json, raw_md, updated_at) VALUES (?, ?, ?, ?, ?)",
                (uid, "genshin", json.dumps(legacy_modes), "", "2026-10-20T12:00:00"),
            )

        written_1 = database.backfill_endgame_cycle_history()
        written_2 = database.backfill_endgame_cycle_history()
        self.assertEqual(written_1, 1)
        self.assertEqual(written_2, 1)

        rows, total = database.get_endgame_cycle_history("genshin", uid=uid)
        self.assertEqual(total, 1)
        self.assertEqual(rows[0]["battles"], 12)
        self.assertEqual(rows[0]["wins"], 12)


class TestEndgameAnalyticsService(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig_db = database.DATABASE_NAME
        database.DATABASE_NAME = os.path.join(self.tmp.name, "test_analytics.db")
        database._DB_SCHEMA_READY_PATHS.clear()
        database.init_db()
        endgame_service.invalidate_endgame_cache()

        self.uid = "600999000"
        with database.get_connection() as conn:
            conn.execute(
                "INSERT INTO game_accounts (uid, game_id, nickname, level, active_days, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (self.uid, "hsr", "TrailTester", 70, 100, "2026-10-20T12:00:00"),
            )
        database.set_active_account("hsr", self.uid)
        self.fake_roster = [
            {
                "id": "1308",
                "name": "Acheron",
                "rarity": 5,
                "element": "lightning",
                "rank_str": "E2",
                "level": 80,
                "overall_score": 82.0,
                "overall_grade": "SS",
                "weapon": {"name": "Limited Signature LC", "rarity": 5, "rank": 1, "icon": "https://example.com/lc.png"},
            },
            {
                "id": "1209",
                "name": "Yanqing",
                "rarity": 5,
                "element": "ice",
                "rank_str": "E1",
                "level": 80,
                "overall_score": 50.0,
                "overall_grade": "A",
                "weapon": {"name": "Cruising in the Stellar Sea", "rarity": 5, "rank": 5, "icon": ""},
            },
            {
                "id": "1211",
                "name": "Pela",
                "rarity": 4,
                "element": "ice",
                "rank_str": "E6",
                "level": 80,
                "overall_score": 68.0,
                "overall_grade": "S",
                "weapon": {"name": "Resolution Shines", "rarity": 4, "rank": 5, "icon": ""},
            },
            {
                "id": "8001",
                "name": "Trailblazer",
                "rarity": 5,
                "element": "ice",
                "rank_str": "E6",
                "level": 80,
                "overall_score": 60.0,
                "overall_grade": "S",
                "weapon": {"name": "4 Star LC", "rarity": 4, "rank": 5, "icon": ""},
            },
            {
                "id": "1310",
                "name": "Firefly",
                "rarity": 5,
                "element": "fire",
                "rank_str": "E0",
                "level": 80,
                "overall_score": 78.0,
                "overall_grade": "SS",
                "weapon": {"name": "4 Star Break LC", "rarity": 4, "rank": 5, "icon": ""},
            },
        ]

        # Dois ciclos distintos para validar diff, MVPs e synergy_cores (Acheron + Pela aparecem 2x)
        database.save_endgame_data(
            self.uid,
            "hsr",
            [
                {
                    "id": "moc",
                    "name": "Caos da Memória (MoC)",
                    "schedule_id": "2001",
                    "stage": "Piso 12",
                    "stars": 3,
                    "max_stars": 3,
                    "cycles_used": 5,
                    "begin_at": "2026-09-01T09:00:00Z",
                    "reset_at": "2026-10-13T09:00:00Z",
                    "teams": [
                        {
                            "name": "Lado 1",
                            "boss": {"name": "Hoolay", "icon": "https://example.com/boss.png"},
                            "characters": [
                                {"id": "1308", "name": "Acheron", "rarity": 5, "rank_str": "E2", "element": "lightning"},
                                {"id": "1211", "name": "Pela", "rarity": 4, "rank_str": "E6", "element": "ice"},
                                {"id": "1209", "name": "Yanqing", "rarity": 5, "rank_str": "E1", "element": "ice"},
                                {"id": "8001", "name": "Trailblazer", "rarity": 5, "rank_str": "E6", "element": "ice"},
                            ],
                        }
                    ],
                }
            ],
        )
        database.save_endgame_data(
            self.uid,
            "hsr",
            [
                {
                    "id": "moc",
                    "name": "Caos da Memória (MoC)",
                    "schedule_id": "2002",
                    "stage": "Piso 12",
                    "stars": 3,
                    "max_stars": 3,
                    "cycles_used": 3,
                    "begin_at": "2026-10-13T09:00:00Z",
                    "reset_at": "2026-11-24T09:00:00Z",
                    "teams": [
                        {
                            "name": "Lado 1",
                            "boss": {"name": "Hoolay", "icon": "https://example.com/boss.png"},
                            "characters": [
                                {"id": "1308", "name": "Acheron", "rarity": 5, "rank_str": "E2", "element": "lightning"},
                                {"id": "1211", "name": "Pela", "rarity": 4, "rank_str": "E6", "element": "ice"},
                                {"id": "1209", "name": "Yanqing", "rarity": 5, "rank_str": "E1", "element": "ice"},
                                {"id": "8001", "name": "Trailblazer", "rarity": 5, "rank_str": "E6", "element": "ice"},
                            ],
                        }
                    ],
                }
            ],
        )

    def tearDown(self):
        endgame_service.invalidate_endgame_cache()
        database.DATABASE_NAME = self.orig_db
        database._DB_SCHEMA_READY_PATHS.clear()
        self.tmp.cleanup()

    def test_cost_rv_mvps_cores_diff_and_benched(self):
        async def _run():
            with (
                patch("services.endgame_service.get_roster", new=AsyncMock(return_value=self.fake_roster)),
                patch("services.gacha_tracker_service.get_standard_5stars_set", return_value={"yanqing"}),
                patch(
                    "scrapers.gacha_catalog_scraper.load_gacha_catalog",
                    return_value={
                        "items": {
                            "1": {
                                "item_id": "24001",
                                "name_en": "Cruising in the Stellar Sea",
                                "name_pt": "Cruzeiro no Mar Estelar",
                                "item_type": "weapon",
                                "is_standard": False,
                                "aliases": ["cruising in the stellar sea"],
                            },
                            "2": {
                                "item_id": "23024",
                                "name_en": "Limited Signature LC",
                                "name_pt": "Cone Assinatura",
                                "item_type": "weapon",
                                "is_standard": False,
                                "aliases": ["limited signature lc"],
                            },
                        }
                    },
                ),
            ):
                return await endgame_service.get_endgame_analytics("hsr", mode_id="moc")

        res = asyncio.run(_run())
        self.assertEqual(res["total_history_records"], 2)
        # Cost esperado: Acheron E2 (1 + 2 = 3) + Limited Signature LC S1 (1) = 4
        # Yanqing (standard), Pela (4★), Trailblazer (protagonista) e Herta LC (24001) = 0
        self.assertEqual(len(res["side_telemetry"]), 1)
        side = res["side_telemetry"][0]
        self.assertEqual(side["team_cost"], 4)
        self.assertAlmostEqual(side["avg_rv_score"], (82.0 + 50.0 + 68.0 + 60.0) / 4.0, places=1)
        self.assertEqual(side["avg_rv_grade"], "S")

        # Diff: 3 - 5 = -2 ciclos
        diff = res["cycle_diff"]
        self.assertTrue(diff["has_previous"])
        self.assertEqual(diff["delta_cycles"], -2)

        # MVPs e Núcleos
        self.assertGreaterEqual(len(res["character_usage"]), 4)
        self.assertEqual(res["character_usage"][0]["appearances"], 2)
        self.assertTrue(any(c["size"] == 2 and c["appearances"] == 2 for c in res["synergy_cores"]))

        # Banco de reservas: Firefly (5★ SS) nunca foi escalada
        benched_names = [b["name"] for b in res["benched_report"]]
        self.assertIn("Firefly", benched_names)
        self.assertNotIn("Acheron", benched_names)

        # Mapa de chefes
        self.assertEqual(len(res["boss_history"]), 1)
        self.assertEqual(res["boss_history"][0]["name"], "Hoolay")
        self.assertEqual(res["boss_history"][0]["appearances"], 2)
        self.assertEqual(res["boss_history"][0]["avg_cycles"], 4.0)


class TestActionValueCalculator(unittest.TestCase):
    def test_cycle_boundaries_and_134_spd_two_actions(self):
        res = simulate_hsr_action_value(
            [{"name": "Carry", "base_spd": 134.0}],
            cycles=1,
            lang="pt",
        )
        self.assertEqual(res["max_av"], CYCLE_0_AV + NEXT_CYCLE_AV)
        char_s = res["characters"][0]
        self.assertEqual(char_s["actions_cycle_0"], 2)
        self.assertLessEqual(res["timeline"][0]["av_timestamp"], 150.0)
        self.assertLessEqual(res["timeline"][1]["av_timestamp"], 150.0)

    def test_vonwacq_eagle_and_ddd_advance(self):
        base = simulate_hsr_action_value(
            [
                {"name": "Support", "base_spd": 160.0, "ult_every": 1},
                {"name": "DPS", "base_spd": 120.0, "ult_every": 5},
            ],
            cycles=0,
        )
        boosted = simulate_hsr_action_value(
            [
                {
                    "name": "Support",
                    "base_spd": 160.0,
                    "vonwacq": True,
                    "eagle_4pc": True,
                    "ddd_level": 5,
                    "ult_every": 1,
                },
                {"name": "DPS", "base_spd": 120.0, "ult_every": 5},
            ],
            cycles=0,
        )
        sup_base_av1 = next(e["av_timestamp"] for e in base["timeline"] if e["actor"] == "Support")
        sup_boost_av1 = next(e["av_timestamp"] for e in boosted["timeline"] if e["actor"] == "Support")
        self.assertAlmostEqual(sup_boost_av1, sup_base_av1 * 0.6, delta=0.1)
        self.assertGreater(
            boosted["characters"][0]["total_actions"],
            base["characters"][0]["total_actions"],
        )
        # DPS também ganha avanço de equipe pelo DDD S5
        dps_base_av1 = next(e["av_timestamp"] for e in base["timeline"] if e["actor"] == "DPS")
        dps_boost_av1 = next(e["av_timestamp"] for e in boosted["timeline"] if e["actor"] == "DPS")
        self.assertLess(dps_boost_av1, dps_base_av1)

    def _solo(self, cycles=0, **actor):
        return simulate_hsr_action_value([{"name": "X", **actor}], cycles=cycles)

    def test_percent_buff_applies_to_base_speed_only(self):
        """102 de base + 32 de bota e subs com buff de 30% dá 164,6; sobre o total daria 174,2."""
        char = self._solo(base_spd=102.0, spd_buff_flat=32.0, spd_buff_pct=30.0)["characters"][0]
        self.assertAlmostEqual(char["effective_spd"], 164.6, places=2)

    def test_vonwacq_needs_120_speed_before_percent_buffs(self):
        def first_turn(**actor):
            event = self._solo(vonwacq=True, **actor)["timeline"][0]
            return event["av_timestamp"], event["advance_tags"]

        self.assertEqual(first_turn(base_spd=95.0), (105.26, []))
        self.assertEqual(first_turn(base_spd=100.0, spd_buff_flat=20.0), (50.0, ["Vonwacq"]))
        self.assertEqual(first_turn(base_spd=100.0, spd_buff_pct=50.0), (66.67, []))

    def test_known_speed_breakpoints(self):
        actions = lambda spd, cycles: self._solo(cycles=cycles, base_spd=spd)["characters"][0]["total_actions"]
        self.assertEqual([actions(133.3, 0), actions(133.4, 0), actions(200.0, 0)], [1, 2, 3])
        self.assertEqual(actions(142.9, 2), 5)
        self.assertEqual(actions(160.0, 1), 4)

    def test_missing_speed_is_measured_in_flat_speed(self):
        """O que falta vem de sub e bota, então não é multiplicado pelo buff em %."""
        char = self._solo(base_spd=100.0, spd_buff_flat=20.0, spd_buff_pct=10.0)["characters"][0]
        self.assertAlmostEqual(char["needed_spd_delta"], 133.34 - 130.0, delta=0.1)

    def test_breakpoint_alert_near_134(self):
        res = simulate_hsr_action_value([{"name": "DPS", "base_spd": 132.5}], cycles=0, lang="pt")
        c = res["characters"][0]
        self.assertEqual(c["actions_cycle_0"], 1)
        self.assertIsNotNone(c["needed_spd_delta"])
        self.assertAlmostEqual(c["needed_spd_delta"], 0.9, delta=0.3)
        self.assertIn("VEL", c["breakpoint_alert"])


class TestTeamMatcherUpgrade(unittest.TestCase):
    def test_affinity_and_conflict_free_pairing(self):
        fake_archetypes = [
            {
                "team_id": "t1",
                "team_name": "Team A",
                "mode": "MoC",
                "recommended_buffs_bosses": "Good vs Hoolay",
                "members": [
                    {"name": "A1", "role": "DPS", "element": "Fire"},
                    {"name": "A2", "role": "Buffer", "element": "Ice"},
                ],
            },
            {
                "team_id": "t2",
                "team_name": "Team B",
                "mode": "MoC",
                "recommended_buffs_bosses": "General",
                "members": [
                    {"name": "B1", "role": "DPS", "element": "Quantum"},
                    {"name": "B2", "role": "Sustain", "element": "Wind"},
                ],
            },
        ]
        fake_roster = [
            {"name": "A1", "element": "Fire", "level": 80, "rarity": 5, "rank_str": "E0"},
            {"name": "A2", "element": "Ice", "level": 80, "rarity": 5, "rank_str": "E0"},
            {"name": "B1", "element": "Quantum", "level": 80, "rarity": 5, "rank_str": "E0"},
            {"name": "B2", "element": "Wind", "level": 80, "rarity": 5, "rank_str": "E0"},
        ]
        fake_endgame = {
            "modes": [
                {
                    "id": "moc",
                    "teams": [
                        {
                            "boss": {"name": "Hoolay"},
                            "characters": [{"name": "A1", "element": "Fire"}],
                        }
                    ],
                }
            ]
        }

        with (
            patch("services.team_matcher_service.load_team_archetypes", return_value=fake_archetypes),
            patch("database.get_active_uid", return_value="123"),
            patch("database.get_roster_data", return_value=fake_roster),
            patch("database.get_endgame_data", return_value=fake_endgame),
        ):
            res = team_matcher_service.match_endgame_teams("hsr", lang="pt")

        self.assertGreater(res.teams[0].cycle_affinity_score, 0)
        self.assertIsNotNone(res.recommended_pairing)
        self.assertTrue(res.recommended_pairing.conflict_free)
        self.assertEqual(
            {res.recommended_pairing.side_1_team_id, res.recommended_pairing.side_2_team_id},
            {"t1", "t2"},
        )


class TestEndgameEndpoints(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_simulate_av_endpoint(self):
        resp = self.client.post(
            "/api/endgame/hsr/simulate-av",
            json={
                "cycles": 1,
                "lang": "pt",
                "characters": [
                    {"name": "Bronya", "base_spd": 134.0, "vonwacq": True},
                    {"name": "Blade", "base_spd": 135.0},
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["max_av"], 250.0)
        self.assertEqual(len(body["characters"]), 2)
        self.assertGreaterEqual(len(body["timeline"]), 4)

    def test_analytics_endpoint_invalid_game(self):
        resp = self.client.get("/api/endgame/invalid_game/analytics")
        self.assertEqual(resp.status_code, 400)

    def test_analytics_endpoint_mocked(self):
        fake_payload = {
            "status": "success",
            "game_id": "hsr",
            "uid": "600",
            "mode_filter": "all",
            "total_history_records": 0,
            "limit": 30,
            "offset": 0,
            "summary": {
                "current_stars": 0,
                "current_max_stars": 0,
                "avg_team_cost": 0.0,
                "avg_rv_score": 0.0,
                "avg_rv_grade": "N/A",
                "archived_cycles": 0,
                "no_reset_rate": None,
                "total_sides_analyzed": 0,
            },
            "cycle_timeline": [],
            "cycle_diff": None,
            "side_telemetry": [],
            "character_usage": [],
            "synergy_cores": [],
            "benched_report": [],
            "boss_history": [],
            "has_gacha_data": False,
        }
        with patch("routers.endgame.get_endgame_analytics", new=AsyncMock(return_value=fake_payload)):
            resp = self.client.get("/api/endgame/hsr/analytics?mode_id=all&limit=10&offset=0")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["game_id"], "hsr")


if __name__ == "__main__":
    unittest.main()

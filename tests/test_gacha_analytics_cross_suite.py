"""Suíte offline para Analytics Profundo, Cruzamentos (RV/Endgame/Lacunas) e Simulador Roadmap."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

import tests  # isola o banco real
import database
from calculators.gacha_math import (
    compute_theoretical_benchmarks,
    estimate_cashback_pulls,
    simulate_gacha_roadmap,
)
from server import app
from services.gacha_analytics_service import (
    get_gacha_cross_analysis,
    get_gacha_deep_analytics,
    invalidate_gacha_analytics_cache,
)
from services.gacha_tracker_service import get_standard_5stars_set


class TestGachaAnalyticsCrossSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_gacha_analytics.db")
        self.orig_db_name = database.DATABASE_NAME
        database.DATABASE_NAME = self.db_path
        database.init_db()
        invalidate_gacha_analytics_cache()

    def tearDown(self):
        invalidate_gacha_analytics_cache()
        database.DATABASE_NAME = self.orig_db_name
        self.tmpdir.cleanup()

    def test_theoretical_benchmarks_and_cashback_rules(self):
        b_hsr = compute_theoretical_benchmarks("hsr", "character")
        self.assertEqual(b_hsr["expected_win_rate_pct"], 56.25)
        self.assertTrue(55.0 <= b_hsr["expected_5star_pity"] <= 68.0)

        b_gi = compute_theoretical_benchmarks("genshin", "character")
        self.assertEqual(b_gi["expected_win_rate_pct"], 55.0)

        b_zzz = compute_theoretical_benchmarks("zzz", "character")
        self.assertEqual(b_zzz["expected_win_rate_pct"], 50.0)

        # Cashback Genshin (div 5): 1a cópia 4* = 0, 2a = 2, 8a = 5; arma 4* = 2
        gi_pulls = [
            {"item_name": "Bennett", "item_type": "character", "rarity": 4, "time": "2026-01-01 10:00:00"}
            for _ in range(8)
        ] + [
            {"item_name": "Favonius Sword", "item_type": "weapon", "rarity": 4, "time": "2026-01-02 10:00:00"}
        ]
        cb_gi = estimate_cashback_pulls("genshin", gi_pulls)
        # 0 + 6*2 + 5 + 2 = 19 brilhos -> 3.8 tiros
        self.assertEqual(cb_gi["cashback_currency"], 19)
        self.assertAlmostEqual(cb_gi["cashback_pulls"], 3.8, places=1)

        # Cashback HSR (div 20): 1a cópia = 0, 2a = 8, cone 5* = 40 -> 48 -> 2.4 tiros
        hsr_pulls = [
            {"item_name": "Dan Heng", "item_type": "character", "rarity": 4, "time": "2026-02-01 10:00:00"},
            {"item_name": "Dan Heng", "item_type": "character", "rarity": 4, "time": "2026-02-02 10:00:00"},
            {"item_name": "Along the Passing Shore", "item_type": "weapon", "rarity": 5, "time": "2026-02-03 10:00:00"},
        ]
        cb_hsr = estimate_cashback_pulls("hsr", hsr_pulls)
        self.assertEqual(cb_hsr["cashback_currency"], 48)
        self.assertAlmostEqual(cb_hsr["cashback_pulls"], 2.4, places=1)

    def test_deep_analytics_timeline_multi5_saboteurs_and_records(self):
        pulls = []
        # 10 tiros 3* antes de Bailu (loss no pity 11)
        for i in range(1, 11):
            pulls.append({
                "id": f"p_{i}", "name": "Arrows", "item_type": "weapon", "rarity": 3,
                "gacha_type": "11", "banner_category": "character", "time": f"2026-05-01 10:{i:02d}:00",
            })
        pulls.append({
            "id": "p_bailu", "name": "Bailu", "item_type": "character", "rarity": 5,
            "gacha_type": "11", "banner_category": "character", "time": "2026-05-01 10:20:00",
        })
        # Double 5* (Acheron apenas 3 tiros depois!)
        for i in range(1, 3):
            pulls.append({
                "id": f"p_d_{i}", "name": "Arrows", "item_type": "weapon", "rarity": 3,
                "gacha_type": "11", "banner_category": "character", "time": f"2026-05-01 10:2{i}:00",
            })
        pulls.append({
            "id": "p_ach", "name": "Acheron", "item_type": "character", "rarity": 5,
            "gacha_type": "11", "banner_category": "character", "time": "2026-05-01 10:25:00",
        })
        pulls.append({
            "id": "p_dh", "name": "Dan Heng", "item_type": "character", "rarity": 4,
            "gacha_type": "11", "banner_category": "character", "time": "2026-05-02 10:00:00",
        })
        database.save_gacha_pulls("hsr", "700100", pulls)
        database.recompute_gacha_pull_metrics("hsr", "700100", get_standard_5stars_set("hsr"))
        database.set_active_account("hsr", "700100")

        res = self.client.get("/api/gacha/tracker/hsr/analytics?uid=700100")
        self.assertEqual(res.status_code, 200)
        a = res.json()
        self.assertEqual(a["total_5stars"], 2)
        self.assertEqual(len(a["pity_timeline"]), 2)
        self.assertEqual(a["pity_timeline"][0]["outcome"], "loss")
        self.assertEqual(a["pity_timeline"][1]["outcome"], "guaranteed")
        self.assertEqual(a["pity_timeline"][1]["pity"], 3)
        self.assertEqual(a["pity_timeline"][1]["moving_avg_5"], 7.0)  # (11+3)/2
        self.assertEqual(len(a["luck_benchmark"]["radar_axes"]), 5)
        self.assertEqual(len(a["fifty_fifty_breakdown"]["saboteurs"]), 1)
        self.assertEqual(a["fifty_fifty_breakdown"]["saboteurs"][0]["name"], "Bailu")
        self.assertEqual(a["fifty_fifty_breakdown"]["saboteurs"][0]["pulls_drained"], 11)
        self.assertEqual(len(a["records"]["multi_5star_sessions"]), 1)
        self.assertEqual(a["records"]["fastest_5star_name"], "Acheron")
        self.assertEqual(a["records"]["fastest_5star_pity"], 3)
        self.assertEqual(a["four_star_stats"]["total_4stars"], 1)
        self.assertEqual(len(a["weekday_distribution"]), 7)

    def test_cross_analysis_roi_tags_true_cost_and_goals_alignment(self):
        pulls = []
        # Bailu loss no pity 70 -> Acheron guaranteed no pity 75 (true_cost = 145!)
        for i in range(69):
            pulls.append({"id": f"x1_{i}", "name": "Arrows", "item_type": "weapon", "rarity": 3, "gacha_type": "11", "banner_category": "character", "time": f"2026-04-01 00:{i%60:02d}:{i//60:02d}"})
        pulls.append({"id": "x_bailu", "name": "Bailu", "item_type": "character", "rarity": 5, "gacha_type": "11", "banner_category": "character", "time": "2026-04-01 02:00:00"})
        for i in range(74):
            pulls.append({"id": f"x2_{i}", "name": "Arrows", "item_type": "weapon", "rarity": 3, "gacha_type": "11", "banner_category": "character", "time": f"2026-04-02 00:{i%60:02d}:{i//60:02d}"})
        pulls.append({"id": "x_ach", "name": "Acheron", "item_type": "character", "rarity": 5, "gacha_type": "11", "banner_category": "character", "time": "2026-04-02 02:00:00"})
        # Firefly (Vaga-lume em PT) no pity 10 (gold_carry!)
        for i in range(9):
            pulls.append({"id": f"x3_{i}", "name": "Arrows", "item_type": "weapon", "rarity": 3, "gacha_type": "11", "banner_category": "character", "time": f"2026-04-03 00:{i:02d}:00"})
        pulls.append({"id": "x_ff", "name": "Firefly", "item_type": "character", "rarity": 5, "gacha_type": "11", "banner_category": "character", "time": "2026-04-03 02:00:00"})
        # Argenti no pity 20 sem build -> unbuilt_new
        pulls.append({"id": "x_arg", "name": "Argenti", "item_type": "character", "rarity": 5, "gacha_type": "11", "banner_category": "character", "time": "2026-04-04 02:00:00"})
        database.save_gacha_pulls("hsr", "700200", pulls)
        database.set_active_account("hsr", "700200")

        # Salva endgame com Vaga-lume (PT-BR!)
        database.save_endgame_data(
            "700200",
            "hsr",
            [{"id": "moc", "badge": "MoC", "teams": [{"characters": [{"name": "Vaga-lume"}]}]}],
        )
        database.save_gacha_goal(
            game_id="hsr", character_name="Robin", target_rank_str="E0",
            current_pulls=30, current_pity=0, is_guaranteed=False,
            target_days=21, has_daily_pass=False, success_rate=50.0, projected_pulls=50,
        )

        fake_roster = [
            {"name": "Acheron", "overall_score": 68.0, "overall_grade": "A", "rank_str": "E0", "equipped_pieces": 6},
            {"name": "Vaga-lume", "overall_score": 92.0, "overall_grade": "SS", "rank_str": "E0", "equipped_pieces": 6},
            {"name": "Bailu", "overall_score": 30.0, "overall_grade": "C", "rank_str": "E0", "equipped_pieces": 6},
        ]
        with patch(
            "services.gacha_analytics_service.analyze_account_gaps",
            return_value={"pull_recommendations": [{"character": "Robin", "reason": "Buffer universal"}], "critical_gaps": [], "elemental_coverage": {}},
        ):
            cross = get_gacha_cross_analysis("hsr", uid="700200", roster_override=fake_roster, use_cache=False)

        by_name = {i.name: i for i in cross.character_roi}
        self.assertEqual(by_name["Acheron"].direct_pulls, 75)
        self.assertEqual(by_name["Acheron"].true_cost_pulls, 145)
        self.assertEqual(by_name["Acheron"].roi_tag, "heavy_investment")
        self.assertEqual(by_name["Vaga-lume"].roi_tag, "gold_carry")
        self.assertTrue(by_name["Vaga-lume"].used_in_endgame)
        self.assertEqual(by_name["Bailu"].roi_tag, "benched_sink")
        self.assertEqual(by_name["Argenti"].roi_tag, "unbuilt_new")
        self.assertEqual(len(cross.goals_gap_alignment), 1)
        self.assertTrue(cross.goals_gap_alignment[0].fills_gap)

    def test_roadmap_simulator_propagates_pity_and_cashback(self):
        res = simulate_gacha_roadmap(
            game_id="hsr",
            initial_pulls=200,
            char_pity=40,
            char_guaranteed=True,
            weapon_pity=10,
            weapon_guaranteed=False,
            monthly_income_pulls=60,
            include_cashback=True,
            num_simulations=1500,
            targets=[
                {"name": "Char A", "banner_type": "character", "copies": 1, "days_until": 0},
                {"name": "Cone A", "banner_type": "weapon", "copies": 1, "days_until": 21},
                {"name": "Char B", "banner_type": "character", "copies": 1, "days_until": 42},
            ],
        )
        self.assertEqual(len(res["stages"]), 3)
        self.assertGreater(res["stages"][0]["stage_success_rate"], 95.0)  # Guaranteed at pity 40 w/ 200 pulls
        self.assertGreaterEqual(res["stages"][0]["cumulative_success_rate"], res["stages"][1]["cumulative_success_rate"])
        self.assertGreaterEqual(res["stages"][1]["cumulative_success_rate"], res["stages"][2]["cumulative_success_rate"])
        self.assertGreater(res["cashback_extra_pulls_avg"], 0.0)

        # Endpoint HTTP
        http_res = self.client.post(
            "/api/gacha/simulate-roadmap",
            json={
                "game_id": "genshin",
                "initial_pulls": 120,
                "char_pity": 20,
                "char_guaranteed": False,
                "weapon_pity": 0,
                "weapon_guaranteed": False,
                "monthly_income_pulls": 30,
                "include_cashback": True,
                "targets": [
                    {"name": "Furina", "banner_type": "character", "copies": 1, "days_until": 0},
                    {"name": "Splendor", "banner_type": "weapon", "copies": 1, "days_until": 21},
                ],
            },
        )
        self.assertEqual(http_res.status_code, 200)
        self.assertEqual(len(http_res.json()["stages"]), 2)

    def test_analytics_cache_invalidation_on_delete(self):
        database.save_gacha_pulls(
            "zzz",
            "100555",
            [{"id": "z1", "name": "Ellen", "item_type": "character", "rarity": 5, "gacha_type": "2", "banner_category": "character", "time": "2026-06-01 10:00:00"}],
        )
        database.set_active_account("zzz", "100555")
        a1 = get_gacha_deep_analytics("zzz", uid="100555")
        self.assertEqual(a1.total_pulls, 1)

        del_res = self.client.delete("/api/gacha/tracker/zzz?uid=100555")
        self.assertEqual(del_res.status_code, 200)

        a2 = get_gacha_deep_analytics("zzz", uid="100555")
        self.assertEqual(a2.total_pulls, 0)

    def test_cross_analysis_returns_proxied_icon_urls_all_games(self):
        samples = [
            ("genshin", "600801", "Furina", "301", "https://enka.network/ui/UI_AvatarIcon_Furina.png"),
            ("hsr", "700801", "Acheron", "11", "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/character/1308.png"),
            ("zzz", "100801", "Ellen", "2", "https://enka.network/ui/zzz/IconRoleCircle22.png"),
        ]
        for gid, uid, cname, gtype, icon_raw in samples:
            database.save_gacha_pulls(
                gid,
                uid,
                [{"id": f"{gid}_ic1", "name": cname, "item_type": "character", "rarity": 5, "gacha_type": gtype, "banner_category": "character", "time": "2026-07-01 12:00:00"}],
            )
            database.set_active_account(gid, uid)
            fake_roster = [{"name": cname, "overall_score": 82.0, "overall_grade": "S", "equipped_pieces": 6, "icon": icon_raw}]
            with patch("database.get_endgame_data", return_value={"modes": []}):
                cross = get_gacha_cross_analysis(gid, uid=uid, roster_override=fake_roster, use_cache=False)
                self.assertEqual(len(cross.character_roi), 1)
                ic = cross.character_roi[0].icon_url
                self.assertTrue(ic.startswith("/api/proxy_image?"), f"Expected proxy URL for {gid}, got {ic}")
                self.assertIn("w=96", ic)
                self.assertIn("format=webp", ic)


if __name__ == "__main__":
    unittest.main()

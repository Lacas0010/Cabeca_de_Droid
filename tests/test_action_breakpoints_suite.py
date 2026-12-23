import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import tests  # isola o banco real
import meta_comparator
from server import app
from build_calculator import calculate_stat_breakpoints
from calculators import stat_breakpoints


class TestActionBreakpointsSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _run(self, game, goals, stats, subs=(), weapon="", source="guide", sets=()):
        context = {"goals": goals, "source": source, "sets": list(sets), "sub_priority": list(subs)}
        with patch.object(stat_breakpoints, "_get_guide_context", return_value=context):
            return calculate_stat_breakpoints(game, "Teste", stats, weapon)

    def _one(self, category, *args, **kwargs):
        found = [b for b in self._run(*args, **kwargs)["breakpoints"] if b["category"] == category]
        self.assertLessEqual(len(found), 1)
        return found[0] if found else None

    def test_speed_goal_and_next_tier(self):
        res = self._run("hsr", {"VEL": "134+"}, {"VEL": "135.2"})
        self.assertAlmostEqual(res["speed_action_value"], 74.0, delta=0.1)
        self.assertIn("2 ação", res["cycles_summary"])
        spd = res["breakpoints"][0]
        self.assertTrue(spd["is_reached"])
        self.assertIn("134.0 SPD", spd["status"])
        self.assertIn("143.0 SPD", spd["next_goal"])

    def test_low_speed_kit_is_not_asked_for_speed(self):
        """Castorice: o guia pede menos de 95 e a tela cobrava +33 de VEL."""
        spd = self._one("speed", "hsr", {"VEL": "<95"}, {"VEL": "87"})
        self.assertTrue(spd["is_reached"])
        self.assertNotIn("+", spd["next_goal"])
        above = self._one("speed", "hsr", {"VEL": "<95"}, {"VEL": "110"})
        self.assertEqual((above["is_reached"], above["next_goal"]), (False, "-15.0 SPD"))

    def test_base_and_relative_speed_branches_are_accepted(self):
        for goal in ("Base Speed / 134", "1-2 Speed slower than carry / 160+"):
            with self.subTest(goal=goal):
                self.assertTrue(self._one("speed", "hsr", {"VEL": goal}, {"VEL": "104"})["is_reached"])
        self.assertFalse(self._one("speed", "hsr", {"VEL": "134+"}, {"VEL": "104"})["is_reached"])

    def test_speed_tuning_tips(self):
        tip = lambda goal, spd, **kw: self._one("speed", "hsr", {"VEL": goal}, {"VEL": spd}, **kw)["speed_tuning_tip"]
        self.assertIn("-1 SPD", tip("1-2 Speed slower than carry / 160+", "134"))
        self.assertIn("Hyperspeed", tip("160+", "161.4"))
        self.assertIn("Vonwacq", tip("120+", "122", sets=["Vonwacq Cintilante"]))
        self.assertIsNone(tip("101 or 134+", "101"))

    def test_no_goal_in_guide_means_no_breakpoint(self):
        """Acheron por ser da Inexistência, DPS do ZZZ por ter Impacto e qualquer um por ter VEL."""
        self.assertEqual(self._run("hsr", {"ATQ": "3.000+"}, {"VEL": "101", "Acerto Efeito": "11%"})["breakpoints"], [])
        self.assertEqual(self._run("zzz", {"ATQ": "2.800+"}, {"Impacto": "95", "Prof. Anomalia": "120"})["breakpoints"], [])
        self.assertEqual(self._run("genshin", {}, {"Recarga": "110%", "Taxa CRIT": "5%"})["breakpoints"], [])

    def test_optional_goal_is_not_charged(self):
        self.assertIsNone(self._one("debuff", "hsr", {"Acerto de Efeito": "0% or 40-67%"}, {"Acerto Efeito": "10%"}))
        self.assertIsNone(self._one("anomaly", "zzz", {"Proficiência de Anomalia": "200 - 300 (Optional)"}, {"Prof. Anomalia": "93"}))

    def test_guide_goals_for_ehr_ap_and_impact(self):
        ehr = self._one("debuff", "hsr", {"Acerto de Efeito": "120%"}, {"Acerto Efeito": "146.3%"})
        self.assertTrue(ehr["is_reached"])
        ap = self._one("anomaly", "zzz", {"Proficiência de Anomalia": "375 - 420+"}, {"Prof. Anomalia": "377"})
        self.assertEqual((ap["current"], ap["is_reached"]), ("377 AP", True))
        impact = self._one("impact", "zzz", {"Impacto": "145 - 170+"}, {"Impacto": "129"})
        self.assertEqual((impact["is_reached"], impact["next_goal"]), (False, "+16 Impacto"))

    def test_reference_goal_is_labelled(self):
        entry = self._one("energy", "genshin", {"Recarga de Energia": "200%+"}, {"Recarga": "170%"}, source="preset")
        self.assertIn("meta de referência", entry["status"])
        self.assertEqual(entry["next_goal"], "+30.0%")

    def test_reference_speed_needs_speed_boots_in_the_guide(self):
        """Castorice usa Botas de HP%: a tabela de referência não pode cobrar 134 de VEL dela."""
        guide = "# X\n\n#### Atributos Principais (Main Stats)\n- Body: CRIT DMG\n- Feet: {}\n- Link Rope: HP%\n"
        bench = {"hsr": {"castorice": {"Vida": "7.000+", "VEL": "134+"}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "castorice.md")
            for feet, charged in (("HP%", False), ("SPD > HP%", True)):
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(guide.format(feet))
                with patch.object(meta_comparator, "find_best_guide_file", return_value=path), patch.object(
                    meta_comparator, "get_character_benchmarks", return_value=bench
                ):
                    goals = meta_comparator.parse_meta_target("hsr", "Castorice", meta_json={})["endgame_stats"]
                self.assertEqual("VEL" in goals, charged, feet)
                self.assertIn("Vida", goals)

    def test_favonius_only_when_equipped(self):
        stats = {"Taxa CRIT": "22%"}
        self.assertIsNone(self._one("energy", "genshin", {}, stats, weapon="Skyward Blade"))
        proc = self._one("energy", "genshin", {}, stats, weapon="Espada de Favonius")
        self.assertIn("40–50%", proc["status"])
        self.assertIsNone(self._one("energy", "genshin", {}, {"Taxa CRIT": "48%"}, weapon="Espada de Favonius"))

    def test_crit_ratio_needs_both_crits_in_the_first_three_subs(self):
        crit = lambda subs, cr, cd, goals=None: self._one(
            "crit", "hsr", goals or {}, {"Taxa CRIT": f"{cr}%", "Dano CRIT": f"{cd}%"}, subs=subs
        )
        dps = ["crit_rate", "crit_dmg", "atk_pct"]
        self.assertTrue(crit(dps, 70, 140)["is_reached"])
        skewed = crit(dps, 35, 195)
        self.assertFalse(skewed["is_reached"])
        self.assertIn("Taxa CRIT", skewed["next_goal"])
        self.assertIsNone(crit(["break_effect", "spd", "atk_pct"], 5, 50))
        self.assertIsNone(crit(["crit_rate", "def_pct", "pen_flat", "crit_dmg"], 60, 60))
        self.assertIsNone(crit(dps, 101.8, 54.8, {"Taxa Crítica": "200% in Combat, 101%"}))
        self.assertTrue(crit(dps, 88, 221.3, {"Taxa Crítica": "70%+", "Dano Crítico": "200%+"})["is_reached"])

    def test_api_stats_breakpoints_endpoint(self):
        """Valida que o endpoint POST /api/stats/breakpoints retorna o contrato correto."""
        payload = {"game_id": "hsr", "char_name": "Sparkle", "stats": {"spd": 160.5, "crit_dmg": 210.0, "ehr": 12.0}}
        context = {"goals": {"VEL": "160+"}, "source": "guide", "sets": [], "sub_priority": []}
        with patch.object(stat_breakpoints, "_get_guide_context", return_value=context):
            response = self.client.post("/api/stats/breakpoints", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["char_name"], "Sparkle")
        self.assertEqual(data["game_id"], "hsr")
        self.assertGreater(len(data["breakpoints"]), 0)
        self.assertIn("160.1+ SPD", data["breakpoints"][0]["speed_tuning_tip"])


if __name__ == "__main__":
    unittest.main()

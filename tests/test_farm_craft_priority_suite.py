"""Bloco B7: rotação real do Farm, corridas pelo que falta, ordem por prioridade e Síntese por ganho esperado."""

import unittest
from unittest.mock import patch

import tests  # isola o banco real
import build_calculator
from calculators import craft_value, farm_costs, progression
from calculators.account_strategy import recommend_relic_crafting

WEDNESDAY, THURSDAY = 2, 3
SKILLS = [{"name": f"Talento {i}", "level": 6, "max_level": 10} for i in range(3)]


def _char(game, name, level, grade="S", score=65.0, skills=SKILLS, **extra):
    char_id = next(k for k, v in progression.load_progression(game)["characters"].items() if v["name"] == name)
    return {
        "id": char_id, "name": name, "level": level, "overall_grade": grade, "overall_score": score,
        "skills": skills, "weapon": {}, **extra,
    }


class TestFarmRotation(unittest.TestCase):
    def _targets(self, game, roster, day=WEDNESDAY, **kwargs):
        plan = build_calculator.get_daily_farm_recommendations(game, roster, day_of_week=day, **kwargs)
        return plan["priority_targets"]

    def test_freedom_is_closed_on_wednesday_even_with_pending_level(self):
        tartaglia = _char("genshin", "Tartaglia", 70)
        target = self._targets("genshin", [tartaglia])[0]
        self.assertFalse(target["talent_open_today"])
        self.assertTrue(target["world_open_today"])
        self.assertNotIn("farmable_today", target)
        self.assertTrue(self._targets("genshin", [tartaglia], THURSDAY)[0]["talent_open_today"])

        order = build_calculator.generate_daily_farm_order(
            "genshin", [tartaglia], {}, current_energy=200, max_energy=200, weekday=WEDNESDAY
        )
        self.assertNotIn("talent_domain", {t["type"] for t in order["tasks"]})
        self.assertIn("boss", {t["type"] for t in order["tasks"]})

    def test_rotation_follows_the_manifest_for_every_character(self):
        """Citlali, Xianyun, Kachina e Ifa divergiam por causa de uma segunda lista fixa."""
        for name in ("Citlali", "Xianyun", "Kachina", "Ifa"):
            char = _char("genshin", name, 90)
            entry = progression.find_character("genshin", char["id"])
            books = progression.character_materials("genshin", entry)["talent"]
            days = progression.material_open_days("genshin", books)
            opened = [d for d in range(7) if self._targets("genshin", [char], d)[0]["talent_open_today"]]
            self.assertEqual(opened, days, name)

    def test_zzz_core_skill_at_seven_is_complete(self):
        skills = [{"name": n, "level": 7 if n == "Passiva Principal" else 12, "max_level": 12}
                  for n in ("Básico", "Especial", "Esquiva", "Corrente", "Passiva Principal", "Assistência")]
        self.assertEqual(self._targets("zzz", [_char("zzz", "Ellen", 60, skills=skills)]), [])

    def test_order_is_focus_then_grade_then_deficit(self):
        low = [{**s, "level": 1} for s in SKILLS]
        roster = [
            _char("genshin", "Citlali", 90, "S"),
            _char("genshin", "Barbara", 90, "B", 40.0),
            _char("genshin", "Diona", 90, "B", 41.0, skills=low),
            _char("genshin", "Amber", 20, "D", 5.0),
            _char("genshin", "Tartaglia", 90, "SS", 80.0),
        ]
        names = [t["name"] for t in self._targets("genshin", roster, focus_names=["Tartaglia"])]
        self.assertEqual(names, ["Tartaglia", "Diona", "Barbara", "Citlali", "Amber"])

    def test_runs_come_from_the_missing_amount(self):
        few = [{**SKILLS[0], "level": 9}, {**SKILLS[1], "level": 10}, {**SKILLS[2], "level": 10}]
        small, big = (self._targets("genshin", [_char("genshin", "Tartaglia", 90, skills=s)])[0]["farm_needs"][0] for s in (few, SKILLS))
        self.assertLess(small["runs"], big["runs"])
        per_unit = progression.load_progression("genshin")["energy"]["per_unit"]["talent4"]
        self.assertEqual(small["runs"], -(-small["missing"] * per_unit // 20))

        order = build_calculator.generate_daily_farm_order(
            "genshin", [_char("genshin", "Tartaglia", 90)], {}, current_energy=200, max_energy=200, weekday=THURSDAY
        )
        task = order["tasks"][0]
        self.assertEqual((task["runs"], task["cost_energy"], task["runs_needed"]), (2, 40, big["runs"]))

    def test_different_hsr_shadows_stay_separate(self):
        names = ("Yanqing", "Serval")
        needs = [n for t in self._targets("hsr", [_char("hsr", n, 60) for n in names]) for n in t["farm_needs"]]
        self.assertEqual(len({n["material"] for n in needs if n["kind"] == "boss"}), 2)
        place = build_calculator.farm_place("hsr", {"kind": "boss"}, {})
        self.assertEqual(place, "Sombra Estagnada")


class TestCraftByExpectedGain(unittest.TestCase):
    META = {
        "main_stats": {"planar_sphere": ["ice_dmg"], "link_rope": ["break_effect"]},
        "substats_priority": ["spd", "break_effect", "atk_pct"],
    }
    GUIDE = {"sets": ["Set X"], "stats": {"Esfera": "Ice DMG", "Corda": "Break Effect"}}

    def _craft(self, roster, focus=(), guide=None, game="hsr"):
        with (
            patch("meta_comparator.find_best_guide_file", return_value="guia.md"),
            patch("meta_comparator.parse_meta_target", return_value=guide or self.GUIDE),
            patch.object(build_calculator, "get_meta_data", return_value={r["name"].lower(): self.META for r in roster}),
        ):
            return recommend_relic_crafting(game, roster, list(focus))

    @staticmethod
    def _owner(name, sphere, rope, rope_main="Quebra (64.8%)", sphere_main="Dano Gelo (38.8%)"):
        return {
            "name": name, "level": 80, "rarity": 5, "overall_score": 60, "overall_grade": "S",
            "relics": [
                {"slot": "Esfera", "main": sphere_main, "score": sphere, "grade": ""},
                {"slot": "Corda", "main": rope_main, "score": rope, "grade": ""},
            ],
        }

    def test_real_gain_beats_endgame_focus(self):
        """Pela (Esfera 8,9) antes de Vaga-lume, que já tem a Corda certa com 65,2."""
        roster = [self._owner("Vaga-lume", 75, 65.2), self._owner("Pela", 8.9, 70, sphere_main="DEF (54%)")]
        recs = self._craft(roster, focus=["Vaga-lume"])["recommendations"]
        self.assertEqual([(r["character_name"], r["slot_name"]) for r in recs], [("Pela", "Esfera")])
        self.assertEqual(recs[0]["score_gain"], round(recs[0]["expected_score"] - 8.9))

    def test_focus_is_a_multiplier(self):
        roster = [self._owner("Ana", 20, 70, sphere_main="DEF (54%)"), self._owner("Bia", 22, 70, sphere_main="DEF (54%)")]
        first = lambda focus: self._craft(roster, focus)["recommendations"][0]["character_name"]  # noqa: E731
        self.assertEqual((first([]), first(["Bia"])), ("Ana", "Bia"))
        self.assertEqual(len(self._craft(roster, ["Bia"])["recommendations"]), 2)

    def test_good_piece_with_right_main_is_never_remade(self):
        self.assertEqual(self._craft([self._owner("Ana", 61, 60.5)])["recommendations"], [])

    def test_tip_matches_the_first_recommendation(self):
        result = self._craft([self._owner("Ana", 8, 70, sphere_main="DEF (54%)")])
        top = result["recommendations"][0]
        self.assertEqual(result["summary_tip_msg"]["params"]["slot"], top["slot_name"])
        self.assertIn(top["recommended_main_stat"], result["summary_tip"])
        self.assertNotIn("Impacto", recommend_relic_crafting("zzz", [])["summary_tip"])

    def test_rarity_weight_uses_published_odds_only(self):
        rope = craft_value.rarity_weight("hsr", "link_rope", "err")
        self.assertGreater(rope, craft_value.rarity_weight("hsr", "link_rope", "break_effect"))
        self.assertEqual(craft_value.rarity_weight("hsr", "link_rope", "atk_pct"), 1.0)
        self.assertGreater(craft_value.rarity_weight("genshin", "goblet", "pyro_dmg"), 1.3)
        self.assertEqual(craft_value.rarity_weight("zzz", "slot_6", "impact"), 1.0)

    def test_expected_score_is_an_average_piece(self):
        weights = {"crit_rate": 1.0, "crit_dmg": 1.0, "atk_pct": 0.7}
        for game, main in (("genshin", "pyro_dmg"), ("hsr", "fire_dmg"), ("zzz", "fire_dmg")):
            self.assertTrue(50 < craft_value.expected_piece_score(game, main, weights) < 95, game)
        # Escolher subs no Elixir vale mais do que sortear todos
        presence = craft_value._sub_presence((("a", 1.0), ("b", 1.0), ("c", 2.0)), 2)
        self.assertAlmostEqual(sum(presence.values()), 2.0)
        self.assertGreater(presence["c"], presence["a"])


if __name__ == "__main__":
    unittest.main()

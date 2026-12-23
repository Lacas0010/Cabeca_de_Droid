"""Metas de build: faixas com nota, limite superior, ramo relativo, combo 2p+2p e ER sem fonte."""

import unittest
from unittest.mock import patch

import tests  # isola o banco real
from calculators import stat_breakpoints
from calculators.benchmark_radar import build_radar_benchmark_payload, parse_benchmark_spec
from calculators.equipment_comparator import evaluate_build_comparison


def _axis(game_id, stats, target):
    return build_radar_benchmark_payload(game_id, "Teste", stats, target)["axes"][0]


class TestGuideTargets(unittest.TestCase):
    def test_range_before_combat_keeps_its_floor(self):
        spec = parse_benchmark_spec("crit_dmg", "120% - 150%+ (before combat)", game_id="zzz")
        self.assertEqual((spec["target_min"], spec["target_ideal"]), (120.0, 150.0))
        self.assertIn("pre_combat", spec["tags"])

    def test_single_value_before_combat_is_unchanged(self):
        spec = parse_benchmark_spec("crit_dmg", "100% (pre-combat)", game_id="hsr")
        self.assertEqual((spec["target_min"], spec["target_ideal"]), (100.0, None))

    def test_base_or_below_rejects_high_speed(self):
        target = {"SPD": "Base Speed OR <95"}
        self.assertEqual(_axis("hsr", {"VEL": "95"}, target)["status"], "ok")
        self.assertEqual(_axis("hsr", {"VEL": "87"}, target)["status"], "ok")
        self.assertEqual(_axis("hsr", {"VEL": "140"}, target)["status"], "low")

    def test_relative_speed_is_not_a_failure(self):
        target = {"SPD": "1-2 Speed slower than carry / 160+"}
        self.assertEqual(_axis("hsr", {"VEL": "134"}, target)["status"], "flex")
        self.assertEqual(_axis("hsr", {"VEL": "161"}, target)["status"], "ok")


class TestTwoPieceCombo(unittest.TestCase):
    TARGET = {"relic_sets_raw": ["Gladiator's Finale + Shimenawa's Reminiscence"]}

    def _sets(self, *sets, target=None):
        return evaluate_build_comparison("genshin", {"sets": list(sets)}, target or self.TARGET)["sets"]

    def test_half_combo_is_not_bis(self):
        half = self._sets("Gladiator's Finale (2p)")
        self.assertEqual((half["has_bis_relic"], half["score"]), (False, 20))

    def test_both_halves_are_bis(self):
        full = self._sets("Gladiator's Finale (2p)", "Shimenawa's Reminiscence (2p)")
        self.assertEqual((full["has_bis_relic"], full["score"]), (True, 25))

    def test_generic_half_accepts_another_active_set(self):
        target = {"relic_sets_raw": ["ATK 2pc + Gladiator's Finale"]}
        self.assertFalse(self._sets("Gladiator's Finale (2p)", target=target)["has_bis_relic"])
        both = self._sets("Gladiator's Finale (2p)", "Shimenawa's Reminiscence (2p)", target=target)
        self.assertTrue(both["has_bis_relic"])


class TestEnergyRechargeTarget(unittest.TestCase):
    def _stats(self, benchmarks):
        context = {"goals": benchmarks, "source": "guide", "sets": [], "sub_priority": []}
        with patch.object(stat_breakpoints, "_get_guide_context", return_value=context):
            result = stat_breakpoints.calculate_stat_breakpoints("genshin", "Teste", {"Recarga": "110%"})
        return [b for b in result["breakpoints"] if b["category"] == "energy"]

    def test_no_source_means_no_breakpoint(self):
        self.assertEqual(self._stats({"ATQ": "2.100+"}), [])

    def test_guide_target_is_still_checked(self):
        entry = self._stats({"Recarga de Energia": "130%+"})[0]
        self.assertFalse(entry["is_reached"])
        self.assertIn("130%", entry["status"])


if __name__ == "__main__":
    unittest.main()

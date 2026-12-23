import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tests  # isola o banco real
import build_calculator as bc
import database
from calculators.grading import RV_FORMULA_VERSION, formula_version_of, score_to_grade
from services import simulation_service

ROOT = Path(__file__).resolve().parents[1]


def _guide(line, game="genshin", **mains):
    stats, ops = bc.parse_sub_priority(line, game)
    return {"name": "Teste", "main_stats": mains, "substats_priority": stats, "substats_ops": ops}


class _GuideCase(unittest.TestCase):
    def score(self, game, guide, slot, main, subs):
        with (
            patch.object(bc, "get_meta_data", return_value={"1": guide}),
            patch.object(bc, "get_character_elemental_stat", return_value=""),
        ):
            return bc.score_relic(game, "1", slot, main, subs)


class ZzzRollStepTests(_GuideCase):
    def test_specs_come_from_the_exact_steps(self):
        steps = bc.ZZZ_EXACT_ROLL_STEPS[5]
        self.assertEqual(bc.MAX_ROLL_VALUES["zzz"], steps)
        self.assertEqual(dict(bc.parse_substat_rolls("zzz", "Taxa CRIT: 7.2%, Dano CRIT: 9.6%, ATQ: 38")),
                         {"crit_rate": 3.0, "crit_dmg": 2.0, "atk_flat": 2.0})

    def test_perfect_disc_reaches_sss(self):
        guide = _guide("Taxa Crítica = Dano Crítico > ATK% > Perfuração", "zzz")
        subs = "Taxa CRIT: 14.4%, Dano CRIT: 4.8%, ATQ: 3%, PEN: 9"
        self.assertEqual(self.score("zzz", guide, "1", "PV (2200)", subs), ("SSS", 100.0))


class GuidePriorityTests(unittest.TestCase):
    def weights(self, line, game="hsr"):
        return bc.weights_from_meta(_guide(line, game))

    def test_operators_are_kept(self):
        cases = {
            "Taxa Crítica = Dano Crítico > ATK% >= EM": (["crit_rate", "crit_dmg", "atk_pct", "em"], ["=", ">", ">="]),
            "ER >>> Taxa Crítica / Dano Crítico": (["er", "crit_rate", "crit_dmg"], [">", "="]),
            "Taxa Crítica (Until 80%) >= Dano Crítico = ATK%": (["crit_rate", "crit_dmg", "atk_pct"], [">=", "="]),
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual(bc.parse_sub_priority(line, "genshin"), expected)

    def test_unreadable_token_keeps_the_strongest_relation(self):
        with self.assertLogs("build_calculator", "WARNING"):
            stats, ops = bc.parse_sub_priority("vel > Defensive Stats = res", "hsr")
        self.assertEqual((stats, ops), (["spd", "res"], [">"]))

    def test_crit_not_in_guide_has_no_weight(self):
        weights = self.weights("vel > crit_dmg > res")
        self.assertNotIn("crit_rate", weights)
        self.assertEqual(weights["crit_dmg"], 0.85)

    def test_last_priority_crit_stays_last(self):
        weights = self.weights("ER > ATK% > ATK > Taxa Crítica", "genshin")
        self.assertEqual(weights["er"], 1.0)
        self.assertEqual(weights["crit_rate"], 0.70)

    def test_adjacent_crit_pair_shares_weight_and_split_pair_does_not(self):
        together = self.weights("crit_rate > crit_dmg > atk_pct")
        self.assertEqual((together["crit_rate"], together["crit_dmg"]), (1.0, 1.0))
        apart = self.weights("Taxa Crítica > DEF% > Dano Crítico", "zzz")
        self.assertEqual((apart["crit_rate"], apart["def_pct"], apart["crit_dmg"]), (1.0, 0.85, 0.70))

    def test_ties_and_near_ties(self):
        tied = self.weights("vel = break_effect > atk_pct")
        self.assertEqual((tied["spd"], tied["break_effect"], tied["atk_pct"]), (1.0, 1.0, 0.70))
        near = self.weights("vel >= break_effect")
        self.assertEqual(near["break_effect"], 0.925)

    def test_old_file_without_operators_is_strict_order(self):
        self.assertEqual(bc.weights_from_meta({"substats_priority": ["spd", "res"]}), {"spd": 1.0, "res": 0.85})


class ShortGuideCeilingTests(_GuideCase):
    ER_GUIDE = _guide("ER", sands=["er"], goblet=["hydro_dmg"], circlet=["crit_rate"])
    FULL_SUBS = "Taxa CRIT: 6.6%, Dano CRIT: 13.2%, ATQ: 9.9%, PV: 508"

    def test_main_that_blocks_the_only_useful_sub_is_judged_by_main_and_growth(self):
        grade, score = self.score("genshin", self.ER_GUIDE, "3", "Recarga de Energia (51.8%)", self.FULL_SUBS)
        self.assertGreater(score, 90.0)
        self.assertEqual(grade, "SSS")

    def test_low_level_or_low_rarity_piece_loses_score(self):
        fresh = self.score("genshin", self.ER_GUIDE, "3", "Recarga (7.8%)", "Taxa CRIT: 3.1%, ATQ: 5.3%, PV: 239")[1]
        self.assertLess(fresh, 50.0)

    def test_wrong_main_does_not_get_a_free_pass(self):
        guide = _guide("ER", sands=["er"])
        guide["substats_priority"], guide["substats_ops"] = ["em"], []
        self.assertEqual(self.score("genshin", guide, "3", "DEF (58.3%)", self.FULL_SUBS)[1], 0.0)

    def test_useful_subs_still_count_when_they_can_roll(self):
        plume = lambda subs: self.score("genshin", self.ER_GUIDE, "2", "ATQ (311)", subs)[1]
        self.assertEqual(plume("Recarga: 25.92%, ATQ: 5%"), 100.0)
        self.assertEqual(plume("ATQ: 5%, DEF: 23"), 30.0)


class SingleGradeScaleTests(unittest.TestCase):
    def test_floors(self):
        expected = {100: "SSS", 90: "SSS", 89.9: "SS", 75: "SS", 60: "S", 45: "A", 30: "B", 15: "C", 14.9: "D", 0: "D"}
        self.assertEqual({k: score_to_grade(k) for k in expected}, expected)

    def test_optimizer_and_sandbox_use_the_official_scale(self):
        with patch.object(bc, "score_relic", return_value=("SS", 78.1)):
            pieces = [{"slot": str(n), "main": "PV", "sub": "PV: 1"} for n in range(1, 6)]
            self.assertEqual(bc.optimize_character_relics("genshin", "1", pieces)["overall_grade"], "SS")
        self.assertIs(simulation_service.score_to_grade, score_to_grade)

    def test_no_module_keeps_its_own_ladder(self):
        """Uma cadeia de faixas própria foi o que fez a mesma nota virar SS numa tela e S em outra."""
        ladder = re.compile(r'>= ?(?:90|75)(?:\.0)?:\s*\n\s*\w[\w ]*(?:=|return) ?"S+\+?"')
        for name in ("build_calculator.py", "database.py", "services/roster_service.py",
                     "services/simulation_service.py", "services/endgame_service.py"):
            with self.subTest(name=name):
                self.assertIsNone(ladder.search((ROOT / name).read_text(encoding="utf-8")))


class SnapshotFormulaVersionTests(unittest.TestCase):
    ROSTER = [{"id": "1", "name": "Teste", "level": 90, "rarity": 5, "rank_str": "C0",
               "relics": [{"slot": "1", "main": "PV (4780)", "sub": "Taxa CRIT: 3.9%"}]}]

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        patcher = patch.object(database, "DATABASE_NAME", os.path.join(self._tmp.name, "t.db"))
        patcher.start()
        self.addCleanup(patcher.stop)
        database.init_db()

    def _save(self, score):
        with patch("build_calculator.score_relic", return_value=("A", score)):
            return database.save_account_snapshot("9", "genshin", self.ROSTER, force=True)

    def _make_old(self, snap_id):
        """Reproduz um snapshot gravado antes da marca de versão."""
        with database.get_connection() as conn:
            raw = conn.execute("SELECT snapshot_json FROM account_snapshots WHERE id=?", (snap_id,)).fetchone()[0]
            data = json.loads(raw)
            del data["rv_formula_version"]
            conn.execute("UPDATE account_snapshots SET snapshot_json=? WHERE id=?", (json.dumps(data), snap_id))

    def _raw(self, snap_id):
        with database.get_connection() as conn:
            return conn.execute("SELECT * FROM account_snapshots WHERE id=?", (snap_id,)).fetchone()[:]

    def test_new_snapshot_carries_the_version(self):
        snap = self._save(50.0)
        history = database.get_account_history("genshin", "9")
        self.assertEqual(history[0]["id"], snap)
        self.assertEqual(history[0]["rv_formula_version"], RV_FORMULA_VERSION)
        self.assertFalse(history[0]["rv_formula_changed"])

    def test_missing_or_broken_mark_is_version_one(self):
        self.assertEqual([formula_version_of(d) for d in ({}, None, {"rv_formula_version": "x"})], [1, 1, 1])

    def test_compare_flags_formula_change_and_never_touches_the_old_snapshot(self):
        old = self._save(50.0)
        self._make_old(old)
        before = tuple(self._raw(old))
        new = self._save(80.0)
        result = database.compare_two_snapshots("genshin", new, old)
        self.assertTrue(result["rv_formula_changed"])
        self.assertEqual(result["snap_a"]["rv_formula_version"], 1)
        self.assertFalse(result["char_diffs"][0]["is_modified"])
        history = database.get_account_history("genshin", "9")
        self.assertTrue(history[1]["rv_formula_changed"])
        self.assertEqual(history[1]["char_diffs"], [])
        self.assertEqual(tuple(self._raw(old)), before)

    def test_same_formula_still_reports_score_change(self):
        first, second = self._save(50.0), self._save(80.0)
        result = database.compare_two_snapshots("genshin", first, second)
        self.assertFalse(result["rv_formula_changed"])
        self.assertTrue(result["char_diffs"][0]["is_modified"])

    def test_timeline_shows_the_notice(self):
        source = (ROOT / "static/js/modules/account_timeline.js").read_text(encoding="utf-8")
        self.assertIn("data.rv_formula_changed", source)
        self.assertIn("snap.rv_formula_changed", source)


if __name__ == "__main__":
    unittest.main()

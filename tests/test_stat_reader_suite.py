"""Leitura única de status e Sandbox (CALC-P0-04, P0-05, P2-02, P2-04)."""

import contextlib
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tests  # isola o banco real
import build_calculator
import database
from calculators import stat_breakpoints
from calculators.benchmark_radar import build_radar_benchmark_payload
from calculators.stat_reader import parse_set_bonus, parse_stat_line, read_final_stats, split_speed
from extractor import extract_base_stats
from schemas.simulation import RelicPieceModel, SimulateSwapRequest
from services.simulation_service import simulate_relic_swap

EFFECTS = {
    "Set A": {"name": "Set A", "two_pc": "ATQ +10%", "four_pc": "Condicional.", "is_planar": False},
    "Set B": {"name": "Set B", "two_pc": "Taxa CRIT +8%", "four_pc": "Condicional.", "is_planar": False},
}


class TestStatReader(unittest.TestCase):
    def test_every_real_label_is_read_with_the_right_unit(self):
        cases = {
            "ATQ: 14.6%": ("atk_pct", 14.6),
            "ATQ: 19": ("atk_flat", 19.0),
            "PV: 8.2%": ("hp_pct", 8.2),
            "PV (2200)": ("hp_flat", 2200.0),
            "Vida: 4.1%": ("hp_pct", 4.1),
            "Vida (4780)": ("hp_flat", 4780.0),
            "DEF: 5.4%": ("def_pct", 5.4),
            "DEF: 23": ("def_flat", 23.0),
            "Quebra: 5.8%": ("break_effect", 5.8),
            "Acerto Efeito: 4.3%": ("ehr", 4.3),
            "RES Efeito: 7.7%": ("res", 7.7),
            "EFF RES%: 7.7": ("res", 7.7),
            "Prof. Anomalia: 18": ("anomaly_prof", 18.0),
            "Perfuração: 9": ("pen_flat", 9.0),
            "Perfuração (24%)": ("pen_pct", 24.0),
            "Dano Éter (30%)": ("ether_dmg", 30.0),
            "Maest. Anomalia (30%)": ("anomaly_mastery", 30.0),
            "VEL: 4": ("spd", 4.0),
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual(parse_stat_line(line)[:2], expected)

    def test_unknown_line_is_not_thrown_into_energy(self):
        self.assertEqual(parse_stat_line("Dano de Laceração: 150%")[0], None)
        self.assertEqual(read_final_stats({"Força Bruta": "2000", "PV": "3,367"}), {"hp_flat": 3367.0})

    def test_set_bonus_only_counts_unconditional_stats(self):
        self.assertEqual(parse_set_bonus("Vida Máx. +1000"), ("hp_flat", 1000.0, False))
        self.assertEqual(parse_set_bonus("Aumenta em 12% o ATQ do usuário. Quando a VEL..."), ("atk_pct", 12.0, True))
        self.assertEqual(parse_set_bonus("Aumenta a VEL em 6%."), ("spd_pct", 6.0, True))
        self.assertIsNone(parse_set_bonus("Quando o usuário usa um Ataque Extra, aumenta o ATQ em 24%"))
        self.assertIsNone(parse_set_bonus("Aumenta o Dano do Ataque Normal e do Ataque Carregado em 15%."))


class TestBreakpointsReading(unittest.TestCase):
    def _run(self, game, benchmarks, stats):
        context = {"goals": benchmarks, "source": "guide", "sets": [], "sub_priority": []}
        with patch.object(stat_breakpoints, "_get_guide_context", return_value=context):
            return stat_breakpoints.calculate_stat_breakpoints(game, "Teste", stats)["breakpoints"]

    def test_hoyolab_short_labels_are_read(self):
        ap = self._run("zzz", {"Proficiência de Anomalia": "420"}, {"Prof. Anomalia": "377"})
        self.assertEqual(ap[0]["current"], "377 AP")
        ehr = self._run("hsr", {"Taxa de Acerto de Efeito": "120%"}, {"Acerto Efeito": "146.3%"})
        self.assertEqual((ehr[0]["current"], ehr[0]["is_reached"]), ("146.3%", True))

    def test_missing_stat_disappears_instead_of_zero(self):
        self.assertEqual(self._run("zzz", {"Proficiência de Anomalia": "420", "Impacto": "130"}, {"PV": "10037"}), [])
        self.assertEqual(self._run("hsr", {"Taxa de Acerto de Efeito": "67%"}, {"PV": "3000"}), [])

    def test_rounded_percent_closes_the_goal(self):
        """119,4% é o que o HoYoLAB mostra para a corda de 19,44%."""
        payload = build_radar_benchmark_payload(
            game_id="hsr",
            char_name="Robin",
            player_stats={"Regen. Energia": "119.4%"},
            endgame_stats={"Taxa de Regeneração de Energia": "119.44%"},
        )
        axis = next(a for a in payload["axes"] if a["stat_key"] == "err")
        self.assertEqual(axis["status"], "ok")


class TestSpeedSplit(unittest.TestCase):
    RELICS = [
        {"main": "VEL (25)", "sub": "PV: 38"},
        {"main": "PV (43.2%)", "sub": "VEL: 4, ATQ: 19"},
    ]

    def test_hoyolab_base_wins(self):
        split = split_speed({"stats": {"VEL": "134"}, "base_stats": {"VEL": "102"}, "relics": self.RELICS})
        self.assertEqual(split, {"base": 102.0, "flat": 32.0, "estimated": False})

    def test_without_base_the_gear_is_discounted(self):
        char = {"stats": {"VEL": "137"}, "relics": self.RELICS}
        self.assertEqual(split_speed(char), {"base": 108.0, "flat": 29.0, "estimated": True})
        char["sets_detail"] = [{"name": "Mensageiro", "pieces": 4, "two_pc": "Aumenta a VEL em 6%."}]
        self.assertEqual(split_speed(char)["base"], 101.9)

    def test_no_speed_means_no_split(self):
        self.assertIsNone(split_speed({"stats": {"PV": "3000"}}))


class TestGuideTokens(unittest.TestCase):
    def test_lost_tokens_are_recovered(self):
        self.assertEqual(build_calculator.sanitize_substats(["SPD", "EFF RES%", "HP"], "hsr"), ["spd", "res", "hp_pct"])
        self.assertEqual(build_calculator.sanitize_substats(["CRIT", "ATK%"], "hsr"), ["crit_rate", "crit_dmg", "atk_pct"])
        self.assertEqual(
            build_calculator.sanitize_substats(["ATK%", "Flat ATK", "Flat Perfuração"], "zzz"),
            ["atk_pct", "atk_flat", "pen_flat"],
        )

    def test_unknown_token_is_logged(self):
        with self.assertLogs(build_calculator.logger, "WARNING") as logs:
            build_calculator.sanitize_substats(["Defensive Stats"], "hsr")
        self.assertIn("Defensive Stats", logs.output[0])


class TestSandboxFinalStats(unittest.TestCase):
    def _swap(self, base_stats=None, **kwargs):
        def piece(slot, main, set_name, sub=""):
            return RelicPieceModel(slot=slot, name="Peça", main_stat=main, sub_stats=sub, set_name=set_name)

        current = [
            piece("Disco 4", "Taxa CRIT (24%)", "Set A"),
            piece("Disco 5", "ATQ (30%)", "Set A"),
            piece("Disco 6", "PV (30%)", "Set B"),
        ]
        req = SimulateSwapRequest(
            game_id="zzz",
            char_name="Teste",
            target_slot="Disco 5",
            replacement_relic=piece("Disco 5", "Dano Éter (30%)", "Set B", "ATQ: 19"),
            current_relics=current,
            current_stats={"ATQ": "2800", "Taxa CRIT": "50%", "Dano Éter": "0%"},
            base_stats=base_stats,
            **kwargs,
        )
        with (
            patch("services.roster_service.lookup_set_effect", side_effect=lambda _g, n: EFFECTS.get(n, {})),
            patch("services.simulation_service.score_relic", return_value=("A", 60.0)),
        ):
            res = simulate_relic_swap(req)
        return res, {s.stat_name: s for s in res.final_stats}

    def test_percent_uses_base_and_sets_are_recomputed(self):
        res, final = self._swap(base_stats={"ATQ": "2000"})
        # -30% do disco, -10% do 2p Set A sobre a base de 2000, +19 flat
        self.assertEqual(final["ATQ"].after, 2800 - 800 + 19)
        self.assertEqual(final["Taxa CRIT"].after, 58.0)
        self.assertEqual(final["Dano Éter"].after, 30.0)
        self.assertEqual({(c.change, c.pieces, c.set_name) for c in res.set_changes}, {("lost", 2, "Set A"), ("gained", 2, "Set B")})
        self.assertFalse(res.base_stats_estimated)
        self.assertIn("Quebra 2p Set A", res.verdict_summary)

    def test_base_is_estimated_when_sync_did_not_save_it(self):
        res, final = self._swap()
        self.assertTrue(res.base_stats_estimated)
        self.assertEqual(final["ATQ"].after, 2800 - 2800 / 1.4 * 0.4 + 19)


class TestBaseStatsExtraction(unittest.TestCase):
    def test_version_9_database_gains_the_column_and_keeps_rows(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(database, "DATABASE_NAME", os.path.join(tmp, "v9.db")):
            old = [m for m in database.MIGRATIONS if m[0] <= 9]
            with patch.object(database, "MIGRATIONS", old), patch.object(database, "CURRENT_DB_VERSION", 9):
                database.init_db()
            with contextlib.closing(sqlite3.connect(database.DATABASE_NAME)) as conn:
                conn.execute("INSERT INTO characters (uid, game_id, name) VALUES ('1', 'zzz', 'Lucy')")
                conn.commit()
            database.init_db()
            database.init_db()
            self.assertEqual(database.get_roster_data("zzz", uid="1")[0]["base_stats"], {})

    def test_base_is_saved_with_short_labels(self):
        class Info:
            name = "Taxa CRIT"

        class Prop:
            info, base, add, final = Info(), "5.0%", "20%", "25%"

        class ZzzProp:
            name, value, add, final = "ATQ", "1600", "900", "2500"

        self.assertEqual(extract_base_stats([Prop(), ZzzProp()]), {"Taxa CRIT": "5.0%", "ATQ": "1600"})


if __name__ == "__main__":
    unittest.main()

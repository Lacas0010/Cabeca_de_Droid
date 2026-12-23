"""Descarte (CALC-P0-02 / CALC-P3-05): peças reais que eram falso positivo ou passavam batido."""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

import tests  # isola o banco real
from build_calculator import find_trash_relics
from calculators.relic_finder import _GuideIndex
from server import app


def _guide(name, subs, **mains):
    return {"name": name, "main_stats": mains, "substats_priority": subs}


GENSHIN = {
    "10000070": _guide("Nilou", ["hp_pct", "em", "er"], sands=["hp_pct"], goblet=["hp_pct"], circlet=["hp_pct"]),
    "10000079": _guide("Dehya", ["crit_rate", "crit_dmg", "hp_pct"], goblet=["pyro_dmg", "hp_pct"], circlet=["crit_rate"]),
}
ZZZ = {
    "1151": _guide("Lucy", ["atk_pct", "crit_rate", "crit_dmg"], slot_4=["atk_pct"], slot_5=["atk_pct"], slot_6=["err"]),
    "1131": _guide("Soukaku", ["atk_pct", "crit_rate"], slot_4=["atk_pct"], slot_5=["atk_pct"], slot_6=["err"]),
    "1141": _guide("Lycaon", ["crit_rate", "crit_dmg"], slot_4=["crit_rate"], slot_5=["ice_dmg"], slot_6=["impact"]),
}


def _piece(slot, main, sub, wearer=None, char_id=None, **extra):
    return {"name": "Peça", "slot": slot, "main_stat": main, "sub": sub, "character_name": wearer, "character_id": char_id, **extra}


class TestRelicFinder(unittest.TestCase):
    def test_guide_main_is_never_trash(self):
        """Cálice e Tiara de Vida da Nilou e Cálice de Vida da Dehya são mains do guia."""
        relics = [
            _piece("4", "Vida (46.6%)", "DEF: 39, ATQ: 5.3%, Prof. Element.: 40, DEF: 13.1%", "Nilou", "10000070"),
            _piece("5", "Vida (46.6%)", "Prof. Element.: 63, ATQ: 19, DEF: 23, Recarga: 6.5%", "Nilou", "10000070"),
            _piece("4", "Vida (46.6%)", "Recarga: 5.2%, ATQ: 35, Dano CRIT: 7.8%, DEF: 23", "Dehya", "10000079"),
        ]
        self.assertEqual(find_trash_relics("genshin", relics, GENSHIN)["trash_relics"], [])

    def test_useless_equipped_piece_is_flagged_as_swap(self):
        relics = [
            _piece("Disco 5", "Dano Éter (7.5%)", "PV: 112, DEF: 4.8%, ATQ: 19", "Lucy", "1151"),
            _piece("Disco 6", "DEF (48%)", "ATQ: 6%, PV: 224, ATQ: 19, DEF: 15", "Soukaku", "1131"),
        ]
        res = find_trash_relics("zzz", relics, ZZZ)
        self.assertEqual([r["character_name"] for r in res["trash_relics"]], ["Lucy", "Soukaku"])
        for item in res["trash_relics"]:
            self.assertEqual((item["action"], item["recommendation"]), ("swap", "Trocar"))
            self.assertNotIn("EXP", item["recommendation"])

    def test_only_loose_piece_can_be_salvaged(self):
        loose = find_trash_relics("zzz", [_piece("Disco 5", "DEF (48%)", "PV: 112, DEF: 15")], ZZZ)["trash_relics"][0]
        self.assertEqual(loose["action"], "salvage")
        self.assertIn("EXP", loose["recommendation"])

    def test_empty_rope_is_flagged_without_inventing_subs(self):
        meta = {"1209": _guide("Yanqing", ["crit_rate", "crit_dmg"], link_rope=["atk_pct"])}
        relic = _piece("Corda de Ligação", "Taxa de Regen. Energia (3.1%)", "", "Yanqing", "1209")
        item = find_trash_relics("hsr", [relic], meta)["trash_relics"][0]
        self.assertEqual(item["reason_msg"]["params"]["cause"]["key"], "finder_cause_no_upgrade")
        self.assertEqual(item["action"], "swap")

    def test_reason_never_denies_a_sub_the_piece_has(self):
        relic = _piece("Disco 5", "DEF (48%)", "ATQ: 6%, PV: 224, DEF: 15, Perfuração: 9", "Lucy", "1151")
        item = find_trash_relics("zzz", [relic], ZZZ)["trash_relics"][0]
        self.assertEqual(item["reason_msg"]["params"]["cause"]["key"], "finder_cause_main")
        self.assertNotRegex(item["reason"], r"(?i)sem (crit|vel|recarga)")

    def test_anomaly_mastery_is_not_a_rare_main(self):
        """O antigo teste `"er" in main_stat` protegia qualquer chave com essas letras."""
        relic = _piece("Disco 6", "Maest. Anomalia (30%)", "Taxa CRIT: 2.4%, PV: 112, DEF: 15", "Lucy", "1151")
        res = find_trash_relics("zzz", [relic], ZZZ)
        self.assertEqual((res["coringa_count"], res["trash_count"]), (0, 1))

    def test_weak_double_crit_is_not_protected(self):
        """Duplo CRIT mínimo (CV 9,6) não segura uma peça que não serve a quem usa."""
        relic = _piece("Disco 6", "DEF (48%)", "Taxa CRIT: 2.4%, Dano CRIT: 4.8%, PV: 112", "Lucy", "1151")
        self.assertEqual(find_trash_relics("zzz", [relic], ZZZ)["trash_count"], 1)

    def test_lists_are_not_truncated(self):
        good = [_piece("1", "Vida (4780)", "Taxa CRIT: 7.8%, Dano CRIT: 14.0%", "Dehya", "10000079")] * 40
        res = find_trash_relics("genshin", good, GENSHIN)
        self.assertEqual((res["coringa_count"], len(res["coringa_relics"])), (40, 40))
        bad = [_piece("Disco 5", "DEF (48%)", "PV: 112", "Lucy", "1151")] * 20
        self.assertEqual(len(find_trash_relics("zzz", bad, ZZZ)["trash_relics"]), 20)

    def test_index_scores_like_score_relic(self):
        """O índice é só cache: a nota precisa ser a mesma da Galeria."""
        import build_calculator as bc

        subs = "Taxa CRIT: 7.8%, Vida: 9.9%, ATQ: 35"
        with patch.dict(bc.META_DATA_CACHE, {"genshin": GENSHIN}):
            expected = bc.score_relic("genshin", "10000079", "4", "Vida (46.6%)", subs)[1]
            index = _GuideIndex("genshin", GENSHIN)
            got = index.score(index.find("10000079"), "goblet", "hp_pct", bc.parse_substat_rolls("genshin", subs))
        self.assertEqual(got, expected)

    @patch("routers.relics.get_meta_data", return_value=ZZZ)
    @patch("routers.relics.database.get_roster_data")
    def test_endpoint_exposes_action_and_scores(self, roster, _meta):
        roster.return_value = [
            {"id": "1151", "name": "Lucy", "relics": [
                {"name": "Disco", "slot": "Disco 5", "main": "Dano Éter (7.5%)", "sub": "PV: 112", "rarity": 5}
            ]}
        ]
        body = TestClient(app).get("/api/relics/trash/zzz").json()["trash_relics"][0]
        self.assertEqual(body["action"], "swap")
        self.assertLess(body["score"], 30.0)


if __name__ == "__main__":
    unittest.main()

"""Guias por ID + Caminho e manifestos validados (CALC-P0-03, CALC-P2-05)."""

import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tests  # isola o banco real
import build_calculator as bc
from scrapers.manifest_validator import (
    assign_ids_by_name,
    is_draft_name,
    normalize_element,
    validate_characters,
)
from static_data_manager import StaticDataManager

REPO_STATIC = os.path.join(os.path.dirname(__file__), "..", "static_data")

GUIDE = """# Guia de Build - {name}
{prelim}
### Atributos Principais
- **Body:** {body}
- **Feet:** SPD
### Subatributos
{subs}
"""

MAPPINGS = {
    "hsr": {
        "1001": "march_7th",
        "1224": "march_7th_•_the_hunt",
        "8009": "trailblazer_•_elation",
        "8010": "trailblazer_•_elation",
    }
}
MANIFEST = {
    "characters": {
        "a": {"name": "7 de Março", "hoyolab_id": "1001", "path": "Preservation"},
        "b": {"name": "7 de Março", "hoyolab_id": "1224", "path": "Hunt"},
        "c": {"name": "Desbravador(a)", "hoyolab_id": "8009", "alt_ids": ["8010"], "path": "Elation"},
    }
}


def _load(name):
    with open(os.path.join(REPO_STATIC, name), encoding="utf-8") as f:
        return json.load(f)


class TestGuideResolution(unittest.TestCase):
    def _generate(self, guides, mappings=MAPPINGS, manifest=MANIFEST):
        static = {"hoyolab_mappings.json": mappings, "hsr_manifest.json": manifest}
        previous = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "hsr", "guias"))
            for stem, (body, prelim) in guides.items():
                with open(os.path.join(tmp, "hsr", "guias", f"{stem}.md"), "w", encoding="utf-8") as f:
                    f.write(GUIDE.format(name=stem, body=body, subs="SPD > CRIT Rate", prelim=prelim))
            os.chdir(tmp)
            try:
                with (
                    patch.object(bc, "_read_static_json", side_effect=lambda n: static.get(n, {})),
                    patch.object(bc, "fetch_master_id_list", return_value={"trailblazer": "8009", "march_7th": "1224", "aha": "1500", "yao_guang": "1500"}),
                    patch.object(bc, "META_DATA_CACHE", {}),
                ):
                    bc.generate_meta_json_from_markdown("hsr")
                    with open("hsr/meta_data_hsr.json", encoding="utf-8") as f:
                        return json.load(f)
            finally:
                os.chdir(previous)

    def test_trailblazer_and_march_resolve_by_id_and_path(self):
        meta = self._generate(
            {
                "trailblazer_•_elation": ("CRIT Rate", ""),
                "trailblazer_•_harmony": ("HP%", ""),
                "march_7th": ("DEF%", ""),
                "march_7th_•_the_hunt": ("CRIT DMG", ""),
            }
        )
        self.assertEqual(meta["8009"]["main_stats"]["body"], ["crit_rate"])
        self.assertEqual(meta["8010"]["main_stats"]["body"], ["crit_rate"])
        self.assertEqual(meta["trailblazer_harmony"]["main_stats"]["body"], ["hp_pct"])
        self.assertEqual(meta["1001"]["main_stats"]["body"], ["def_pct"])
        self.assertEqual(meta["1224"]["main_stats"]["body"], ["crit_dmg"])

    def test_two_official_guides_for_one_id_abort_the_generation(self):
        with self.assertRaises(bc.GuideIdConflictError) as ctx, self.assertLogs(bc.logger, "ERROR"):
            self._generate({"aha": ("CRIT Rate", ""), "yao_guang": ("HP%", "")})
        self.assertIn("1500: aha.md e yao_guang.md", str(ctx.exception))

    def test_preliminary_guide_never_conflicts(self):
        meta = self._generate({"aha": ("CRIT Rate", "ai_preliminary"), "yao_guang": ("HP%", "")})
        self.assertEqual(meta["1500"]["main_stats"]["body"], ["hp_pct"])

    def test_generic_name_is_not_harmony(self):
        self.assertEqual(bc.normalize_char_name("Desbravador(a)"), "trailblazer")
        self.assertEqual(bc.normalize_char_name("Desbravador (Euforia)"), "trailblazer_elation")


class TestManifestValidator(unittest.TestCase):
    def test_draft_names(self):
        for name in ("Phoenix3.x", "Severian3.3", "RoxyNew", "KafkaHSR", "Hutao (Teste)", "phoenix3.x"):
            self.assertTrue(is_draft_name(name), name)
        for name in ("Andrew", "Kafka", "Soldier 11", "Anby: Soldier 0", "Loba Prateada Nv. 999"):
            self.assertFalse(is_draft_name(name), name)

    def test_ids_are_unique_and_facts_win(self):
        clean, rejected = validate_characters(
            "genshin",
            {
                "kazuha": {"name": "Kaedehara Kazuha", "hoyolab_id": "10000047"},
                "kaedehara_kazuha": {"name": "Kaedehara Kazuha", "hoyolab_id": "10000047", "talent_key": "x"},
                "columbina": {"name": "Columbina", "hoyolab_id": "10000125", "element": "Pyro"},
                "sem_id": {"name": "Sem Id"},
                "historia": {"name": "Columbina", "hoyolab_id": "10000904"},
                "traveler_geo": {"name": "Traveler Geo"},
            },
            {"10000125": {"element": "Hydro"}},
            {"10000047": "kaedehara_kazuha"},
        )
        self.assertEqual(set(clean), {"kaedehara_kazuha", "columbina", "traveler_geo"})
        self.assertEqual(clean["kaedehara_kazuha"]["aliases"], ["kazuha"])
        self.assertEqual(clean["columbina"]["element"], "Hydro")
        self.assertEqual(rejected, ["sem_id", "historia"])

    def test_soldier_0_does_not_take_anby_id(self):
        chars = {
            "anby": {"name": "Anby Demara", "hoyolab_id": "1011"},
            "anby_soldier_0": {"name": "Anby: Soldier 0", "hoyolab_id": "1011"},
        }
        assign_ids_by_name(chars, {"1011": ["Anby"], "1381": ["Soldier 0 - Anby", "Soldado\nN.º0\xa0-\xa0Anby"]})
        self.assertEqual((chars["anby"]["hoyolab_id"], chars["anby_soldier_0"]["hoyolab_id"]), ("1011", "1381"))

    def test_elements(self):
        self.assertEqual(normalize_element("zzz", "ELEMENT_300"), "Lumiflux")
        self.assertEqual(normalize_element("genshin", "Grass"), "Dendro")
        self.assertEqual(normalize_element("hsr", "Thunder"), "Lightning")


class TestSyncedCatalogs(unittest.TestCase):
    """Os JSON versionados saem do sync já validados."""

    def test_no_duplicates_or_drafts(self):
        for game in ("genshin", "hsr", "zzz"):
            chars = _load(f"{game}_manifest.json")["characters"]
            ids = [c["hoyolab_id"] for c in chars.values() if c.get("hoyolab_id")]
            self.assertEqual(len(ids), len(set(ids)), game)
            self.assertEqual([k for k, c in chars.items() if is_draft_name(c["name"])], [], game)
            self.assertEqual([k for k, c in chars.items() if not c.get("hoyolab_id") and not c.get("form_of")], [], game)

    def test_known_wrong_entries_are_fixed(self):
        genshin = _load("genshin_manifest.json")["characters"]
        self.assertEqual((genshin["columbina"]["element"], genshin["aloy"]["rarity"]), ("Hydro", 5))
        self.assertEqual(_load("character_elements.json")["genshin"]["nefer"], "Dendro")
        maps = _load("hoyolab_mappings.json")
        self.assertEqual((maps["zzz"]["1011"], maps["zzz"]["1381"]), ("anby", "anby_soldier_0"))
        self.assertEqual((maps["hsr"]["1001"], maps["hsr"]["1224"]), ("march_7th", "march_7th_•_the_hunt"))
        self.assertIn("travessuras à luz de vela", _load("weapon_rarities.json")["zzz"]["4"])

    def test_sync_upstream_runs_validation_offline(self):
        """Sem rede, o sync mantém o manifesto e ainda remove lixo antigo."""
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(StaticDataManager, "__init__", lambda self: None):
                manager = StaticDataManager()
            manager.data_dir = tmp
            manager._cache = {
                "hsr": {"characters": {
                    "kafka": {"id": "kafka", "name": "Kafka", "hoyolab_id": "1005", "path": "Nihility"},
                    "novo_personagem_teste": {"name": "Novo Personagem Teste"},
                }}
            }
            with patch("static_data_manager.fetch_json_with_retry", return_value=(None, None)):
                manager._sync_hsr()
            with open(os.path.join(tmp, "hsr_manifest.json"), encoding="utf-8") as f:
                self.assertEqual(list(json.load(f)["characters"]), ["kafka"])


if __name__ == "__main__":
    unittest.main()

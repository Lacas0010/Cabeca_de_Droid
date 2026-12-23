"""Contrato PT/EN: toda mensagem que o backend emite precisa existir nos dois idiomas do frontend."""

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tests  # isola o banco real
from core.messages import msg
from scrapers import official_names_scraper
from services import translation_service

ROOT = Path(__file__).resolve().parent.parent
MODULES = ROOT / "static" / "js" / "modules"
BACKEND_DIRS = ("calculators", "services")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _i18n_blocks():
    source = _read(MODULES / "i18n.js")
    source = source[source.index("const TRANSLATIONS") :]
    pt, en = re.split(r"\n    en: \{", source[: source.index("\n};")], maxsplit=1)
    return pt, en


class I18nContractTest(unittest.TestCase):
    def test_backend_message_keys_exist_in_both_languages(self):
        sources = [_read(ROOT / "build_calculator.py")]
        for folder in BACKEND_DIRS:
            sources += [_read(p) for p in sorted((ROOT / folder).glob("*.py"))]
        emitted = {(m[1], bool(m[0])) for src in sources for m in re.findall(r'\bmsg\(\s*(f?)"([^"]+)"', src)}
        self.assertGreater(len(emitted), 10)
        for lang, block in zip(("pt", "en"), _i18n_blocks()):
            keys = set(re.findall(r"^\s+([a-z0-9_]+):", block, re.M))
            for key, is_template in emitted:
                pattern = re.sub(r"\\\{[^}]*\\\}", "[a-z0-9_]+", re.escape(key)) if is_template else re.escape(key)
                self.assertTrue(any(re.fullmatch(pattern, k) for k in keys), f"{lang}: falta {key}")

    def test_i18n_blocks_have_the_same_keys(self):
        pt, en = (set(re.findall(r"^\s{8}([a-z0-9_]+):", b, re.M)) for b in _i18n_blocks())
        self.assertEqual(pt ^ en, set())

    def test_account_gap_texts_have_english_pair(self):
        """Os textos das lacunas são a própria chave da tradução em i18n_texts.js."""
        translated = set(re.findall(r'^    "((?:[^"\\]|\\.)*)": "', _read(MODULES / "i18n_texts.js"), re.M))
        source = _read(ROOT / "calculators" / "account_strategy.py")
        body = source[source.index("def analyze_account_gaps") :]
        body = body[: body.index("\ndef ", 10)] if "\ndef " in body[10:] else body
        fields = "title|description|severity|badge|endgame_impact|archetype|reason|impact_score|status|summary"
        literals = set(re.findall(rf'"(?:{fields})":\s*"([^"]+)"', body))
        self.assertGreater(len(literals), 30)
        missing = sorted(t for t in literals if t not in translated and not re.fullmatch(r"[\w/ +★%-]*\d[\w/ +★%-]*", t))
        self.assertEqual(missing, [])

    def test_msg_shape(self):
        self.assertEqual(msg("a", n=1), {"key": "a", "params": {"n": 1}})


class OfficialNamesTest(unittest.TestCase):
    def _sync(self, tmp, response):
        target = Path(tmp) / "official_names.json"
        with (
            patch.object(official_names_scraper, "get_data_path", return_value=str(target)),
            patch.object(official_names_scraper, "get_resource_path", return_value=str(target)),
            patch.object(official_names_scraper, "_fetch_json_mirrors", side_effect=response),
        ):
            return official_names_scraper.sync_official_names(["zzz"], force=True)

    def test_sync_pairs_names_by_official_id(self):
        locs = {
            "pt": {"EquipmentSuit_31000_name": "Pica-Pau Eletro", "Outro_name": "x"},
            "en": {"EquipmentSuit_31000_name": "Woodpecker Electro"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._sync(tmp, lambda urls: locs), {"zzz": "updated"})
            saved = json.loads((Path(tmp) / "official_names.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["zzz"]["sets"], {"31000": {"pt": "Pica-Pau Eletro", "en": "Woodpecker Electro"}})

    def test_empty_download_keeps_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "official_names.json"
            target.write_text('{"zzz": {"sets": {"1": {"pt": "a", "en": "b"}}}}', encoding="utf-8")
            before = target.read_text(encoding="utf-8")
            self.assertEqual(self._sync(tmp, lambda urls: None), {"zzz": "preserved_existing"})
            self.assertEqual(target.read_text(encoding="utf-8"), before)

    def test_glossary_pairs_come_from_catalog(self):
        pairs = translation_service._load_official_index()["pairs"]
        self.assertGreater(len(pairs), 500)
        self.assertTrue(all(len(p) == 2 and all(p) for p in pairs))


if __name__ == "__main__":
    unittest.main()

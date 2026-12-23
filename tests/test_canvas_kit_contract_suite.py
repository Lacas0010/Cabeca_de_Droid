import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULES = ROOT / "static" / "js" / "modules"
EXPORTERS = (
    "team_builder.js",
    "build_comparator.js",
    "card_exporter.js",
    "endgame_card_exporter.js",
    "gacha_card_exporter.js",
)


def _read(name: str) -> str:
    return (MODULES / name).read_text(encoding="utf-8")


class TestCanvasKitContract(unittest.TestCase):
    def test_kit_defines_official_size_and_brand_colors(self):
        kit = _read("canvas_kit.js")
        self.assertIn("const CARD_W = 2400;", kit)
        self.assertIn("const CARD_H = 1350;", kit)
        for color in ("#F5B82E", "#38D6FF", "#FF7A1A", "#0D0E11", "#14161A", "#1B1E24", "#242832", "#2B303B"):
            self.assertIn(color, kit)

    def test_kit_loads_before_exporters(self):
        app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
        for name in EXPORTERS:
            with self.subTest(module=name):
                if f"modules/{name}" in app:
                    self.assertLess(app.index("modules/canvas_kit.js"), app.index(f"modules/{name}"))

    def test_exporters_use_kit_instead_of_private_helpers(self):
        for name in EXPORTERS:
            with self.subTest(module=name):
                src = _read(name)
                self.assertIn("CanvasKit", src)
                self.assertNotRegex(src, r"function (_\w*)?(loadImage|LoadImg|drawRoundedRect|drawChamferRect)\(")
                self.assertNotIn("html2canvas", src)
                self.assertNotIn("quadraticCurveTo", src)

    def test_soft_pity_label_sits_on_axis_margin(self):
        for name in ("gacha_analytics.js", "gacha_card_exporter.js"):
            with self.subTest(module=name):
                self.assertRegex(_read(name), r"SOFT \$\{soft(Start)?\}(</text>|`, tlX - 10)")
        css = (ROOT / "static" / "css" / "gacha.css").read_text(encoding="utf-8")
        marker = re.search(r"\.tracker-soft-pity-marker \{([^}]*)\}", css).group(1)
        self.assertRegex(marker, r"top:\s*0;")
        revamp = (ROOT / "static" / "css" / "rpg_revamp.css").read_text(encoding="utf-8")
        self.assertNotIn(".tracker-soft-pity-marker", revamp)


if __name__ == "__main__":
    unittest.main()

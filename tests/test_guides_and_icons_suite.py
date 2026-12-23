"""B9: guias sem buracos nem palavras partidas, subs reais ou marcados como estimados, artes que existem."""

import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import tests  # isola o banco real
import build_calculator
import meta_comparator
from scrapers import banner_images, genshin_subs_scraper, scraper_genshin
from scrapers.guide_writer import efficacy_suffix, would_lose_build
from scrapers.scraper_genshin import PrydwenGenshinScraper, energy_goal
from scrapers.scraper_prydwen import PrydwenScraper
from scrapers.scraper_zzz import PrydwenZZZScraper

WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 32

GENSHIN_PAGE = """
<div class="main-stat-row"><div class="main-stat-slot">Sands</div><strong>Energy Recharge</strong></div>
<div class="main-stat-row"><div class="main-stat-slot">Goblet</div><strong>HP%</strong></div>
<div class="main-stat-row"><div class="main-stat-slot">Circlet</div><strong>CRIT Rate</strong></div>
<div class="stat-priority-strip" aria-label="ER > CRIT Rate = CRIT DMG > HP%"></div>
<table class="build-energy-table"><thead><tr><th class="build-energy-col">Favonius</th><th class="build-energy-col">Other</th></tr></thead>
<tbody><tr class="build-energy-row"><th>Solo Hydro</th><td>210-230%</td><td>270-300%</td></tr>
<tr class="build-energy-row"><th>Reduction per trigger</th><td>-20%</td><td>-10%</td></tr></tbody></table>
<div class="genshin-statistics">Observed Profile Data Based on Enka-connected profiles</div>
<script>self.push("{\\"stats\\":\\"ER\\",\\"statsComments\\":\\"Hit the \\\\\\"ER\\\\\\" goal first.\\",\\"x\\":1}")</script>
"""

BUILD_JS = """export const builds = {
  ganyu: {
    roles: {
      'MELT DPS': {
        recommended: true,
        mainStats: {
          sands: ['Elemental Mastery', 'ATK%'],
          goblet: ['Cryo DMG'],
          circlet: ['Crit Rate', 'DMG'],
        },
        subStats: ['Crit Rate / DMG', 'Elemental Mastery', 'Flat ATK'],
      },
      'FREEZE DPS': {
        recommended: true,
        mainStats: {
          sands: ['ATK%'],
          goblet: ['Cryo DMG'],
          circlet: ['Crit DMG'],
        },
        subStats: ['Energy Recharge (until needed)', 'HP% ~= Crit Rate / DMG'],
      },
    },
  },
};
"""


def _guide(main="", sub="", extra=""):
    text = "# Guia de Build - X\n\n## Atributos Recomendados (Stats)\n\n"
    if main:
        text += f"### Atributos Principais (Main Stats)\n{main}\n\n"
    if sub:
        text += f"### Subatributos Prioritários (Sub-stats)\n{sub}\n\n"
    return text + extra


MAINS = "- **Ampulheta (Sands):** ATK%\n- **Cálice (Goblet):** Bônus de Dano Cryo\n- **Tiara (Circlet):** Dano Crítico"


def _response(**fields):
    fields.setdefault("status_code", 200)
    return MagicMock(**fields)


class TestGuideText(unittest.TestCase):
    def test_efficacy_only_with_a_number(self):
        self.assertEqual(efficacy_suffix(""), "")
        self.assertEqual(efficacy_suffix(None), "")
        self.assertEqual(efficacy_suffix("-"), "")
        self.assertEqual(efficacy_suffix("98.5%"), " (98.5% de eficácia)")

    def test_hsr_guide_has_no_empty_efficacy(self):
        item = lambda name, pct: {"name": name, "percentage": pct, "justification": "", "super": "S1"}
        data = {
            "pros": [], "cons": [], "review": [], "skills_active": [], "skills_traces": [], "skills_eidolons": [],
            "light_cones": [item("Cone A", ""), item("Cone B", "91%")], "relics": [item("Set A", "")],
            "planar_ornaments": [item("Planar A", "")], "stats_main": ["Body: CRIT Rate"], "stats_sub": "vel",
            "endgame_stats": [], "stats_info": "", "talent_priority": "", "teams": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            with open(PrydwenScraper().save_to_markdown("X", data, tmp), encoding="utf-8") as fh:
                text = fh.read()
        self.assertNotIn("( de eficácia)", text)
        self.assertIn("- **Cone A S1**\n", text)
        self.assertIn("**Cone B S1** (91% de eficácia)", text)

    def test_terms_are_not_translated_inside_other_words(self):
        hsr, zzz, genshin = (c().translate_to_portuguese for c in (PrydwenScraper, PrydwenZZZScraper, PrydwenGenshinScraper))
        for word in ("Basically", "calamitous", "critically", "Speedy", "Ultimately"):
            self.assertEqual(hsr(word), word)
        self.assertEqual(hsr("Basic Attack"), "Ataque Básico")
        self.assertEqual(hsr("Basic ATK DMG"), "Dano de Ataque Básico")
        self.assertEqual(hsr("CRIT DMG and SPD"), "Dano Crítico and Velocidade")
        self.assertEqual(zzz("Attack DMG"), "Dano de Ataque")
        self.assertEqual(zzz("Basic Attack DMG Boost"), "Aumento de Dano de Ataque Básico")
        self.assertEqual(genshin("Overloaded"), "Overloaded")
        self.assertEqual(genshin("Healing% > ATK%"), "Bônus de Cura > ATK%")
        self.assertEqual(hsr(""), "")


class TestGuideOverwriteGuard(unittest.TestCase):
    def test_partial_page_keeps_the_saved_guide(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.md")
            self.assertFalse(would_lose_build(path, "novo"))
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(_guide(MAINS, "ER > ATK%"))
            self.assertTrue(would_lose_build(path, _guide()))
            self.assertTrue(would_lose_build(path, _guide(MAINS)))
            self.assertFalse(would_lose_build(path, _guide(MAINS, "ATK%")))

    def test_official_guide_replaces_estimated_subs_of_the_preliminary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("> Guia Preliminar\n" + _guide(MAINS, "ER > ATK%"))
            self.assertFalse(would_lose_build(path, _guide(MAINS)))
            self.assertTrue(would_lose_build(path, _guide()))

    def test_empty_scrape_does_not_touch_the_file(self):
        empty = {"weapons": [], "artifacts": [], "stats_main": [], "stats_sub": "", "stats_info": "", "talent_priority": "",
                 "skills_active": [], "skills_passives": [], "constellations": [], "synergies": [], "teams": []}
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(_guide(MAINS, "ER > ATK%"))
            for data in (empty, {**empty, "weapons": ["**A**"]}, {**empty, "stats_main": [{"slot": "Sands", "value": "HP%"}]}):
                PrydwenGenshinScraper().save_to_markdown("X", data, tmp)
                with open(path, encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), _guide(MAINS, "ER > ATK%"))


class TestGenshinGuide(unittest.TestCase):
    def test_page_gives_subs_energy_and_author_notes(self):
        with patch.object(scraper_genshin.requests, "get", return_value=_response(text=GENSHIN_PAGE)):
            data = PrydwenGenshinScraper().scrape_character_guide("X", "http://x")
        self.assertEqual(data["stats_sub"], "ER > CRIT Rate = CRIT DMG > HP%")
        self.assertEqual(data["stats_info"], 'Hit the "ER" goal first.')
        self.assertEqual(energy_goal(data["energy_rows"]), "210-300%")
        with tempfile.TemporaryDirectory() as tmp:
            with open(PrydwenGenshinScraper().save_to_markdown("X", data, tmp), encoding="utf-8") as fh:
                text = fh.read()
        self.assertNotIn("Enka", text)
        self.assertIn("- **Recarga de Energia:** 210-300%", text)
        self.assertIn("- **Solo Hydro** - Favonius: 210-230%; Other: 270-300%", text)

    def test_energy_goal_ignores_rows_that_are_not_targets(self):
        rows = [
            ("Solo", [("A", "~200%"), ("Reduction", "-20%"), ("B", "25-30%")]),
            ("Reduction from C1", [("A", "150%")]),
            ("Other", [("A", "244% (Don't build, burst less)"), ("B", "Not recommended")]),
        ]
        self.assertEqual(energy_goal(rows), "200%")
        self.assertEqual(energy_goal([]), "")


class TestGenshinSubstats(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        previous = os.getcwd()
        os.chdir(self._dir.name)
        self.addCleanup(os.chdir, previous)
        os.makedirs("genshin/guias")
        self.addCleanup(build_calculator.META_DATA_CACHE.pop, "genshin", None)

    def _meta(self, guides, curated=None):
        for name, text in guides.items():
            with open(f"genshin/guias/{name}.md", "w", encoding="utf-8") as fh:
                fh.write(text)
        with patch.object(genshin_subs_scraper, "load_curated_substats", return_value=curated or {}):
            build_calculator.generate_meta_json_from_markdown("genshin")
        with open("genshin/meta_data_genshin.json", encoding="utf-8") as fh:
            return {v["name"].lower(): v for v in json.load(fh).values()}

    def test_builds_are_read_per_role(self):
        ganyu = genshin_subs_scraper.parse_builds(BUILD_JS)["ganyu"]
        self.assertEqual([r["role"] for r in ganyu], ["MELT DPS", "FREEZE DPS"])
        self.assertEqual(ganyu[0]["substats"], "CRIT Rate = CRIT DMG > Elemental Mastery > Flat ATK")
        self.assertEqual(ganyu[1]["substats"], "Energy Recharge > HP% = CRIT Rate = CRIT DMG")

    def test_role_follows_the_main_stats_of_the_guide(self):
        roles = genshin_subs_scraper.parse_builds(BUILD_JS)["ganyu"]
        pick = lambda sands, circlet: genshin_subs_scraper.pick_role(roles, {"sands": [sands], "circlet": [circlet]})["role"]
        self.assertEqual(pick("em", "crit_rate"), "MELT DPS")
        self.assertEqual(pick("atk_pct", "crit_dmg"), "FREEZE DPS")
        self.assertIsNone(genshin_subs_scraper.pick_role([], {}))

    def test_source_of_the_substats_is_declared(self):
        curated = genshin_subs_scraper.parse_builds(BUILD_JS)
        meta = self._meta({"ganyu": _guide(MAINS), "navia": _guide(MAINS), "skirk": _guide(MAINS, "ATK% > CRIT Rate")}, curated)
        self.assertEqual(meta["ganyu"]["substats_source"], "curated")
        self.assertEqual(meta["ganyu"]["substats_priority"][0], "er")
        self.assertEqual(meta["navia"]["substats_source"], "estimated")
        self.assertEqual((meta["skirk"]["substats_source"], meta["skirk"]["substats_priority"]), ("guide", ["atk_pct", "crit_rate"]))

    def test_energy_sands_put_recharge_first_in_the_estimate(self):
        mains = MAINS.replace("ATK%", "Recarga de Energia")
        self.assertEqual(self._meta({"navia": _guide(mains)})["navia"]["substats_priority"][:3], ["er", "crit_rate", "crit_dmg"])

    def test_guide_energy_goal_reaches_the_benchmarks(self):
        extra = "### Atributos Finais Recomendados (Endgame Stats)\n- **Recarga de Energia:** 180-300%\n"
        meta = self._meta({"navia": _guide(MAINS, "ER > ATK%", extra)})
        self.assertEqual(meta["navia"]["general_benchmarks"], {"er": "180-300%"})

    def test_partial_download_keeps_the_saved_file(self):
        saved = {f"c{i}": [{"substats": "ER"}] for i in range(30)}
        with patch.object(genshin_subs_scraper, "load_curated_substats", return_value=saved), patch.object(
            genshin_subs_scraper, "atomic_write_json"
        ) as write:
            for text in ("", BUILD_JS):
                with patch.object(genshin_subs_scraper.requests, "get", return_value=_response(text=text)):
                    self.assertEqual(genshin_subs_scraper.sync_genshin_substats()["status"], "kept")
        write.assert_not_called()


class TestGoalSource(unittest.TestCase):
    def _target(self, text, benchmarks=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "navia.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            with patch.object(meta_comparator, "find_best_guide_file", return_value=path), patch.object(
                meta_comparator, "get_character_benchmarks", return_value={"genshin": benchmarks or {}}
            ):
                return meta_comparator.parse_meta_target("genshin", "Navia", meta_json={})

    def test_guide_energy_replaces_only_the_energy_reference(self):
        extra = "### Atributos Finais Recomendados (Endgame Stats)\n- **Recarga de Energia:** 180-300%\n"
        target = self._target(_guide(MAINS, "ER > CRIT Rate", extra))
        self.assertEqual(target["endgame_source"], "derived")
        self.assertEqual(target["guide_goals"], ["Recarga de Energia"])
        self.assertEqual(target["endgame_stats"]["Recarga de Energia"], "180-300%")
        self.assertGreater(len(target["endgame_stats"]), 1)

    def test_no_published_goal_is_never_called_guide(self):
        target = self._target(_guide(MAINS, "ATK%"))
        self.assertEqual((target["endgame_source"], target["guide_goals"]), ("derived", []))


class TestBannerArt(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        patcher = patch("core.paths.get_data_path", side_effect=lambda *parts: os.path.join(self._dir.name, *parts))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _localize(self, entry, response):
        with patch.object(banner_images.requests, "get", return_value=response):
            banner_images.localize_banner_art({"hsr": {"banners": [entry]}}, ["hsr"], {})
        return entry

    def test_local_path_only_when_the_image_was_saved(self):
        entry = self._localize({"character_name": "Saber", "banner_image": "https://x/saber.webp"}, _response(content=WEBP))
        self.assertTrue(entry["banner_image"].startswith("/assets/banners/hsr_saber_"))
        self.assertTrue(os.path.isfile(os.path.join(self._dir.name, entry["banner_image"].lstrip("/"))))
        self.assertEqual(entry["remote_banner_image"], "https://x/saber.webp")

    def test_error_page_keeps_the_remote_url(self):
        for response in (_response(status_code=404, content=WEBP), _response(content=b"<html>Forbidden page</html>")):
            entry = self._localize({"character_name": "Saber", "banner_image": "https://x/saber.webp"}, response)
            self.assertEqual(entry["banner_image"], "https://x/saber.webp")

    def test_missing_local_file_is_not_kept(self):
        missing = {"character_name": "Saber", "banner_image": "/assets/banners/banner_saber_char.webp"}
        self.assertEqual(self._localize(dict(missing), _response(status_code=404, content=b""))["banner_image"], "")
        entry = self._localize({**missing, "remote_banner_image": "https://x/a.webp"}, _response(content=WEBP))
        self.assertTrue(banner_images.local_art_exists(entry["banner_image"]))

    def test_old_generated_art_is_removed_and_other_files_stay(self):
        folder = os.path.join(self._dir.name, "assets", "banners")
        os.makedirs(folder)
        for name in ("hsr_old_0a1b2c3d.webp", "zzz_old_0a1b2c3d.webp", "banner_meu.webp"):
            with open(os.path.join(folder, name), "wb") as fh:
                fh.write(WEBP)
        self._localize({"character_name": "Saber", "banner_image": "https://x/saber.webp"}, _response(content=WEBP))
        left = os.listdir(folder)
        self.assertNotIn("hsr_old_0a1b2c3d.webp", left)
        self.assertIn("zzz_old_0a1b2c3d.webp", left)
        self.assertIn("banner_meu.webp", left)


if __name__ == "__main__":
    unittest.main()

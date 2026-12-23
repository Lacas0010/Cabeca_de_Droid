"""Custos e materiais por ID oficial: tabelas, raridade, teto por habilidade, energia e o scraper que os gera."""

import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import tests  # isola o banco real
from calculators import farm_costs, progression
from calculators.farm_costs import calculate_ascension
from scrapers import scraper_progression as scraper
from static_data_manager import static_data_manager


def _count(mats, game, role):
    return sum(n for i, n in mats.items() if progression.item_info(game, i)["role"] == role)


class TestOfficialCostTables(unittest.TestCase):
    """CALC-P0-06: os totais conferem com as tabelas do jogo."""

    def test_full_level_cost_of_each_game(self):
        expected = {
            ("genshin", "10000111", 90): (8_362_650, 2_092_530, 418),
            ("hsr", "1407", 80): (5_797_920, 887_792, 289),
            ("zzz", "1091", 60): (900_000, 800_000, 300),
        }
        for (game, char_id, top), (exp, coin, books) in expected.items():
            with self.subTest(game=game):
                cost = progression.level_cost(game, progression.find_character(game, char_id), 1, top)
                self.assertEqual((cost["exp"], cost["coin"]), (exp, coin))
                self.assertEqual(cost["exp_items"][0]["count"], books)
                self.assertGreaterEqual(sum(i["count"] * i["value"] for i in cost["exp_items"]), exp)

    def test_hsr_level_40_is_exact(self):
        cost = progression.level_cost("hsr", progression.find_character("hsr", "1407"), 1, 40)
        self.assertEqual(cost["exp"], 497_340)
        self.assertEqual(_count(cost["mats"], "hsr", "boss"), 0)

    def test_genshin_talent_one_to_ten(self):
        entry = progression.find_character("genshin", "10000111")
        skills = [{"name": entry["skills"][0]["name"], "level": 1}]
        row = progression.skill_costs("genshin", entry, skills)[0]
        purple = sum(n for i, n in row["mats"].items() if progression.item_info("genshin", i)["role"] == "talent"
                     and progression.item_info("genshin", i)["rarity"] == 4)
        self.assertEqual((row["target"], purple, row["coin"]), (10, 38, 1_652_500))
        self.assertEqual(_count(row["mats"], "genshin", "weekly"), 6)
        self.assertEqual(_count(row["mats"], "genshin", "crown"), 1)

    def test_rarity_changes_the_hsr_cost(self):
        pela, castorice = (
            progression.level_cost("hsr", progression.find_character("hsr", i), 1, 80)["mats"] for i in ("1106", "1407")
        )
        self.assertEqual((_count(pela, "hsr", "boss"), _count(castorice, "hsr", "boss")), (50, 65))

    def test_energy_counts_exp_and_coin_not_only_boss(self):
        res = calculate_ascension("genshin", 80, 90, char_name="Varesa", char_id="10000111")
        self.assertGreater(res["energy_breakdown"]["exp"]["energy"], 0)
        self.assertGreater(res["energy_breakdown"]["coin"]["energy"], 0)
        self.assertEqual(res["energy_needed"], sum(p["energy"] for p in res["energy_breakdown"].values()))
        self.assertTrue(res["energy_estimated"])

    def test_phase_at_current_cap_is_reported_as_unsure(self):
        """No Nv. 80 não dá para saber se a ascensão já foi feita: o chefe não entra no custo certo."""
        res = calculate_ascension("genshin", 80, 90, char_name="Varesa", char_id="10000111")
        self.assertEqual(res["boss_items_needed"], 0)
        self.assertEqual(res["unsure_level"], 80)
        self.assertEqual(next(m["count"] for m in res["unsure_materials"] if m["kind"] == "boss"), 20)
        self.assertIsNone(calculate_ascension("genshin", 81, 90, char_id="10000111")["unsure_level"])


class TestOfficialMaterials(unittest.TestCase):
    """CALC-P0-07: material sai do ID; sem registro, nada é adivinhado."""

    def test_varesa_uses_natlan_book(self):
        profile = static_data_manager.get_character_profile("genshin", "varesa")
        self.assertEqual(profile["talent_book"], "Filosofia do Conflito")
        self.assertEqual(profile["domain_days"], [2, 5, 6])
        self.assertEqual(profile["boss_mat_name"], "Núcleo da Estátua Apagado")

    def test_same_element_does_not_share_material(self):
        names = {
            static_data_manager.get_character_profile("genshin", n)["talent_book"] for n in ("skirk", "escoffier", "eula")
        }
        self.assertGreater(len(names), 1)
        self.assertEqual(static_data_manager.get_character_profile("zzz", "velina")["talent_book"][:13], "Chip de Erosã")

    def test_unknown_character_has_no_material(self):
        item = {"id": "zzyzx", "name": "Zzyzx", "element": "Pyro", "hoyolab_id": "10000899", "boss_mat": "Pilar de Basalto"}
        profile = static_data_manager._enrich_character_profile("genshin", item)
        self.assertFalse(profile["materials_known"])
        self.assertFalse(profile["open_today"])
        self.assertNotIn("boss_mat", profile)
        res = calculate_ascension("genshin", 1, 90, char_name="Zzyzx", char_profile={}, char_id="10000899")
        self.assertEqual(res["boss_item_name"], progression.UNKNOWN_MATERIAL)
        self.assertNotIn("boss", res["energy_breakdown"])
        self.assertEqual(res["xp_needed"], 8_362_650)

    def test_every_manifest_character_with_id_has_materials(self):
        # O livro do Viajante depende do elemento em uso na conta, que o manifesto não sabe.
        for game, expected in (("genshin", ["Viajante"]), ("hsr", []), ("zzz", [])):
            with self.subTest(game=game):
                missing = [c["name"] for c in static_data_manager.get_all_characters(game) if not c["materials_known"]]
                self.assertEqual(missing, expected)

    def test_traveler_book_depends_on_element(self):
        anemo, geo = (progression.find_character("genshin", "10000007", element=e) for e in ("Anemo", "Geo"))
        self.assertNotEqual(anemo["mats"], geo["mats"])

    def test_no_guess_table_is_left_in_code_or_static_data(self):
        import build_calculator

        for name in ("ASCENSION_TABLES", "FARM_CALENDAR", "ITEM_ICONS", "is_genshin_farmable_today"):
            self.assertFalse(hasattr(build_calculator, name), name)
        for game in ("genshin", "hsr", "zzz"):
            entry = next(iter(static_data_manager._cache[game]["characters"].values()))
            self.assertFalse([k for k in entry if "talent" in k or "boss" in k or "_mat" in k])


class TestSkillMatching(unittest.TestCase):
    def test_zzz_core_skill_caps_at_seven(self):
        entry = progression.find_character("zzz", "1091")
        rows = progression.skill_costs("zzz", entry, [{"name": str(i), "level": 7} for i in range(6)])
        self.assertEqual([r["target"] for r in rows], [12, 12, 12, 12, 7, 12])
        self.assertEqual((rows[4]["current"], rows[4]["mats"]), (7, {}))

    def test_constellation_levels_do_not_hide_missing_books(self):
        entry = progression.find_character("genshin", "10000032")  # Bennett: C3 na Habilidade, C5 no Supremo
        skills = [{"name": s["name"], "level": 12} for s in entry["skills"]]
        plain = progression.skill_costs("genshin", entry, skills, rank=0)
        boosted = progression.skill_costs("genshin", entry, skills, rank=6)
        self.assertEqual([r["current"] for r in plain], [10, 10, 10])
        self.assertEqual([r["current"] for r in boosted], [10, 9, 9])

    def test_alternate_sprint_is_not_a_talent(self):
        """Mona tem 'Vicissitude' antes do Supremo: a terceira posição da ficha não é talento que sobe."""
        entry = progression.find_character("genshin", "10000041")
        skills = [{"name": n, "level": lv} for n, lv in
                  (("Destino Desencapado", 1), ("Água Ilusória", 2), ("Vicissitude", 1), ("Órbita Divina", 8))]
        rows = progression.skill_costs("genshin", entry, skills)
        self.assertEqual([r["name"] for r in rows], ["Destino Desencapado", "Água Ilusória", "Órbita Divina"])

    def test_locked_hsr_nodes_take_the_most_expensive_steps(self):
        entry = progression.find_character("hsr", "1407")
        name = "Bônus de Dano CRIT"
        rows = progression.skill_costs("hsr", entry, [{"name": name, "level": 1}, {"name": name, "level": 0}])
        self.assertEqual([(r["current"], r["coin"]) for r in rows], [(1, 0), (0, 140_000)])

    def test_weapon_uses_its_own_rarity_and_id(self):
        data = {"name": "Nunca Esqueça Sua Chama", "level": 1, "rarity": 5}
        row = farm_costs.weapon_details("hsr", data)
        self.assertEqual((row["target_level"], row["xp_needed"], row["materials_known"]), (80, 995_700, True))
        unknown = farm_costs.weapon_details("hsr", {"name": "Zzyzx", "level": 1, "rarity": 5})
        self.assertEqual((unknown["materials"], unknown["materials_known"]), ([], False))


class _FakeWeb:
    """Responde às URLs do scraper sem rede."""

    def __init__(self, routes, text=""):
        self.routes, self.text = routes, text

    def __call__(self, urls, timeout=25):
        for url in urls:
            for suffix, payload in self.routes.items():
                if url.endswith(suffix):
                    return SimpleNamespace(json=lambda p=payload: p, text=json.dumps(payload))
            if "west-games" in url or "game8" in url:
                return SimpleNamespace(json=lambda: None, text=self.text)
        return None


class TestProgressionScraper(unittest.TestCase):
    def _routes(self):
        def item(name, rank, tags):
            return {"name": name, "rank": rank, "tags": tags}

        items = {
            "2": item("Crédito", 3, []),
            "10": item("Elo", 4, ["AvatarRank"]),
            "20": item("Semente", 2, ["TracePath"]),
            "30": item("Ovo", 2, ["CommonMonsterDrop"]),
            "213": item("Guia", 4, ["AvatarExp"]),
            "223": item("Éter", 4, []),
        }
        avatar = {
            "id": 1, "name": "Desbrava{M#dor}{F#dora}", "rank": 5,
            "upgrade": [{"maxLevel": 2, "costItems": {"2": 100, "10": 3, "30": 5}}, {"maxLevel": 3, "costItems": None}],
            "traces": {
                "mainSkills": {"p1": {"name": None, "maxLevel": 6, "skillList": {"101": {"name": "Golpe"}},
                                      "promote": {"1": None, "2": {"costItems": {"2": 50, "20": 2}}}}},
                "servantSkills": {}, "subSkills": {},
            },
            "eidolons": {"3": {"rank": 3, "skillAddLevelList": {"101": 1}}},
        }
        return {
            "/pt/item": {"data": {"items": items}},
            "/en/item": {"data": {"items": {k: {"name": f"EN {v['name']}"} for k, v in items.items()}}},
            "/pt/avatar": {"data": {"items": {"1001": {}, "1002": {}}}},
            "/pt/avatar/1001": {"data": avatar},
            "/pt/equipment": {"data": {"items": {"21": {}}}},
            "/pt/equipment/21": {"data": {"name": "Cone", "rank": 5, "upgrade": [{"maxLevel": 2, "costItems": {"2": 9, "20": 1}}]}},
            "/ExpType.json": [{"TypeID": 1, "Level": 1, "Exp": 40}, {"TypeID": 1, "Level": 2, "Exp": 60}],
            "/EquipmentExpType.json": [{"ExpType": 3, "Level": 1, "Exp": 5}, {"ExpType": 3, "Level": 2, "Exp": 6}],
            "/AvatarExpItemConfig.json": [{"ItemID": 213, "Exp": 20000}],
            "/EquipmentExpItemConfig.json": [{"ItemID": 223, "ExpProvide": 6000}],
        }

    def _sync(self, folder, routes, text="", **kwargs):
        path = os.path.join(folder, "progression_hsr.json")
        with (
            patch.object(scraper, "_path", return_value=path),
            patch.object(scraper, "get_resource_path", return_value=os.path.join(folder, "nada.json")),
            patch.object(scraper, "_get", side_effect=_FakeWeb(routes, text)),
        ):
            summary = scraper.sync_progression(["hsr"], **kwargs)
        if not os.path.exists(path):
            return summary, {}
        with open(path, encoding="utf-8") as fh:
            return summary, json.load(fh)

    TEXT = 'id="wgHsrShadowYield1" value="5"> id="wgHsrCalyxYield1" value="2"> expPower = guideGap * 6; up to 24,000 credits'

    def test_builds_file_from_official_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            summary, data = self._sync(folder, self._routes(), self.TEXT)
        self.assertEqual(summary["hsr"], {"characters": 1, "weapons": 1})  # 1002 sem resposta fica de fora
        entry = data["characters"]["1001"]
        self.assertEqual(entry["name"], "Desbravador")
        self.assertEqual(entry["mats"], {"talent2": "20", "boss4": "10", "enemy2": "30"})
        self.assertEqual(entry["bonus"], {"3": {"0": 1}})
        self.assertEqual(data["templates"][entry["ascension"]], [{"cap": 2, "coin": 100, "mats": {"boss4": 3, "enemy2": 5}}])
        self.assertEqual(data["exp"]["character"], [40, 60])
        self.assertEqual(data["items"]["10"]["name_en"], "EN Elo")
        self.assertEqual(data["energy"]["per_unit"]["boss"], 6)
        self.assertAlmostEqual(data["energy"]["per_unit"]["coin"], 10 / 24000, places=7)

    def test_empty_or_partial_source_keeps_the_saved_file(self):
        with tempfile.TemporaryDirectory() as folder:
            _summary, before = self._sync(folder, self._routes(), self.TEXT)
            for broken in ({}, {**self._routes(), "/ExpType.json": []}, {**self._routes(), "/pt/avatar/1001": {}}):
                summary, after = self._sync(folder, broken, "", force=True)
                self.assertEqual(summary["hsr"], "kept")
                self.assertEqual(after, before)

    def test_incremental_sync_keeps_known_characters_and_yields(self):
        with tempfile.TemporaryDirectory() as folder:
            _summary, before = self._sync(folder, self._routes(), self.TEXT)
            self.assertEqual(self._sync(folder, {}, "")[0]["hsr"], "cached")
            before["updated_at"] = "2020-01-01T00:00:00+00:00"
            with open(os.path.join(folder, "progression_hsr.json"), "w", encoding="utf-8") as fh:
                json.dump(before, fh)
            routes = {k: v for k, v in self._routes().items() if k != "/pt/equipment/21"}
            _summary, after = self._sync(folder, routes, "página mudou")
        self.assertEqual(after["weapons"], before["weapons"])
        self.assertEqual(after["energy"]["per_unit"], before["energy"]["per_unit"])

    def test_exp_value_reads_official_text(self):
        self.assertEqual(scraper._exp_value("Material. Concede 20000 de EXP.\\n"), 20000)
        self.assertEqual(scraper._exp_value("É possível obter <unbreak>5.000</unbreak> de EXP de Personagem."), 5000)
        self.assertEqual(scraper._exp_value("+3.000 EXP a um Agente."), 3000)

    def test_sync_upstream_calls_the_progression_scraper(self):
        with (
            patch.object(static_data_manager, "_sync_hsr", return_value={}),
            patch.object(static_data_manager, "_sync_hoyolab_mappings", return_value={}),
            patch.object(static_data_manager, "_sync_character_elements", return_value=0),
            patch.object(static_data_manager, "_sync_weapon_rarities", return_value=0),
            patch("scrapers.scraper_progression.sync_progression", return_value={"hsr": "cached"}) as sync,
            patch("scrapers.endgame_icons_scraper.sync_endgame_icons", return_value={}),
            patch("scrapers.role_icons_scraper.sync_role_icons", return_value={}),
            patch("scrapers.resource_icons_scraper.sync_resource_icons", return_value={}),
            patch("scrapers.equipment_effects_scraper.sync_equipment_effects", return_value={}),
            patch("scrapers.gacha_catalog_scraper.sync_gacha_catalogs", return_value={}),
        ):
            result = static_data_manager.sync_upstream_data("hsr")
        sync.assert_called_once_with(["hsr"])
        self.assertEqual(result["progression"], {"hsr": "cached"})


if __name__ == "__main__":
    unittest.main()

"""Motor único de pity, pool de derrota, collab separada, ordem do multi e regras por banner."""

import os
import random
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

import tests  # isola o banco real
import database
from calculators import gacha_rules as rules
from calculators.gacha_math import compute_theoretical_benchmarks, simulate_gacha_probabilities, simulate_gacha_roadmap
from scrapers import gacha_catalog_scraper, gacha_pool_scraper
from services import gacha_analytics_service, gacha_tracker_service as gts


def pull(name, rarity=5, code="301", time="2025-01-01 10:00:00", **extra):
    return {"item_name": name, "rarity": rarity, "gacha_type": code, "time": time, **extra}


def filler(count, code="301", time="2025-01-01 09:00:00"):
    return [pull("Filler", 3, code, time) for _ in range(count)]


def catalog(items=(), custom=(), banners=None):
    return {
        "items": {
            f"k{i}": {"item_id": i, "name_pt": n, "name_en": n, "item_type": t, "rarity": 5, "is_standard": std}
            for i, n, t, std in items
        },
        "custom_pool_ids": list(custom),
        "featured_banners": banners or {},
    }


GENSHIN_WEAPONS = catalog(
    [("12501", "Skyward Pride", "weapon", True), ("15502", "Amos' Bow", "weapon", True), ("1", "Azurelight", "weapon", False)],
    banners={
        "Epitome/2025-02-01": {
            "category": "weapon",
            "start": "2025-02-01 18:00:00",
            "end": "2025-02-20 14:59:59",
            "global_start": False,
            "item_ids": ["15502", "1"],
        }
    },
)


class TestPityEngine(unittest.TestCase):
    def outcomes(self, game, pulls, pool, category):
        return [p.outcome for p in rules.track_pulls(game, pulls, pool)[category].five_stars]

    def test_standard_weapon_is_loss_and_next_is_guaranteed(self):
        pool = rules.build_loss_pool(GENSHIN_WEAPONS)
        pulls = [pull("Skyward Pride", code="302"), pull("Azurelight", code="302"), pull("Azurelight", code="302")]
        track = rules.track_pulls("genshin", pulls, pool)["weapon"]
        self.assertEqual([p.outcome for p in track.five_stars], ["loss", "guaranteed", "win"])
        self.assertEqual((track.wins, track.losses, track.guaranteed_hits), (1, 1, 1))

    def test_standard_item_counts_as_win_only_while_featured(self):
        pool = rules.build_loss_pool(GENSHIN_WEAPONS)
        inside = pull("Amos' Bow", code="302", time="2025-02-05 10:00:00")
        outside = pull("Amos' Bow", code="302", time="2025-03-05 10:00:00")
        self.assertFalse(pool.is_loss(inside, "weapon"))
        self.assertTrue(pool.is_loss(outside, "weapon"))
        # O calendário de armas não vale para o banner de personagem
        self.assertTrue(pool.is_loss(inside, "character"))

    def test_custom_pool_needs_schedule_coverage_to_be_a_loss(self):
        banners = {
            "A/2026-05-13": {"category": "character", "start": "2026-05-13 12:00:00", "end": "2026-06-01 15:00:00", "item_ids": ["1510"]},
        }
        items = [("1208", "Fu Xuan", "character", False), ("1510", "Evanescia", "character", False)]
        pool = rules.build_loss_pool(catalog(items, custom=["1208"], banners=banners))
        pulls = [
            pull("Fu Xuan", code="11", time="2023-09-20 19:02:27"),
            pull("Fu Xuan", code="11", time="2026-05-13 12:07:01"),
            pull("Evanescia", code="11", time="2026-05-13 12:07:40"),
        ]
        self.assertEqual(self.outcomes("hsr", pulls, pool, "character"), ["win", "loss", "guaranteed"])

    def test_global_banner_start_accepts_american_server_clock(self):
        banner = {"category": "weapon", "start": "2025-02-05 11:00:00", "end": None, "item_ids": ["15502"]}
        moment = pull("Amos' Bow", code="302", time="2025-02-04 22:10:00")
        for is_global, expected_loss in ((True, False), (False, True)):
            data = catalog([("15502", "Amos' Bow", "weapon", True)], banners={"x": {**banner, "global_start": is_global}})
            self.assertEqual(rules.build_loss_pool(data).is_loss(moment, "weapon"), expected_loss)

    def test_match_by_official_id_when_name_is_localized(self):
        pool = rules.build_loss_pool(GENSHIN_WEAPONS)
        self.assertTrue(pool.is_loss(pull("Orgulho Celestial", code="302", item_id="12501"), "weapon"))

    def test_collab_keeps_separate_pity_for_character_and_cone(self):
        pulls = filler(74, "21") + filler(69, "22") + [pull("Rin Tohsaka", code="21"), pull("A Thankless Coronation", code="22")] + filler(34, "22")
        tracks = rules.track_pulls("hsr", pulls)
        self.assertEqual(tracks["collab_character"].five_pities, [75])
        self.assertEqual(tracks["collab_weapon"].five_pities, [70])
        self.assertEqual((tracks["collab_character"].pity_5, tracks["collab_weapon"].pity_5), (0, 34))
        self.assertEqual(rules.get_banner_rules("hsr", "collab_weapon").hard_pity, 80)

    def test_legacy_collab_label_is_split_by_official_code(self):
        self.assertEqual(rules.resolve_banner_category("hsr", "22", "collab"), "collab_weapon")
        self.assertEqual(rules.resolve_banner_category("hsr", "21", "character"), "collab_character")
        self.assertEqual(rules.resolve_banner_category("zzz", "103", ""), "weapon")

    def test_capturing_radiance_after_three_straight_losses(self):
        losses = [("Diluc", "loss"), ("Furina", "guaranteed")]
        pulls = [pull(name) for name, _ in losses * 3] + [pull("Citlali")]
        track = rules.track_pulls("genshin", pulls, {"Diluc"})["character"]
        self.assertEqual(track.five_stars[-1].outcome, "capturing_radiance")
        self.assertEqual(track.radiance_count, 0)
        self.assertEqual((track.wins, track.losses), (1, 3))

        broken = [pull(n) for n in ("Diluc", "Furina", "Diluc", "Furina", "Nahida", "Diluc", "Furina", "Citlali")]
        self.assertEqual(rules.track_pulls("genshin", broken, {"Diluc"})["character"].five_stars[-1].outcome, "win")

    def test_capturing_radiance_does_not_exist_before_its_release(self):
        pulls = [pull(n, time="2023-01-01 10:00:00") for n in ("Diluc", "Furina") * 3] + [pull("Nahida", time="2023-02-01 10:00:00")]
        self.assertEqual(rules.track_pulls("genshin", pulls, {"Diluc"})["character"].five_stars[-1].outcome, "win")

    def test_loss_during_guarantee_keeps_the_guarantee(self):
        track = rules.track_pulls("genshin", [pull("Diluc"), pull("Mona")], {"Diluc", "Mona"})["character"]
        self.assertTrue(track.is_guaranteed)

    def test_streaks_and_rate_ignore_guaranteed(self):
        self.assertEqual(rules.coinflip_win_rate(3, 1), 75.0)
        self.assertIsNone(rules.coinflip_win_rate(0, 0))
        self.assertEqual(rules.compute_streaks(["win", "capturing_radiance", "loss"]), ("loss", 1, 2, 1))


class TestSingleRulesTable(unittest.TestCase):
    def test_win_rate_matches_official_consolidated_rates(self):
        # chance consolidada do destaque = consolidada do 5★ / (2 - p)
        official = [("hsr", "character", 1.6, 1.113), ("hsr", "weapon", 1.87, 1.534), ("zzz", "character", 1.6, 1.067), ("zzz", "weapon", 2.0, 1.6)]
        for game, category, five_star, featured in official:
            with self.subTest(game=game, category=category):
                p = rules.get_banner_rules(game, category).win_rate
                self.assertAlmostEqual(five_star / (2 - p), featured, delta=0.001)

    def test_simulator_and_benchmark_share_the_same_odds(self):
        for game in ("genshin", "hsr", "zzz"):
            with self.subTest(game=game):
                expected = compute_theoretical_benchmarks(game, "character")["expected_win_rate_pct"]
                random.seed(7)
                # 90 tiros a partir do pity 0 sempre dão ao menos um 5★; pity 89 e 1 tiro isolam a disputa
                sim = simulate_gacha_probabilities(game, 89, False, 1, target_copies=1, num_simulations=20000)
                self.assertAlmostEqual(sim["success_rate"], expected, delta=1.5)

    def test_genshin_weapon_target_chance_and_fate_point(self):
        random.seed(7)
        one = simulate_gacha_probabilities("genshin", 79, False, 1, banner_type="weapon", num_simulations=20000)
        self.assertAlmostEqual(one["success_rate"], 37.5, delta=1.5)
        two = simulate_gacha_probabilities("genshin", 79, False, 81, banner_type="weapon", num_simulations=300)
        self.assertEqual(two["success_rate"], 100.0)

    def test_roadmap_uses_the_same_odds(self):
        random.seed(7)
        res = simulate_gacha_roadmap("hsr", 1, [{"banner_type": "character", "copies": 1}], char_pity=89, include_cashback=False, num_simulations=20000)
        self.assertAlmostEqual(res["combined_success_rate"], 56.25, delta=1.5)


class TestSequence(unittest.TestCase):
    def test_official_sequence(self):
        self.assertEqual(rules.official_sequence("genshin_1_301_10"), 10)
        self.assertEqual(rules.official_sequence("1757469960001480816"), 1757469960001480816)
        self.assertIsNone(rules.official_sequence("9" * 19))
        self.assertIsNone(rules.official_sequence("a94a8fe5ccb19ba61c4c0873d391e987982fbbd3"))

    def test_assign_sequences_detects_file_direction(self):
        self.assertEqual(rules.assign_sequences([{"time": "2025-01-02"}, {"time": "2025-01-01"}, {"time": "2025-01-01"}]), [3, 2, 1])
        self.assertEqual(rules.assign_sequences([{"time": "2025-01-01"}, {"time": "2025-01-01"}]), [1, 2])


class TestHistoryInDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        db_patch = patch.object(database, "DATABASE_NAME", os.path.join(self.tmp.name, "gacha.db"))
        db_patch.start()
        self.addCleanup(db_patch.stop)
        gacha_analytics_service.invalidate_gacha_analytics_cache()

    def multi(self, ids):
        """10-pull no mesmo segundo com o 5★ no 4º tiro."""
        return [
            {**pull("Furina" if i == 3 else f"Item {i}", 5 if i == 3 else 3), **({"id": f"genshin_1_301_{i + 1}"} if ids else {})}
            for i in range(10)
        ]

    def five_star_pity(self):
        database.recompute_gacha_pull_metrics("genshin", "1", set())
        rows, _ = database.get_gacha_pulls_paginated("genshin", uid="1", rarities=[5])
        return rows[0]["pity_count"]

    def test_ten_pull_order_with_short_ids(self):
        database.save_gacha_pulls("genshin", "1", self.multi(ids=True))
        self.assertEqual(self.five_star_pity(), 4)
        names = [p["item_name"] for p in database.get_gacha_pulls("genshin", uid="1")]
        self.assertEqual(names[-1], "Item 9")

    def test_ten_pull_order_without_ids_in_both_directions(self):
        for newest_first in (False, True):
            with self.subTest(newest_first=newest_first):
                batch = self.multi(ids=False)
                later = pull("Depois", 3, time="2025-01-02 10:00:00")
                batch = [later, *batch[::-1]] if newest_first else [*batch, later]
                database.delete_gacha_pulls("genshin", "1")
                database.save_gacha_pulls("genshin", "1", batch)
                self.assertEqual(self.five_star_pity(), 4)

    def test_migration_backfills_seq_of_existing_pulls(self):
        database.save_gacha_pulls("genshin", "1", self.multi(ids=True))
        with closing(sqlite3.connect(database.DATABASE_NAME)) as conn, conn:
            conn.execute("ALTER TABLE gacha_pulls_history DROP COLUMN seq")
            conn.execute("PRAGMA user_version = 5")
        database.init_db()
        self.assertEqual(self.five_star_pity(), 4)

    def test_recompute_splits_old_collab_rows_and_filters_match(self):
        database.save_gacha_pulls("hsr", "1", [
            {**pull("Saber", code="21"), "id": "hsr_1_21_1", "banner_category": "collab"},
            {**pull("A Thankless Coronation", code="22"), "id": "hsr_1_22_1", "banner_category": "collab"},
        ])

        def total(category):
            return database.get_gacha_pulls_paginated("hsr", uid="1", banner_category=category)[1]

        # Antes do recálculo o filtro já separa pelo código oficial
        self.assertEqual((total("collab_character"), total("collab_weapon"), total("collab")), (1, 1, 2))
        gts.recompute_gacha_history("hsr", "1")
        self.assertEqual({p["banner_category"] for p in database.get_gacha_pulls("hsr", uid="1")}, {"collab_character", "collab_weapon"})
        self.assertEqual((total("collab_character"), total("collab_weapon"), total("collab")), (1, 1, 2))

    def test_every_screen_reports_the_same_win_rate(self):
        names = ["Diluc", "Furina", "Nahida", "Diluc", "Furina"]
        database.save_gacha_pulls("genshin", "1", [pull(n, time=f"2025-01-0{i + 1} 10:00:00") for i, n in enumerate(names)])
        with patch.object(gts, "get_loss_pool", return_value=rules.LossPool(["Diluc"])), patch.object(
            gacha_analytics_service, "get_loss_pool", return_value=rules.LossPool(["Diluc"])
        ):
            overview = gts.calculate_gacha_tracker_stats("genshin", "1").character_banner
            summary = gts.get_gacha_tracker_summary("genshin", "1")
            analytics = gacha_analytics_service.get_gacha_deep_analytics("genshin", "1").fifty_fifty_breakdown
        self.assertEqual(overview.win_5050_rate, 33.3)
        self.assertEqual(summary.win_5050_rate, 33.3)
        self.assertEqual(summary.banners[0].win_5050_rate, 33.3)
        self.assertEqual((analytics.wins, analytics.losses, analytics.guaranteed), (1, 2, 2))


class TestPoolScraper(unittest.TestCase):
    WIKI = (
        "{{Warp\n|time_start        = 2026-01-07 11:00:00\n|time_start_offset = GMT+8\n"
        "|time_end          = 2026/01/28 11:59:00\n}}\n{{Warp Pool\n|character_5_F = Caesar King; Desconhecida\n|character_5   = Seele\n}}"
    )

    def items(self):
        return {
            "a": {"item_id": "1", "name_en": "Lycaon", "item_type": "character", "rarity": 5},
            "b": {"item_id": "2", "name_en": "Caesar", "item_type": "character", "rarity": 5},
            "c": {"item_id": "3", "name_en": "The Brimstone", "item_type": "weapon", "rarity": 5},
            "d": {"item_id": "4", "name_en": "Caesar", "item_type": "bangboo", "rarity": 5},
        }

    def fetch(self, urls, browser=True):
        url = urls[0]
        if url.endswith("list.json"):
            return {"data": {"list": [{"gacha_type": 1001, "gacha_id": "std"}, {"gacha_type": 2001, "gacha_id": "char"}]}}
        if "/std/" in url:
            return {"data": {"items_avatar_star_5": [{"item_name": "Lycaon", "item_type": "Agents"}], "items_light_cone_star_5": [{"item_name": "The Brimstone", "item_type": "W-Engines"}]}}
        if "/char/" in url:
            return {"data": {"s_group_customize_items": [{"item_name": "Lycaon"}, {"item_name": "Caesar"}]}}
        if "Exclusive" in url:
            text = self.WIKI.replace("character_5_F", "agent_S_F")
            return {"query": {"pages": {"9": {"title": "Banner/2026-01-07", "revisions": [{"slots": {"main": {"*": text}}}]}}}}
        return None

    def apply(self, fetch, existing=None, items=None):
        return gacha_pool_scraper.apply_gacha_pools(
            "zzz", items or self.items(), existing or {}, fetch, gacha_catalog_scraper.normalize_lookup_key
        )

    def test_marks_standard_weapons_and_custom_pool_by_id(self):
        items = self.items()
        pools = self.apply(self.fetch, items=items)
        self.assertEqual(pools["standard_item_ids"], ["1", "3"])
        self.assertEqual(pools["custom_pool_ids"], ["2"])
        self.assertTrue(items["c"]["is_standard"])
        self.assertFalse(items["b"]["is_standard"])

    def test_featured_schedule_resolves_ids_and_ignores_unknown_names(self):
        banner = self.apply(self.fetch)["featured_banners"]["Banner/2026-01-07"]
        self.assertEqual(banner, {
            "category": "character", "start": "2026-01-07 11:00:00", "end": "2026-01-28 11:59:00", "global_start": True, "item_ids": ["2"],
        })

    def test_offline_sources_keep_saved_pools(self):
        saved = {"standard_item_ids": ["3"], "custom_pool_ids": ["2"], "featured_banners": {"x": {"item_ids": ["2"]}}}

        def broken(urls, browser=True):
            raise RuntimeError("sem rede")

        for fetch in (broken, lambda urls, browser=True: None):
            items = self.items()
            pools = self.apply(fetch, saved, items)
            self.assertEqual(pools, saved)
            self.assertTrue(items["c"]["is_standard"])

    def test_wiki_banner_without_dates_or_names_is_skipped(self):
        self.assertIsNone(gacha_pool_scraper.parse_wiki_banner("|time_start = \n|agent_S_F = A", "agent_S_F"))
        self.assertIsNone(gacha_pool_scraper.parse_wiki_banner("|time_start = 2026-01-01 10:00:00\n|agent_S_F = \n|x = y", "agent_S_F"))


if __name__ == "__main__":
    unittest.main()

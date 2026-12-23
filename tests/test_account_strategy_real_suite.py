"""Bloco B8: sorte por peça comparável, lacunas pela função real e times pela fraqueza do ciclo."""

import random
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import tests  # noqa: F401  isola o banco real
import build_calculator as bc
from calculators import character_roles, luck
from calculators.account_strategy import analyze_account_gaps
from calculators.character_roles import canonical_element, character_profile, current_cycle
from scrapers import character_roles_scraper as roles_scraper
from scrapers import endgame_cycles_scraper as cycles_scraper
from services import team_matcher_service as matcher

WEIGHTS = {"crit_rate": 1.0, "crit_dmg": 1.0, "atk_pct": 0.7}
FULL_GOOD = "Taxa CRIT: 11.3%, Dano CRIT: 21.8%, ATQ: 4.7%, Vida: 209"
FULL_BAD = "Vida: 508, DEF: 39, DEF: 12.4%, Prof. Element.: 40"


def _relic(sub, rarity=5, slot="1", procs=None):
    return {"slot": slot, "main": "Vida (4780)", "sub": sub, "rarity": rarity, "sub_procs": procs, "name": "Peça"}


class LuckIndexTest(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(bc, "extract_weights_from_guide", return_value=WEIGHTS)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _luck(self, **characters):
        roster = [{"name": name, "id": "1", "relics": relics} for name, relics in characters.items()]
        return bc.analyze_account_luck("genshin", roster)

    def test_four_star_and_unfinished_pieces_never_become_cursed(self):
        result = self._luck(
            Ana=[
                _relic(FULL_GOOD),
                _relic("Vida: 167, DEF: 13, Prof. Element.: 13, ATQ: 11", rarity=4),
                _relic("Vida: 269, DEF: 21", rarity=5),
            ]
        )
        self.assertEqual(result["total_relics_analyzed"], 1)
        self.assertEqual(result["pieces_left_out"], 2)
        self.assertEqual(result["cursed_roll"]["substats_str"], FULL_GOOD)

    def test_ranking_needs_three_qualified_pieces(self):
        result = self._luck(Duas=[_relic(FULL_GOOD)] * 2, Tres=[_relic(FULL_BAD)] * 3)
        self.assertEqual([c["character_name"] for c in result["character_breakdown"]], ["Tres"])

    def test_no_qualified_piece_returns_empty_result(self):
        result = self._luck(Ana=[_relic(FULL_GOOD, rarity=4)])
        self.assertIsNone(result["god_roll"])
        self.assertEqual((result["total_relics_analyzed"], result["pieces_left_out"]), (0, 1))

    def test_roll_quality_does_not_saturate(self):
        """Peça normal passava de 5 RV e marcava 100% de qualidade de roll."""
        piece = bc.calculate_relic_luck_index("genshin", "1", "1", "Vida (4780)", FULL_BAD)
        self.assertLess(piece["rv_pct"], 95)
        self.assertGreater(piece["rv_pct"], 70)

    def test_score_orders_pieces_by_useful_rolls_against_expected(self):
        good = bc.calculate_relic_luck_index("genshin", "1", "1", "Vida (4780)", FULL_GOOD)
        bad = bc.calculate_relic_luck_index("genshin", "1", "1", "Vida (4780)", FULL_BAD)
        self.assertGreater(good["luck_score"], 95)
        self.assertLess(bad["luck_score"], 20)
        self.assertGreater(good["useful_rolls"], good["expected_rolls"])
        self.assertLess(bad["useful_rolls"], bad["expected_rolls"])

    def test_percentile_matches_simulated_drops(self):
        """O percentil calculado bate com 20 mil peças sorteadas com as chances do jogo."""
        rng = random.Random(8)
        odds = {s: w for s, w in luck._odds("genshin")["sub_weights"].items() if s != "hp_flat"}
        specs = bc.GAME_ROLL_SPECS["genshin"]["stats"]

        def drop():
            pool, picked = dict(odds), []
            for _ in range(4):
                stat = rng.choices(list(pool), list(pool.values()))[0]
                picked.append(stat)
                pool.pop(stat)
            total = 0.0
            for stat in picked + [rng.choice(picked) for _ in range(4)]:
                low = specs[stat]["min"] / specs[stat]["max"]
                total += WEIGHTS.get(stat, 0.0) * (low + (1 - low) * rng.randrange(4) / 3)
            return total

        sample = [drop() for _ in range(20000)]
        for useful in (1.0, 2.0, 3.0, 4.5):
            subs = [{"stat_key": "crit_rate", "procs": 4, "roll_value": useful}] + [
                {"stat_key": s, "procs": 0, "roll_value": 0.0} for s in ("def_flat", "em", "er")
            ]
            simulated = 100 * sum(x < useful for x in sample) / len(sample)
            self.assertAlmostEqual(luck.piece_luck("genshin", "hp_flat", WEIGHTS, subs)["percentile"], simulated, delta=6)


class AccountGapsTest(unittest.TestCase):
    def _cards(self, game_id, roster):
        result = analyze_account_gaps(game_id, roster)
        return result, {card["key"]: card for card in result["archetypes_summary"]}

    def test_genshin_roles_come_from_the_tier_list(self):
        names = ("Nilou", "Fischl", "Xiangling", "Bennett")
        _result, cards = self._cards("genshin", [{"name": n, "level": 90, "rarity": 4} for n in names])
        self.assertEqual(cards["sustain"]["owned_characters"], ["Bennett"])
        self.assertEqual(cards["main_dps"]["owned_characters"], [])
        self.assertIn("Nilou", cards["buffers"]["owned_characters"])

    def test_lumiflux_and_wind_count_in_zzz(self):
        roster = [
            {"name": "Remielle", "level": 60, "rarity": 5, "element": "ELEMENT_300"},
            {"name": "Velina", "level": 60, "rarity": 5, "element": "WIND"},
        ]
        result, cards = self._cards("zzz", roster)
        coverage = {row["element"]: row["characters"] for row in result["elemental_coverage"]}
        self.assertEqual(coverage["Lumiflux"], ["Remielle"])
        self.assertEqual(coverage["Vento"], ["Velina"])
        self.assertEqual(sorted(cards["anomaly_dps"]["owned_characters"]), ["Remielle", "Velina"])

    def test_new_paths_and_specialties_are_grouped(self):
        for game_id, name, group in (
            ("hsr", "Castorice", "main_dps"),
            ("hsr", "Sparxie", "main_dps"),
            ("hsr", "Hyacine", "sustain"),
            ("zzz", "Yixuan", "attack_dps"),
            ("zzz", "Claret", "attack_dps"),
        ):
            level = 60 if game_id == "zzz" else 80
            _result, cards = self._cards(game_id, [{"name": name, "level": level, "rarity": 5}])
            self.assertEqual(cards[group]["owned_characters"], [name])

    def test_level_and_score_are_both_required(self):
        base = {"name": "Zhongli", "rarity": 5, "element": "Geo"}
        for level, score, built in ((90, 70.0, 1), (90, 0.0, 0), (20, 70.0, 0), (90, None, 1)):
            result, cards = self._cards("genshin", [{**base, "level": level, "overall_score": score}])
            self.assertEqual(result["built_characters"], built, (level, score))
            self.assertEqual(cards["sustain"]["unbuilt_characters"], [] if built else ["Zhongli"])

    def test_owned_but_unbuilt_asks_for_resin_not_pulls(self):
        roster = [{"name": "Zhongli", "level": 20, "rarity": 5, "element": "Geo", "overall_score": 0.0}]
        result = analyze_account_gaps("genshin", roster)
        gap = next(g for g in result["critical_gaps"] if g["id"] == "genshin_no_t0_sustain")
        self.assertEqual(gap["build_first"], ["Zhongli"])
        self.assertEqual(gap["description_msg"]["params"]["names"], "Zhongli")
        self.assertFalse(any("Sustentador" in p["archetype"] for p in result["pull_recommendations"]))

    def test_name_fragment_is_not_a_match(self):
        """"Dan Heng" contava como "Dan Heng - Permansor Terrae" e virava sustentação."""
        _result, cards = self._cards("hsr", [{"name": "Dan Heng", "level": 80, "rarity": 4}])
        self.assertEqual(cards["sustain"]["owned_characters"], [])

    def test_unbuilt_account_does_not_score_100(self):
        names = ("Neuvillette", "Furina", "Kaedehara Kazuha", "Zhongli", "Arlecchino", "Yelan", "Bennett")
        roster = [{"name": n, "level": 20, "rarity": 5, "overall_score": 0.0} for n in names]
        result = analyze_account_gaps("genshin", roster)
        self.assertLess(result["overall_score"], 70)
        self.assertEqual(result["endgame_readiness"]["teams_ready"], 0)


CYCLE_SIDES = [{"weak": ["fire"], "resist": []}, {"weak": ["quantum"], "resist": ["fire"]}, {"weak": ["ice"], "resist": []}]


def _team(team_id, mode, dealer, element, support):
    return {
        "team_id": team_id,
        "team_name": team_id,
        "mode": mode,
        "members": [
            {"name": dealer, "role": "DPS Principal", "element": element},
            {"name": support, "role": "Buffer / Harmonia", "element": "Physical"},
        ],
    }


class TeamMatcherTest(unittest.TestCase):
    def _match(self, teams, roster, sides=CYCLE_SIDES, endgame=None, game="hsr"):
        season = {"sides": sides} if sides else None
        with (
            patch.object(matcher, "load_team_archetypes", return_value=teams),
            patch.object(matcher, "current_cycle", return_value=season),
            patch.object(matcher.database, "get_active_uid", return_value="1"),
            patch.object(matcher.database, "get_endgame_data", return_value=endgame),
        ):
            return matcher.match_endgame_teams(game, roster=roster)

    @staticmethod
    def _owned(*names, **extra):
        return [{"name": n, "level": 80, "rarity": 5, "element": "", **extra} for n in names]

    def test_affinity_follows_weakness_not_elements_already_used(self):
        teams = [_team("fogo", "Memory of Chaos", "A1", "Fire", "A2"), _team("vento", "Memory of Chaos", "B1", "Wind", "B2")]
        used = {"modes": [{"id": "moc", "teams": [{"characters": [{"name": "B1", "element": "Wind"}]}]}]}
        result = {t.team_id: t for t in self._match(teams, self._owned("A1", "A2", "B1", "B2"), endgame=used).teams}
        self.assertEqual(result["fogo"].cycle_affinity_score, 70.0)
        self.assertEqual(result["fogo"].cycle_affinity_tags, ["Lado 1 fraco a Fogo"])
        self.assertEqual(result["vento"].cycle_affinity_score, 0.0)

    def test_unknown_cycle_gives_no_affinity(self):
        teams = [_team("fogo", "Memory of Chaos", "A1", "Fire", "A2")]
        team = self._match(teams, self._owned("A1", "A2"), sides=None).teams[0]
        self.assertEqual((team.cycle_affinity_score, team.cycle_affinity_tags), (0.0, []))

    def test_three_sides_go_to_the_side_each_team_beats(self):
        teams = [
            _team("gelo", "Memory of Chaos", "C1", "Ice", "C2"),
            _team("fogo", "Memory of Chaos", "A1", "Fire", "A2"),
            _team("quantico", "Memory of Chaos", "B1", "Quantum", "B2"),
        ]
        pairing = self._match(teams, self._owned("A1", "A2", "B1", "B2", "C1", "C2")).recommended_pairing
        self.assertEqual([s.team_id for s in pairing.sides], ["fogo", "quantico", "gelo"])
        self.assertEqual((pairing.side_1_team_id, pairing.side_2_team_id), ("fogo", "quantico"))

    def test_teams_of_different_modes_are_never_paired(self):
        teams = [_team("moc", "Memory of Chaos", "A1", "Fire", "A2"), _team("pf", "Pure Fiction", "B1", "Ice", "B2")]
        self.assertIsNone(self._match(teams, self._owned("A1", "A2", "B1", "B2")).recommended_pairing)

    def test_ready_needs_level_and_score_and_counter_agrees(self):
        teams = [_team("fraco", "Memory of Chaos", "A1", "Fire", "A2"), _team("forte", "Memory of Chaos", "B1", "Ice", "B2")]
        roster = self._owned("A1", "A2", overall_score=0.0) + self._owned("B1", "B2", overall_score=70.0)
        result = self._match(teams, roster)
        ready = {t.team_id: t.is_ready for t in result.teams}
        self.assertEqual(ready, {"fraco": False, "forte": True})
        self.assertEqual(result.ready_teams_count, 1)

    def test_super_break_prefers_fugue_over_yukong(self):
        team = next(t for t in matcher.load_team_archetypes("hsr") if t["team_id"] == "hsr_firefly_superbreak")
        roster = self._owned("Yukong", "Fugue", "Vaga-lume", "Ruan Mei", "Gallagher")
        found = self._match([team], roster).teams[0]
        missing = next(m for m in found.members if not m.is_owned)
        self.assertEqual([s.name for s in missing.substitutes][:2], ["Fugue", "Yukong"])

    def test_genshin_roster_is_not_all_dps(self):
        expected = {"Nilou": "BUFFER", "Zhongli": "SUSTAIN", "Fischl": "SUB_DPS", "Navia": "DPS", "Ninguém": ""}
        self.assertEqual({n: matcher.infer_char_role("genshin", n) for n in expected}, expected)


class StaticSourcesTest(unittest.TestCase):
    def test_every_guide_team_member_has_a_known_role(self):
        for game_id in ("hsr", "genshin", "zzz"):
            for team in matcher.load_team_archetypes(game_id):
                for member in team["members"]:
                    self.assertIsNotNone(character_profile(game_id, member["name"]), member["name"])

    def test_every_manifest_element_is_known(self):
        for game_id in ("hsr", "genshin", "zzz"):
            for slug, info in character_roles._load(f"{game_id}_manifest.json")["characters"].items():
                if info.get("element") not in (None, "", "None"):  # o Viajante troca de elemento
                    self.assertTrue(canonical_element(game_id, info["element"]), (slug, info["element"]))

    def test_current_cycle_picks_the_season_of_the_day(self):
        seasons = [
            {"id": "a", "begin": "2026-12-01 04:00:00", "end": "2026-12-15 04:00:00", "sides": []},
            {"id": "b", "begin": "2026-12-15 04:00:00", "end": "2026-12-29 04:00:00", "sides": []},
        ]
        with patch.dict(character_roles._CACHE, {"endgame_cycles.json": {"hsr": {"moc": seasons}}}):
            self.assertEqual(current_cycle("hsr", "moc", datetime(2026, 12, 20, tzinfo=timezone.utc))["id"], "b")
            self.assertIsNone(current_cycle("hsr", "moc", datetime(2027, 2, 1, tzinfo=timezone.utc)))

    def test_tier_page_parser(self):
        page = (
            r'{\"slug\":\"nilou\",\"name\":\"Nilou\",\"_tierRatings\":[{\"category\":\"Support\",\"tags\":\"\"}]},'
            r'{\"slug\":\"fugue\",\"name\":\"Fugue\",\"path\":\"Nihility\",\"tierRatings\":[{\"category\":\"Amplifier\",\"apo_tags\":\"Break, Buff\"}]},'
            r'{\"slug\":\"sem-nota\",\"name\":\"X\"}'
        )
        self.assertEqual(
            roles_scraper.parse_tier_page(page),
            {
                "nilou": {"name": "Nilou", "roles": ["support"], "tags": []},
                "fugue": {"name": "Fugue", "roles": ["support"], "tags": ["break", "buff"], "class": "nihility"},
            },
        )

    def test_self_heal_and_stance_shield_are_not_sustain(self):
        self.assertTrue(roles_scraper.keeps_team_alive(["Regenera Vida para todos os membros da equipe."]))
        self.assertTrue(roles_scraper.keeps_team_alive(["Cria um escudo que absorve dano."]))
        self.assertFalse(roles_scraper.keeps_team_alive(["Regenera a própria Vida ao acertar."]))
        self.assertFalse(roles_scraper.keeps_team_alive(["Ergue seu escudo para bloquear.", "O escudo absorve dano."]))

    def test_failed_sync_keeps_saved_files(self):
        with (
            patch.object(roles_scraper, "_fetch", return_value="<html></html>"),
            patch.object(roles_scraper, "atomic_write_json") as write_roles,
            patch.object(cycles_scraper, "_get", side_effect=OSError("sem rede")),
            patch.object(cycles_scraper, "atomic_write_json") as write_cycles,
        ):
            self.assertEqual(roles_scraper.sync_character_roles(["hsr"]), {"hsr": "kept"})
            self.assertEqual(cycles_scraper.sync_endgame_cycles(["zzz"]), {"zzz": "kept"})
        write_roles.assert_not_called()
        write_cycles.assert_not_called()

    def test_cycle_parsers(self):
        hsr = [
            {"damage_type1": ["Ice"], "damage_type2": ["Fire"]},
            {"damage_type1": ["Physical", "Thunder"], "damage_type2": ["Wind"]},
            {"damage_type": ["Quantum"]},
        ]
        self.assertEqual(
            [s["weak"] for s in cycles_scraper.parse_hsr_sides(hsr)], [["lightning", "physical"], ["wind"], ["quantum"]]
        )
        room = {"monster_weakness": {"201": "Fire"}, "monster_resistance": {"202": "Ice"}}
        shiyu = {"zone": {"4": {"child": [], "layer_room": {}}, "5": {"child": [51]}, "51": {"layer_room": {"1": room}}}}
        self.assertEqual(cycles_scraper.parse_shiyu_sides(shiyu), [{"weak": ["fire"], "resist": ["ice"]}])


if __name__ == "__main__":
    unittest.main()

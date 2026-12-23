"""Farm por domínio, foco do endgame recente, alvos de Síntese, comparação de snapshots e virada do dia de farm."""

import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

import tests  # isola o banco real
import database
from calculators.account_strategy import craft_main_options, recommend_relic_crafting
from services import endgame_service, farming_service


def _target(name, **extra):
    base = {"name": name, "icon": "", "grade": "S", "level": 80, "max_level": 80, "farm_needs": []}
    return {**base, **extra}


def _need(kind="talent", material="Flecha", runs=10, run_cost=10, open_today=True):
    return {
        "kind": kind, "material_id": "1", "material": material, "material_en": material, "domain": "",
        "open_today": open_today, "missing": 9, "runs": runs, "run_cost": run_cost,
    }


BOSS = [_need("boss", "Chifre", 5, 30)]


class TestFarmDomainPlanSuite(unittest.TestCase):
    PROFILES = {
        "Ana": {"path": "Caça"},
        "Bia": {"path": "Caça"},
    }

    def _plan(self, targets, notes, game="hsr", done=()):
        with (
            patch("services.endgame_service.server_game_date", return_value=date(2026, 12, 23)),
            patch.object(farming_service.database, "get_completed_farm_tasks", return_value=list(done)),
            patch("static_data_manager.static_data_manager.get_character_profile", side_effect=lambda g, n: self.PROFILES.get(n)),
            patch.object(farming_service, "_recommended_set", return_value="Set X"),
            patch.object(farming_service.database, "get_cached_daily_notes", return_value=notes),
        ):
            return farming_service.build_domain_plan(game, targets)

    def test_groups_by_domain_and_fits_runs_in_current_energy(self):
        plan = self._plan(
            [_target("Ana", farm_needs=[_need()]), _target("Bia", farm_needs=[_need()]), _target("Caio", level=60, farm_needs=BOSS)],
            {"hsr": {"current_energy": 100, "max_energy": 300}},
        )
        first = plan.domains[0]
        self.assertEqual([b.name for b in first.beneficiaries], ["Ana", "Bia"])
        self.assertEqual(first.material, "Flecha")
        self.assertEqual(sum(d.runs * d.cost_per_run for d in plan.domains) + plan.leftover, 100)
        self.assertTrue(all(d.runs >= 1 for d in plan.domains))
        self.assertEqual((first.runs_needed, first.beneficiaries[0].runs_needed), (20, 10))
        # Quem falta pouco não recebe corrida além do que falta
        plan = self._plan([_target("Ana", farm_needs=[_need(runs=2)])], {"hsr": {"current_energy": 300, "max_energy": 300}})
        self.assertEqual((plan.domains[0].runs, plan.leftover), (2, 280))

    def test_different_shadows_never_share_a_row(self):
        plan = self._plan(
            [_target(n, level=60, farm_needs=[_need("boss", m, 4, 30)]) for n, m in (("Ana", "Chifre"), ("Bia", "Coroa"), ("Caio", "Chifre"))],
            {},
        )
        self.assertEqual({d.material: [b.name for b in d.beneficiaries] for d in plan.domains}, {"Chifre": ["Ana", "Caio"], "Coroa": ["Bia"]})
        self.assertEqual({d.title for d in plan.domains}, {"Sombra Estagnada"})

    def test_without_synced_energy_nothing_is_invented(self):
        plan = self._plan([_target("Caio", level=60, farm_needs=BOSS)], {})
        self.assertIsNone(plan.energy)
        self.assertEqual([d.runs for d in plan.domains], [0])

    def test_done_domain_goes_last_and_frees_the_energy(self):
        """UX-23: marcar como feito persiste por task_id e devolve a energia para os demais domínios."""
        targets = [_target("Ana", farm_needs=[_need()]), _target("Bia", farm_needs=[_need()]), _target("Caio", level=60, farm_needs=BOSS)]
        notes = {"hsr": {"current_energy": 60, "max_energy": 300}}
        task_id = self._plan(targets, notes).domains[0].task_id
        self.assertEqual(task_id, "domain:talent:Flecha")
        plan = self._plan(targets, notes, done=[task_id])
        self.assertEqual([d.completed for d in plan.domains], [False, True])
        self.assertEqual(plan.domains[-1].runs, 0)
        self.assertGreater(plan.domains[0].runs, 0)

    def test_game_date_turns_at_the_server_reset(self):
        """O dia de farm vira às 04:00 do servidor (UTC-5), junto do reset diário."""
        srv = (timezone(timedelta(hours=-5)), "UTC-5")
        with patch.object(endgame_service, "_detect_primary_server_timezone", return_value=srv):
            before = endgame_service.server_game_date(datetime(2026, 12, 24, 8, 59, tzinfo=timezone.utc))
            after = endgame_service.server_game_date(datetime(2026, 12, 24, 9, 0, tzinfo=timezone.utc))
        self.assertEqual((before, after), (date(2026, 12, 23), date(2026, 12, 24)))

    def test_closed_domain_gets_no_run(self):
        plan = self._plan(
            [_target("Ana", farm_needs=[_need(open_today=False)])],
            {"genshin": {"current_energy": 200, "max_energy": 200}},
            game="genshin",
        )
        self.assertFalse(plan.domains[0].open_today)
        self.assertEqual(plan.domains[0].runs, 0)

    def test_endgame_focus_uses_latest_cycle_of_each_mode(self):
        def side(*names):
            return [{"characters": [{"name": n} for n in names]}]

        cycles = [
            {"mode_id": "moc", "sides": side("Ana", "Bia")},
            {"mode_id": "pf", "sides": side("Ana", "Convidado")},
            {"mode_id": "moc", "sides": side("Caio")},
        ]
        roster = [{"name": n} for n in ("Ana", "Bia", "Caio")]
        with patch.object(farming_service.database, "get_endgame_cycle_history", return_value=(cycles, 3)):
            self.assertEqual(farming_service.get_endgame_focus_names("hsr", roster), ["Ana", "Bia"])
            with (
                patch.object(farming_service.build_calculator, "get_daily_farm_recommendations") as recs,
                patch.object(farming_service, "build_domain_plan", return_value=farming_service.FarmDomainPlan()),
            ):
                recs.return_value = {"all_roster_names": ["Ana", "Bia", "Caio"], "priority_targets": []}
                plan = farming_service.get_today_farming_plan("hsr", roster, farming_service.ENDGAME_FOCUS)
        self.assertEqual(plan["focus"], {"source": "endgame", "names": ["Ana", "Bia"]})
        self.assertEqual(recs.call_args.kwargs["selected_chars"], ["Ana", "Bia"])

    def test_craft_main_options_are_clean(self):
        self.assertEqual(craft_main_options("ATK% >= Energy Regen Rate"), ["ATQ%", "Energy Regen Rate"])
        self.assertEqual(craft_main_options("CRIT Rate = CRIT DMG > ATK%"), ["Taxa Crítica", "Dano Crítico"])
        self.assertEqual(craft_main_options("ATK% / ATQ%"), ["ATQ%"])

    def test_craft_points_to_the_piece_with_wrong_main(self):
        relics = [
            {"slot": "Corpo", "main": "Taxa CRIT (32.4%)", "score": 20, "grade": "C"},
            {"slot": "Pés", "main": "DEF (54%)", "score": 10, "grade": "D"},
        ]
        guide = {"sets": ["Set X"], "stats": {"Corpo": "CRIT Rate", "Bota": "Speed > ATK%"}}
        roster = [{"name": "Ana", "level": 80, "rarity": 5, "relics": relics, "substats_priority": ["spd", "atk_pct"]}]
        with (
            patch("meta_comparator.find_best_guide_file", return_value="guia.md"),
            patch("meta_comparator.parse_meta_target", return_value=guide),
        ):
            rec = recommend_relic_crafting("hsr", roster)["recommendations"][0]
        self.assertEqual(rec["slot_name"], "Bota")
        self.assertFalse(rec["current_piece"]["main_ok"])
        self.assertEqual(rec["current_piece"]["grade"], "D")
        self.assertEqual(rec["recommended_main_stat"], "Velocidade ou ATQ%")
        self.assertEqual(rec["recommended_substats"], ["VEL", "ATQ%"])

    def test_snapshot_compare_ignores_icon_url_changes(self):
        def snap(icon, main):
            return json.dumps({"all_characters": [{
                "name": "Ana", "norm": "ana", "level": 80, "score": 70.0, "rank_str": "E0",
                "relics": [{"name": "Elmo", "main": main, "icon": icon}],
                "skills": [{"name": "Básico", "level": 6, "icon": icon}], "stats": {"ATQ": "3000"},
            }]})

        with tempfile.TemporaryDirectory() as tmp, patch.object(database, "DATABASE_NAME", os.path.join(tmp, "t.db")):
            database.init_db()
            ids = []
            with database.get_connection() as conn:
                for day, (icon, main) in enumerate((("a.png", "PV"), ("b.png", "PV"), ("b.png", "ATQ")), 1):
                    cur = conn.execute(
                        "INSERT INTO account_snapshots (uid, game_id, character_count, five_star_count, average_build_score, snapshot_json, created_at)"
                        " VALUES ('1', 'hsr', 1, 1, 70, ?, ?)",
                        (snap(icon, main), f"2026-12-0{day} 10:00:00"),
                    )
                    ids.append(cur.lastrowid)
            same = database.compare_two_snapshots("hsr", ids[0], ids[1])["char_diffs"][0]
            swapped = database.compare_two_snapshots("hsr", ids[1], ids[2])["char_diffs"][0]
        self.assertFalse(same["is_modified"])
        self.assertTrue(swapped["diffs"]["relics_changed"])


if __name__ == "__main__":
    unittest.main()

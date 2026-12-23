"""Main stat elemental, scheduler do sync diário, chaves de i18n e energia do briefing."""

import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tests  # isola o banco real
import build_calculator
import database
from notifications import notifier
from services import sync_service

SUBS = "Taxa Crítica: 10.5%, Dano Crítico: 21.0%, ATQ%: 5.8%, Recarga de Energia: 6.5%"


def _meta(name, goblet):
    return {
        "name": name,
        "main_stats": {"goblet": goblet} if goblet else {},
        "substats_priority": ["crit_rate", "crit_dmg", "atk_pct", "er"],
    }


class TestElementalMainStat(unittest.TestCase):
    META = {
        "hu tao": _meta("Hu Tao", ["pyro_dmg"]),
        "ganyu": _meta("Ganyu", ["cryo_dmg", "atk_pct"]),
        "eula": _meta("Eula", ["physical_dmg", "atk_pct"]),
        "klee": _meta("Klee", ["elemental_dmg"]),
        "diluc": _meta("Diluc", []),
        "heroi sem elemento": _meta("Heroi sem elemento", ["pyro_dmg"]),
        "heroi sem guia": _meta("Heroi sem guia", []),
    }

    def _score(self, char: str, main: str) -> float:
        with patch("build_calculator.get_meta_data", return_value=self.META):
            return build_calculator.score_relic("genshin", char, "goblet", main, SUBS)[1]

    def test_wrong_element_loses_main_stat_credit(self) -> None:
        for char, right, wrong in (("hu tao", "Pyro", "Cryo"), ("ganyu", "Cryo", "Pyro")):
            good = self._score(char, f"Bônus de Dano {right} (46.6%)")
            bad = self._score(char, f"Bônus de Dano {wrong} (46.6%)")
            self.assertAlmostEqual(good - bad, 40.0, places=1, msg=char)

    def test_other_element_counts_only_when_guide_lists_it(self) -> None:
        physical = self._score("eula", "Bônus de Dano Físico (58.3%)")
        self.assertEqual(self._score("eula", "Bônus de Dano Cryo (46.6%)"), physical)
        self.assertLess(self._score("eula", "Bônus de Dano Pyro (46.6%)"), physical)

    def test_generic_or_missing_guide_uses_own_element(self) -> None:
        for char in ("klee", "diluc"):
            good = self._score(char, "Bônus de Dano Pyro (46.6%)")
            self.assertLess(self._score(char, "Bônus de Dano Hydro (46.6%)"), good, char)

    def test_unknown_element_follows_guide_or_accepts(self) -> None:
        good = self._score("heroi sem elemento", "Bônus de Dano Pyro (46.6%)")
        self.assertLess(self._score("heroi sem elemento", "Bônus de Dano Cryo (46.6%)"), good)
        self.assertEqual(self._score("heroi sem guia", "Bônus de Dano Cryo (46.6%)"), good)

    def test_element_names_map_to_stats_in_every_game(self) -> None:
        for game, char, stat in (
            ("genshin", "ganyu", "cryo_dmg"),
            ("hsr", "acheron", "lightning_dmg"),
            ("zzz", "miyabi", "ice_dmg"),
        ):
            self.assertEqual(build_calculator.get_character_elemental_stat(game, char), stat)


class TestDailySyncScheduler(unittest.TestCase):
    def setUp(self) -> None:
        saved = dict(sync_service.sync_status)
        self.addCleanup(sync_service.sync_status.update, saved)

    def test_due_after_schedule_until_it_runs(self) -> None:
        cfg = {"auto_sync_time": "04:00", "last_auto_sync_date": "2026-12-22"}
        self.assertFalse(sync_service.is_auto_sync_due(cfg, datetime(2026, 12, 23, 3, 59)))
        self.assertTrue(sync_service.is_auto_sync_due(cfg, datetime(2026, 12, 23, 4, 0)))
        self.assertTrue(sync_service.is_auto_sync_due(cfg, datetime(2026, 12, 23, 21, 0)))
        cfg["last_auto_sync_date"] = "2026-12-23"
        self.assertFalse(sync_service.is_auto_sync_due(cfg, datetime(2026, 12, 23, 21, 0)))
        self.assertFalse(sync_service.is_auto_sync_due({"auto_sync_enabled": False}, datetime(2026, 12, 23, 21)))
        self.assertTrue(sync_service.is_auto_sync_due({"auto_sync_time": "xx"}, datetime(2026, 12, 23, 4, 1)))

    def test_run_saves_date_in_vault(self) -> None:
        with (
            patch("services.sync_service.get_cookies", return_value={"a": "b"}),
            patch("services.sync_service._bg_sync_thread") as sync,
            patch("services.sync_service.security_vault.update_secure_config") as save,
        ):
            self.assertTrue(sync_service.run_auto_sync({}, datetime(2026, 12, 23, 5)))
        self.assertEqual([c.args[0] for c in sync.call_args_list], ["hsr", "genshin", "zzz"])
        save.assert_called_once_with({"last_auto_sync_date": "2026-12-23"})

    def test_second_sync_of_same_game_is_refused(self) -> None:
        nested = []

        def run(game_id, *_):
            nested.append(sync_service._bg_sync_thread(game_id, True, False, False))
            self.assertTrue(sync_service.is_sync_running(game_id))

        with patch("services.sync_service._run_sync", side_effect=run) as body:
            self.assertTrue(sync_service._bg_sync_thread("hsr", True, False, False))
        self.assertEqual(nested, [False])
        body.assert_called_once()
        self.assertFalse(sync_service._SYNC_LOCKS["hsr"].locked())

    def test_logs_are_bounded(self) -> None:
        sync_service.sync_status["hsr"] = sync_service.new_sync_status()
        with patch("builtins.print"):
            for i in range(700):
                sync_service.log_game("hsr", f"linha {i}")
        logs = sync_service.sync_status["hsr"]["logs"]
        self.assertEqual(len(logs), 500)
        self.assertIn("linha 699", logs[-1])


class TestTextsAndBriefing(unittest.TestCase):
    def test_empty_codes_keys_exist_in_both_languages(self) -> None:
        src = (Path(__file__).resolve().parent.parent / "static/js/modules/i18n.js").read_text(encoding="utf-8")
        for key in ("codes_empty_title", "codes_empty_desc"):
            self.assertEqual(len(re.findall(rf"^\s+{key}: ", src, re.M)), 2, key)

    def test_briefing_reports_missing_energy(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(database, "DATABASE_NAME", os.path.join(tmp, "b.db")),
        ):
            database.save_daily_notes("1", "hsr", "x", 57, 300, "0", {})
            data = notifier.generate_morning_briefing()
            english = notifier.generate_morning_briefing(lang="en")
        games = {g["game_id"]: g for g in data["games"]}
        self.assertEqual((games["hsr"]["current_energy"], games["hsr"]["energy_label"]), (57, "57/300"))
        self.assertIsNone(games["genshin"]["current_energy"])
        self.assertEqual(games["genshin"]["energy_label"], "sem dados")
        self.assertEqual(english["games"][1]["energy_label"], "no data")
        self.assertNotIn("180/", json.dumps(data["discord_fields"], ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()

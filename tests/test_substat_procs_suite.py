import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import tests  # isola o banco real
import database
from build_calculator import compute_relic_substat_procs, extract_substat_upgrade_procs
from services.roster_service import _format_build_pieces


class TestSubstatProcsEngine(unittest.TestCase):
    """Testes unitários para extração exata e cálculo/estimativa de procs (+1..+5)."""

    def test_zzz_exact_roll_steps_all_rarities(self):
        # Rank S (raridade 5)
        res_s = compute_relic_substat_procs(
            "zzz",
            "Taxa CRIT: 7.2%, Dano CRIT: 14.4%, ATQ: 3%, Prof. Anomalia: 27",
            rarity=5,
        )
        self.assertEqual([item["procs"] for item in res_s], [2, 2, 0, 2])
        self.assertTrue(all(item["exact"] for item in res_s))

        # Rank A (raridade 4)
        res_a = compute_relic_substat_procs(
            "zzz",
            "Dano CRIT: 3.2%, ATQ: 6%, Taxa CRIT: 1.6%, PV: 75",
            rarity=4,
        )
        self.assertEqual([item["procs"] for item in res_a], [0, 2, 0, 0])
        self.assertTrue(all(item["exact"] for item in res_a))

        # Rank B (raridade 3)
        res_b = compute_relic_substat_procs(
            "zzz",
            "Taxa CRIT: 1.6%, Dano CRIT: 1.6%",
            rarity=3,
        )
        self.assertEqual([item["procs"] for item in res_b], [1, 0])
        self.assertTrue(all(item["exact"] for item in res_b))

    def test_genshin_fallback_and_piece_cap(self):
        res_gi = compute_relic_substat_procs(
            "genshin",
            "Taxa CRIT: 7.0%, Dano CRIT: 18.7%, ATQ: 5.8%, Prof. Element.: 23",
            rarity=5,
        )
        self.assertEqual([item["procs"] for item in res_gi], [1, 2, 0, 0])
        self.assertTrue(all(not item["exact"] for item in res_gi))
        self.assertLessEqual(sum(item["procs"] for item in res_gi), 5)

        # Garante teto de 5 upgrades mesmo quando todos os rolls têm valores muito altos individuais
        res_capped = compute_relic_substat_procs(
            "genshin",
            "Taxa CRIT: 7.8%, Dano CRIT: 15.5%, ATQ: 11.7%, Recarga: 13.0%",
            rarity=5,
        )
        self.assertLessEqual(sum(item["procs"] for item in res_capped), 5)

        # Raridade 4 estrelas: teto de 4 upgrades e escala 0.8x
        res_4 = compute_relic_substat_procs(
            "genshin",
            "Dano CRIT: 11.2%, Taxa CRIT: 3.1%, DEF: 13",
            rarity=4,
        )
        self.assertEqual(res_4[0]["procs"], 1)
        self.assertEqual(res_4[1]["procs"], 0)
        self.assertLessEqual(sum(item["procs"] for item in res_4), 4)

    def test_hsr_fallback_and_exact_override(self):
        res_hsr = compute_relic_substat_procs(
            "hsr",
            "Taxa CRIT: 3.2%, Dano CRIT: 15.5%, VEL: 6, PV: 6.9%",
            rarity=5,
        )
        self.assertEqual([item["procs"] for item in res_hsr], [0, 2, 2, 1])

        # Override exato deve prevalecer sobre estimativa
        res_override = compute_relic_substat_procs(
            "hsr",
            "Taxa CRIT: 5.8%, Dano CRIT: 12.0%, VEL: 4, PV: 3.8%",
            rarity=5,
            exact_procs=[1, 1, 1, 0],
        )
        self.assertEqual([item["procs"] for item in res_override], [1, 1, 1, 0])
        self.assertTrue(all(item["exact"] for item in res_override))

    def test_extract_substat_upgrade_procs_genshin_hsr_zzz(self):
        # Genshin 0-based (times=0 significa 0 procs de upgrade)
        gi_props = [
            SimpleNamespace(info=SimpleNamespace(name="Taxa CRIT"), value="6.6%", times=1),
            SimpleNamespace(info=SimpleNamespace(name="Dano CRIT"), value="18.7%", times=2),
            SimpleNamespace(info=SimpleNamespace(name="DEF"), value="42", times=1),
            SimpleNamespace(info=SimpleNamespace(name="Prof. Element."), value="23", times=0),
        ]
        self.assertEqual(extract_substat_upgrade_procs("genshin", gi_props, rarity=5), [1, 2, 1, 0])

        # HSR 1-based (times=1 significa 0 procs de upgrade, times=3 significa +2)
        hsr_props = [
            SimpleNamespace(info=SimpleNamespace(name="Taxa CRIT"), value="3.2%", times=1),
            SimpleNamespace(info=SimpleNamespace(name="Dano CRIT"), value="15.5%", times=3),
            SimpleNamespace(info=SimpleNamespace(name="RES Efeito"), value="7.3%", times=2),
            SimpleNamespace(info=SimpleNamespace(name="PV"), value="6.9%", times=2),
        ]
        self.assertEqual(extract_substat_upgrade_procs("hsr", hsr_props, rarity=5), [0, 2, 1, 1])

        # Caso ambíguo [1, 1, 1, 1]: no HSR (valores base) -> [0, 0, 0, 0]
        hsr_base_props = [
            SimpleNamespace(info=SimpleNamespace(name="Taxa CRIT"), value="2.9%", times=1),
            SimpleNamespace(info=SimpleNamespace(name="Dano CRIT"), value="5.8%", times=1),
            SimpleNamespace(info=SimpleNamespace(name="VEL"), value="2", times=1),
            SimpleNamespace(info=SimpleNamespace(name="PV"), value="3.8%", times=1),
        ]
        self.assertEqual(extract_substat_upgrade_procs("hsr", hsr_base_props, rarity=5), [0, 0, 0, 0])

        # No Genshin, valores dobrados com [1, 1, 1, 1] -> 0-based [1, 1, 1, 1]
        gi_upgraded_props = [
            SimpleNamespace(info=SimpleNamespace(name="Taxa CRIT"), value="6.6%", times=1),
            SimpleNamespace(info=SimpleNamespace(name="Dano CRIT"), value="13.2%", times=1),
            SimpleNamespace(info=SimpleNamespace(name="ATQ"), value="9.9%", times=1),
            SimpleNamespace(info=SimpleNamespace(name="Recarga"), value="11.0%", times=1),
        ]
        self.assertEqual(extract_substat_upgrade_procs("genshin", gi_upgraded_props, rarity=5), [1, 1, 1, 1])

        # ZZZ calcula direto pelos passos fixos
        zzz_props = [
            SimpleNamespace(name="Taxa CRIT", value="7.2%"),
            SimpleNamespace(name="Dano CRIT", value="4.8%"),
            SimpleNamespace(name="ATQ", value="6%"),
        ]
        self.assertEqual(extract_substat_upgrade_procs("zzz", zzz_props, rarity=5), [2, 0, 1])


class TestSubstatProcsPersistenceAndService(unittest.TestCase):
    """Testes de persistência SQLite idempotente e enriquecimento em roster_service."""

    def test_sqlite_migration_and_roundtrip_sub_procs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_procs.db")
            # Cria tabela legada sem sub_stats_procs para testar migração idempotente
            conn = sqlite3.connect(db_path)
            conn.execute(
                """
                CREATE TABLE character_relics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    uid TEXT,
                    character_name TEXT,
                    name TEXT,
                    slot TEXT,
                    main_stat TEXT,
                    sub_stats TEXT,
                    icon TEXT
                )
                """
            )
            conn.execute("PRAGMA user_version = 2")
            conn.commit()
            conn.close()

            with patch.object(database, "DATABASE_NAME", db_path):
                database.init_db()
                with database.get_connection() as c:
                    cols = {r[1] for r in c.execute("PRAGMA table_info(character_relics)").fetchall()}
                    self.assertIn("sub_stats_procs", cols)

                database.save_game_account("600000001", "genshin", "Traveler", 60)
                database.set_active_account("genshin", "600000001")
                database.save_character(
                    uid="600000001",
                    game_id="genshin",
                    name="Kaeya",
                    level=90,
                    rarity=4,
                    rank_str="C6",
                    element="Cryo",
                    icon="",
                    weapon_name="Espada",
                    weapon_level=90,
                    weapon_rank=1,
                    weapon_icon="",
                    raw_md="",
                )
                database.save_relics_batch(
                    uid="600000001",
                    game_id="genshin",
                    character_name="Kaeya",
                    relics=[
                        {
                            "name": "Sinalizador",
                            "slot": "2",
                            "main": "ATQ (311)",
                            "sub": "Taxa CRIT: 7.0%, Dano CRIT: 18.7%, DEF: 42, Prof. Element.: 23",
                            "sub_procs": [1, 2, 1, 0],
                            "icon": "",
                            "rarity": 5,
                        }
                    ],
                    clear_existing=True,
                )

                roster = database.get_roster_data("genshin", uid="600000001")
                self.assertEqual(len(roster), 1)
                self.assertEqual(len(roster[0]["relics"]), 1)
                self.assertEqual(roster[0]["relics"][0]["sub_procs"], [1, 2, 1, 0])

                pieces, _ = _format_build_pieces("genshin", "kaeya", roster[0]["relics"])
                self.assertEqual(len(pieces), 1)
                self.assertEqual([d["procs"] for d in pieces[0]["substats_detail"]], [1, 2, 1, 0])
                self.assertTrue(all(d["exact"] for d in pieces[0]["substats_detail"]))


if __name__ == "__main__":
    unittest.main()

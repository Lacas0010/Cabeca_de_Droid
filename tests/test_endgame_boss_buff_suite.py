import asyncio
import copy
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import endgame_extractor
import tests  # isola o banco real
from services import endgame_service


ROOT_DIR = Path(__file__).resolve().parent.parent


class TestEndgameBossBuffSuite(unittest.TestCase):
    """Testes unitários offline da Etapa 3: ícones de chefes e buffs nos cards de endgame."""

    def setUp(self):
        endgame_service.invalidate_endgame_cache()

    def tearDown(self):
        endgame_service.invalidate_endgame_cache()

    def test_clean_hoyolab_markup_strips_tags_and_links(self):
        raw = (
            "Aumenta o ATQ em <color=#f39001>500</color> e ativa "
            "{LINK#N1101}Surto de Bravura{/LINK}.\\n<i>Efeito acumulável.</i>"
        )
        cleaned = endgame_extractor._clean_hoyolab_markup(raw)
        self.assertNotIn("<color", cleaned)
        self.assertNotIn("</color>", cleaned)
        self.assertNotIn("{LINK", cleaned)
        self.assertNotIn("<i>", cleaned)
        self.assertIn("500", cleaned)
        self.assertIn("Surto de Bravura", cleaned)
        self.assertIn("Efeito acumulável.", cleaned)

    def test_hsr_extracts_pf_buffs_and_apc_bosses_plus_buffs_all_3_sides(self):
        mock_avatar = SimpleNamespace(
            id=1308, name="Acheron", level=80, element="lightning", rarity=5, icon="https://cdn.example/acheron.png", rank=2
        )
        pf_floor = SimpleNamespace(
            name="Palavras Imaginadas (IV)",
            star_num=4,
            score=78000,
            node_1=SimpleNamespace(
                avatars=[mock_avatar],
                monsters=[],
                buff=SimpleNamespace(
                    name="Habilidade de Toque",
                    icon="https://cdn.example/pf_buff1.png",
                    description="Aumenta Dano de Perícia Suprema em <color=#f39001>40%</color>.",
                    simple_description="Acumula Valor de Bravura.",
                ),
            ),
            node_2=SimpleNamespace(
                avatars=[mock_avatar],
                monsters=[],
                buff=SimpleNamespace(
                    name="Cadência Alegre",
                    icon="https://cdn.example/pf_buff2.png",
                    description="Inflige Indulgência.",
                    simple_description="",
                ),
            ),
            node_3=SimpleNamespace(
                avatars=[mock_avatar],
                monsters=[],
                buff=SimpleNamespace(
                    name="Eco Estelar",
                    icon="https://cdn.example/pf_buff3.png",
                    description="Bônus do Lado 3.",
                    simple_description="",
                ),
            ),
        )
        apc_season = SimpleNamespace(
            begin_time=SimpleNamespace(year=2026, month=11, day=16, hour=4, minute=0),
            end_time=SimpleNamespace(year=2026, month=12, day=28, hour=4, minute=0),
            upper_boss=SimpleNamespace(name="O Condutor Sofredor", icon="https://cdn.example/boss1.png"),
            lower_boss=SimpleNamespace(name="Guia do Declínio", icon="https://cdn.example/boss2.png"),
            starward_boss=SimpleNamespace(name="Cavaleiro Prateado", icon="https://cdn.example/boss3.png"),
        )
        apc_floor = SimpleNamespace(
            name="Dificuldade 4",
            star_num=4,
            score=7200,
            node_1=SimpleNamespace(
                avatars=[mock_avatar],
                monsters=[],
                buff=SimpleNamespace(name="Hora de Magia", icon="https://cdn.example/apc_b1.png", description="Euforia +30%."),
            ),
            node_2=SimpleNamespace(
                avatars=[mock_avatar],
                monsters=[],
                buff=SimpleNamespace(name="Enervação", icon="https://cdn.example/apc_b2.png", description="Dano de Perícia +30%."),
            ),
            node_3=SimpleNamespace(
                avatars=[mock_avatar],
                monsters=[],
                buff=SimpleNamespace(name="Alegria Radiante", icon="https://cdn.example/apc_b3.png", description="Quebra +50%."),
            ),
        )

        client = MagicMock()
        client.get_starrail_characters = AsyncMock(return_value=SimpleNamespace(characters=[]))
        client.get_starrail_challenge = AsyncMock(return_value=SimpleNamespace(floors=[], seasons=[]))
        client.get_starrail_pure_fiction = AsyncMock(return_value=SimpleNamespace(floors=[pf_floor], seasons=[]))
        client.get_starrail_apc_shadow = AsyncMock(return_value=SimpleNamespace(floors=[apc_floor], seasons=[apc_season]))

        _, modes = asyncio.run(endgame_extractor.extrair_endgame_hsr_data(client, 600156277))
        by_id = {m["id"]: m for m in modes}

        # Ficção Pura
        pf_teams = by_id["pure_fiction"]["teams"]
        self.assertEqual(len(pf_teams), 3)
        self.assertEqual(pf_teams[0]["buffs"][0]["name"], "Habilidade de Toque")
        self.assertEqual(pf_teams[0]["buffs"][0]["icon"], "https://cdn.example/pf_buff1.png")
        self.assertNotIn("<color", pf_teams[0]["buffs"][0]["desc"])
        self.assertEqual(pf_teams[2]["buffs"][0]["name"], "Eco Estelar")

        # Sombra Apocalíptica
        apc_teams = by_id["apocalyptic_shadow"]["teams"]
        self.assertEqual(len(apc_teams), 3)
        self.assertEqual(apc_teams[0]["boss"]["name"], "O Condutor Sofredor")
        self.assertEqual(apc_teams[0]["boss"]["icon"], "https://cdn.example/boss1.png")
        self.assertEqual(apc_teams[1]["boss"]["name"], "Guia do Declínio")
        self.assertEqual(apc_teams[2]["boss"]["name"], "Cavaleiro Prateado")
        self.assertEqual(apc_teams[0]["buffs"][0]["name"], "Hora de Magia")
        self.assertEqual(apc_teams[2]["buffs"][0]["name"], "Alegria Radiante")

    def test_genshin_theater_extracts_blessings_cards_and_boss_from_raw_and_parsed(self):
        mock_char = SimpleNamespace(
            id=10000089, name="Furina", level=90, element="Hydro", rarity=5, icon="https://cdn.example/furina.png"
        )
        act3 = SimpleNamespace(
            round_id=3,
            medal_obtained=True,
            characters=[mock_char],
            mystery_caches=[
                SimpleNamespace(
                    name="Surpresa: Milhares de Mistérios",
                    icon="https://cdn.example/card1.png",
                    description="Aumenta escolhas em <color=#f39001>1</color>.",
                )
            ],
            wondroud_booms=[
                SimpleNamespace(
                    name="Bônus Maravilhoso: Fúria",
                    icon="https://cdn.example/boom1.png",
                    description="ATQ +20%.",
                )
            ],
        )
        parsed_theater = SimpleNamespace(
            datas=[
                SimpleNamespace(
                    has_data=True,
                    schedule=SimpleNamespace(id=28, schedule_type=1, start_time=1793520000, end_time=1796112000),
                    stats=SimpleNamespace(medal_num=10, best_record=10, difficulty=4),
                    acts=[act3],
                )
            ]
        )
        raw_theater = {
            "data": [
                {
                    "has_detail_data": True,
                    "schedule": {"schedule_id": 28},
                    "detail": {
                        "rounds_data": [
                            {
                                "round_id": 3,
                                "enemies": [
                                    {
                                        "name": "Dragarto Primordial",
                                        "icon": "https://cdn.example/boss_geovishap.png",
                                        "level": 95,
                                    }
                                ],
                                "splendour_buff": {
                                    "buffs": [
                                        {
                                            "name": "Bênção de Cristal Electro",
                                            "icon": "https://cdn.example/blessing_electro.png",
                                            "level": 3,
                                            "level_effect": [
                                                {
                                                    "name": "Nível 3",
                                                    "desc": "Dano de Cristalização <color=#f39001>+60%</color>.",
                                                }
                                            ],
                                        }
                                    ]
                                },
                                "choice_cards": [],
                                "buffs": [],
                            }
                        ]
                    },
                }
            ]
        }

        async def fake_get_theater(uid, raw=False):
            return raw_theater if raw else parsed_theater

        client = MagicMock()
        client.get_genshin_spiral_abyss = AsyncMock(return_value=SimpleNamespace(floors=[]))
        client.get_imaginarium_theater = AsyncMock(side_effect=fake_get_theater)

        _, modes = asyncio.run(endgame_extractor.extrair_endgame_genshin_data(client, 615929016))
        self.assertEqual(len(modes), 1)
        team = modes[0]["teams"][0]
        self.assertEqual(team["boss"]["name"], "Dragarto Primordial")
        self.assertEqual(team["boss"]["icon"], "https://cdn.example/boss_geovishap.png")

        buff_kinds = [b["kind"] for b in team["buffs"]]
        self.assertEqual(buff_kinds, ["blessing", "buff", "card"])
        self.assertEqual(team["buffs"][0]["level"], 3)
        self.assertIn("+60%", team["buffs"][0]["desc"])
        self.assertNotIn("<color", team["buffs"][0]["desc"])

    def test_zzz_deadly_assault_extracts_boss_and_buffs(self):
        mock_agent = SimpleNamespace(
            id=1091, name="Miyabi", level=60, element="ice", rarity="S", icon="https://cdn.example/miyabi.png", rank=0
        )
        challenge = SimpleNamespace(
            score=35000,
            star=3,
            boss=[SimpleNamespace(name="Dead End Butcher", icon="https://cdn.example/butcher.png")],
            buffs=[
                SimpleNamespace(
                    name="Frenesi de Anomalia",
                    icon="https://cdn.example/da_buff.png",
                    description="Aumenta acúmulo de Anomalia em 25%.",
                )
            ],
            agents=[mock_agent],
            bangboo=None,
        )
        client = MagicMock()
        client.get_shiyu_defense = AsyncMock(return_value=SimpleNamespace(floors=[]))
        client.get_deadly_assault = AsyncMock(
            return_value=SimpleNamespace(
                start_time=1793520000,
                end_time=1794729600,
                total_star=9,
                total_score=100000,
                challenges=[challenge],
            )
        )

        _, modes = asyncio.run(endgame_extractor.extrair_endgame_zzz_data(client, 1000135767))
        self.assertEqual(len(modes), 1)
        team = modes[0]["teams"][0]
        self.assertEqual(team["boss"]["name"], "Dead End Butcher")
        self.assertEqual(team["boss"]["icon"], "https://cdn.example/butcher.png")
        self.assertEqual(team["buffs"][0]["name"], "Frenesi de Anomalia")

    def test_endgame_service_backfills_legacy_modes_and_proxies_tactical_icons(self):
        legacy_modes = [
            {
                "id": "apocalyptic_shadow",
                "name": "Sombra Apocalíptica",
                "badge": "AS",
                "stage": "Dificuldade 4",
                "stars": 4,
                "max_stars": 4,
                "metric_label": "Pontuação",
                "metric_value": "7.200",
                "reset_at": "2099-12-28T09:00:00Z",
                "teams": [
                    {
                        "name": "Lado 1",
                        "characters": [{"id": "1308", "name": "Acheron", "level": 80, "icon": "/assets/hsr_icon.png"}],
                        "monsters": [],
                    }
                ],
            }
        ]
        tactical_payload = {
            "apocalyptic_shadow": [
                {
                    "name": "Lado 1",
                    "boss": {"name": "O Condutor Sofredor", "icon": "https://act-webstatic.hoyoverse.com/boss.png"},
                    "buffs": [
                        {
                            "name": "Hora de Magia",
                            "icon": "https://act-webstatic.hoyoverse.com/buff.png",
                            "desc": "Euforia +30%",
                            "kind": "buff",
                        }
                    ],
                }
            ]
        }

        saved_calls = []

        def fake_save(uid, game_id, modes):
            saved_calls.append((uid, game_id, copy.deepcopy(modes)))

        with (
            patch("services.endgame_service.database.get_active_uid", return_value="600156277"),
            patch(
                "services.endgame_service.database.get_endgame_data",
                return_value={"modes": copy.deepcopy(legacy_modes), "updated_at": "2026-11-24", "uid": "600156277"},
            ),
            patch("services.endgame_service.database.save_endgame_data", side_effect=fake_save),
            patch("services.endgame_service.get_roster", new=AsyncMock(return_value=[])),
            patch("services.endgame_service.get_cookies", return_value={"ltuid_v2": "1", "ltoken_v2": "x"}),
            patch("services.endgame_service._fetch_live_reset_schedules", new=AsyncMock(return_value={})),
            patch(
                "services.endgame_service.endgame_extractor.extract_endgame_tactical_meta",
                new=AsyncMock(return_value=tactical_payload),
            ),
        ):
            res = asyncio.run(endgame_service.get_endgame("hsr", lang="pt"))

        team = res["modes"][0]["teams"][0]
        self.assertEqual(team["boss"]["name"], "O Condutor Sofredor")
        self.assertTrue(team["boss"]["icon"].startswith("/api/proxy_image?url="))
        self.assertIn("&w=64&format=webp", team["boss"]["icon"])
        self.assertEqual(team["buffs"][0]["name"], "Hora de Magia")
        self.assertTrue(team["buffs"][0]["icon"].startswith("/api/proxy_image?url="))

        # Persistiu no SQLite sem URL já envelopada em proxy e na ordem correta (uid, game_id, modes)
        self.assertEqual(len(saved_calls), 1)
        self.assertEqual(saved_calls[0][0], "600156277")
        self.assertEqual(saved_calls[0][1], "hsr")
        persisted_boss_icon = saved_calls[0][2][0]["teams"][0]["boss"]["icon"]
        self.assertTrue(persisted_boss_icon.startswith("https://"))

    def test_hsr_cycles_used_0_pf_scores_and_as_av_roundtrip_markdown(self):
        """Valida MoC com 0 ciclos, PF com ciclos + score por lado, AS com AV gasto e roundtrip do Markdown."""
        mock_avatar = SimpleNamespace(
            id=1308, name="Acheron", level=80, element="lightning", rarity=5, icon="https://cdn.example/acheron.png", rank=2
        )
        moc_floor = SimpleNamespace(
            name="Eco XII",
            star_num=3,
            round_num=0,
            node_1=SimpleNamespace(avatars=[mock_avatar], monsters=[]),
            node_2=SimpleNamespace(avatars=[mock_avatar], monsters=[]),
        )
        pf_floor = SimpleNamespace(
            name="Palavras IV",
            star_num=4,
            round_num=9,
            score=107240,
            node_1=SimpleNamespace(avatars=[mock_avatar], monsters=[], buff=None, score=40000),
            node_2=SimpleNamespace(avatars=[mock_avatar], monsters=[], buff=None, score=27240),
            node_3=SimpleNamespace(avatars=[mock_avatar], monsters=[], buff=None, score=40000),
        )
        apc_floor = SimpleNamespace(
            name="Dificuldade 4",
            star_num=4,
            score=10793,
            node_1=SimpleNamespace(avatars=[mock_avatar], monsters=[], buff=None, score=3690, boss_defeated=True),
            node_2=SimpleNamespace(avatars=[mock_avatar], monsters=[], buff=None, score=3306, boss_defeated=True),
            node_3=SimpleNamespace(avatars=[mock_avatar], monsters=[], buff=None, score=3797, boss_defeated=True),
        )
        client = MagicMock()
        client.get_starrail_characters = AsyncMock(return_value=SimpleNamespace(avatar_list=[]))
        client.get_starrail_challenge = AsyncMock(return_value=SimpleNamespace(floors=[moc_floor], seasons=[]))
        client.get_starrail_pure_fiction = AsyncMock(return_value=SimpleNamespace(floors=[pf_floor], seasons=[]))
        client.get_starrail_apc_shadow = AsyncMock(return_value=SimpleNamespace(floors=[apc_floor], seasons=[]))

        md_text, modes = asyncio.run(endgame_extractor.extrair_endgame_hsr_data(client, 600156277))
        by_id = {m["id"]: m for m in modes}

        # MoC preserva 0 ciclos
        self.assertEqual(by_id["moc"]["cycles_used"], 0)
        self.assertEqual(by_id["moc"]["metric_label"], "Ciclos Gastos")
        self.assertEqual(by_id["moc"]["metric_value"], "0")
        self.assertIn("Ciclos Gastos: 0", md_text)

        # Ficção Pura extrai ciclos + pontuação por lado
        self.assertEqual(by_id["pure_fiction"]["cycles_used"], 9)
        self.assertEqual(by_id["pure_fiction"]["teams"][1]["score"], 27240)
        self.assertIn("Pontuação: 107240 | Ciclos Gastos: 9", md_text)
        self.assertIn("Desempenho: Pontuação: 27.240", md_text)

        # Sombra Apocalíptica extrai score + AV gasto por lado e total
        self.assertEqual(by_id["apocalyptic_shadow"]["teams"][0]["score"], 3690)
        self.assertEqual(by_id["apocalyptic_shadow"]["teams"][0]["action_value_used"], 310)
        self.assertEqual(by_id["apocalyptic_shadow"]["action_value_used"], 1207)
        self.assertIn("AV Gasto: 1207", md_text)

        # Roundtrip parser
        parsed = endgame_extractor.parse_endgame_from_markdown("hsr", md_text, [])
        p_by_id = {m["id"]: m for m in parsed}
        self.assertEqual(p_by_id["moc"]["cycles_used"], 0)
        self.assertEqual(p_by_id["pure_fiction"]["cycles_used"], 9)
        self.assertEqual(p_by_id["pure_fiction"]["teams"][1]["score"], 27240)
        self.assertEqual(p_by_id["apocalyptic_shadow"]["action_value_used"], 1207)
        self.assertEqual(p_by_id["apocalyptic_shadow"]["teams"][0]["action_value_used"], 310)

    def test_genshin_abyss_timing_and_theater_total_seconds_roundtrip(self):
        """Valida extração multi-câmara (Câmaras 1–3) com métricas reais no Abismo (sem tempo estimado) e tempo total no Teatro."""
        mock_char = SimpleNamespace(id=10000089, name="Furina", level=90, element="Hydro", rarity=5, icon="")
        ch1 = SimpleNamespace(
            chamber=1,
            stars=3,
            max_stars=3,
            first_half_enemies=[SimpleNamespace(name="Leão Alado", level=95)],
            second_half_enemies=[SimpleNamespace(name="Vigia Caída", level=95)],
            battles=[
                SimpleNamespace(half=1, timestamp=1797463667, characters=[mock_char]),
                SimpleNamespace(half=2, timestamp=1797463730, characters=[mock_char]),
            ],
        )
        ch2 = SimpleNamespace(
            chamber=2,
            stars=3,
            max_stars=3,
            first_half_enemies=[],
            second_half_enemies=[],
            battles=[
                SimpleNamespace(half=1, timestamp=1797463978, characters=[mock_char]),
                SimpleNamespace(half=2, timestamp=1797464026, characters=[mock_char]),
            ],
        )
        ch3 = SimpleNamespace(
            chamber=3,
            stars=3,
            max_stars=3,
            first_half_enemies=[],
            second_half_enemies=[],
            battles=[
                SimpleNamespace(half=1, timestamp=1797464117, characters=[mock_char]),
                SimpleNamespace(half=2, timestamp=1797464175, characters=[mock_char]),
            ],
        )
        abyss = SimpleNamespace(
            start_time=1797411600,
            end_time=1800089999,
            total_battles=15,
            total_wins=9,
            floors=[SimpleNamespace(floor=12, stars=9, max_stars=9, chambers=[ch1, ch2, ch3])],
        )
        theater = SimpleNamespace(
            datas=[
                SimpleNamespace(
                    has_data=True,
                    schedule=SimpleNamespace(id=32, schedule_type=1, start_time=1796115600, end_time=1798793999),
                    stats=SimpleNamespace(medal_num=10, best_record=10, difficulty=4),
                    battle_stats=SimpleNamespace(total_cast_seconds=451),
                    acts=[SimpleNamespace(round_id=1, medal_obtained=True, characters=[mock_char], mystery_caches=[], wondrous_booms=[])],
                )
            ]
        )

        async def fake_theater(uid, raw=False):
            return {"data": []} if raw else theater

        client = MagicMock()
        client.get_genshin_spiral_abyss = AsyncMock(return_value=abyss)
        client.get_imaginarium_theater = AsyncMock(side_effect=fake_theater)

        md_text, modes = asyncio.run(endgame_extractor.extrair_endgame_genshin_data(client, 615929016))
        by_id = {m["id"]: m for m in modes}

        # Abismo multi-câmara: 3 câmaras × 2 metades = 6 times; apenas métricas reais (sem clear_time_*)
        ab = by_id["spiral_abyss"]
        self.assertEqual(ab["stage"], "Piso 12 (Câmaras 1–3)")
        self.assertEqual(len(ab["teams"]), 6)
        self.assertEqual(ab["teams"][0]["name"], "Câmara 1 — 1ª Metade")
        self.assertEqual(ab["teams"][1]["name"], "Câmara 1 — 2ª Metade")
        self.assertEqual(ab["teams"][5]["name"], "Câmara 3 — 2ª Metade")
        self.assertNotIn("clear_time_seconds", ab)
        self.assertNotIn("clear_time_display", ab)
        self.assertEqual(ab["total_battles"], 15)
        self.assertEqual(ab["total_wins"], 9)
        for tm in ab["teams"]:
            self.assertEqual(tm["stars"], 3)
            self.assertEqual(tm["max_stars"], 3)
            self.assertNotIn("clear_time_seconds", tm)
            self.assertNotIn("clear_time_display", tm)

        # Teatro: tempo oficial real 451s = 7m 31s permanece intacto
        it = by_id["imaginarium_theater"]
        self.assertEqual(it["clear_time_seconds"], 451)
        self.assertEqual(it["clear_time_display"], "7m 31s")

        # Roundtrip Markdown
        parsed = endgame_extractor.parse_endgame_from_markdown("genshin", md_text, [])
        p_by_id = {m["id"]: m for m in parsed}
        p_ab = p_by_id["spiral_abyss"]
        self.assertEqual(p_ab["stage"], "Piso 12 (Câmaras 1–3)")
        self.assertEqual(len(p_ab["teams"]), 6)
        self.assertEqual(p_ab["teams"][0]["chamber"], 1)
        self.assertEqual(p_ab["teams"][0]["half"], 1)
        self.assertEqual(p_ab["teams"][0]["stars"], 3)
        self.assertEqual(p_ab["teams"][0]["max_stars"], 3)
        self.assertEqual(p_ab["total_battles"], 15)
        self.assertEqual(p_ab["total_wins"], 9)
        self.assertNotIn("clear_time_seconds", p_ab)
        self.assertNotIn("clear_time_display", p_ab)
        self.assertNotIn("clear_time_seconds", p_ab["teams"][4])
        self.assertEqual(p_by_id["imaginarium_theater"]["clear_time_seconds"], 451)
        self.assertEqual(p_by_id["imaginarium_theater"]["clear_time_display"], "7m 31s")

    def test_genshin_abyss_legacy_2half_backfill_upgrades_all_chambers_and_en_translation(self):
        """Valida que Abismo legado com 2 metades e tempo estimado limpa clear_time_*, atualiza 6 metades e traduz EN."""
        endgame_service.invalidate_endgame_cache("genshin")
        legacy_modes = [
            {
                "id": "spiral_abyss",
                "name": "Abismo Espiral",
                "badge": "Abyss",
                "stage": "Piso 12 (Câmara 3)",
                "stars": 9,
                "max_stars": 9,
                "clear_time_seconds": 149,
                "clear_time_display": "2m 29s",
                "total_battles": 15,
                "reset_at": "2099-12-16T08:59:59Z",
                "teams": [
                    {
                        "name": "Primeira Metade",
                        "characters": [{"name": "Furina", "level": 90}],
                        "monsters": [],
                        "clear_time_seconds": 91,
                        "clear_time_display": "1m 31s",
                    },
                    {
                        "name": "Segunda Metade",
                        "characters": [{"name": "Varesa", "level": 90}],
                        "monsters": [],
                        "clear_time_seconds": 58,
                        "clear_time_display": "58s",
                    },
                ],
            }
        ]
        self.assertTrue(endgame_service._needs_tactical_enrichment(legacy_modes))

        upgraded_teams = [
            {
                "name": f"Câmara {ch} — {'1ª Metade' if h == 1 else '2ª Metade'}",
                "chamber": ch,
                "half": h,
                "stars": 3,
                "max_stars": 3,
                "characters": [{"id": "10000089", "name": "Furina", "level": 90, "icon": "/assets/genshin_icon.png"}],
                "monsters": [{"name": "Inimigo", "level": 95 + ch}],
            }
            for ch in (1, 2, 3)
            for h in (1, 2)
        ]
        tactical_payload = {
            "spiral_abyss": {
                "mode_meta": {
                    "stage": "Piso 12 (Câmaras 1–3)",
                    "total_battles": 15,
                    "total_wins": 9,
                },
                "teams": upgraded_teams,
            }
        }

        saved_calls = []

        def fake_save(uid, game_id, modes):
            saved_calls.append((uid, game_id, copy.deepcopy(modes)))

        with (
            patch("services.endgame_service.database.get_active_uid", return_value="615929016"),
            patch(
                "services.endgame_service.database.get_endgame_data",
                return_value={"modes": copy.deepcopy(legacy_modes), "updated_at": "2026-12-01", "uid": "615929016"},
            ),
            patch("services.endgame_service.database.save_endgame_data", side_effect=fake_save),
            patch("services.endgame_service.get_roster", new=AsyncMock(return_value=[])),
            patch("services.endgame_service.get_cookies", return_value={"ltuid_v2": "1", "ltoken_v2": "x"}),
            patch("services.endgame_service._fetch_live_reset_schedules", new=AsyncMock(return_value={})),
            patch(
                "services.endgame_service.endgame_extractor.extract_endgame_tactical_meta",
                new=AsyncMock(return_value=tactical_payload),
            ),
        ):
            res_en = asyncio.run(endgame_service.get_endgame("genshin", lang="en"))

        ab = res_en["modes"][0]
        self.assertEqual(len(ab["teams"]), 6)
        self.assertEqual(ab["stage"], "Floor 12 (Chambers 1–3)")
        self.assertNotIn("clear_time_seconds", ab)
        self.assertNotIn("clear_time_display", ab)
        self.assertEqual(ab["total_battles"], 15)
        self.assertEqual(ab["total_wins"], 9)
        self.assertEqual(ab["teams"][0]["name"], "Chamber 1 — 1st Half")
        self.assertEqual(ab["teams"][0]["stars"], 3)
        self.assertEqual(ab["teams"][5]["name"], "Chamber 3 — 2nd Half")
        self.assertNotIn("clear_time_seconds", ab["teams"][0])
        self.assertGreaterEqual(len(saved_calls), 1)
        persisted_ab = saved_calls[-1][2][0]
        self.assertEqual(len(persisted_ab["teams"]), 6)
        self.assertNotIn("clear_time_seconds", persisted_ab)

    def test_zzz_shiyu_v1_v2_clear_times_and_deadly_assault_markdown(self):
        """Valida extração de tempo em Defesa Shiyu V1/V2 e blocos do Assalto Mortal no Markdown."""
        from datetime import timedelta

        agent = SimpleNamespace(id=1091, name="Miyabi", level=60, element="ice", rarity="S", icon="", rank=0)
        shiyu_v1 = SimpleNamespace(
            begin_time=1793520000,
            end_time=1794729600,
            fastest_clear_time=140,
            floors=[
                SimpleNamespace(
                    name="Fronteira Crítica 7",
                    rating="S",
                    node_1=SimpleNamespace(characters=[agent], bangboo=None, enemies=[], battle_time=timedelta(seconds=62)),
                    node_2=SimpleNamespace(characters=[agent], bangboo=None, enemies=[], battle_time=timedelta(seconds=78)),
                )
            ],
        )
        client = MagicMock()
        client.get_shiyu_defense = AsyncMock(return_value=shiyu_v1)
        client.get_deadly_assault = AsyncMock(return_value=SimpleNamespace(challenges=[]))

        md_v1, modes_v1 = asyncio.run(endgame_extractor.extrair_endgame_zzz_data(client, 1000135767))
        self.assertEqual(modes_v1[0]["clear_time_seconds"], 140)
        self.assertEqual(modes_v1[0]["clear_time_display"], "2m 20s")
        self.assertEqual(modes_v1[0]["teams"][0]["clear_time_display"], "1m 02s")
        parsed_v1 = endgame_extractor.parse_endgame_from_markdown("zzz", md_v1, [])
        self.assertEqual(parsed_v1[0]["clear_time_seconds"], 140)
        self.assertEqual(parsed_v1[0]["teams"][1]["clear_time_seconds"], 78)

        # Shiyu V2 + Deadly Assault
        shiyu_v2 = SimpleNamespace(
            begin_time=1796979600,
            end_time=1798189199,
            floors=[],
            brief_info=SimpleNamespace(total_clear_time=185, rating="S"),
            fourth_frontier=None,
            fifth_frontier=SimpleNamespace(
                layers=[
                    SimpleNamespace(characters=[agent], bangboo=None, clear_time=85, score=42000, boss_icon="", buff=None),
                    SimpleNamespace(characters=[agent], bangboo=None, clear_time=100, score=39000, boss_icon="", buff=None),
                ]
            ),
        )
        da_challenge = SimpleNamespace(
            score=35000,
            star=3,
            boss=[SimpleNamespace(name="Dead End Butcher", icon="")],
            buffs=[],
            agents=[agent],
            bangboo=None,
        )
        client.get_shiyu_defense = AsyncMock(return_value=shiyu_v2)
        client.get_deadly_assault = AsyncMock(
            return_value=SimpleNamespace(
                start_time=1796979600,
                end_time=1798189199,
                total_star=3,
                total_score=35000,
                challenges=[da_challenge],
            )
        )
        md_v2, modes_v2 = asyncio.run(endgame_extractor.extrair_endgame_zzz_data(client, 1000135767))
        by_id = {m["id"]: m for m in modes_v2}
        self.assertEqual(by_id["shiyu_defense"]["clear_time_seconds"], 185)
        self.assertEqual(by_id["shiyu_defense"]["clear_time_display"], "3m 05s")
        self.assertEqual(by_id["shiyu_defense"]["teams"][0]["clear_time_display"], "1m 25s")
        self.assertEqual(by_id["deadly_assault"]["teams"][0]["score"], 35000)
        parsed_v2 = endgame_extractor.parse_endgame_from_markdown("zzz", md_v2, [])
        p_by_id = {m["id"]: m for m in parsed_v2}
        self.assertEqual(p_by_id["shiyu_defense"]["clear_time_seconds"], 185)
        self.assertEqual(p_by_id["deadly_assault"]["teams"][0]["score"], 35000)

    def test_frontend_endgame_boss_buff_markup_and_styles(self):
        endgame_js = (ROOT_DIR / "static" / "js" / "modules" / "endgame.js").read_text(encoding="utf-8")
        self.assertIn("function renderEndgameTacticalStrip", endgame_js)
        self.assertIn("function renderModePerformanceChips", endgame_js)
        self.assertIn("function formatEndgameDuration", endgame_js)
        self.assertIn("endgame-boss-pill", endgame_js)
        self.assertIn("endgame-buff-chip", endgame_js)
        self.assertIn("endgame-team-perf-pill", endgame_js)
        self.assertIn("emerald-time", endgame_js)
        self.assertIn("slate-battles", endgame_js)
        self.assertIn("is-stars", endgame_js)
        self.assertIn("endgame-tactical-tooltip", endgame_js)
        self.assertIn("1st Half", endgame_js)
        self.assertIn("onerror=", endgame_js)

        endgame_css = (ROOT_DIR / "static" / "css" / "endgame_strategy.css").read_text(encoding="utf-8")
        self.assertIn(".endgame-tactical-strip", endgame_css)
        self.assertIn(".endgame-boss-pill", endgame_css)
        self.assertIn(".endgame-buff-chip", endgame_css)
        self.assertIn(".endgame-metric-chip.emerald-time", endgame_css)
        self.assertIn(".endgame-metric-chip.slate-battles", endgame_css)
        self.assertIn(".endgame-team-perf-pill.is-stars", endgame_css)
        self.assertIn(".endgame-team-perf-pill", endgame_css)
        self.assertIn(".endgame-tactical-tooltip", endgame_css)
        self.assertIn(".teams-count-6", endgame_css)
        self.assertIn("@media (max-width: 768px)", endgame_css)


if __name__ == "__main__":
    unittest.main()

"""Suíte completa offline para a central 04 Gacha (catálogo, sync anti-SSRF, analytics, paginação, coleção)."""

import json
import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

import tests  # isola o banco real
import database
from calculators.gacha_math import (
    compute_5050_luck_percentile,
    compute_five_star_pity_pmf,
    compute_pity_luck_percentile,
)
from scrapers import gacha_catalog_scraper
from server import app
from services import gacha_tracker_service as gts


class TestGachaFullHubSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_gacha_hub.db")
        self.orig_db_name = database.DATABASE_NAME
        database.DATABASE_NAME = self.db_path
        database.init_db()
        gts.reload_icons_cache()

    def tearDown(self):
        database.DATABASE_NAME = self.orig_db_name
        gts.reload_icons_cache()
        self.tmpdir.cleanup()

    # 1. Catálogo dinâmico (3★/4★/5★ + Bangboos) e guarda anti-sobrescrita
    def test_catalog_scraper_mocked_and_anti_overwrite_guard(self):
        def fake_get(url, **kwargs):
            resp = MagicMock()
            resp.status_code = 200
            if "yatta.moe/api/v2/pt/avatar" in url:
                resp.json.return_value = {"data": {"items": {"10000089": {"name": "Furina", "rank": 5, "icon": "UI_AvatarIcon_Furina", "weaponType": "WEAPON_SWORD_ONE_HAND"}}}}
            elif "yatta.moe/api/v2/en/avatar" in url:
                resp.json.return_value = {"data": {"items": {"10000089": {"name": "Furina", "rank": 5, "icon": "UI_AvatarIcon_Furina", "weaponType": "WEAPON_SWORD_ONE_HAND"}}}}
            elif "yatta.moe/api/v2/pt/weapon" in url:
                resp.json.return_value = {"data": {"items": {"11301": {"name": "Lâmina Fria", "rank": 3, "icon": "UI_EquipIcon_Sword_Steel", "type": "WEAPON_SWORD_ONE_HAND"}}}}
            elif "yatta.moe/api/v2/en/weapon" in url:
                resp.json.return_value = {"data": {"items": {"11301": {"name": "Cool Steel", "rank": 3, "icon": "UI_EquipIcon_Sword_Steel", "type": "WEAPON_SWORD_ONE_HAND"}}}}
            elif "StarRailRes" in url and "pt/characters" in url:
                resp.json.return_value = {"1308": {"name": "Acheron", "rarity": 5, "icon": "icon/character/1308.png", "path": "Warlock"}}
            elif "StarRailRes" in url and "en/characters" in url:
                resp.json.return_value = {"1308": {"name": "Acheron", "rarity": 5, "icon": "icon/character/1308.png", "path": "Warlock"}}
            elif "StarRailRes" in url and "pt/light_cones" in url:
                resp.json.return_value = {"20000": {"name": "Flechas", "rarity": 3, "icon": "icon/light_cone/20000.png", "path": "Rogue"}}
            elif "StarRailRes" in url and "en/light_cones" in url:
                resp.json.return_value = {"20000": {"name": "Arrows", "rarity": 3, "icon": "icon/light_cone/20000.png", "path": "Rogue"}}
            elif "zzz/locs.json" in url:
                resp.json.return_value = {
                    "pt": {"Avatar_Ellen": "Ellen", "Weapon_B_01": "[Lunar] Plenilúnio"},
                    "en": {"Avatar_Ellen": "Ellen", "Weapon_B_01": "[Lunar] Pleniluna"},
                }
            elif "zzz/avatars.json" in url:
                resp.json.return_value = {"1191": {"Name": "Avatar_Ellen", "Rarity": 4, "ProfessionType": "Attack", "CircleIcon": "/ui/zzz/IconEllen.png", "Image": "/ui/zzz/FullEllen.png"}}
            elif "zzz/weapons.json" in url:
                resp.json.return_value = {"12001": {"ItemName": "Weapon_B_01", "Rarity": 2, "ProfessionType": "Attack", "ImagePath": "/ui/zzz/Weapon_B_01.png"}}
            elif "zzz/bangboos.json" in url:
                resp.json.return_value = {"53001": {"Name": "Bangvolver", "Rarity": 4, "ImagePath": "/ui/zzz/Bangvolver.png"}}
            else:
                resp.status_code = 404
                resp.json.return_value = {}
            return resp

        def fake_write_path(game_id):
            return os.path.join(self.tmpdir.name, f"{game_id}_gacha_catalog.json")

        with (
            patch("scrapers.gacha_catalog_scraper.requests.get", side_effect=fake_get),
            patch("scrapers.gacha_catalog_scraper._catalog_write_path", side_effect=fake_write_path),
            patch("scrapers.gacha_catalog_scraper._catalog_read_paths", side_effect=lambda g: [fake_write_path(g)]),
            patch("scrapers.gacha_catalog_scraper._icons_read_paths", return_value=[]),
        ):
            res_gi = gacha_catalog_scraper.sync_gacha_catalog("genshin", force=True)
            self.assertEqual(res_gi["status"], "updated")
            self.assertEqual(res_gi["count"], 2)

            res_hsr = gacha_catalog_scraper.sync_gacha_catalog("hsr", force=True)
            self.assertEqual(res_hsr["status"], "updated")
            self.assertEqual(res_hsr["count"], 2)

            res_zzz = gacha_catalog_scraper.sync_gacha_catalog("zzz", force=True)
            self.assertEqual(res_zzz["status"], "updated")
            self.assertEqual(res_zzz["count"], 3)

            with open(fake_write_path("zzz"), "r", encoding="utf-8") as f:
                zzz_cat = json.load(f)
            self.assertEqual(zzz_cat["items"]["wengine_12001"]["rarity"], 3)
            self.assertEqual(zzz_cat["items"]["bangboo_53001"]["item_type"], "bangboo")

            # Guarda anti-sobrescrita: rede vazia não apaga catálogo existente
            empty_resp = MagicMock()
            empty_resp.status_code = 500
            empty_resp.json.return_value = {}
            with patch("scrapers.gacha_catalog_scraper.requests.get", return_value=empty_resp):
                res_keep = gacha_catalog_scraper.sync_gacha_catalog("hsr", force=True)
                self.assertEqual(res_keep["status"], "preserved_existing")
                self.assertEqual(res_keep["count"], 2)

    # 2. Allowlist anti-SSRF & mascaramento de authkey
    def test_url_allowlist_and_authkey_masking(self):
        secret = "SUPER_SECRET_AUTHKEY_1234567890"
        ok_hsr = f"https://public-operation-hkrpg-sg.hoyoverse.com/common/gacha_record/api/getGachaLog?authkey={secret}&gacha_type=11"
        ok_gi_cn = f"https://public-operation-hk4e.mihoyo.com/gacha_info/api/getGachaLog?authkey={secret}&gacha_type=301"
        ok_zzz = f"https://public-operation-nap-sg.hoyoverse.com/common/gacha_record/api/getGachaLog?authkey={secret}&gacha_type=2"

        self.assertIsNotNone(gts.validate_official_gacha_url("hsr", ok_hsr))
        self.assertIsNotNone(gts.validate_official_gacha_url("genshin", ok_gi_cn))
        self.assertIsNotNone(gts.validate_official_gacha_url("zzz", ok_zzz))

        for bad_url in [
            f"http://public-operation-hkrpg-sg.hoyoverse.com/common/gacha_record/api/getGachaLog?authkey={secret}",
            f"https://127.0.0.1/api?authkey={secret}",
            f"https://169.254.169.254/latest/meta-data/?authkey={secret}",
            f"https://evil.example.com/getGachaLog?authkey={secret}",
            "https://public-operation-hkrpg-sg.hoyoverse.com/common/gacha_record/api/getGachaLog?gacha_type=11",
        ]:
            with self.assertRaises(ValueError):
                gts.validate_official_gacha_url("hsr", bad_url)

        masked = gts.mask_gacha_url(ok_hsr)
        self.assertNotIn(secret, masked)
        self.assertIn("authkey=", masked)

        # Endpoint rejeita host inválido sem vazar authkey
        res_bad = self.client.post(
            "/api/gacha/tracker/hsr/sync-url",
            json={"url": f"https://evil.example.com/?authkey={secret}", "incremental": True},
        )
        self.assertEqual(res_bad.status_code, 400)
        self.assertNotIn(secret, res_bad.text)

    # 3. Sync oficial paginado: incremental vs full, retry -110, erro -101, unificação 400->301
    def test_url_sync_worker_incremental_retry_and_400_unification(self):
        secret = "TOKEN_FOR_WORKER_TEST_987654"
        url_gi = f"https://public-operation-hk4e-sg.hoyoverse.com/gacha_info/api/getGachaLog?authkey={secret}&gacha_type=301"

        # Seed de 1 pull já salvo para testar parada incremental
        database.save_gacha_pulls(
            "genshin",
            "600001",
            [{"id": "genshin_600001_301_900", "name": "Cool Steel", "rarity": 3, "gacha_type": "301", "banner_category": "character", "time": "2026-01-01 10:00:00"}],
        )
        database.set_active_account("genshin", "600001")

        calls = {"301_p1": 0}

        def fake_get(req_url, **kwargs):
            resp = MagicMock()
            resp.status_code = 200
            if "gacha_type=301" in req_url and "end_id=0" in req_url:
                calls["301_p1"] += 1
                if calls["301_p1"] == 1:
                    resp.json.return_value = {"retcode": -110, "message": "visit too frequently"}
                    return resp
                # Página com 20 itens sendo 1 novo (901, gacha_type=400!) e 19 antigos -> deve continuar ou unificar 400->301
                items = [
                    {"id": "901", "uid": "600001", "gacha_type": "400", "name": "Furina", "item_type": "Personagem", "rank_type": "5", "time": "2026-01-02 10:00:00"},
                ] + [
                    {"id": "900", "uid": "600001", "gacha_type": "301", "name": "Cool Steel", "item_type": "Arma", "rank_type": "3", "time": "2026-01-01 10:00:00"}
                    for _ in range(19)
                ]
                resp.json.return_value = {"retcode": 0, "data": {"list": items}}
                return resp
            if "gacha_type=301" in req_url and "end_id=900" in req_url:
                # Página 2 totalmente existente -> incremental deve parar!
                resp.json.return_value = {
                    "retcode": 0,
                    "data": {"list": [{"id": "900", "uid": "600001", "gacha_type": "301", "name": "Cool Steel", "item_type": "Arma", "rank_type": "3", "time": "2026-01-01 10:00:00"}]},
                }
                return resp
            resp.json.return_value = {"retcode": 0, "data": {"list": []}}
            return resp

        with patch("services.gacha_tracker_service.cffi_requests.get", side_effect=fake_get):
            res = gts._run_url_sync_worker("genshin", url_gi, incremental=True, sleep_fn=lambda _: None)

        self.assertTrue(res["success"])
        self.assertEqual(calls["301_p1"], 2)  # Retentou após -110
        pulls = database.get_gacha_pulls("genshin", uid="600001")
        furina = next(p for p in pulls if p["item_name"] == "Furina")
        self.assertEqual(furina["gacha_type"], "301")  # 400 unificado em 301

        # Authkey expirada (-101)
        expired_resp = MagicMock()
        expired_resp.status_code = 200
        expired_resp.json.return_value = {"retcode": -101, "message": "authkey timeout"}
        with patch("services.gacha_tracker_service.cffi_requests.get", return_value=expired_resp):
            res_exp = gts._run_url_sync_worker("genshin", url_gi, incremental=False, sleep_fn=lambda _: None)
        self.assertFalse(res_exp["success"])
        self.assertIn("-101", res_exp["error"])
        self.assertNotIn(secret, res_exp["error"])

    # 4. Auto-detecção local: 403 fora de loopback + leitura segura por cópia
    def test_detect_local_url_loopback_restriction_and_temp_copy(self):
        # TestClient padrão usa host 'testclient' -> deve retornar 403
        res_tc = self.client.post("/api/gacha/tracker/hsr/detect-local-url")
        self.assertEqual(res_tc.status_code, 403)

        # Cliente LAN explícito -> 403
        lan_client = TestClient(app, client=("192.168.1.50", 51234))
        res_lan = lan_client.post("/api/gacha/tracker/hsr/detect-local-url")
        self.assertEqual(res_lan.status_code, 403)

        # Extração somente leitura via pasta simulando webCaches/2.25/Cache/Cache_Data/data_2
        cache_dir = os.path.join(self.tmpdir.name, "StarRail_Data", "webCaches", "2.25.0.0", "Cache", "Cache_Data")
        os.makedirs(cache_dir, exist_ok=True)
        cache_file = os.path.join(cache_dir, "data_2")
        fake_url = "https://public-operation-hkrpg-sg.hoyoverse.com/common/gacha_record/api/getGachaLog?authkey=LOCAL_TEST_KEY_999&gacha_type=11"
        with open(cache_file, "wb") as f:
            f.write(b"\x00junk" + fake_url.encode("utf-8") + b"\x00end")

        extracted = gts.extract_latest_local_cache_url("hsr", data_dir_hint=os.path.join(self.tmpdir.name, "StarRail_Data"))
        self.assertEqual(extracted, fake_url)
        # Arquivo original permanece intacto
        self.assertTrue(os.path.isfile(cache_file))

    # 5. Import/export multi-formato & deduplicação idempotente
    def test_multi_format_import_and_export(self):
        # Paimon.moe
        pm = {
            "uid": "600111",
            "wish-counter-character-event": {
                "pulls": [
                    {"id": "pm1", "name": "Diluc", "type": "character", "rarity": 5, "time": "2024-01-01 10:00:00"},
                    {"id": "pm2", "name": "Cool Steel", "type": "weapon", "rarity": 3, "time": "2024-01-01 10:01:00"},
                ]
            },
        }
        r_pm = gts.import_gacha_log_data("genshin", pm)
        self.assertEqual(r_pm.detected_format, "paimon_moe")
        self.assertEqual(r_pm.total_imported, 2)
        self.assertEqual(gts.import_gacha_log_data("genshin", pm).total_duplicates, 2)

        # StarDB / SRS
        srad = {
            "warps": [
                {"id": "sd1", "uid": "700222", "name": "Bailu", "item_type": "character", "rarity": 5, "gacha_type": "11", "time": "2024-05-01 10:00:00"},
                {"id": "sd2", "uid": "700222", "name": "Acheron", "item_type": "character", "rarity": 5, "gacha_type": "11", "time": "2024-05-02 10:00:00"},
                {"id": "sd3", "uid": "700222", "name": "Arrows", "item_type": "weapon", "rarity": 3, "gacha_type": "11", "time": "2024-05-02 10:01:00"},
            ]
        }
        r_sd = gts.import_gacha_log_data("hsr", srad)
        self.assertEqual(r_sd.detected_format, "stardb_srs")
        self.assertEqual(r_sd.total_imported, 3)

        # RNG.moe
        rng = {
            "profiles": {
                "1000333": {
                    "signals": [
                        {"id": "rg1", "name": "Ellen", "item_type": "character", "rank_type": "4", "gacha_type": "2", "time": "2024-07-04 10:00:00"},
                    ]
                }
            }
        }
        r_rng = gts.import_gacha_log_data("zzz", rng)
        self.assertEqual(r_rng.detected_format, "rng_moe")
        self.assertEqual(r_rng.total_imported, 1)

        # SRGF v1
        srgf = {
            "info": {"uid": "700222", "srgf_version": "v1.0"},
            "list": [{"id": "sr1", "name": "Dan Heng", "item_type": "character", "rank_type": "4", "gacha_type": "11", "time": "2024-05-03 10:00:00"}],
        }
        self.assertEqual(gts.import_gacha_log_data("hsr", srgf).detected_format, "srgf_v1")

        # CSV
        csv_body = "id,uid,time,gacha_type,name,item_type,rarity\ncsv1,700222,2024-05-04 10:00:00,11,March 7th,character,4\n"
        r_csv = gts.import_gacha_log_data("hsr", None, csv_text=csv_body)
        self.assertEqual(r_csv.detected_format, "csv")
        self.assertEqual(r_csv.total_imported, 1)

        # Exportações: uigf4, srgf e csv
        exp_v4 = self.client.get("/api/gacha/tracker/export/hsr?uid=700222&format=uigf4")
        self.assertEqual(exp_v4.status_code, 200)
        self.assertIn("hkrpg", exp_v4.json())

        exp_srgf = self.client.get("/api/gacha/tracker/export/hsr?uid=700222&format=srgf")
        self.assertEqual(exp_srgf.status_code, 200)
        self.assertEqual(exp_srgf.json()["info"]["srgf_version"], "v1.0")

        exp_csv = self.client.get("/api/gacha/tracker/export/hsr?uid=700222&format=csv")
        self.assertEqual(exp_csv.status_code, 200)
        self.assertIn("text/csv", exp_csv.headers["content-type"])
        self.assertIn("Acheron", exp_csv.text)

    # 6. Percentis matemáticos, Capturing Radiance, streaks, paginação SQLite e coleção
    def test_percentiles_analytics_pagination_and_collection(self):
        # Matemática exata
        pmf = compute_five_star_pity_pmf("genshin", "character")
        self.assertEqual(len(pmf), 90)
        self.assertAlmostEqual(sum(pmf), 1.0, places=5)

        p_lucky = compute_pity_luck_percentile("genshin", "character", [15, 22])
        p_unlucky = compute_pity_luck_percentile("genshin", "character", [82, 84])
        self.assertLess(p_lucky["top_pct"], p_unlucky["top_pct"])

        w_lucky = compute_5050_luck_percentile(5, 5, p_win=0.5)
        w_unlucky = compute_5050_luck_percentile(0, 5, p_win=0.5)
        self.assertLess(w_lucky["top_pct"], w_unlucky["top_pct"])

        # Dataset Genshin com 3 derrotas 50/50 para testar Capturing Radiance + paginação + coleção
        pulls = [
            {"id": "c1", "name": "Diluc", "item_type": "character", "rarity": 5, "gacha_type": "301", "banner_category": "character", "time": "2025-01-01 10:00:00"},
            {"id": "c2", "name": "Furina", "item_type": "character", "rarity": 5, "gacha_type": "301", "banner_category": "character", "time": "2025-01-02 10:00:00"},
            {"id": "c3", "name": "Mona", "item_type": "character", "rarity": 5, "gacha_type": "301", "banner_category": "character", "time": "2025-01-03 10:00:00"},
            {"id": "c4", "name": "Lâmina Fria", "item_type": "weapon", "rarity": 3, "gacha_type": "301", "banner_category": "character", "time": "2025-01-04 10:00:00"},
            {"id": "c5", "name": "Lâmina Fria", "item_type": "weapon", "rarity": 3, "gacha_type": "301", "banner_category": "character", "time": "2025-01-05 10:00:00"},
            {"id": "c6", "name": "Bennett", "item_type": "character", "rarity": 4, "gacha_type": "301", "banner_category": "character", "time": "2025-01-06 10:00:00"},
        ]
        database.save_gacha_pulls("genshin", "600999", pulls)
        database.recompute_gacha_pull_metrics("genshin", "600999", gts.get_standard_5stars_set("genshin"))

        # Summary
        res_sum = self.client.get("/api/gacha/tracker/genshin/summary?uid=600999")
        self.assertEqual(res_sum.status_code, 200)
        s = res_sum.json()
        self.assertEqual(s["total_pulls"], 6)
        self.assertEqual(s["total_currency_spent"], 960)
        self.assertEqual(s["loss_5050_count"], 2)
        self.assertEqual(s["capturing_radiance_count"], 2)
        self.assertIsNotNone(s["pity_luck"])

        # Pulls paginado com busca sem acento + filtro raridade 3★ + ícones
        res_p = self.client.get("/api/gacha/tracker/genshin/pulls?uid=600999&rarities=3&q=lamina&page=1&page_size=1")
        self.assertEqual(res_p.status_code, 200)
        pdata = res_p.json()
        self.assertEqual(pdata["total_pulls"], 2)
        self.assertEqual(pdata["total_pages"], 2)
        self.assertEqual(len(pdata["pulls"]), 1)
        self.assertTrue(pdata["pulls"][0]["icon_url"])
        self.assertTrue(pdata["pulls"][0]["splash_url"])

        # Filtro outcome=loss
        res_loss = self.client.get("/api/gacha/tracker/genshin/pulls?uid=600999&outcome=loss")
        self.assertEqual(res_loss.status_code, 200)
        self.assertEqual(res_loss.json()["total_pulls"], 2)

        # Coleção agregada
        res_col = self.client.get("/api/gacha/tracker/genshin/collection?uid=600999")
        self.assertEqual(res_col.status_code, 200)
        col = res_col.json()
        self.assertEqual(col["unique_characters"], 4)
        self.assertEqual(col["unique_weapons"], 1)
        cold_steel = next(i for i in col["items"] if i["item_name"] == "Lâmina Fria")
        self.assertEqual(cold_steel["count"], 2)
        self.assertEqual(cold_steel["rank_label"], "x2")

    # 7. Import UIGF v4 (hk4e, nap, hkrpg), UIGF v2/v3 legado, item_id-only, ZZZ rank_type 2/3/4 vs 3/4/5 e HTTP 400 diagnóstico
    def test_uigf_genshin_zzz_hsr_and_diagnostic_errors(self):
        # Genshin UIGF v4 com 400->301 e item apenas com item_id (sem name/rank_type)
        mock_gi_cat = {
            "game_id": "genshin",
            "standard_5stars": ["jean"],
            "items": {
                "char_10000002": {"item_id": "10000002", "name_pt": "Kamisato Ayaka", "name_en": "Kamisato Ayaka", "rarity": 5, "item_type": "character", "is_standard": False},
                "char_10000003": {"item_id": "10000003", "name_pt": "Jean", "name_en": "Jean", "rarity": 5, "item_type": "character", "is_standard": True},
            },
        }
        mock_zzz_cat = {
            "game_id": "zzz",
            "standard_5stars": ["nekomata"],
            "items": {
                "char_1021": {"item_id": "1021", "name_pt": "Nekomata", "name_en": "Nekomata", "rarity": 5, "item_type": "character", "is_standard": True},
                "char_1011": {"item_id": "1011", "name_pt": "Anby", "name_en": "Anby", "rarity": 4, "item_type": "character", "is_standard": False},
            },
        }
        def fake_cat_loader(gid):
            if gid == "genshin":
                return mock_gi_cat
            if gid == "zzz":
                return mock_zzz_cat
            return {"game_id": gid, "standard_5stars": [], "items": {}}

        with patch("services.gacha_tracker_service.load_gacha_catalog", side_effect=fake_cat_loader):
            gts.reload_icons_cache()

            # UIGF v4 hk4e (Genshin) com item_id-only + uigf_gacha_type=301 / gacha_type=400
            uigf4_gi = {
                "info": {"version": "v4.0"},
                "hk4e": [
                    {
                        "uid": "600111222",
                        "timezone": -3,
                        "list": [
                            {"id": "gi1", "gacha_type": "400", "uigf_gacha_type": "301", "item_id": "10000002", "time": "2025-02-01 10:00:00"},
                            {"id": "gi2", "gacha_type": "301", "item_id": "10000003", "name": "Jean", "rank_type": "5", "time": "2025-02-02 10:00:00"},
                        ],
                    }
                ],
            }
            r_gi = self.client.post("/api/gacha/tracker/import/genshin", json={"raw_data": uigf4_gi})
            self.assertEqual(r_gi.status_code, 200)
            self.assertEqual(r_gi.json()["total_imported"], 2)
            gi_pulls = database.get_gacha_pulls("genshin", uid="600111222")
            self.assertTrue(any(p["item_name"] == "Kamisato Ayaka" and p["rarity"] == 5 and p["gacha_type"] == "301" for p in gi_pulls))

            # Erro diagnóstico HTTP 400 ao tentar importar UIGF v4 de Genshin na aba de ZZZ
            r_wrong = self.client.post("/api/gacha/tracker/import/zzz", json={"raw_data": uigf4_gi})
            self.assertEqual(r_wrong.status_code, 400)
            self.assertIn("hk4e", r_wrong.json()["detail"].lower())

            # ZZZ UIGF v4 com escala nativa rank_type 2/3/4 e gacha_type 2001/1001/3001/5001
            uigf4_zzz_234 = {
                "info": {"version": "v4.1"},
                "nap": [
                    {
                        "uid": "1000888999",
                        "timezone": -3,
                        "list": [
                            {"id": "z1", "gacha_type": "2001", "item_id": "1021", "rank_type": "4", "time": "2025-03-01 10:00:00"},
                            {"id": "z2", "gacha_type": "3001", "item_id": "1011", "rank_type": "3", "time": "2025-03-01 10:00:01"},
                            {"id": "z3", "gacha_type": "1001", "name": "Engine B", "rank_type": "2", "time": "2025-03-01 10:00:02"},
                            {"id": "z4", "gacha_type": "5001", "name": "Bangboo A", "rank_type": "3", "time": "2025-03-01 10:00:03"},
                        ],
                    }
                ],
            }
            r_z234 = self.client.post("/api/gacha/tracker/import/zzz", json={"raw_data": uigf4_zzz_234})
            self.assertEqual(r_z234.status_code, 200)
            self.assertEqual(r_z234.json()["total_imported"], 4)
            zp = {p["id"].split("_")[-1]: p for p in database.get_gacha_pulls("zzz", uid="1000888999")}
            self.assertEqual(zp["z1"]["rarity"], 5)
            self.assertEqual(zp["z1"]["banner_category"], "character")
            self.assertEqual(zp["z1"]["item_name"], "Nekomata")
            self.assertEqual(zp["z2"]["rarity"], 4)
            self.assertEqual(zp["z2"]["banner_category"], "weapon")
            self.assertEqual(zp["z3"]["rarity"], 3)
            self.assertEqual(zp["z3"]["banner_category"], "standard")
            self.assertEqual(zp["z4"]["rarity"], 4)
            self.assertEqual(zp["z4"]["banner_category"], "bangboo")

            # ZZZ UIGF v4 com escala já normalizada 3/4/5 (não pode promover 4★ -> 5★!)
            uigf4_zzz_345 = {
                "info": {"version": "v4.0"},
                "nap": [
                    {
                        "uid": "1000777666",
                        "list": [
                            {"id": "zn1", "gacha_type": "2", "name": "Ellen", "rank_type": "5", "time": "2025-04-01 10:00:00"},
                            {"id": "zn2", "gacha_type": "2", "name": "Anby", "rank_type": "4", "time": "2025-04-01 10:00:01"},
                            {"id": "zn3", "gacha_type": "2", "name": "Motor B", "rank_type": "3", "time": "2025-04-01 10:00:02"},
                        ],
                    }
                ],
            }
            r_z345 = self.client.post("/api/gacha/tracker/import/zzz", json={"raw_data": uigf4_zzz_345})
            self.assertEqual(r_z345.status_code, 200)
            zpn = {p["id"].split("_")[-1]: p for p in database.get_gacha_pulls("zzz", uid="1000777666")}
            self.assertEqual(zpn["zn1"]["rarity"], 5)
            self.assertEqual(zpn["zn2"]["rarity"], 4)
            self.assertEqual(zpn["zn3"]["rarity"], 3)

            # UIGF v2/v3 legado do Genshin
            uigf3_gi = {
                "info": {"uid": "600333444", "uigf_version": "v3.0"},
                "list": [
                    {"id": "l1", "uigf_gacha_type": "301", "gacha_type": "400", "name": "Furina", "item_type": "Personagem", "rank_type": "5", "time": "2024-08-01 10:00:00"},
                ],
            }
            r_leg = self.client.post("/api/gacha/tracker/import/genshin", json={"raw_data": uigf3_gi})
            self.assertEqual(r_leg.status_code, 200)
            self.assertEqual(r_leg.json()["detected_format"], "uigf_v2_v3")
            self.assertEqual(r_leg.json()["total_imported"], 1)

            # UIGF v4 hkrpg (HSR) na rota HSR
            uigf4_hsr = {
                "info": {"version": "v4.0"},
                "hkrpg": [
                    {
                        "uid": "700444555",
                        "list": [
                            {"id": "h1", "gacha_type": "11", "name": "Firefly", "rank_type": "5", "item_type": "Character", "time": "2025-01-10 10:00:00"},
                        ],
                    }
                ],
            }
            r_hsr = self.client.post("/api/gacha/tracker/import/hsr", json={"raw_data": uigf4_hsr})
            self.assertEqual(r_hsr.status_code, 200)
            self.assertEqual(r_hsr.json()["total_imported"], 1)


if __name__ == "__main__":
    unittest.main()

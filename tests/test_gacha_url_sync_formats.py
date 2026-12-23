"""Formatos atuais de URL de histórico, leitura do cache com o jogo aberto e deduplicação no sync (offline)."""

import os
import re
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tests  # isola o banco real
import database
from services import gacha_tracker_service as gts

HSR_URL = "https://public-operation-hkrpg-sg.hoyoverse.com/common/hkrpg_gacha_record/api/getGachaLog"
ZZZ_URL = "https://public-operation-common-sg.hoyoverse.com/common/gacha_record/api/getGachaLog"
GI_URL = "https://public-operation-hk4e-sg.hoyoverse.com/gacha_info/api/getGachaLog"
HTTP_GET = "services.gacha_tracker_service.cffi_requests.get"


def _json_response(payload):
    return MagicMock(status_code=200, json=MagicMock(return_value=payload))


def _fake_api(pools):
    """API paginada de 20 em 20; `pools` mapeia gacha_type -> lista do mais novo para o mais antigo."""
    requested = []

    def get(url, **_):
        qs = parse_qs(urlparse(url).query)
        gt, end_id = qs["gacha_type"][0], qs["end_id"][0]
        requested.append((gt, end_id))
        rows = pools.get(gt, [])
        start = 0 if end_id == "0" else next(i for i, r in enumerate(rows) if r["id"] == end_id) + 1
        return _json_response({"retcode": 0, "data": {"list": rows[start : start + 20]}})

    return get, requested


def _pull(num, uid="700", gt="11", rank="3", name="Arrows"):
    return {
        "id": str(1800000000000000000 + num),
        "uid": uid,
        "gacha_type": gt,
        "name": name,
        "item_type": "Weapon",
        "rank_type": rank,
        "time": f"2026-12-01 10:{num // 60:02d}:{num % 60:02d}",
    }


class TestGachaUrlSyncFormats(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_db_name = database.DATABASE_NAME
        database.DATABASE_NAME = os.path.join(self.tmpdir.name, "test.db")
        database.init_db()

    def tearDown(self):
        database.DATABASE_NAME = self.orig_db_name
        self.tmpdir.cleanup()

    def _sync(self, game, url, pools, incremental=True):
        get, requested = _fake_api(pools)
        with patch(HTTP_GET, side_effect=get):
            res = gts._run_url_sync_worker(game, url, incremental=incremental, sleep_fn=lambda _: None)
        self.assertTrue(res["success"], res)
        return res, requested

    def _write_cache(self, *urls):
        cache_dir = os.path.join(self.tmpdir.name, "Data", "webCaches", "2.58.0.0", "Cache", "Cache_Data")
        os.makedirs(cache_dir, exist_ok=True)
        path = os.path.join(cache_dir, "data_2")
        with open(path, "wb") as f:
            f.write(b"\x00junk\x00" + b"\x00\x00".join(u.encode() for u in urls) + b"\x00end")
        return path, os.path.join(self.tmpdir.name, "Data")

    def test_current_url_formats_are_extracted(self):
        for game, url in [
            ("hsr", f"{HSR_URL}?authkey=K&game_biz=hkrpg_global"),
            ("zzz", f"{ZZZ_URL}?authkey=K&game_biz=nap_global"),
            ("zzz", f"{ZZZ_URL}V3?authkey=K&game_biz=nap_global"),
            ("genshin", f"{GI_URL}?authkey=K&game_biz=hk4e_global"),
        ]:
            with self.subTest(url=url):
                _, data_dir = self._write_cache(url)
                self.assertEqual(gts.extract_latest_local_cache_url(game, data_dir_hint=data_dir), url)

    def test_url_from_another_game_is_rejected(self):
        for url in (f"{ZZZ_URL}?authkey=K&game_biz=hkrpg_global", f"{ZZZ_URL}?authkey=K"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                gts.validate_official_gacha_url("zzz", url)

    @unittest.skipUnless(os.name == "nt", "Compartilhamento de arquivos específico do Windows")
    def test_cache_is_readable_while_game_holds_it_open(self):
        import ctypes
        from ctypes import wintypes

        url = f"{GI_URL}?authkey=K"
        path, data_dir = self._write_cache(url)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateFileW.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        # Como o Chromium do jogo: acesso com DELETE, que open() do Python não aceita compartilhar
        handle = kernel32.CreateFileW(path, 0xC0010000, 7, None, 3, 0, None)
        self.assertNotEqual(handle, wintypes.HANDLE(-1).value)
        try:
            with self.assertRaises(PermissionError):
                open(path, "rb").close()
            self.assertEqual(gts.extract_latest_local_cache_url("genshin", data_dir_hint=data_dir), url)
        finally:
            kernel32.CloseHandle(handle)

    def test_detect_skips_expired_authkeys(self):
        _, data_dir = self._write_cache(
            f"{GI_URL}?authkey=GOOD&timestamp=100", f"{GI_URL}?authkey=OLD&timestamp=200"
        )

        def get(url, **_):
            return _json_response({"retcode": -101 if "authkey=OLD" in url else 0, "message": ""})

        with patch(HTTP_GET, side_effect=get), patch.object(gts, "start_url_sync") as start:
            gts.detect_and_sync_local_cache("genshin", data_dir_hint=data_dir)
        self.assertIn("authkey=GOOD", start.call_args.args[1])

    def test_detect_reports_when_all_authkeys_expired(self):
        _, data_dir = self._write_cache(f"{ZZZ_URL}?authkey=SECRET_KEY&game_biz=nap_global")
        expired = _json_response({"retcode": -1, "message": "auth key time out"})
        with patch(HTTP_GET, return_value=expired), patch.object(gts, "start_url_sync") as start:
            res = gts.detect_and_sync_local_cache("zzz", data_dir_hint=data_dir)
        start.assert_not_called()
        self.assertEqual(res.status, "not_found")
        self.assertIn("expiraram", res.error)
        self.assertNotIn("SECRET_KEY", res.error)

    def test_second_sync_imports_only_new_pulls(self):
        url = f"{HSR_URL}?authkey=K&game_biz=hkrpg_global"
        history = [_pull(n) for n in range(100, 0, -1)]
        first, _ = self._sync("hsr", url, {"11": history})
        self.assertEqual((first["imported"], first["duplicates"]), (100, 0))

        updated = [_pull(n) for n in range(103, 100, -1)] + history
        second, requested = self._sync("hsr", url, {"11": updated})
        self.assertEqual(second["imported"], 3)
        # Para na primeira página inteiramente conhecida em vez de baixar o histórico todo
        self.assertEqual(len([r for r in requested if r[0] == "11"]), 2)

        full, _ = self._sync("hsr", url, {"11": updated}, incremental=False)
        self.assertEqual((full["imported"], full["duplicates"]), (0, 103))
        self.assertEqual(len(database.get_gacha_pulls("hsr", uid="700")), 103)

    def test_zzz_api_codes_match_file_import(self):
        exported = [_pull(n, gt="2", rank="2") for n in range(5, 0, -1)]
        gts.import_gacha_log_data("zzz", {"nap": [{"uid": "700", "list": exported}]})
        api_rows = [{**p, "gacha_type": "2001"} for p in exported]
        res, _ = self._sync("zzz", f"{ZZZ_URL}?authkey=K&game_biz=nap_global", {"2": api_rows})
        self.assertEqual((res["imported"], res["duplicates"]), (0, 5))

    def test_pulls_saved_without_official_id_are_not_duplicated(self):
        api_rows = [_pull(n, gt="301") for n in range(3, 0, -1)]
        legacy = [
            {
                "id": f"genshin_700_301_{i}",
                "name": "Outro idioma",
                "rarity": 3,
                "gacha_type": "301",
                "banner_category": "character",
                "time": p["time"],
            }
            for i, p in enumerate(api_rows[1:])
        ]
        database.save_gacha_pulls("genshin", "700", legacy)
        res, _ = self._sync("genshin", f"{GI_URL}?authkey=K", {"301": api_rows})
        self.assertEqual((res["imported"], res["duplicates"]), (1, 2))

    def test_ready_made_scripts_use_the_same_url_pattern(self):
        js_path = os.path.join(os.path.dirname(__file__), "..", "static", "js", "modules", "gacha_tracker.js")
        with open(js_path, encoding="utf-8") as f:
            js = f.read()
        patterns = re.findall(r"https://\[a-z0-9\.-\]\+/.*?getGachaLog\([^)]*\)\?", js)
        self.assertEqual(len(patterns), 2)  # Windows e Linux
        for pattern in patterns:
            for url in (HSR_URL, ZZZ_URL, f"{ZZZ_URL}V3", GI_URL):
                self.assertRegex(url, f"^{pattern}$")


if __name__ == "__main__":
    unittest.main()

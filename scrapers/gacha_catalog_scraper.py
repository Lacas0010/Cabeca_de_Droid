"""Scraper modular para catálogo dinâmico de itens pulláveis (3★/4★/5★ e Bangboos).

Gera `static_data/{game}_gacha_catalog.json` para Genshin Impact, Honkai: Star Rail
e Zenless Zone Zero usando `curl_cffi` com `impersonate="chrome"`, fallback offline e
guarda anti-sobrescrita.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from curl_cffi import requests

from core.config import get_data_path, get_resource_path
from scrapers.gacha_pool_scraper import apply_gacha_pools

logger = logging.getLogger(__name__)

SUPPORTED_GAMES = ("genshin", "hsr", "zzz")

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

_PLAIN_HEADERS = {"User-Agent": "metagame-catalog-sync/1.0", "Accept": "application/json"}

_CATALOG_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CATALOG_CACHE_TTL = 300.0


def normalize_lookup_key(text: str) -> str:
    """Normaliza nome de item para chave de lookup sem acentos, minúscula e sem pontuação excessiva."""
    raw = str(text or "").strip().lower()
    if not raw:
        return ""
    decomposed = unicodedata.normalize("NFD", raw)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    cleaned = re.sub(r"[^a-z0-9]+", " ", stripped).strip()
    return cleaned


def _catalog_write_path(game_id: str) -> str:
    return get_data_path(os.path.join("static_data", f"{game_id}_gacha_catalog.json"))


def _catalog_read_paths(game_id: str) -> List[str]:
    rel = os.path.join("static_data", f"{game_id}_gacha_catalog.json")
    return [get_data_path(rel), get_resource_path(rel)]


def _icons_read_paths(game_id: str) -> List[str]:
    rel = os.path.join("static_data", f"{game_id}_gacha_icons.json")
    return [get_data_path(rel), get_resource_path(rel)]


def _atomic_write_json(path: str, payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def _fetch_json_mirrors(
    urls: List[str],
    timeout: int = 12,
    retries: int = 1,
    backoff: float = 0.4,
    browser: bool = True,
) -> Optional[Any]:
    """Busca JSON usando curl_cffi com impersonate='chrome', fallback entre mirrors e retry.

    `browser=False` usa um cliente HTTP simples: a API da wiki atende clientes comuns e barra navegador simulado.
    """
    client = {"headers": _DEFAULT_HEADERS, "impersonate": "chrome"} if browser else {"headers": _PLAIN_HEADERS}
    for url in urls:
        for attempt in range(retries + 1):
            try:
                resp = requests.get(
                    url,
                    timeout=timeout,
                    **client,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if data:
                        return data
                if resp.status_code in (403, 429, 502, 503, 504):
                    time.sleep(backoff * (2**attempt))
                    continue
                break
            except Exception:
                if attempt < retries:
                    time.sleep(backoff * (2**attempt))
                continue
    return None


def _load_existing_icons_map(game_id: str) -> Dict[str, str]:
    for path in _icons_read_paths(game_id):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return {str(k).strip().lower(): str(v).strip() for k, v in data.items() if k and v}
            except Exception:
                continue
    return {}


def load_gacha_catalog(game_id: str, force_reload: bool = False) -> Dict[str, Any]:
    """Carrega `static_data/{game}_gacha_catalog.json` com cache em memória."""
    clean_game = (game_id or "hsr").lower().strip()
    now = time.time()
    if not force_reload:
        cached = _CATALOG_CACHE.get(clean_game)
        if cached and (now - cached[0]) < _CATALOG_CACHE_TTL:
            return cached[1]

    for path in _catalog_read_paths(clean_game):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("items"), dict):
                    _CATALOG_CACHE[clean_game] = (now, data)
                    return data
            except Exception:
                continue

    empty = {
        "game_id": clean_game,
        "updated_at": "",
        "source": "empty",
        "standard_5stars": [],
        "items": {},
    }
    _CATALOG_CACHE[clean_game] = (now, empty)
    return empty


def invalidate_catalog_cache(game_id: Optional[str] = None) -> None:
    if game_id:
        _CATALOG_CACHE.pop(game_id.lower().strip(), None)
    else:
        _CATALOG_CACHE.clear()


def _infer_standard_from_existing(game_id: str, existing: Dict[str, Any]) -> List[str]:
    std = existing.get("standard_5stars")
    if isinstance(std, list) and std:
        return sorted({normalize_lookup_key(x) for x in std if x})
    return []


def _upsert_item(
    items: Dict[str, Dict[str, Any]],
    key: str,
    entry: Dict[str, Any],
) -> None:
    if not key:
        return
    prev = items.get(key)
    if not prev:
        items[key] = entry
        return
    # Preserva campos preenchidos anteriormente se o novo registro vier parcial
    for field in ("item_id", "name_pt", "name_en", "subtype", "icon_url", "splash_url"):
        if not prev.get(field) and entry.get(field):
            prev[field] = entry[field]
    if entry.get("rarity", 0) and not prev.get("rarity"):
        prev["rarity"] = entry["rarity"]
    if entry.get("item_type") and not prev.get("item_type"):
        prev["item_type"] = entry["item_type"]
    if entry.get("is_standard"):
        prev["is_standard"] = True
    merged_aliases = sorted(
        {a for a in (prev.get("aliases") or []) + (entry.get("aliases") or []) if a}
    )
    prev["aliases"] = merged_aliases


def _merge_legacy_icons_fallback(
    game_id: str,
    items: Dict[str, Dict[str, Any]],
    icons_map: Dict[str, str],
) -> None:
    """Mescla entradas de `{game}_gacha_icons.json` para não perder nenhum item offline."""
    existing_aliases: Set[str] = set()
    for it in items.values():
        existing_aliases.add(normalize_lookup_key(it.get("name_pt", "")))
        existing_aliases.add(normalize_lookup_key(it.get("name_en", "")))
        for al in it.get("aliases") or []:
            existing_aliases.add(normalize_lookup_key(al))

    for raw_name, url in icons_map.items():
        norm = normalize_lookup_key(raw_name)
        if not norm or norm in existing_aliases:
            continue
        url_l = url.lower()
        if "bangboo" in url_l:
            itype = "bangboo"
        elif any(tok in url_l for tok in ("light_cone", "weapon", "w-engine", "w_engine", "equipicon")):
            itype = "weapon"
        else:
            itype = "character"
        _upsert_item(
            items,
            f"legacy_{norm}",
            {
                "item_id": "",
                "name_pt": raw_name,
                "name_en": raw_name,
                "aliases": sorted({raw_name.lower().strip(), norm}),
                "rarity": 0,
                "item_type": itype,
                "subtype": "",
                "is_standard": False,
                "icon_url": url,
                "splash_url": url,
            },
        )
        existing_aliases.add(norm)


def _fetch_genshin_catalog(existing: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], str, List[str]]:
    items: Dict[str, Dict[str, Any]] = {}
    sources_used: List[str] = []

    av_pt = _fetch_json_mirrors(
        [
            "https://gi.yatta.moe/api/v2/pt/avatar",
            "https://api.ambr.top/v2/pt/avatar",
        ]
    )
    av_en = _fetch_json_mirrors(
        [
            "https://gi.yatta.moe/api/v2/en/avatar",
            "https://api.ambr.top/v2/en/avatar",
        ]
    )
    wp_pt = _fetch_json_mirrors(
        [
            "https://gi.yatta.moe/api/v2/pt/weapon",
            "https://api.ambr.top/v2/pt/weapon",
        ]
    )
    wp_en = _fetch_json_mirrors(
        [
            "https://gi.yatta.moe/api/v2/en/weapon",
            "https://api.ambr.top/v2/en/weapon",
        ]
    )

    def _extract_dict(payload: Any) -> Dict[str, Any]:
        if isinstance(payload, dict):
            data = payload.get("data")
            if isinstance(data, dict):
                sub = data.get("items")
                if isinstance(sub, dict):
                    return sub
                return data
            return payload
        return {}

    av_pt_map = _extract_dict(av_pt)
    av_en_map = _extract_dict(av_en)
    wp_pt_map = _extract_dict(wp_pt)
    wp_en_map = _extract_dict(wp_en)

    std_set: Set[str] = set(_infer_standard_from_existing("genshin", existing))

    if av_pt_map or av_en_map:
        sources_used.append("Yatta/Ambr Avatar")
        all_av_ids = sorted(set(av_pt_map.keys()) | set(av_en_map.keys()))
        for aid in all_av_ids:
            pt_info = av_pt_map.get(aid) or {}
            en_info = av_en_map.get(aid) or {}
            if not isinstance(pt_info, dict):
                pt_info = {}
            if not isinstance(en_info, dict):
                en_info = {}
            name_pt = str(pt_info.get("name") or en_info.get("name") or "").strip()
            name_en = str(en_info.get("name") or name_pt).strip()
            if not name_pt and not name_en:
                continue
            rank_raw = en_info.get("rank") or pt_info.get("rank") or 4
            try:
                rarity = int(rank_raw)
            except (TypeError, ValueError):
                rarity = 4
            if rarity not in (3, 4, 5):
                continue
            icon_key = str(en_info.get("icon") or pt_info.get("icon") or "").strip()
            icon_url = f"https://gi.yatta.moe/assets/UI/{icon_key}.png" if icon_key else ""
            if icon_key.startswith("UI_AvatarIcon_"):
                gacha_key = icon_key.replace("UI_AvatarIcon_", "UI_Gacha_AvatarImg_", 1)
                splash_url = f"https://gi.yatta.moe/assets/UI/{gacha_key}.png"
            else:
                splash_url = icon_url
            subtype = str(en_info.get("weaponType") or pt_info.get("weaponType") or "").strip()
            aliases = sorted(
                {
                    name_pt.lower(),
                    name_en.lower(),
                    normalize_lookup_key(name_pt),
                    normalize_lookup_key(name_en),
                }
                - {""}
            )
            is_std = normalize_lookup_key(name_en) in std_set or normalize_lookup_key(name_pt) in std_set
            _upsert_item(
                items,
                f"char_{aid}",
                {
                    "item_id": str(aid),
                    "name_pt": name_pt,
                    "name_en": name_en,
                    "aliases": aliases,
                    "rarity": rarity,
                    "item_type": "character",
                    "subtype": subtype,
                    "is_standard": is_std,
                    "icon_url": icon_url,
                    "splash_url": splash_url,
                },
            )

    if wp_pt_map or wp_en_map:
        sources_used.append("Yatta/Ambr Weapon")
        all_wp_ids = sorted(set(wp_pt_map.keys()) | set(wp_en_map.keys()))
        for wid in all_wp_ids:
            pt_info = wp_pt_map.get(wid) or {}
            en_info = wp_en_map.get(wid) or {}
            if not isinstance(pt_info, dict):
                pt_info = {}
            if not isinstance(en_info, dict):
                en_info = {}
            name_pt = str(pt_info.get("name") or en_info.get("name") or "").strip()
            name_en = str(en_info.get("name") or name_pt).strip()
            if not name_pt and not name_en:
                continue
            rank_raw = en_info.get("rank") or pt_info.get("rank") or 3
            try:
                rarity = int(rank_raw)
            except (TypeError, ValueError):
                rarity = 3
            if rarity not in (3, 4, 5):
                continue
            icon_key = str(en_info.get("icon") or pt_info.get("icon") or "").strip()
            icon_url = f"https://gi.yatta.moe/assets/UI/{icon_key}.png" if icon_key else ""
            if icon_key.startswith("UI_EquipIcon_"):
                splash_url = f"https://gi.yatta.moe/assets/UI/{icon_key}_Awaken.png"
            else:
                splash_url = icon_url
            subtype = str(en_info.get("type") or pt_info.get("type") or "").strip()
            aliases = sorted(
                {
                    name_pt.lower(),
                    name_en.lower(),
                    normalize_lookup_key(name_pt),
                    normalize_lookup_key(name_en),
                }
                - {""}
            )
            _upsert_item(
                items,
                f"wp_{wid}",
                {
                    "item_id": str(wid),
                    "name_pt": name_pt,
                    "name_en": name_en,
                    "aliases": aliases,
                    "rarity": rarity,
                    "item_type": "weapon",
                    "subtype": subtype,
                    "is_standard": False,
                    "icon_url": icon_url,
                    "splash_url": splash_url,
                },
            )

    source_str = " + ".join(sources_used) if sources_used else "fallback_local"
    return items, source_str, sorted(std_set)


def _fetch_hsr_catalog(existing: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], str, List[str]]:
    items: Dict[str, Dict[str, Any]] = {}
    sources_used: List[str] = []
    base_raw = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master"

    def _srr_mirrors(rel_path: str) -> List[str]:
        return [
            f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/{rel_path}",
            f"https://cdn.jsdelivr.net/gh/Mar-7th/StarRailRes@master/{rel_path}",
            f"https://fastly.jsdelivr.net/gh/Mar-7th/StarRailRes@master/{rel_path}",
        ]

    chars_pt = _fetch_json_mirrors(_srr_mirrors("index_min/pt/characters.json"))
    chars_en = _fetch_json_mirrors(_srr_mirrors("index_min/en/characters.json"))
    lc_pt = _fetch_json_mirrors(_srr_mirrors("index_min/pt/light_cones.json"))
    lc_en = _fetch_json_mirrors(_srr_mirrors("index_min/en/light_cones.json"))

    std_set: Set[str] = set(_infer_standard_from_existing("hsr", existing))

    if isinstance(chars_pt, dict) or isinstance(chars_en, dict):
        sources_used.append("StarRailRes Characters")
        cp = chars_pt if isinstance(chars_pt, dict) else {}
        ce = chars_en if isinstance(chars_en, dict) else {}
        for cid in sorted(set(cp.keys()) | set(ce.keys())):
            pt_info = cp.get(cid) or {}
            en_info = ce.get(cid) or {}
            name_pt = str(pt_info.get("name") or en_info.get("name") or "").strip()
            name_en = str(en_info.get("name") or name_pt).strip()
            if not name_pt or name_pt == "{NICKNAME}" or name_en == "{NICKNAME}":
                continue
            try:
                rarity = int(en_info.get("rarity") or pt_info.get("rarity") or 4)
            except (TypeError, ValueError):
                rarity = 4
            if rarity not in (3, 4, 5):
                continue
            icon_rel = str(en_info.get("icon") or pt_info.get("icon") or f"icon/character/{cid}.png")
            splash_rel = str(
                en_info.get("portrait")
                or pt_info.get("portrait")
                or f"image/character_portrait/{cid}.png"
            )
            icon_url = icon_rel if icon_rel.startswith("http") else f"{base_raw}/{icon_rel.lstrip('/')}"
            splash_url = splash_rel if splash_rel.startswith("http") else f"{base_raw}/{splash_rel.lstrip('/')}"
            subtype = str(en_info.get("path") or pt_info.get("path") or "").strip()
            aliases = sorted(
                {
                    name_pt.lower(),
                    name_en.lower(),
                    normalize_lookup_key(name_pt),
                    normalize_lookup_key(name_en),
                }
                - {""}
            )
            is_std = normalize_lookup_key(name_en) in std_set or normalize_lookup_key(name_pt) in std_set
            _upsert_item(
                items,
                f"char_{cid}",
                {
                    "item_id": str(cid),
                    "name_pt": name_pt,
                    "name_en": name_en,
                    "aliases": aliases,
                    "rarity": rarity,
                    "item_type": "character",
                    "subtype": subtype,
                    "is_standard": is_std,
                    "icon_url": icon_url,
                    "splash_url": splash_url,
                },
            )

    if isinstance(lc_pt, dict) or isinstance(lc_en, dict):
        sources_used.append("StarRailRes LightCones")
        lp = lc_pt if isinstance(lc_pt, dict) else {}
        le = lc_en if isinstance(lc_en, dict) else {}
        for lid in sorted(set(lp.keys()) | set(le.keys())):
            pt_info = lp.get(lid) or {}
            en_info = le.get(lid) or {}
            name_pt = str(pt_info.get("name") or en_info.get("name") or "").strip()
            name_en = str(en_info.get("name") or name_pt).strip()
            if not name_pt and not name_en:
                continue
            try:
                rarity = int(en_info.get("rarity") or pt_info.get("rarity") or 3)
            except (TypeError, ValueError):
                rarity = 3
            if rarity not in (3, 4, 5):
                continue
            icon_rel = str(en_info.get("icon") or pt_info.get("icon") or f"icon/light_cone/{lid}.png")
            splash_rel = str(
                en_info.get("portrait")
                or pt_info.get("portrait")
                or f"image/light_cone_portrait/{lid}.png"
            )
            icon_url = icon_rel if icon_rel.startswith("http") else f"{base_raw}/{icon_rel.lstrip('/')}"
            splash_url = splash_rel if splash_rel.startswith("http") else f"{base_raw}/{splash_rel.lstrip('/')}"
            subtype = str(en_info.get("path") or pt_info.get("path") or "").strip()
            aliases = sorted(
                {
                    name_pt.lower(),
                    name_en.lower(),
                    normalize_lookup_key(name_pt),
                    normalize_lookup_key(name_en),
                }
                - {""}
            )
            _upsert_item(
                items,
                f"lc_{lid}",
                {
                    "item_id": str(lid),
                    "name_pt": name_pt,
                    "name_en": name_en,
                    "aliases": aliases,
                    "rarity": rarity,
                    "item_type": "weapon",
                    "subtype": subtype,
                    "is_standard": False,
                    "icon_url": icon_url,
                    "splash_url": splash_url,
                },
            )

    source_str = " + ".join(sources_used) if sources_used else "fallback_local"
    return items, source_str, sorted(std_set)


def _prydwen_img_url(node: Any) -> str:
    """Extrai URL absoluta de imagem de nós Gatsby/Prydwen."""
    if not isinstance(node, dict):
        return ""
    local = node.get("localFile") or {}
    if isinstance(local, dict):
        child = local.get("childImageSharp") or {}
        if isinstance(child, dict):
            gdata = child.get("gatsbyImageData") or {}
            if isinstance(gdata, dict):
                images = gdata.get("images") or {}
                fallback = images.get("fallback") or {}
                src = fallback.get("src") or ""
                if src:
                    return src if src.startswith("http") else f"https://www.prydwen.gg{src}"
        pub = local.get("publicURL") or ""
        if pub:
            return pub if pub.startswith("http") else f"https://www.prydwen.gg{pub}"
    direct = node.get("url") or node.get("src") or ""
    if isinstance(direct, str) and direct:
        return direct if direct.startswith("http") else f"https://www.prydwen.gg{direct}"
    return ""


def _zzz_rank_to_stars(rank_raw: Any) -> int:
    """Converte raridade ZZZ (Enka: 2=B, 3=A, 4=S; texto: B/A/S) para escala 3/4/5★."""
    s = str(rank_raw or "").strip().upper()
    if s in ("S", "5", "RANK S"):
        return 5
    if s in ("A", "RANK A"):
        return 4
    if s in ("B", "RANK B"):
        return 3
    if s.isdigit():
        val = int(s)
        if val == 4:
            return 5
        if val == 3:
            return 4
        if val == 2:
            return 3
        if val == 5:
            return 5
    return 4


def _fetch_zzz_catalog(existing: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], str, List[str]]:
    items: Dict[str, Dict[str, Any]] = {}
    sources_used: List[str] = []
    std_set: Set[str] = set(_infer_standard_from_existing("zzz", existing))

    enka_locs = _fetch_json_mirrors(
        ["https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/zzz/locs.json"]
    )
    loc_pt: Dict[str, str] = {}
    loc_en: Dict[str, str] = {}
    if isinstance(enka_locs, dict):
        loc_pt = enka_locs.get("pt") if isinstance(enka_locs.get("pt"), dict) else {}
        loc_en = enka_locs.get("en") if isinstance(enka_locs.get("en"), dict) else {}

    def _loc_name(key: str) -> Tuple[str, str]:
        en_val = str(loc_en.get(key) or "").strip()
        pt_val = str(loc_pt.get(key) or "").strip()
        if not en_val and not pt_val:
            return "", ""
        return pt_val or en_val, en_val or pt_val

    # 1. Agentes ZZZ (Enka store)
    enka_avatars = _fetch_json_mirrors(
        ["https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/zzz/avatars.json"]
    )
    if isinstance(enka_avatars, dict) and enka_avatars:
        sources_used.append("Enka ZZZ Avatars")
        for aid, info in enka_avatars.items():
            if not isinstance(info, dict):
                continue
            raw_key = str(info.get("Name") or "").strip()
            name_pt, name_en = _loc_name(raw_key)
            if not name_en:
                # Fallback para sufixo após último '_'
                parts = [p for p in raw_key.split("_") if p]
                name_en = parts[-1] if parts else str(aid)
                name_pt = name_en
            rarity = _zzz_rank_to_stars(info.get("Rarity"))
            circle_rel = str(info.get("CircleIcon") or "").strip()
            full_rel = str(info.get("Image") or "").strip()
            icon_url = (
                circle_rel if circle_rel.startswith("http") else (f"https://enka.network{circle_rel}" if circle_rel else "")
            )
            splash_url = (
                full_rel if full_rel.startswith("http") else (f"https://enka.network{full_rel}" if full_rel else icon_url)
            )
            if not icon_url:
                icon_url = splash_url
            aliases = sorted(
                {
                    name_pt.lower(),
                    name_en.lower(),
                    normalize_lookup_key(name_pt),
                    normalize_lookup_key(name_en),
                    raw_key.lower(),
                }
                - {""}
            )
            is_std = normalize_lookup_key(name_en) in std_set or normalize_lookup_key(name_pt) in std_set
            _upsert_item(
                items,
                f"char_{aid}",
                {
                    "item_id": str(aid),
                    "name_pt": name_pt,
                    "name_en": name_en,
                    "aliases": aliases,
                    "rarity": rarity,
                    "item_type": "character",
                    "subtype": str(info.get("ProfessionType") or "").strip(),
                    "is_standard": is_std,
                    "icon_url": icon_url,
                    "splash_url": splash_url,
                },
            )

    # 2. Motores-W ZZZ (Rank B / A / S — Enka store)
    enka_weap = _fetch_json_mirrors(
        ["https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/zzz/weapons.json"]
    )
    if isinstance(enka_weap, dict) and enka_weap:
        sources_used.append("Enka ZZZ W-Engines")
        for wid, info in enka_weap.items():
            if not isinstance(info, dict):
                continue
            raw_key = str(info.get("ItemName") or info.get("Name") or "").strip()
            name_pt, name_en = _loc_name(raw_key)
            if not name_en:
                name_en = raw_key
                name_pt = raw_key
            if not name_en:
                continue
            rarity = _zzz_rank_to_stars(info.get("Rarity"))
            icon_path = str(info.get("ImagePath") or "").strip()
            img = (
                icon_path
                if icon_path.startswith("http")
                else (f"https://enka.network{icon_path}" if icon_path else "")
            )
            aliases = sorted(
                {
                    name_pt.lower(),
                    name_en.lower(),
                    normalize_lookup_key(name_pt),
                    normalize_lookup_key(name_en),
                }
                - {""}
            )
            _upsert_item(
                items,
                f"wengine_{wid}",
                {
                    "item_id": str(wid),
                    "name_pt": name_pt,
                    "name_en": name_en,
                    "aliases": aliases,
                    "rarity": rarity,
                    "item_type": "weapon",
                    "subtype": str(info.get("ProfessionType") or "").strip(),
                    "is_standard": False,
                    "icon_url": img,
                    "splash_url": img,
                },
            )

    # 3. Bangboos ZZZ (Enka store se disponível + fallback Prydwen / legacy icons)
    enka_bangboos = _fetch_json_mirrors(
        ["https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/zzz/bangboos.json"]
    )
    if isinstance(enka_bangboos, dict) and enka_bangboos:
        sources_used.append("Enka ZZZ Bangboos")
        for bid, info in enka_bangboos.items():
            if not isinstance(info, dict):
                continue
            raw_key = str(info.get("Name") or info.get("ItemName") or "").strip()
            name_pt, name_en = _loc_name(raw_key)
            if not name_en:
                name_en = raw_key
                name_pt = raw_key
            rarity = _zzz_rank_to_stars(info.get("Rarity"))
            img_path = str(info.get("ImagePath") or info.get("Image") or "").strip()
            img = img_path if img_path.startswith("http") else (f"https://enka.network{img_path}" if img_path else "")
            aliases = sorted({name_pt.lower(), name_en.lower(), normalize_lookup_key(name_en)} - {""})
            _upsert_item(
                items,
                f"bangboo_{bid}",
                {
                    "item_id": str(bid),
                    "name_pt": name_pt,
                    "name_en": name_en,
                    "aliases": aliases,
                    "rarity": rarity,
                    "item_type": "bangboo",
                    "subtype": "Bangboo",
                    "is_standard": False,
                    "icon_url": img,
                    "splash_url": img,
                },
            )

    source_str = " + ".join(sources_used) if sources_used else "fallback_local"
    return items, source_str, sorted(std_set)


def sync_gacha_catalog(game_id: str, force: bool = False) -> Dict[str, Any]:
    """Sincroniza e persiste o catálogo de itens pulláveis de um jogo com guarda anti-sobrescrita."""
    clean_game = (game_id or "").lower().strip()
    if clean_game not in SUPPORTED_GAMES:
        return {"game_id": clean_game, "status": "skipped", "count": 0}

    existing = load_gacha_catalog(clean_game, force_reload=True)
    existing_items = dict(existing.get("items") or {})
    target_path = _catalog_write_path(clean_game)

    if not force and len(existing_items) >= 50 and os.path.exists(target_path):
        updated_at = str(existing.get("updated_at") or "")
        if updated_at:
            try:
                age_sec = (
                    datetime.now(timezone.utc)
                    - datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                ).total_seconds()
                if age_sec < 86400:
                    return {
                        "game_id": clean_game,
                        "status": "cached",
                        "count": len(existing_items),
                        "source": existing.get("source", "cache"),
                    }
            except ValueError:
                pass

    if clean_game == "genshin":
        fetched_items, source_str, std_list = _fetch_genshin_catalog(existing)
    elif clean_game == "hsr":
        fetched_items, source_str, std_list = _fetch_hsr_catalog(existing)
    else:
        fetched_items, source_str, std_list = _fetch_zzz_catalog(existing)

    # Guarda anti-sobrescrita: nunca descarta um catálogo válido existente se a rede falhou/veio vazia
    if not fetched_items:
        if existing_items:
            logger.warning(
                "[GACHA-CATALOG] Resposta vazia para %s; preservando %d itens existentes.",
                clean_game,
                len(existing_items),
            )
            return {
                "game_id": clean_game,
                "status": "preserved_existing",
                "count": len(existing_items),
                "source": existing.get("source", "cache"),
            }
        # Sem catálogo prévio e sem rede: constrói a partir do manifesto de ícones local
        merged_items: Dict[str, Dict[str, Any]] = {}
        _merge_legacy_icons_fallback(clean_game, merged_items, _load_existing_icons_map(clean_game))
        if not merged_items:
            return {"game_id": clean_game, "status": "empty", "count": 0, "source": "none"}
        fetched_items = merged_items
        source_str = "legacy_icons_fallback"
    else:
        # Preserva itens existentes que não vieram no delta e mescla ícones legados ausentes
        for k, prev_entry in existing_items.items():
            if k not in fetched_items:
                fetched_items[k] = prev_entry
            else:
                _upsert_item(fetched_items, k, prev_entry)
        _merge_legacy_icons_fallback(clean_game, fetched_items, _load_existing_icons_map(clean_game))

    pools = apply_gacha_pools(clean_game, fetched_items, existing, _fetch_json_mirrors, normalize_lookup_key)
    payload = {
        "game_id": clean_game,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": source_str,
        "standard_5stars": std_list,
        **pools,
        "items": fetched_items,
    }
    _atomic_write_json(target_path, payload)
    invalidate_catalog_cache(clean_game)
    return {
        "game_id": clean_game,
        "status": "updated",
        "count": len(fetched_items),
        "source": source_str,
    }


def sync_gacha_catalogs(
    target_games: Optional[Iterable[str]] = None,
    force: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """Sincroniza catálogos de gacha para os jogos informados (ou todos)."""
    games = [g.lower().strip() for g in target_games] if target_games else list(SUPPORTED_GAMES)
    results: Dict[str, Dict[str, Any]] = {}
    for g in games:
        if g not in SUPPORTED_GAMES:
            continue
        try:
            results[g] = sync_gacha_catalog(g, force=force)
        except Exception as exc:
            logger.warning("[GACHA-CATALOG] Falha ao sincronizar catálogo de %s: %s", g, exc)
            results[g] = {"game_id": g, "status": "error", "count": 0, "error": str(exc)}
    return results

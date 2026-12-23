"""Nomes oficiais PT-BR/EN por ID (materiais, conjuntos e peças) para o app trocar de idioma sem adivinhar tradução.

Fontes: Yatta (Genshin), StarRailRes (HSR) e Enka (ZZZ). Armas e personagens já vêm de `{jogo}_gacha_catalog.json`.
"""

import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.atomic_io import atomic_write_json
from core.paths import get_data_path
from core.config import get_resource_path
from scrapers.gacha_catalog_scraper import _fetch_json_mirrors

logger = logging.getLogger(__name__)

_FILE = os.path.join("static_data", "official_names.json")
_YATTA = "https://gi.yatta.moe/api/v2"
_SRR_MIRRORS = (
    "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/index_new",
    "https://cdn.jsdelivr.net/gh/Mar-7th/StarRailRes@master/index_new",
)
_ENKA_ZZZ_LOCS = "https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/zzz/locs.json"
_KINDS = ("materials", "sets", "pieces")
_cache: Dict[str, Any] = {"path": None, "mtime": None, "data": {}}

Names = Dict[str, Dict[str, str]]


def load_official_names() -> Dict[str, Any]:
    """Lê o catálogo salvo, com cache por data de modificação."""
    for path in (get_data_path(_FILE), get_resource_path(_FILE)):
        if not os.path.exists(path):
            continue
        mtime = os.path.getmtime(path)
        if _cache["path"] != path or _cache["mtime"] != mtime:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    _cache.update(path=path, mtime=mtime, data=json.load(fh))
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("[NOMES] Catálogo ilegível em %s: %s", path, exc)
                continue
        return _cache["data"]
    return {}


def _pair(pt: Any, en: Any, icon: Any = None) -> Optional[Dict[str, str]]:
    pt_s, en_s = str(pt or "").strip(), str(en or "").strip()
    if not pt_s or not en_s or "{" in pt_s + en_s:
        return None
    entry = {"pt": pt_s, "en": en_s}
    if icon:
        entry["icon"] = os.path.splitext(os.path.basename(str(icon)))[0]
    return entry


def _merge_langs(pt: Dict[str, Any], en: Dict[str, Any], with_icon: bool = False) -> Names:
    out: Names = {}
    for item_id, row in pt.items():
        other = en.get(item_id) or {}
        pair = _pair(row.get("name"), other.get("name"), row.get("icon") if with_icon else None)
        if pair:
            out[str(item_id)] = pair
    return out


def _yatta_items(lang: str, kind: str) -> Dict[str, Any]:
    payload = _fetch_json_mirrors([f"{_YATTA}/{lang}/{kind}"]) or {}
    return (payload.get("data") or {}).get("items") or {}


def _fetch_genshin(existing: Dict[str, Names]) -> Dict[str, Names]:
    jobs = [("pt", "material"), ("en", "material"), ("pt", "reliquary"), ("en", "reliquary")]
    with ThreadPoolExecutor(max_workers=4) as pool:
        mat_pt, mat_en, set_pt, set_en = pool.map(lambda job: _yatta_items(*job), jobs)

    sets = _merge_langs(set_pt, set_en)
    pieces: Names = dict(existing.get("pieces") or {})
    known_sets = {piece.get("set") for piece in pieces.values()}
    pending = [sid for sid in sets if sid not in known_sets]

    def _suit(job: tuple) -> Dict[str, Any]:
        sid, lang = job
        payload = _fetch_json_mirrors([f"{_YATTA}/{lang}/reliquary/{sid}"]) or {}
        return (payload.get("data") or {}).get("suit") or {}

    with ThreadPoolExecutor(max_workers=6) as pool:
        suits = list(pool.map(_suit, [(sid, lang) for sid in pending for lang in ("pt", "en")]))
    for idx, sid in enumerate(pending):
        for slot, row in suits[idx * 2].items():
            pair = _pair(row.get("name"), (suits[idx * 2 + 1].get(slot) or {}).get("name"))
            if pair:
                pieces[str(row.get("id") or f"{sid}_{slot}")] = {**pair, "set": sid}
    return {"materials": _merge_langs(mat_pt, mat_en, with_icon=True), "sets": sets, "pieces": pieces}


def _fetch_hsr(_existing: Dict[str, Names]) -> Dict[str, Names]:
    def _load(job: tuple) -> Dict[str, Any]:
        lang, name = job
        return _fetch_json_mirrors([f"{base}/{lang}/{name}.json" for base in _SRR_MIRRORS]) or {}

    jobs = [(lang, name) for name in ("items", "relic_sets", "relics") for lang in ("pt", "en")]
    with ThreadPoolExecutor(max_workers=6) as pool:
        items_pt, items_en, sets_pt, sets_en, relics_pt, relics_en = pool.map(_load, jobs)
    materials = {k: v for k, v in items_pt.items() if str(v.get("type") or "") in ("Material", "Virtual")}
    return {
        "materials": _merge_langs(materials, items_en, with_icon=True),
        "sets": _merge_langs(sets_pt, sets_en),
        "pieces": _merge_langs(
            {k: v for k, v in relics_pt.items() if int(v.get("rarity") or 0) >= 5}, relics_en
        ),
    }


def _fetch_zzz(_existing: Dict[str, Names]) -> Dict[str, Names]:
    locs = _fetch_json_mirrors([_ENKA_ZZZ_LOCS]) or {}
    pt, en = locs.get("pt") or {}, locs.get("en") or {}
    sets: Names = {}
    for key, pt_name in pt.items():
        if key.startswith("EquipmentSuit_") and key.endswith("_name"):
            pair = _pair(pt_name, en.get(key))
            if pair:
                sets[key.split("_")[1]] = pair
    return {"materials": {}, "sets": sets, "pieces": {}}


_FETCHERS = {"genshin": _fetch_genshin, "hsr": _fetch_hsr, "zzz": _fetch_zzz}


def sync_official_names(games: Optional[List[str]] = None, force: bool = False) -> Dict[str, Any]:
    """Atualiza `static_data/official_names.json`. Resposta vazia nunca apaga o que já foi salvo."""
    current = load_official_names()
    payload: Dict[str, Any] = {game: dict(current.get(game) or {}) for game in _FETCHERS}
    stamps: Dict[str, str] = dict(current.get("updated_at") or {})
    summary: Dict[str, Any] = {}
    for game in games or list(_FETCHERS):
        if game not in _FETCHERS:
            continue
        stamp = stamps.get(game)
        if stamp and not force:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(stamp)
            if age.total_seconds() < 86400:
                summary[game] = "cached"
                continue
        try:
            fetched = _FETCHERS[game](payload[game])
        except Exception as exc:  # rede/estrutura externa: mantém o catálogo anterior
            logger.warning("[NOMES] Falha ao sincronizar %s: %s", game, exc)
            fetched = {}
        changed = False
        for kind in _KINDS:
            if fetched.get(kind):
                payload[game][kind] = {**(payload[game].get(kind) or {}), **fetched[kind]}
                changed = True
        summary[game] = "updated" if changed else "preserved_existing"
        if changed:
            stamps[game] = datetime.now(timezone.utc).isoformat()
    if "updated" in summary.values():
        atomic_write_json(
            get_data_path(_FILE), {"source": "Yatta + StarRailRes + Enka", "updated_at": stamps, **payload}
        )
    return summary

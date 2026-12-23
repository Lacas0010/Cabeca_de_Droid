"""Serviço de histórico real, sync oficial anti-SSRF, importação multi-formato e analytics de Gacha."""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import re
import threading
import time
import unicodedata
import urllib.parse
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from curl_cffi import requests as cffi_requests

import database
from calculators.gacha_math import compute_5050_luck_percentile, compute_pity_luck_percentile
from core.config import get_data_path, get_resource_path
from core.security import mask_token
from schemas.gacha_tracker import (
    BannerTrackerStats,
    FiveStarRecord,
    GachaBannerSummary,
    GachaBannerWindow,
    GachaCollectionItem,
    GachaCollectionResponse,
    GachaDetailedPullItem,
    GachaHistoryListResponse,
    GachaLuckPercentileInfo,
    GachaMonthlyBucket,
    GachaPullItem,
    GachaPullsPageResponse,
    GachaSummaryResponse,
    GachaSyncStatusResponse,
    GachaTrackerOverviewResponse,
    GachaUidOption,
    ImportGachaResponse,
)
from scrapers.gacha_catalog_scraper import load_gacha_catalog, normalize_lookup_key

logger = logging.getLogger(__name__)

# Mapeamento oficial de chaves de jogos no formato universal UIGF v4.x
UIGF_GAME_KEY_MAP = {
    "hk4e": "genshin",
    "hkrpg": "hsr",
    "nap": "zzz",
}

GAME_TO_UIGF_KEY = {v: k for k, v in UIGF_GAME_KEY_MAP.items()}

# Allowlist estrita de domínios oficiais da HoYoverse (anti-SSRF)
OFFICIAL_GACHA_API_HOSTS: Dict[str, Set[str]] = {
    "genshin": {
        "public-operation-hk4e-sg.hoyoverse.com",
        "hk4e-api-os.hoyoverse.com",
        "public-operation-hk4e.mihoyo.com",
        "hk4e-api.mihoyo.com",
    },
    "hsr": {
        "public-operation-hkrpg-sg.hoyoverse.com",
        "api-os-takumi.mihoyo.com",
        "public-operation-hkrpg.mihoyo.com",
    },
    "zzz": {
        "public-operation-nap-sg.hoyoverse.com",
        "public-operation-nap.mihoyo.com",
        "public-operation-common-sg.hoyoverse.com",
    },
}

# Prefixo de `game_biz` esperado por jogo (ex.: hkrpg_global, nap_cn)
_GAME_BIZ_PREFIX = {"genshin": "hk4e", "hsr": "hkrpg", "zzz": "nap"}
# Hosts compartilhados entre jogos: exigem `game_biz` para confirmar o jogo da URL
_SHARED_GACHA_HOSTS = {"public-operation-common-sg.hoyoverse.com"}

# Pools oficiais por jogo (gacha_type -> rótulo PT)
OFFICIAL_SYNC_POOLS: Dict[str, List[Tuple[str, str]]] = {
    "genshin": [
        ("301", "Personagem"),
        ("302", "Arma"),
        ("200", "Mochileiro"),
        ("500", "Crônicas"),
        ("100", "Novato"),
    ],
    "hsr": [
        ("11", "Personagem"),
        ("12", "Cone de Luz"),
        ("1", "Salto Estelar"),
        ("2", "Salto de Partida"),
        ("21", "Collab Personagem"),
        ("22", "Collab Cone"),
    ],
    "zzz": [
        ("2", "Canal Exclusivo"),
        ("3", "Motor-W"),
        ("1", "Canal Estável"),
        ("5", "Bangboo"),
    ],
}

# Mapeamento oficial de gacha_type das APIs da HoYoverse para categorias canônicas
GACHA_TYPE_MAPPING = {
    # Genshin Impact
    "100": "beginner",
    "200": "standard",
    "301": "character",
    "400": "character",
    "302": "weapon",
    "500": "chronicled",
    # Honkai: Star Rail
    "1": "standard",
    "2": "beginner",
    "11": "character",
    "12": "weapon",
    "21": "collab",
    "22": "collab",
    # Zenless Zone Zero
    "1001": "standard",
    "2001": "character",
    "3001": "weapon",
    "5001": "bangboo",
}

# Cache em memória para manifestos e índices de catálogo
_STATIC_ICONS_CACHE: Dict[str, Dict[str, str]] = {}
_CATALOG_INDEX_CACHE: Dict[str, Tuple[float, Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Set[str]]] = {}
_DB_ICONS_CACHE: Dict[str, Tuple[float, Dict[str, str]]] = {}
_DB_ICONS_TTL = 60.0

# Estado thread-safe do sync direto por URL
_SYNC_LOCK = threading.Lock()
_SYNC_STATES: Dict[str, Dict[str, Any]] = {}

_AUTHKEY_PARAM_RE = re.compile(r"([?&](?:authkey|sign|authkey_ver)=)([^&#\s]+)", re.IGNORECASE)
_ANY_GACHA_URL_RE = re.compile(
    r"https://[a-z0-9.-]+/(?:gacha_info|common/(?:[a-z0-9]+_)?gacha_record)/api/getGachaLog(?:V\d+)?\?[^\s\"'<>\\\x00-\x1f]+",
    re.IGNORECASE,
)


def mask_gacha_url(url: str) -> str:
    """Mascara `authkey` e parâmetros sensíveis usando `mask_token()` antes de logar ou reportar erros."""
    if not url:
        return ""
    return _AUTHKEY_PARAM_RE.sub(lambda m: f"{m.group(1)}{mask_token(m.group(2))}", str(url))


def _sanitize_error_text(text: str) -> str:
    """Remove qualquer possível authkey ou query string sensível de mensagens de erro."""
    return mask_gacha_url(str(text or ""))


def _get_catalog_indices(
    clean_game: str,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Set[str]]:
    """Constrói e cacheia índices por item_id, nome normalizado e conjunto de 5★ permanentes."""
    now = time.time()
    cached = _CATALOG_INDEX_CACHE.get(clean_game)
    if cached and (now - cached[0]) < 120.0:
        return cached[1], cached[2], cached[3]

    catalog = load_gacha_catalog(clean_game)
    items = catalog.get("items") or {}
    by_id: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, Dict[str, Any]] = {}
    std_set: Set[str] = {normalize_lookup_key(x) for x in (catalog.get("standard_5stars") or []) if x}

    for entry in items.values():
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("item_id") or "").strip()
        if eid:
            by_id[eid] = entry
        for raw in [entry.get("name_pt"), entry.get("name_en")] + list(entry.get("aliases") or []):
            k = normalize_lookup_key(str(raw or ""))
            if k:
                prev = by_name.get(k)
                # Prioriza registros com raridade/item_id conhecidos sobre fallbacks legados
                if prev is None or (not prev.get("item_id") and eid) or (not prev.get("rarity") and entry.get("rarity")):
                    by_name[k] = entry
                if entry.get("is_standard"):
                    std_set.add(k)

    _CATALOG_INDEX_CACHE[clean_game] = (now, by_id, by_name, std_set)
    return by_id, by_name, std_set


def get_standard_5stars_set(game_id: str) -> Set[str]:
    """Obtém dinamicamente o conjunto de 5★ permanentes a partir do catálogo gerado em static_data/."""
    clean_game = (game_id or "hsr").lower().strip()
    _, _, std_set = _get_catalog_indices(clean_game)
    return set(std_set)


def _get_db_icons_map(clean_game: str) -> Dict[str, str]:
    """Carrega em lote os ícones de personagens e armas do SQLite para evitar queries N+1."""
    now = time.time()
    cached = _DB_ICONS_CACHE.get(clean_game)
    if cached and (now - cached[0]) < _DB_ICONS_TTL:
        return cached[1]

    icons_map: Dict[str, str] = {}
    try:
        with database.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT name, icon, weapon_name, weapon_icon FROM characters WHERE game_id = ?",
                (clean_game,),
            )
            for row in cursor.fetchall():
                c_name = str(row["name"] or "").strip().lower()
                c_icon = str(row["icon"] or "").strip()
                if c_name and c_icon and c_name not in icons_map:
                    icons_map[c_name] = c_icon
                w_name = str(row["weapon_name"] or "").strip().lower()
                w_icon = str(row["weapon_icon"] or "").strip()
                if w_name and w_icon and w_name not in icons_map:
                    icons_map[w_name] = w_icon
    except Exception:
        pass

    _DB_ICONS_CACHE[clean_game] = (now, icons_map)
    return icons_map


def _proxy_url_if_remote(url: str) -> str:
    if not url:
        return ""
    if url.startswith("/api/proxy_image") or url.startswith("data:") or url.startswith("/assets/"):
        return url
    if url.startswith("http"):
        return f"/api/proxy_image?url={urllib.parse.quote(url, safe='')}"
    return url


def build_svg_fallback_art(item_type: str = "weapon", rarity: int = 3, label: str = "") -> str:
    """Gera fallback SVG offline elegante por raridade e tipo de item."""
    r = int(rarity or 3)
    if r == 5:
        accent, bg1, bg2 = "#F5B82E", "#2B2210", "#14161A"
    elif r == 4:
        accent, bg1, bg2 = "#A855F7", "#231730", "#14161A"
    else:
        accent, bg1, bg2 = "#38BDF8", "#102430", "#14161A"

    t = (item_type or "weapon").lower()
    if t == "character":
        glyph = f"<circle cx='60' cy='46' r='16' fill='none' stroke='{accent}' stroke-width='3'/><path d='M32 94c4-18 16-28 28-28s24 10 28 28' fill='none' stroke='{accent}' stroke-width='3'/>"
    elif t == "bangboo":
        glyph = f"<rect x='34' y='38' width='52' height='42' rx='10' fill='none' stroke='{accent}' stroke-width='3'/><circle cx='49' cy='58' r='4' fill='{accent}'/><circle cx='71' cy='58' r='4' fill='{accent}'/><path d='M48 38l-6-12M72 38l6-12' stroke='{accent}' stroke-width='3'/>"
    else:
        glyph = f"<path d='M60 22l10 34 26 4-20 18 6 26-22-14-22 14 6-26-20-18 26-4z' fill='none' stroke='{accent}' stroke-width='3'/>"

    stars = "★" * max(1, min(5, r))
    short_lbl = re.sub(r"[^A-Za-z0-9 ]", "", (label or "").upper())[:10].strip()
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 120'>"
        f"<defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'>"
        f"<stop offset='0%' stop-color='{bg1}'/><stop offset='100%' stop-color='{bg2}'/>"
        f"</linearGradient></defs>"
        f"<rect width='120' height='120' fill='url(#g)'/>"
        f"<rect x='3' y='3' width='114' height='114' fill='none' stroke='{accent}' stroke-opacity='0.45' stroke-width='2'/>"
        f"{glyph}"
        f"<text x='60' y='108' text-anchor='middle' font-family='sans-serif' font-size='10' font-weight='700' fill='{accent}'>{stars}</text>"
        + (
            f"<text x='60' y='18' text-anchor='middle' font-family='sans-serif' font-size='8' fill='#9BA1AE'>{short_lbl}</text>"
            if short_lbl
            else ""
        )
        + "</svg>"
    )
    return "data:image/svg+xml;charset=utf-8," + urllib.parse.quote(svg, safe="")


def _load_legacy_icons(clean_game: str) -> Dict[str, str]:
    if clean_game not in _STATIC_ICONS_CACHE or not _STATIC_ICONS_CACHE[clean_game]:
        _STATIC_ICONS_CACHE[clean_game] = {}
        rel_icon_path = os.path.join("static_data", f"{clean_game}_gacha_icons.json")
        data_manifest = get_data_path(rel_icon_path)
        manifest_path = data_manifest if os.path.exists(data_manifest) else get_resource_path(rel_icon_path)
        if not os.path.exists(manifest_path):
            manifest_path = os.path.join(database.BASE_DIR, "static_data", f"{clean_game}_gacha_icons.json")
        if os.path.exists(manifest_path):
            try:
                with open(manifest_path, "r", encoding="utf-8") as f:
                    _STATIC_ICONS_CACHE[clean_game] = json.load(f)
            except Exception:
                pass
    return _STATIC_ICONS_CACHE[clean_game]


def get_gacha_item_media(
    game_id: str,
    item_name: str,
    item_type: str = "character",
    item_id: str = "",
    rarity: int = 3,
    db_icons_map: Optional[Dict[str, str]] = None,
) -> Tuple[str, str]:
    """
    Resolve (icon_url, splash_url) para 3★, 4★, 5★ e Bangboos via catálogo dinâmico,
    manifesto legado, SQLite e fallback SVG offline.
    """
    clean_game = (game_id or "hsr").lower().strip()
    name_clean = (item_name or "").strip()
    name_lower = name_clean.lower()
    norm_key = normalize_lookup_key(name_clean)
    fallback_svg = build_svg_fallback_art(item_type, rarity, name_clean)

    if not name_clean and not item_id:
        return fallback_svg, fallback_svg

    # 1. Catálogo dinâmico static_data/{game}_gacha_catalog.json
    by_id, by_name, _ = _get_catalog_indices(clean_game)
    entry = None
    if item_id and str(item_id).strip() in by_id:
        entry = by_id[str(item_id).strip()]
    if entry is None and norm_key:
        entry = by_name.get(norm_key)

    if entry:
        raw_icon = str(entry.get("icon_url") or "").strip()
        raw_splash = str(entry.get("splash_url") or raw_icon).strip()
        if raw_icon or raw_splash:
            icon_out = _proxy_url_if_remote(raw_icon or raw_splash)
            splash_out = _proxy_url_if_remote(raw_splash or raw_icon)
            return icon_out, splash_out

    # 2. Manifesto legado de ícones estáticos
    game_icons = _load_legacy_icons(clean_game)
    cached_icon = game_icons.get(name_lower)
    if not cached_icon:
        name_no_accents = "".join(
            c for c in unicodedata.normalize("NFD", name_lower) if unicodedata.category(c) != "Mn"
        )
        clean_punct = " ".join(name_lower.replace("'", " ").replace("-", " ").split())
        cached_icon = (
            game_icons.get(name_no_accents)
            or game_icons.get(clean_punct)
            or game_icons.get("-".join(clean_punct.split()))
            or game_icons.get(name_lower.replace("'", ""))
        )
    if cached_icon:
        prox = _proxy_url_if_remote(cached_icon)
        return prox, prox

    # 3. Mapa em lote do SQLite (characters)
    icons_lookup = db_icons_map if db_icons_map is not None else _get_db_icons_map(clean_game)
    db_icon = icons_lookup.get(name_lower)
    if db_icon:
        prox = _proxy_url_if_remote(db_icon)
        return prox, prox

    # 4. Fallback heurístico compatível (URLs conhecidas) ou SVG offline
    slug = re.sub(r"[^a-z0-9\s-]", "", name_lower)
    slug = re.sub(r"[\s-]+", "-", slug).strip("-")
    if slug:
        if clean_game == "genshin" and item_type == "weapon":
            raw = f"https://genshin.jmp.blue/weapons/{slug}/icon"
            prox = _proxy_url_if_remote(raw)
            return prox, prox
        if clean_game == "hsr":
            if item_type == "weapon":
                raw = f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/light_cone/{slug}.png"
            else:
                raw = f"https://cdn.prydwen.gg/images/honkai-star-rail/characters/{slug}_icon.webp"
            prox = _proxy_url_if_remote(raw)
            return prox, prox
        if clean_game == "zzz":
            if item_type == "bangboo" or name_lower.endswith("boo"):
                raw = f"https://cdn.prydwen.gg/images/zenless-zone-zero/bangboos/{slug}.webp"
                prox = _proxy_url_if_remote(raw)
                return prox, prox
            if item_type == "character":
                raw = f"https://cdn.prydwen.gg/images/zenless-zone-zero/characters/{slug}_card.webp"
                prox = _proxy_url_if_remote(raw)
                return prox, prox

    return fallback_svg, fallback_svg


def get_gacha_item_icon(
    game_id: str,
    item_name: str,
    item_type: str = "character",
    db_icons_map: Optional[Dict[str, str]] = None,
    item_id: str = "",
    rarity: int = 3,
) -> str:
    """Resolve URL segura do ícone do item (mantém assinatura retrocompatível)."""
    icon_url, _ = get_gacha_item_media(
        game_id=game_id,
        item_name=item_name,
        item_type=item_type,
        item_id=item_id,
        rarity=rarity,
        db_icons_map=db_icons_map,
    )
    return icon_url


def reload_icons_cache(game_id: Optional[str] = None) -> None:
    """Invalida os caches em memória de ícones, catálogo e ícones do SQLite."""
    global _STATIC_ICONS_CACHE, _DB_ICONS_CACHE, _CATALOG_INDEX_CACHE
    from scrapers.gacha_catalog_scraper import invalidate_catalog_cache

    invalidate_catalog_cache(game_id)
    if game_id:
        clean = game_id.lower().strip()
        _STATIC_ICONS_CACHE.pop(clean, None)
        _DB_ICONS_CACHE.pop(clean, None)
        _CATALOG_INDEX_CACHE.pop(clean, None)
    else:
        _STATIC_ICONS_CACHE.clear()
        _DB_ICONS_CACHE.clear()
        _CATALOG_INDEX_CACHE.clear()


def normalize_banner_category(game_id: str, gacha_type: str, fallback_cat: str = "") -> str:
    """Normaliza o tipo de banner a partir do gacha_type numérico ou textual."""
    clean_game = (game_id or "").lower().strip()
    gt_clean = str(gacha_type or "").strip()
    fb = (fallback_cat or "").lower().strip()

    if fb in ("collab", "beginner", "bangboo", "chronicled"):
        return fb

    if clean_game == "zzz":
        if gt_clean in ("1", "1001"):
            return "standard"
        if gt_clean in ("2", "2001"):
            return "character"
        if gt_clean in ("3", "3001"):
            return "weapon"
        if gt_clean in ("5", "5001"):
            return "bangboo"

    if clean_game == "hsr":
        if gt_clean in ("21", "22"):
            return "collab"
        if gt_clean == "2":
            return "beginner"

    if clean_game == "genshin":
        if gt_clean == "100":
            return "beginner"
        if gt_clean == "500":
            return "chronicled"

    if gt_clean in GACHA_TYPE_MAPPING:
        return GACHA_TYPE_MAPPING[gt_clean]

    if any(k in fb for k in ("collab", "colabora")):
        return "collab"
    if any(k in fb for k in ("beginner", "iniciante", "novato", "partida")):
        return "beginner"
    if "bangboo" in fb:
        return "bangboo"
    if any(k in fb for k in ("chronicled", "crônica", "cronica")):
        return "chronicled"
    if any(k in fb for k in ("char", "personagem", "limitado", "event")):
        return "character"
    if any(k in fb for k in ("weapon", "cone", "arma", "engine", "motor")):
        return "weapon"
    if any(k in fb for k in ("standard", "mochileiro", "padrao", "padrão", "regular")):
        return "standard"

    return "character"


def is_standard_5_star(game_id: str, item_name: str) -> bool:
    """Verifica se o personagem 5★ pertence ao pool permanente usando o catálogo dinâmico."""
    game_clean = (game_id or "hsr").lower().strip()
    norm = normalize_lookup_key(item_name)
    if not norm:
        return False
    return norm in get_standard_5stars_set(game_clean)


# ==========================================================================
# ALLOWLIST ANTI-SSRF & COLETOR DIRETO POR URL OFICIAL
# ==========================================================================


def validate_official_gacha_url(game_id: str, raw_url: str) -> urllib.parse.ParseResult:
    """
    Valida estritamente a URL de histórico contra a allowlist oficial por jogo (anti-SSRF).
    Exige HTTPS, domínio oficial e parâmetro `authkey`.
    """
    clean_game = (game_id or "").lower().strip()
    allowed_hosts = OFFICIAL_GACHA_API_HOSTS.get(clean_game)
    if not allowed_hosts:
        raise ValueError(f"Jogo inválido: {clean_game}")

    url = (raw_url or "").strip()
    if not url:
        raise ValueError("URL de histórico vazia.")

    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() != "https":
        raise ValueError("Apenas URLs HTTPS oficiais da HoYoverse são permitidas.")

    host = (parsed.hostname or "").strip().lower()
    if host not in allowed_hosts:
        raise ValueError(f"Domínio não autorizado para {clean_game.upper()}: {host}")

    qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
    if not qs.get("authkey"):
        raise ValueError("A URL não contém o parâmetro obrigatório authkey.")

    game_biz = (qs.get("game_biz") or [""])[0].strip().lower()
    if (game_biz or host in _SHARED_GACHA_HOSTS) and not game_biz.startswith(f"{_GAME_BIZ_PREFIX[clean_game]}_"):
        raise ValueError(f"A URL pertence a outro jogo, não a {clean_game.upper()}. Troque o jogo no topo.")

    return parsed


def _is_authkey_expired(retcode: Any, message: str) -> bool:
    """Genshin/HSR respondem -101; ZZZ responde -1 com a mensagem 'auth key time out'."""
    compact = re.sub(r"[^a-z]", "", str(message or "").lower())
    return retcode == -101 or "authkeytimeout" in compact


def _get_sync_state_unlocked(game_id: str) -> Dict[str, Any]:
    state = _SYNC_STATES.get(game_id)
    if state is None:
        state = {
            "game_id": game_id,
            "running": False,
            "status": "idle",
            "progress": 0.0,
            "banner_name": "",
            "current_page": 0,
            "fetched_pulls": 0,
            "imported_pulls": 0,
            "duplicate_pulls": 0,
            "uid": None,
            "message": "Aguardando sincronização.",
            "error": None,
            "detected_local": None,
        }
        _SYNC_STATES[game_id] = state
    return state


def get_url_sync_status(game_id: str) -> GachaSyncStatusResponse:
    clean_game = (game_id or "hsr").lower().strip()
    with _SYNC_LOCK:
        snap = dict(_get_sync_state_unlocked(clean_game))
    return GachaSyncStatusResponse(**snap)


def _update_sync_state(game_id: str, **kwargs: Any) -> None:
    with _SYNC_LOCK:
        st = _get_sync_state_unlocked(game_id)
        for k, v in kwargs.items():
            if k in ("message", "error") and isinstance(v, str):
                v = _sanitize_error_text(v)
            st[k] = v


def _build_api_page_url(parsed: urllib.parse.ParseResult, game_id: str, gacha_type: str, end_id: str) -> str:
    """Reconstrói a URL oficial preservando authkey/region/lang e ajustando paginação."""
    qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
    qs["size"] = ["20"]
    qs["end_id"] = [str(end_id or "0")]
    qs["gacha_type"] = [str(gacha_type)]
    if game_id == "zzz":
        qs["real_gacha_type"] = [str(gacha_type)]
    new_query = urllib.parse.urlencode(qs, doseq=True)
    return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", new_query, ""))


_REOPEN_HISTORY_HINT = "Abra o histórico de tiros dentro do jogo e tente novamente em seguida."


def _drop_legacy_duplicates(
    game_id: str, uid: str, pulls: List[Dict[str, Any]], known_ids: Set[str]
) -> Tuple[List[Dict[str, Any]], int]:
    """
    Descarta pulls já salvos sem o ID oficial (ex.: Paimon.moe gera 0, 1, 2...).
    Compara banner + horário + raridade, um a um; o nome fica de fora porque varia com o idioma.
    """
    legacy = database.get_legacy_gacha_pull_counts(game_id, uid)
    if not legacy:
        return pulls, 0
    kept: List[Dict[str, Any]] = []
    for p in pulls:
        key = (p["gacha_type"], p["time"], p["rarity"])
        if p["id"] not in known_ids and legacy.get(key, 0) > 0:
            legacy[key] -= 1
        else:
            kept.append(p)
    return kept, len(pulls) - len(kept)


def _run_url_sync_worker(
    game_id: str,
    raw_url: str,
    incremental: bool = True,
    sleep_fn=time.sleep,
) -> Dict[str, Any]:
    """Worker síncrono (testável offline com mock) que pagina os banners oficiais e salva no SQLite."""
    clean_game = (game_id or "").lower().strip()
    parsed = validate_official_gacha_url(clean_game, raw_url)
    pools = OFFICIAL_SYNC_POOLS.get(clean_game, [])
    active_uid = database.get_active_uid(clean_game)
    # IDs já salvos, por UID: a authkey pode pertencer a uma conta diferente da ativa
    known_ids: Dict[str, Set[str]] = {}

    all_collected: List[Dict[str, Any]] = []
    detected_uid: Optional[str] = active_uid
    total_pools = max(1, len(pools))
    last_error: Optional[str] = None

    try:
        for p_idx, (gt_code, pool_label) in enumerate(pools):
            end_id = "0"
            page = 0
            while page < 500:
                page += 1
                _update_sync_state(
                    clean_game,
                    running=True,
                    status="syncing",
                    banner_name=pool_label,
                    current_page=page,
                    fetched_pulls=len(all_collected),
                    progress=round(min(0.95, (p_idx + 0.5) / total_pools), 2),
                    message=f"{pool_label} · Pág. {page} · {len(all_collected)} pulls",
                )

                page_url = _build_api_page_url(parsed, clean_game, gt_code, end_id)
                data_json = None
                retcode = None
                message = ""

                for attempt in range(4):
                    try:
                        resp = cffi_requests.get(page_url, impersonate="chrome", timeout=15)
                        if resp.status_code != 200:
                            if resp.status_code in (429, 502, 503, 504) and attempt < 3:
                                sleep_fn(0.8 * (2**attempt))
                                continue
                            raise RuntimeError(f"HTTP {resp.status_code} ao consultar API oficial.")
                        data_json = resp.json()
                        retcode = data_json.get("retcode")
                        message = str(data_json.get("message") or "")
                        if retcode == -110 and attempt < 3:
                            sleep_fn(1.1 * (2**attempt))
                            continue
                        break
                    except Exception as exc:
                        if attempt < 3:
                            sleep_fn(0.8 * (2**attempt))
                            continue
                        raise RuntimeError(_sanitize_error_text(str(exc)))

                if _is_authkey_expired(retcode, message):
                    raise RuntimeError(f"Authkey expirada ou inválida ({retcode}). {_REOPEN_HISTORY_HINT}")
                if retcode == -110:
                    raise RuntimeError("Limite de requisições atingido (-110). Aguarde alguns segundos e tente novamente.")
                if retcode not in (0, None):
                    if clean_game == "hsr" and gt_code in ("21", "22"):
                        # Pools de collab podem retornar erro caso não existam na conta
                        break
                    raise RuntimeError(f"API retornou erro ({retcode}): {_sanitize_error_text(message)}")

                payload_data = (data_json or {}).get("data") or {}
                rows = payload_data.get("list") or []
                if not isinstance(rows, list) or not rows:
                    break

                page_all_existing = True
                for item in rows:
                    if not isinstance(item, dict):
                        continue
                    item_uid = str(item.get("uid") or detected_uid or "default_uid").strip()
                    if item_uid:
                        detected_uid = item_uid
                    raw_gt = str(item.get("gacha_type") or gt_code).strip()
                    # Unifica banner duplo Genshin 400 dentro do pool 301
                    canon_gt = "301" if (clean_game == "genshin" and raw_gt == "400") else raw_gt
                    if clean_game == "zzz":
                        # Mesmo código da importação por arquivo (2001 -> 2), senão o ID muda e duplica
                        canon_gt = _ZZZ_GACHA_TYPE_CANON.get(raw_gt, raw_gt)
                    cat = normalize_banner_category(clean_game, canon_gt)
                    raw_id = str(item.get("id") or "").strip()
                    pull_id = f"{clean_game}_{item_uid}_{canon_gt}_{raw_id}" if raw_id else ""

                    if item_uid not in known_ids:
                        known_ids[item_uid] = database.get_existing_gacha_pull_ids(clean_game, item_uid)
                    if not pull_id or pull_id not in known_ids[item_uid]:
                        page_all_existing = False

                    rank_raw = str(item.get("rank_type") or item.get("rarity") or "3").strip()
                    if clean_game == "zzz":
                        rarity = {"4": 5, "3": 4, "2": 3}.get(rank_raw, int(rank_raw) if rank_raw.isdigit() else 3)
                    else:
                        rarity = int(rank_raw) if rank_raw.isdigit() else 3

                    raw_itype = str(item.get("item_type") or "").lower()
                    if "bangboo" in raw_itype or cat == "bangboo":
                        item_type = "bangboo"
                    elif any(t in raw_itype for t in ("char", "personag", "agent", "agente")):
                        item_type = "character"
                    elif any(t in raw_itype for t in ("weapon", "arma", "cone", "engine", "motor")):
                        item_type = "weapon"
                    else:
                        item_type = "character" if rarity >= 4 else "weapon"

                    all_collected.append(
                        {
                            "id": pull_id,
                            "uid": item_uid,
                            "game_id": clean_game,
                            "gacha_type": canon_gt,
                            "banner_category": cat,
                            "item_id": str(item.get("item_id") or ""),
                            "item_name": str(item.get("name") or "Item").strip(),
                            "item_type": item_type,
                            "rarity": rarity,
                            "time": str(item.get("time") or datetime.now().isoformat()).strip(),
                        }
                    )

                end_id = str(rows[-1].get("id") or "").strip()
                if not end_id:
                    break
                if incremental and page_all_existing:
                    break
                if len(rows) < 20:
                    break

                sleep_fn(0.6)

        final_uid = detected_uid or "default_uid"
        inserted, ignored = 0, 0
        if all_collected:
            new_pulls, already_saved = _drop_legacy_duplicates(
                clean_game, final_uid, all_collected, known_ids.get(final_uid, set())
            )
            inserted, ignored = database.save_gacha_pulls(clean_game, final_uid, new_pulls)
            ignored += already_saved
            database.recompute_gacha_pull_metrics(clean_game, final_uid, get_standard_5stars_set(clean_game))
            database.set_active_account(clean_game, final_uid)
            try:
                from services.gacha_analytics_service import invalidate_gacha_analytics_cache

                invalidate_gacha_analytics_cache(clean_game)
            except Exception:
                pass

        msg = f"Sync concluído: {inserted} novos, {ignored} duplicados."
        _update_sync_state(
            clean_game,
            running=False,
            status="done",
            progress=1.0,
            banner_name="",
            fetched_pulls=len(all_collected),
            imported_pulls=inserted,
            duplicate_pulls=ignored,
            uid=final_uid,
            message=msg,
            error=None,
        )
        return {
            "success": True,
            "uid": final_uid,
            "fetched": len(all_collected),
            "imported": inserted,
            "duplicates": ignored,
            "message": msg,
        }
    except Exception as exc:
        last_error = _sanitize_error_text(str(exc))
        logger.warning("[GACHA-SYNC] Erro em %s: %s", clean_game, last_error)
        _update_sync_state(
            clean_game,
            running=False,
            status="error",
            progress=0.0,
            error=last_error,
            message=last_error,
        )
        return {"success": False, "error": last_error}


def start_url_sync(game_id: str, raw_url: str, incremental: bool = True) -> GachaSyncStatusResponse:
    """Valida URL contra allowlist anti-SSRF e inicia o sync em background."""
    clean_game = (game_id or "hsr").lower().strip()
    validate_official_gacha_url(clean_game, raw_url)

    with _SYNC_LOCK:
        st = _get_sync_state_unlocked(clean_game)
        if st.get("running"):
            return GachaSyncStatusResponse(**st)
        st.update(
            {
                "running": True,
                "status": "starting",
                "progress": 0.02,
                "banner_name": "",
                "current_page": 0,
                "fetched_pulls": 0,
                "imported_pulls": 0,
                "duplicate_pulls": 0,
                "error": None,
                "message": "Iniciando sincronização oficial...",
            }
        )

    thread = threading.Thread(
        target=_run_url_sync_worker,
        args=(clean_game, raw_url, incremental),
        daemon=True,
    )
    thread.start()
    return get_url_sync_status(clean_game)


def _read_shared_bytes(path: str) -> bytes:
    """
    Lê um arquivo que o jogo mantém aberto. No Windows, `open()` não concede FILE_SHARE_DELETE
    e falha com PermissionError enquanto o jogo roda; CreateFileW com compartilhamento total funciona.
    """
    if os.name != "nt":
        with open(path, "rb") as f:
            return f.read()

    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.restype = wintypes.HANDLE
    create_file.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    generic_read, share_all, open_existing = 0x80000000, 0x1 | 0x2 | 0x4, 3
    handle = create_file(path, generic_read, share_all, None, open_existing, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    with os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY), "rb") as f:
        return f.read()


def extract_latest_local_cache_url(game_id: str, data_dir_hint: Optional[str] = None) -> Optional[str]:
    """Retorna a URL oficial mais provável de estar válida no cache local, ou None."""
    urls = extract_local_cache_urls(game_id, data_dir_hint=data_dir_hint)
    return urls[0] if urls else None


def extract_local_cache_urls(game_id: str, data_dir_hint: Optional[str] = None) -> List[str]:
    """
    Localiza o `webCaches/*/Cache/Cache_Data/data_2` mais recente do jogo no Windows e extrai,
    somente leitura, uma URL oficial por authkey, das mais recentes para as mais antigas.
    Nunca loga ou retorna fora da camada service a URL com authkey.
    """
    clean_game = (game_id or "").lower().strip()
    if clean_game not in OFFICIAL_GACHA_API_HOSTS:
        return []

    candidate_data_dirs: List[str] = []
    if data_dir_hint and os.path.isdir(data_dir_hint):
        candidate_data_dirs.append(data_dir_hint)
    elif os.name == "nt":
        user_profile = os.environ.get("USERPROFILE", "")
        local_low = os.path.join(user_profile, "AppData", "LocalLow")
        log_candidates = {
            "genshin": [
                os.path.join(local_low, "miHoYo", "Genshin Impact", "output_log.txt"),
            ],
            "hsr": [
                os.path.join(local_low, "Cognosphere", "Star Rail", "Player.log"),
                os.path.join(local_low, "miHoYo", "Star Rail", "Player.log"),
            ],
            "zzz": [
                os.path.join(local_low, "miHoYo", "ZenlessZoneZero", "Player.log"),
                os.path.join(local_low, "Cognosphere", "ZenlessZoneZero", "Player.log"),
            ],
        }.get(clean_game, [])

        path_re = re.compile(
            r"([A-Za-z]:[/\\][^\"'\r\n]+?(?:GenshinImpact_Data|YuanShen_Data|StarRail_Data|ZenlessZoneZero_Data))",
            re.IGNORECASE,
        )
        for log_file in log_candidates:
            if not os.path.isfile(log_file):
                continue
            try:
                with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                for m in path_re.finditer(content):
                    p = os.path.normpath(m.group(1))
                    if os.path.isdir(p) and p not in candidate_data_dirs:
                        candidate_data_dirs.append(p)
            except OSError:
                continue

    cache_files: List[str] = []
    for ddir in candidate_data_dirs:
        wc_root = os.path.join(ddir, "webCaches")
        if not os.path.isdir(wc_root):
            continue
        try:
            for sub in os.listdir(wc_root):
                cand = os.path.join(wc_root, sub, "Cache", "Cache_Data", "data_2")
                if os.path.isfile(cand):
                    cache_files.append(cand)
        except OSError:
            continue

    if not cache_files:
        return []

    cache_files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    target_cache = cache_files[0]

    text = _read_shared_bytes(target_cache).decode("utf-8", errors="ignore")
    candidates: List[Tuple[int, str]] = []
    seen_keys: Set[str] = set()
    for url in reversed(_ANY_GACHA_URL_RE.findall(text)):
        try:
            qs = urllib.parse.parse_qs(validate_official_gacha_url(clean_game, url).query)
        except ValueError:
            continue
        authkey = qs["authkey"][0]
        if authkey in seen_keys:
            continue
        seen_keys.add(authkey)
        ts_raw = (qs.get("timestamp") or ["0"])[0]
        candidates.append((int(ts_raw) if ts_raw.isdecimal() else 0, url))
    # sort estável: no mesmo timestamp, prevalece a última URL gravada no arquivo
    candidates.sort(key=lambda c: c[0], reverse=True)
    return [url for _, url in candidates]


def _pick_valid_cache_url(game_id: str, urls: List[str], max_checks: int = 8) -> Optional[str]:
    """
    A ordem no cache não garante qual authkey ainda vale; consulta a API até achar uma não expirada.
    Retorna None apenas se todas as verificadas estiverem expiradas.
    """
    first_pool = OFFICIAL_SYNC_POOLS[game_id][0][0]
    for url in urls[:max_checks]:
        try:
            page_url = _build_api_page_url(urllib.parse.urlparse(url), game_id, first_pool, "0")
            data = cffi_requests.get(page_url, impersonate="chrome", timeout=10).json()
            expired = _is_authkey_expired(data.get("retcode"), data.get("message"))
        except Exception:
            # Falha de rede/API: deixa o worker tentar de novo e reportar o erro
            return url
        if not expired:
            return url
    return None


def detect_and_sync_local_cache(
    game_id: str,
    incremental: bool = True,
    data_dir_hint: Optional[str] = None,
) -> GachaSyncStatusResponse:
    """Detecta cache web local (somente leitura) e dispara sync sem expor a authkey."""
    clean_game = (game_id or "hsr").lower().strip()
    if os.name != "nt" and not data_dir_hint:
        return GachaSyncStatusResponse(
            game_id=clean_game,
            running=False,
            status="error",
            detected_local=False,
            error="Auto-detecção disponível apenas no Windows.",
            message="Auto-detecção disponível apenas no Windows.",
        )

    urls = extract_local_cache_urls(clean_game, data_dir_hint=data_dir_hint)
    if not urls:
        return GachaSyncStatusResponse(
            game_id=clean_game,
            running=False,
            status="not_found",
            detected_local=False,
            error="Nenhuma URL válida encontrada no cache web do jogo. Abra o histórico dentro do jogo e tente novamente.",
            message="Cache local sem URL válida.",
        )

    url = _pick_valid_cache_url(clean_game, urls)
    if not url:
        msg = f"As URLs encontradas no cache já expiraram. {_REOPEN_HISTORY_HINT}"
        return GachaSyncStatusResponse(
            game_id=clean_game,
            running=False,
            status="not_found",
            detected_local=True,
            error=msg,
            message=msg,
        )

    status = start_url_sync(clean_game, url, incremental=incremental)
    return status.model_copy(update={"detected_local": True})


# ==========================================================================
# ANALYTICS, HISTOGRAMA, TIMELINE, PAGINAÇÃO & COLEÇÃO
# ==========================================================================


def _banner_configs_for_game(clean_game: str) -> List[Tuple[str, str, int, int]]:
    if clean_game == "genshin":
        return [
            ("character", "Banner de Personagem Limitado", 90, 74),
            ("weapon", "Banner de Armas de Evento", 80, 63),
            ("standard", "Banner Padrão / Mochileiro", 90, 74),
            ("beginner", "Desejo dos Novatos (Iniciante)", 20, 20),
            ("chronicled", "Oração das Crônicas (Regional)", 90, 74),
        ]
    if clean_game == "hsr":
        return [
            ("character", "Salto Hiperespacial de Personagem", 90, 74),
            ("weapon", "Salto de Cones de Luz", 80, 65),
            ("collab", "Salto de Colaboração (Fate/stay night)", 90, 74),
            ("standard", "Salto Estelar Padrão", 90, 74),
            ("beginner", "Salto de Partida (Iniciante)", 50, 50),
        ]
    if clean_game == "zzz":
        return [
            ("character", "Canal Exclusivo de Agente", 90, 75),
            ("weapon", "Canal de Motores-W", 80, 65),
            ("bangboo", "Canal de Bangboos de Destaque", 80, 65),
            ("standard", "Canal Estelar Padrão", 90, 74),
        ]
    return [
        ("character", "Banner de Personagem", 90, 74),
        ("weapon", "Banner de Armas", 80, 64),
        ("standard", "Banner Padrão", 90, 74),
    ]


def _build_pity_histogram(pity_values: List[int], hard_pity_cap: int = 90) -> List[Dict[str, Any]]:
    if hard_pity_cap <= 80:
        bins = [
            ("1-20", 1, 20),
            ("21-40", 21, 40),
            ("41-60", 41, 60),
            ("61-64", 61, 64),
            ("65-72", 65, 72),
            ("73-80", 73, 80),
        ]
    else:
        bins = [
            ("1-20", 1, 20),
            ("21-40", 21, 40),
            ("41-60", 41, 60),
            ("61-73", 61, 73),
            ("74-80", 74, 80),
            ("81-90", 81, 90),
        ]
    counts = []
    for label, lo, hi in bins:
        c = sum(1 for v in pity_values if lo <= v <= hi)
        counts.append({"label": label, "min": lo, "max": hi, "count": c})
    return counts


def _compute_streaks(outcomes: List[str]) -> Tuple[Optional[str], int, int, int]:
    """Recebe lista cronológica de outcomes ('win'/'loss'/'capturing_radiance')."""
    cur_type: Optional[str] = None
    cur_len = 0
    max_win = 0
    max_loss = 0
    for o in outcomes:
        norm = "win" if o in ("win", "capturing_radiance") else ("loss" if o == "loss" else None)
        if not norm:
            continue
        if norm == cur_type:
            cur_len += 1
        else:
            cur_type = norm
            cur_len = 1
        if norm == "win":
            max_win = max(max_win, cur_len)
        else:
            max_loss = max(max_loss, cur_len)
    return cur_type, cur_len, max_win, max_loss


def calculate_gacha_tracker_stats(game_id: str, uid: Optional[str] = None) -> GachaTrackerOverviewResponse:
    """
    Calcula as estatísticas precisas de Pity Atual, 50/50 Garantido e histórico de 5★
    a partir das puxadas registradas no SQLite para o UID selecionado.
    """
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game)
    if not target_uid:
        empty_banner = lambda cat, name, hard=90, soft=74: BannerTrackerStats(
            banner_category=cat, display_name=name, hard_pity_cap=hard, soft_pity_start=soft
        )
        return GachaTrackerOverviewResponse(
            game_id=clean_game,
            uid="Não sincronizado",
            character_banner=empty_banner("character", "Banner de Personagem"),
            weapon_banner=empty_banner("weapon", "Banner de Arma/Cone", hard=80, soft=64),
            standard_banner=empty_banner("standard", "Banner Padrão"),
            overall_luck_rating="Sem dados",
            banners=[],
        )

    all_pulls = database.get_gacha_pulls(clean_game, uid=target_uid, limit=50000)
    db_icons_map = _get_db_icons_map(clean_game)
    std_set = get_standard_5stars_set(clean_game)

    pulls_by_cat: Dict[str, List[Dict[str, Any]]] = {
        "character": [],
        "weapon": [],
        "standard": [],
        "beginner": [],
        "collab": [],
        "bangboo": [],
        "chronicled": [],
    }

    for p in all_pulls:
        cat = normalize_banner_category(clean_game, p.get("gacha_type", ""), p.get("banner_category", ""))
        pulls_by_cat.setdefault(cat, []).append(p)

    def process_banner(
        cat: str, display_name: str, hard_pity_cap: int = 90, soft_pity_start: int = 74
    ) -> BannerTrackerStats:
        items_sorted = sorted(
            pulls_by_cat.get(cat, []),
            key=lambda x: (str(x.get("time", "")), str(x.get("id", ""))),
        )
        current_pity = 0
        is_guaranteed = False
        five_stars: List[FiveStarRecord] = []
        four_stars_count = 0
        three_stars_count = 0

        for p in items_sorted:
            current_pity += 1
            rarity = int(p.get("rarity") or 3)
            name = str(p.get("item_name") or "Item Desconhecido")
            time_val = str(p.get("time") or "")
            itype = str(p.get("item_type") or "character")
            item_id = str(p.get("item_id") or "")

            if rarity == 5:
                is_std = normalize_lookup_key(name) in std_set
                if cat in ("character", "collab"):
                    if is_guaranteed:
                        is_win, is_rate_up, is_guaranteed = True, True, False
                    elif is_std:
                        is_win, is_rate_up, is_guaranteed = False, False, True
                    else:
                        is_win, is_rate_up, is_guaranteed = True, True, False
                elif cat == "bangboo":
                    is_win, is_rate_up = True, True
                elif cat == "weapon":
                    if is_guaranteed:
                        is_win, is_rate_up, is_guaranteed = True, True, False
                    elif is_std:
                        is_win, is_rate_up, is_guaranteed = False, False, True
                    else:
                        is_win, is_rate_up = True, True
                else:
                    is_win, is_rate_up = not is_std, not is_std

                icon_url = get_gacha_item_icon(
                    clean_game, name, itype, db_icons_map=db_icons_map, item_id=item_id, rarity=5
                )
                five_stars.append(
                    FiveStarRecord(
                        name=name,
                        rarity=5,
                        time=time_val,
                        pity=current_pity,
                        is_win_5050=is_win,
                        is_rate_up=is_rate_up,
                        banner_category=cat,
                        icon=icon_url,
                        item_type=itype,
                    )
                )
                current_pity = 0
            elif rarity == 4:
                four_stars_count += 1
            else:
                three_stars_count += 1

        five_stars_count = len(five_stars)
        avg_pity = round(sum(f.pity for f in five_stars) / five_stars_count, 1) if five_stars_count > 0 else 0.0
        wins = sum(1 for f in five_stars if f.is_win_5050)
        win_rate = round((wins / five_stars_count) * 100, 1) if five_stars_count > 0 else 100.0
        return BannerTrackerStats(
            banner_category=cat,
            display_name=display_name,
            current_pity=current_pity,
            is_guaranteed=is_guaranteed,
            total_pulls=len(items_sorted),
            five_stars_count=five_stars_count,
            four_stars_count=four_stars_count,
            three_stars_count=three_stars_count,
            avg_five_star_pity=avg_pity,
            win_5050_rate=win_rate,
            recent_five_stars=list(reversed(five_stars))[:15],
            next_soft_pity_in=max(0, soft_pity_start - current_pity),
            pulls_to_hard_pity=max(0, hard_pity_cap - current_pity),
            hard_pity_cap=hard_pity_cap,
            soft_pity_start=soft_pity_start,
        )

    configs = _banner_configs_for_game(clean_game)
    stats_map: Dict[str, BannerTrackerStats] = {}
    ordered_banners: List[BannerTrackerStats] = []
    for cat, label, hard, soft in configs:
        st = process_banner(cat, label, hard_pity_cap=hard, soft_pity_start=soft)
        stats_map[cat] = st
        if cat == "chronicled" and st.total_pulls == 0:
            continue
        ordered_banners.append(st)

    char_stats = stats_map.get("character") or process_banner("character", "Banner de Personagem")
    weapon_stats = stats_map.get("weapon") or process_banner("weapon", "Banner de Armas", 80, 64)
    standard_stats = stats_map.get("standard") or process_banner("standard", "Banner Padrão")

    if char_stats.five_stars_count >= 2:
        if char_stats.avg_five_star_pity <= 62:
            luck_rating = "Top 15% sorte"
        elif char_stats.avg_five_star_pity <= 72:
            luck_rating = "Acima da média"
        elif char_stats.avg_five_star_pity <= 77:
            luck_rating = "Na média"
        else:
            luck_rating = "Hard pity alto"
    else:
        luck_rating = "Dados iniciais"

    return GachaTrackerOverviewResponse(
        game_id=clean_game,
        uid=target_uid,
        character_banner=char_stats,
        weapon_banner=weapon_stats,
        standard_banner=standard_stats,
        beginner_banner=stats_map.get("beginner"),
        collab_banner=stats_map.get("collab"),
        bangboo_banner=stats_map.get("bangboo"),
        chronicled_banner=stats_map.get("chronicled"),
        banners=ordered_banners,
        total_pulls_all_banners=len(all_pulls),
        total_five_stars_all_banners=sum(b.five_stars_count for b in ordered_banners),
        overall_luck_rating=luck_rating,
    )


def get_gacha_tracker_summary(game_id: str, uid: Optional[str] = None) -> GachaSummaryResponse:
    """Entrega resumo analítico completo (KPIs, banners, 50/50 streaks, percentis, histograma, timeline)."""
    clean_game = (game_id or "hsr").lower().strip()
    available_uids = [GachaUidOption(**u) for u in database.list_gacha_uids(clean_game)]
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game)
    if not target_uid and available_uids:
        target_uid = available_uids[0].uid

    if not target_uid:
        return GachaSummaryResponse(
            game_id=clean_game,
            uid="",
            available_uids=available_uids,
            overall_luck_rating="Sem dados",
            banners=[],
        )

    all_pulls = database.get_gacha_pulls(clean_game, uid=target_uid, limit=100000)
    db_icons_map = _get_db_icons_map(clean_game)
    std_set = get_standard_5stars_set(clean_game)

    pulls_by_cat: Dict[str, List[Dict[str, Any]]] = {}
    monthly_map: Dict[str, Dict[str, int]] = {}
    for p in all_pulls:
        cat = normalize_banner_category(clean_game, p.get("gacha_type", ""), p.get("banner_category", ""))
        pulls_by_cat.setdefault(cat, []).append(p)
        t_str = str(p.get("time") or "")
        ym = t_str[:7] if len(t_str) >= 7 and t_str[4] == "-" else "0000-00"
        if ym != "0000-00":
            b = monthly_map.setdefault(ym, {"total": 0, "four_stars": 0, "five_stars": 0})
            b["total"] += 1
            r = int(p.get("rarity") or 3)
            if r == 5:
                b["five_stars"] += 1
            elif r == 4:
                b["four_stars"] += 1

    banner_summaries: List[GachaBannerSummary] = []
    global_5_pities: List[int] = []
    global_up_pities: List[int] = []
    global_4_pities: List[int] = []
    global_outcomes: List[str] = []
    global_wins = 0
    global_losses = 0
    global_cr_count = 0
    banner_windows: List[GachaBannerWindow] = []

    for cat, display_name, hard_cap, soft_start in _banner_configs_for_game(clean_game):
        items = sorted(
            pulls_by_cat.get(cat, []),
            key=lambda x: (str(x.get("time", "")), str(x.get("id", ""))),
        )
        pity_5 = 0
        pity_4 = 0
        is_guaranteed = False
        cr_count = 0
        five_pities: List[int] = []
        up_pities: List[int] = []
        four_pities: List[int] = []
        coinflip_outcomes: List[str] = []
        recent_5: List[FiveStarRecord] = []
        wins = 0
        losses = 0
        guaranteed_hits = 0
        four_count = 0
        three_count = 0

        for p in items:
            pity_5 += 1
            pity_4 += 1
            rarity = int(p.get("rarity") or 3)
            name = str(p.get("item_name") or "Item")
            itype = str(p.get("item_type") or "character")
            item_id = str(p.get("item_id") or "")
            time_val = str(p.get("time") or "")

            if rarity == 5:
                five_pities.append(pity_5)
                is_std = normalize_lookup_key(name) in std_set
                is_win_display = True
                is_rate_up = False
                if cat in ("character", "collab"):
                    if is_guaranteed:
                        outcome_lbl = "guaranteed"
                        is_win_display, is_rate_up, is_guaranteed = True, True, False
                        guaranteed_hits += 1
                        up_pities.append(pity_5)
                    elif is_std:
                        outcome_lbl = "loss"
                        is_win_display, is_rate_up, is_guaranteed = False, False, True
                        losses += 1
                        coinflip_outcomes.append("loss")
                        if clean_game == "genshin" and cat == "character":
                            cr_count = min(3, cr_count + 1)
                    else:
                        if clean_game == "genshin" and cat == "character" and cr_count >= 3:
                            outcome_lbl = "capturing_radiance"
                            cr_count = 0
                        else:
                            outcome_lbl = "win"
                            if clean_game == "genshin" and cat == "character" and cr_count > 0:
                                cr_count = max(0, cr_count - 1)
                        is_win_display, is_rate_up = True, True
                        wins += 1
                        coinflip_outcomes.append(outcome_lbl)
                        up_pities.append(pity_5)
                elif cat == "weapon":
                    if is_guaranteed:
                        is_win_display, is_rate_up, is_guaranteed = True, True, False
                        guaranteed_hits += 1
                        up_pities.append(pity_5)
                    elif is_std:
                        is_win_display, is_rate_up, is_guaranteed = False, False, True
                        losses += 1
                        coinflip_outcomes.append("loss")
                    else:
                        is_win_display, is_rate_up = True, True
                        wins += 1
                        coinflip_outcomes.append("win")
                        up_pities.append(pity_5)
                elif cat == "bangboo":
                    is_win_display, is_rate_up = True, True
                    up_pities.append(pity_5)
                else:
                    is_win_display = not is_std
                    is_rate_up = False

                icon_url = get_gacha_item_icon(
                    clean_game, name, itype, db_icons_map=db_icons_map, item_id=item_id, rarity=5
                )
                recent_5.append(
                    FiveStarRecord(
                        name=name,
                        rarity=5,
                        time=time_val,
                        pity=pity_5,
                        is_win_5050=is_win_display,
                        is_rate_up=is_rate_up,
                        banner_category=cat,
                        icon=icon_url,
                        item_type=itype,
                    )
                )
                pity_5 = 0
                pity_4 = 0
            elif rarity == 4:
                four_count += 1
                four_pities.append(pity_4)
                pity_4 = 0
            else:
                three_count += 1

        if cat == "chronicled" and not items:
            continue

        total_b = len(items)
        fives_b = len(five_pities)
        coinflips = wins + losses
        p_win_expected = 0.75 if cat == "weapon" else 0.5
        cur_st_type, cur_st_len, max_w_st, max_l_st = _compute_streaks(coinflip_outcomes)
        pity_luck_raw = compute_pity_luck_percentile(clean_game, cat, five_pities)
        win_luck_raw = compute_5050_luck_percentile(wins, coinflips, p_win=p_win_expected) if cat in ("character", "collab", "weapon") else None

        if cat in ("character", "collab"):
            global_wins += wins
            global_losses += losses
            global_outcomes.extend(coinflip_outcomes)
        if clean_game == "genshin" and cat == "character":
            global_cr_count = cr_count
        global_5_pities.extend(five_pities)
        global_up_pities.extend(up_pities)
        global_4_pities.extend(four_pities)

        if items:
            # Agrupa em janelas simples de 21 dias por banner para visão de gasto por ciclo
            win_start = str(items[0].get("time") or "")
            win_end = win_start
            win_pulls = 0
            win_5s: List[str] = []
            try:
                dt_start = datetime.fromisoformat(win_start[:19].replace(" ", "T"))
            except ValueError:
                dt_start = None
            for it in items:
                it_t = str(it.get("time") or "")
                try:
                    dt_cur = datetime.fromisoformat(it_t[:19].replace(" ", "T"))
                except ValueError:
                    dt_cur = None
                if dt_start and dt_cur and (dt_cur - dt_start).days > 21 and win_pulls > 0:
                    banner_windows.append(
                        GachaBannerWindow(
                            banner_category=cat,
                            label=f"{display_name} ({win_start[:10]})",
                            start_time=win_start,
                            end_time=win_end,
                            total_pulls=win_pulls,
                            five_stars=win_5s,
                        )
                    )
                    win_start = it_t
                    dt_start = dt_cur
                    win_pulls = 0
                    win_5s = []
                win_end = it_t
                win_pulls += 1
                if int(it.get("rarity") or 3) == 5:
                    win_5s.append(str(it.get("item_name") or ""))
            if win_pulls > 0:
                banner_windows.append(
                    GachaBannerWindow(
                        banner_category=cat,
                        label=f"{display_name} ({win_start[:10]})",
                        start_time=win_start,
                        end_time=win_end,
                        total_pulls=win_pulls,
                        five_stars=win_5s,
                    )
                )

        banner_summaries.append(
            GachaBannerSummary(
                banner_category=cat,
                display_name=display_name,
                current_pity=pity_5,
                current_4star_pity=pity_4,
                is_guaranteed=is_guaranteed,
                total_pulls=total_b,
                currency_spent=total_b * 160,
                first_pull_time=str(items[0].get("time") or "") if items else None,
                last_pull_time=str(items[-1].get("time") or "") if items else None,
                five_stars_count=fives_b,
                four_stars_count=four_count,
                three_stars_count=three_count,
                avg_five_star_pity=round(sum(five_pities) / fives_b, 1) if fives_b else 0.0,
                avg_up_five_star_pity=round(sum(up_pities) / len(up_pities), 1) if up_pities else 0.0,
                avg_four_star_pity=round(sum(four_pities) / len(four_pities), 1) if four_pities else 0.0,
                five_star_rate=round((fives_b / total_b) * 100.0, 2) if total_b else 0.0,
                four_star_rate=round((four_count / total_b) * 100.0, 2) if total_b else 0.0,
                win_5050_count=wins,
                loss_5050_count=losses,
                guaranteed_5_count=guaranteed_hits,
                win_5050_rate=round((wins / coinflips) * 100.0, 1) if coinflips else (100.0 if fives_b else 0.0),
                current_streak_type=cur_st_type,
                current_streak_count=cur_st_len,
                max_win_streak=max_w_st,
                max_loss_streak=max_l_st,
                capturing_radiance_count=cr_count if (clean_game == "genshin" and cat == "character") else 0,
                recent_five_stars=list(reversed(recent_5))[:15],
                next_soft_pity_in=max(0, soft_start - pity_5),
                pulls_to_hard_pity=max(0, hard_cap - pity_5),
                hard_pity_cap=hard_cap,
                soft_pity_start=soft_start,
                pity_luck=GachaLuckPercentileInfo(**pity_luck_raw) if pity_luck_raw else None,
                win_luck=GachaLuckPercentileInfo(**win_luck_raw) if win_luck_raw else None,
                pity_histogram=_build_pity_histogram(five_pities, hard_cap),
            )
        )

    total_all = len(all_pulls)
    fives_all = sum(1 for p in all_pulls if int(p.get("rarity") or 3) == 5)
    fours_all = sum(1 for p in all_pulls if int(p.get("rarity") or 3) == 4)
    threes_all = total_all - fives_all - fours_all
    global_cf = global_wins + global_losses
    g_cur_type, g_cur_len, g_max_w, g_max_l = _compute_streaks(global_outcomes)

    char_pities_for_pct = [f.pity for b in banner_summaries if b.banner_category == "character" for f in b.recent_five_stars]
    global_pity_luck = compute_pity_luck_percentile(
        clean_game,
        "character",
        [int(p) for p in global_5_pities] if global_5_pities else char_pities_for_pct,
    )
    global_win_luck = compute_5050_luck_percentile(global_wins, global_cf, p_win=0.5)

    overall_label = (
        global_pity_luck["label_pt"]
        if global_pity_luck
        else ("Dados iniciais" if total_all > 0 else "Sem dados")
    )

    monthly_timeline = [
        GachaMonthlyBucket(month=ym, total=vals["total"], four_stars=vals["four_stars"], five_stars=vals["five_stars"])
        for ym, vals in sorted(monthly_map.items())
    ][-24:]

    return GachaSummaryResponse(
        game_id=clean_game,
        uid=target_uid,
        available_uids=available_uids,
        total_pulls=total_all,
        total_currency_spent=total_all * 160,
        five_stars_count=fives_all,
        four_stars_count=fours_all,
        three_stars_count=threes_all,
        first_pull_time=str(all_pulls[0].get("time") or "") if all_pulls else None,
        last_pull_time=str(all_pulls[-1].get("time") or "") if all_pulls else None,
        avg_five_star_pity=round(sum(global_5_pities) / len(global_5_pities), 1) if global_5_pities else 0.0,
        avg_up_five_star_pity=round(sum(global_up_pities) / len(global_up_pities), 1) if global_up_pities else 0.0,
        avg_four_star_pity=round(sum(global_4_pities) / len(global_4_pities), 1) if global_4_pities else 0.0,
        five_star_rate=round((fives_all / total_all) * 100.0, 2) if total_all else 0.0,
        four_star_rate=round((fours_all / total_all) * 100.0, 2) if total_all else 0.0,
        win_5050_count=global_wins,
        loss_5050_count=global_losses,
        win_5050_rate=round((global_wins / global_cf) * 100.0, 1) if global_cf else 0.0,
        current_streak_type=g_cur_type,
        current_streak_count=g_cur_len,
        max_win_streak=g_max_w,
        max_loss_streak=g_max_l,
        capturing_radiance_count=global_cr_count,
        overall_luck_rating=overall_label,
        pity_luck=GachaLuckPercentileInfo(**global_pity_luck) if global_pity_luck else None,
        win_luck=GachaLuckPercentileInfo(**global_win_luck) if global_win_luck else None,
        banners=banner_summaries,
        pity_histogram=_build_pity_histogram(global_5_pities, 90),
        monthly_timeline=monthly_timeline,
        banner_windows=list(reversed(banner_windows))[:20],
    )


def get_gacha_pulls_paginated_response(
    game_id: str,
    uid: Optional[str] = None,
    gacha_type: Optional[str] = None,
    banner_category: Optional[str] = None,
    rarities: Optional[str] = None,
    item_type: Optional[str] = None,
    outcome: Optional[str] = None,
    pity_band: Optional[str] = None,
    q: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 50,
) -> GachaPullsPageResponse:
    """Listagem paginada direto no SQLite enriquecida com icon_url e splash_url (inclui 3★)."""
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game)
    if not target_uid:
        return GachaPullsPageResponse(game_id=clean_game, uid="", page=1, page_size=page_size, total_pulls=0, total_pages=1)

    rarity_list: Optional[List[int]] = None
    if rarities and rarities.strip():
        parsed_r = [int(tok.strip()) for tok in rarities.split(",") if tok.strip().isdigit()]
        if parsed_r:
            rarity_list = parsed_r

    safe_size = max(1, min(int(page_size or 50), 200))
    safe_page = max(1, int(page or 1))
    rows, total = database.get_gacha_pulls_paginated(
        game_id=clean_game,
        uid=target_uid,
        gacha_type=gacha_type,
        banner_category=banner_category,
        rarities=rarity_list,
        item_type=item_type,
        outcome=outcome,
        pity_band=pity_band,
        q=q,
        sort=sort,
        page=safe_page,
        page_size=safe_size,
    )

    # Fallback para registros antigos que ainda não passaram por recompute_gacha_pull_metrics
    if rows and any(r.get("pull_index") is None for r in rows):
        database.recompute_gacha_pull_metrics(clean_game, target_uid, get_standard_5stars_set(clean_game))
        rows, total = database.get_gacha_pulls_paginated(
            game_id=clean_game,
            uid=target_uid,
            gacha_type=gacha_type,
            banner_category=banner_category,
            rarities=rarity_list,
            item_type=item_type,
            outcome=outcome,
            pity_band=pity_band,
            q=q,
            sort=sort,
            page=safe_page,
            page_size=safe_size,
        )

    db_icons_map = _get_db_icons_map(clean_game)
    items: List[GachaDetailedPullItem] = []
    for r in rows:
        name = str(r.get("item_name") or "Item")
        itype = str(r.get("item_type") or "character")
        item_id = str(r.get("item_id") or "")
        rar = int(r.get("rarity") or 3)
        icon_url, splash_url = get_gacha_item_media(
            clean_game, name, itype, item_id=item_id, rarity=rar, db_icons_map=db_icons_map
        )
        items.append(
            GachaDetailedPullItem(
                id=str(r.get("id") or ""),
                pull_index=int(r.get("pull_index") or 0),
                time=str(r.get("time") or ""),
                name=name,
                item_id=item_id,
                item_type=itype,
                rarity=rar,
                gacha_type=str(r.get("gacha_type") or ""),
                banner_category=str(r.get("banner_category") or "character"),
                pity=int(r.get("pity_count") or 1),
                pity_4star=int(r.get("pity_4star") or 1),
                outcome=str(r.get("outcome") or "none"),
                is_up=bool(r.get("is_up")),
                icon_url=icon_url,
                splash_url=splash_url,
            )
        )

    total_pages = max(1, (total + safe_size - 1) // safe_size)
    return GachaPullsPageResponse(
        game_id=clean_game,
        uid=target_uid,
        page=safe_page,
        page_size=safe_size,
        total_pulls=total,
        total_pages=total_pages,
        pulls=items,
    )


def get_gacha_collection_response(
    game_id: str,
    uid: Optional[str] = None,
    rarities: Optional[str] = None,
    item_type: Optional[str] = None,
    q: Optional[str] = None,
) -> GachaCollectionResponse:
    """Agrupa cópias obtidas no histórico (personagens, armas/cones/motores 3★-5★ e Bangboos)."""
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game)
    if not target_uid:
        return GachaCollectionResponse(game_id=clean_game, uid="")

    rarity_list: Optional[List[int]] = None
    if rarities and rarities.strip():
        parsed_r = [int(tok.strip()) for tok in rarities.split(",") if tok.strip().isdigit()]
        if parsed_r:
            rarity_list = parsed_r

    rows = database.get_gacha_collection_aggregated(
        game_id=clean_game,
        uid=target_uid,
        rarities=rarity_list,
        item_type=item_type,
        q=q,
    )
    db_icons_map = _get_db_icons_map(clean_game)
    char_prefix = {"genshin": "C", "hsr": "E", "zzz": "M"}.get(clean_game, "C")
    weap_prefix = {"genshin": "R", "hsr": "S", "zzz": "W"}.get(clean_game, "R")

    items: List[GachaCollectionItem] = []
    u_chars = 0
    u_weaps = 0
    u_boos = 0

    for r in rows:
        name = str(r.get("item_name") or "Item")
        item_id = str(r.get("item_id") or "")
        itype = str(r.get("item_type") or "weapon")
        rar = int(r.get("rarity") or 3)
        cnt = int(r.get("count") or 1)
        if itype == "character":
            u_chars += 1
            rank_label = f"{char_prefix}{max(0, cnt - 1)}" if cnt <= 7 else f"x{cnt}"
        elif itype == "bangboo":
            u_boos += 1
            rank_label = f"x{cnt}"
        else:
            u_weaps += 1
            rank_label = f"{weap_prefix}{cnt}" if cnt <= 5 and rar >= 4 else f"x{cnt}"

        icon_url, splash_url = get_gacha_item_media(
            clean_game, name, itype, item_id=item_id, rarity=rar, db_icons_map=db_icons_map
        )
        items.append(
            GachaCollectionItem(
                item_name=name,
                item_id=item_id,
                item_type=itype,
                rarity=rar,
                count=cnt,
                rank_label=rank_label,
                first_time=str(r.get("first_time") or ""),
                last_time=str(r.get("last_time") or ""),
                icon_url=icon_url,
                splash_url=splash_url,
            )
        )

    return GachaCollectionResponse(
        game_id=clean_game,
        uid=target_uid,
        total_unique_items=len(items),
        unique_characters=u_chars,
        unique_weapons=u_weaps,
        unique_bangboos=u_boos,
        items=items,
    )


def get_gacha_pulls_history_detailed(
    game_id: str,
    uid: Optional[str] = None,
    banner_category: Optional[str] = None,
    rarity: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
) -> GachaHistoryListResponse:
    """Mantém compatibilidade com o endpoint legado GET /api/gacha/tracker/history/{game_id}."""
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game)
    if not target_uid:
        return GachaHistoryListResponse(game_id=clean_game, uid="", total_pulls=0, pulls=[])

    rows, total_count = database.get_gacha_pulls_filtered(
        game_id=clean_game,
        uid=target_uid,
        banner_category=banner_category,
        rarity=rarity,
        order_desc=True,
        limit=limit,
        offset=offset,
    )
    db_icons_map = _get_db_icons_map(clean_game)
    pull_items: List[GachaPullItem] = []
    for r in rows:
        name = str(r.get("item_name") or "Item Desconhecido")
        itype = str(r.get("item_type") or "character")
        rar = int(r.get("rarity") or 3)
        icon_url = get_gacha_item_icon(
            clean_game, name, itype, db_icons_map=db_icons_map, item_id=str(r.get("item_id") or ""), rarity=rar
        )
        pity_val = r.get("pity_count")
        pull_items.append(
            GachaPullItem(
                id=str(r.get("id") or ""),
                time=str(r.get("time") or ""),
                name=name,
                item_type=itype,
                rarity=rar,
                gacha_type=str(r.get("gacha_type") or ""),
                banner_category=str(r.get("banner_category") or "character"),
                pity=int(pity_val) if pity_val is not None else 1,
                icon=icon_url,
            )
        )

    return GachaHistoryListResponse(
        game_id=clean_game,
        uid=target_uid,
        total_pulls=total_count,
        pulls=pull_items,
    )


# ==========================================================================
# IMPORTAÇÃO MULTI-FORMATO (UIGF v4/v3/v2, SRGF, Paimon.moe, StarDB, RNG.moe, CSV)
# ==========================================================================


def _invalidate_analytics_cache_safe(game_id: Optional[str] = None) -> None:
    """Invalida o cache de analytics/cruzamentos de forma segura após mutações no histórico."""
    try:
        from services.gacha_analytics_service import invalidate_gacha_analytics_cache

        invalidate_gacha_analytics_cache(game_id)
    except Exception:
        pass


def _detect_zzz_rank_scale(pulls_list: List[Dict[str, Any]]) -> str:
    """
    Detecta se a lista de pulls do ZZZ usa a escala nativa UIGF/API ('2'=B/3★, '3'=A/4★, '4'=S/5★)
    ou a escala já normalizada ('3'/'4'/'5').
    """
    vals: Set[str] = set()
    for p in pulls_list:
        if not isinstance(p, dict):
            continue
        raw = str(p.get("rarity") if p.get("rarity") is not None else (p.get("rank_type") if p.get("rank_type") is not None else (p.get("rank") or ""))).strip().upper()
        if raw in ("2", "3", "4", "5"):
            vals.add(raw)
    if "5" in vals and "2" not in vals:
        return "345"
    return "234"


_ZZZ_GACHA_TYPE_CANON = {
    "1001": "1",
    "2001": "2",
    "3001": "3",
    "5001": "5",
}


def _normalize_pull_dict(
    clean_game: str,
    target_uid: str,
    p: Dict[str, Any],
    fallback_gacha_type: str = "301",
    fallback_cat: str = "",
    zzz_rank_scale: str = "234",
    catalog_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
    catalog_by_name: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    if not isinstance(p, dict):
        return None

    # No Genshin (UIGF v2/v3/v4), uigf_gacha_type unifica 400 -> 301 corretamente
    if clean_game == "genshin":
        gacha_type = str(
            p.get("uigf_gacha_type") or p.get("gacha_type") or p.get("gacha_id") or p.get("banner") or fallback_gacha_type
        ).strip()
        if gacha_type == "400":
            gacha_type = "301"
    elif clean_game == "zzz":
        gacha_type = str(
            p.get("gacha_type") or p.get("uigf_gacha_type") or p.get("gacha_id") or p.get("banner") or fallback_gacha_type
        ).strip()
        gacha_type = _ZZZ_GACHA_TYPE_CANON.get(gacha_type, gacha_type)
    else:
        gacha_type = str(
            p.get("gacha_type") or p.get("uigf_gacha_type") or p.get("gacha_id") or p.get("banner") or fallback_gacha_type
        ).strip()

    if not gacha_type or gacha_type == "default":
        gacha_type = {"genshin": "301", "hsr": "11", "zzz": "2"}.get(clean_game, "301")

    cat = normalize_banner_category(clean_game, gacha_type, str(p.get("banner_category") or fallback_cat or ""))

    item_id = str(p.get("item_id") or "").strip()
    raw_name = str(p.get("name") or p.get("item_name") or p.get("item") or "").strip()

    # Resolução via catálogo local (crucial para UIGF v4 que pode omitir `name`/`rank_type`)
    cat_entry: Optional[Dict[str, Any]] = None
    if catalog_by_id and item_id:
        cat_entry = catalog_by_id.get(item_id)
    if cat_entry is None and catalog_by_name and raw_name:
        cat_entry = catalog_by_name.get(normalize_lookup_key(raw_name))

    if raw_name:
        name = raw_name
    elif cat_entry:
        name = str(cat_entry.get("name_pt") or cat_entry.get("name_en") or "").strip()
    else:
        name = ""

    if not name:
        if item_id:
            name = f"Item {item_id}"
        else:
            return None

    # Se não tinha item_id mas catálogo encontrou por nome, enriquece item_id
    if not item_id and cat_entry and cat_entry.get("item_id"):
        item_id = str(cat_entry["item_id"]).strip()

    rank_raw = str(
        p.get("rarity") if p.get("rarity") is not None else (p.get("rank_type") if p.get("rank_type") is not None else (p.get("rank") or ""))
    ).strip()
    if not rank_raw:
        if cat_entry and cat_entry.get("rarity"):
            rarity = max(3, min(5, int(cat_entry["rarity"])))
        else:
            rarity = 3
    elif rank_raw.upper() == "S":
        rarity = 5
    elif rank_raw.upper() == "A":
        rarity = 4
    elif rank_raw.upper() == "B":
        rarity = 3
    elif clean_game == "zzz":
        if zzz_rank_scale == "234" and rank_raw in ("2", "3", "4"):
            rarity = {"4": 5, "3": 4, "2": 3}[rank_raw]
        elif rank_raw.isdigit():
            rarity = max(3, min(5, int(rank_raw)))
        elif cat_entry and cat_entry.get("rarity"):
            rarity = max(3, min(5, int(cat_entry["rarity"])))
        else:
            rarity = 3
    else:
        rarity = max(3, min(5, int(rank_raw))) if rank_raw.isdigit() else 3

    time_val = str(p.get("time") or p.get("datetime") or p.get("date") or datetime.now().isoformat()).strip()
    raw_id = str(p.get("id") or "").strip()
    pull_id = f"{clean_game}_{target_uid}_{gacha_type}_{raw_id}" if raw_id else ""

    raw_item_type = str(p.get("item_type") or p.get("type") or "").lower()
    if "bangboo" in raw_item_type or cat == "bangboo":
        item_type = "bangboo"
    elif any(c in raw_item_type for c in ("char", "personag", "agent", "agente")):
        item_type = "character"
    elif any(w in raw_item_type for w in ("weapon", "arma", "cone", "w-engine", "engine", "motor")):
        item_type = "weapon"
    elif cat_entry and cat_entry.get("item_type"):
        item_type = str(cat_entry["item_type"]).lower()
    else:
        item_type = (
            "character"
            if rarity >= 4
            and not any(k in name.lower() for k in ("espada", "lança", "cone", "arco", "motor", "amplificador", "w-engine"))
            else "weapon"
        )

    return {
        "id": pull_id,
        "uid": target_uid,
        "game_id": clean_game,
        "gacha_type": gacha_type,
        "banner_category": cat,
        "item_id": item_id,
        "item_name": name,
        "item_type": item_type,
        "rarity": rarity,
        "time": time_val,
    }


def _parse_csv_pulls(game_id: str, csv_text: str, uid: Optional[str] = None) -> Tuple[str, List[Dict[str, Any]]]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    target_uid = uid or database.get_active_uid(game_id) or "default_uid"
    rows_raw = list(reader)
    by_id, by_name, _ = _get_catalog_indices(game_id)
    zzz_scale = _detect_zzz_rank_scale(
        [{"rarity": str(r.get("rarity") or r.get("rank_type") or r.get("rank") or "")} for r in rows_raw]
    )
    out: List[Dict[str, Any]] = []
    for row in rows_raw:
        low = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
        r_uid = low.get("uid") or target_uid
        if r_uid and not uid:
            target_uid = r_uid
        rec = _normalize_pull_dict(
            game_id,
            target_uid,
            {
                "id": low.get("id") or low.get("pull_id") or "",
                "name": low.get("name") or low.get("item") or low.get("item_name") or "",
                "item_type": low.get("item_type") or low.get("type") or "",
                "rarity": low.get("rarity") or low.get("rank_type") or low.get("rank") or "",
                "gacha_type": low.get("gacha_type") or low.get("banner") or low.get("banner_category") or "",
                "banner_category": low.get("banner_category") or low.get("banner") or "",
                "time": low.get("time") or low.get("date") or low.get("datetime") or "",
                "item_id": low.get("item_id") or "",
            },
            fallback_gacha_type={"genshin": "301", "hsr": "11", "zzz": "2"}.get(game_id, "301"),
            zzz_rank_scale=zzz_scale,
            catalog_by_id=by_id,
            catalog_by_name=by_name,
        )
        if rec:
            out.append(rec)
    return target_uid, out


def _parse_paimon_moe_dict(raw_data: Dict[str, Any]) -> Tuple[Optional[str], List[Tuple[str, str, Dict[str, Any]]]]:
    key_map = {
        "wish-counter-character-event": ("301", "character"),
        "wish-counter-weapon-event": ("302", "weapon"),
        "wish-counter-standard": ("200", "standard"),
        "wish-counter-beginners": ("100", "beginner"),
        "wish-counter-chronicled": ("500", "chronicled"),
    }
    found: List[Tuple[str, str, Dict[str, Any]]] = []
    for k, (gt, cat) in key_map.items():
        block = raw_data.get(k)
        if isinstance(block, dict) and isinstance(block.get("pulls"), list):
            for p in block["pulls"]:
                if isinstance(p, dict):
                    found.append((gt, cat, p))
        elif isinstance(block, list):
            for p in block:
                if isinstance(p, dict):
                    found.append((gt, cat, p))
    uid_guess = str(raw_data.get("uid") or "").strip() or None
    return uid_guess, found


def import_gacha_log_data(
    game_id: str,
    raw_data: Any,
    uid: Optional[str] = None,
    csv_text: Optional[str] = None,
) -> ImportGachaResponse:
    """
    Importa histórico de gacha com detecção automática de formato:
    UIGF v4.x, UIGF v3.0/v2.x, SRGF v1.0, Paimon.moe, StarDB/SRS, RNG.moe e CSV.
    """
    clean_game = (game_id or "all").lower().strip()

    # 0. CSV direto
    if csv_text or isinstance(raw_data, str):
        csv_body = csv_text if csv_text else str(raw_data)
        target_game = "hsr" if clean_game == "all" else clean_game
        target_uid, pulls_to_save = _parse_csv_pulls(target_game, csv_body, uid=uid)
        if not pulls_to_save:
            raise ValueError("Nenhum pull válido encontrado no CSV.")
        inserted, ignored = database.save_gacha_pulls(target_game, target_uid, pulls_to_save)
        database.recompute_gacha_pull_metrics(target_game, target_uid, get_standard_5stars_set(target_game))
        database.set_active_account(target_game, target_uid)
        _invalidate_analytics_cache_safe(target_game)
        return ImportGachaResponse(
            success=True,
            game_id=target_game,
            uid=target_uid,
            total_imported=inserted,
            total_duplicates=ignored,
            detected_format="csv",
            message=f"CSV importado: {inserted} novos, {ignored} duplicados.",
        )

    # 1. UIGF v4.x multi-jogo (chaves hk4e / hkrpg / nap)
    if isinstance(raw_data, dict) and any(k in raw_data for k in UIGF_GAME_KEY_MAP):
        present_keys = [k for k in UIGF_GAME_KEY_MAP if k in raw_data]
        present_labels = [f"{UIGF_GAME_KEY_MAP[k].upper()} ({k})" for k in present_keys]

        if clean_game in GAME_TO_UIGF_KEY:
            expected_key = GAME_TO_UIGF_KEY[clean_game]
            if expected_key not in raw_data:
                raise ValueError(
                    f"Este arquivo UIGF v4 contém dados de {', '.join(present_labels)}, "
                    f"mas não possui registros de {clean_game.upper()} ({expected_key}). "
                    f"Troque o jogo no topo para importar."
                )
            keys_to_import = [expected_key]
            other_labels = [f"{UIGF_GAME_KEY_MAP[k].upper()}" for k in present_keys if k != expected_key]
        else:
            keys_to_import = present_keys
            other_labels = []

        total_inserted_all = 0
        total_ignored_all = 0
        total_parsed_all = 0
        game_summaries: List[str] = []
        last_uid = uid

        for uigf_key in keys_to_import:
            target_game = UIGF_GAME_KEY_MAP[uigf_key]
            by_id, by_name, std_set = _get_catalog_indices(target_game)
            fallback_gt = {"genshin": "301", "hsr": "11", "zzz": "2"}.get(target_game, "301")
            game_data = raw_data[uigf_key]
            entries = game_data if isinstance(game_data, list) else [game_data]
            touched_game = False

            for acc in entries:
                if not isinstance(acc, dict):
                    continue
                acc_uid = str(acc.get("uid") or uid or "").strip() or database.get_active_uid(target_game) or "default_uid"
                pulls_list = acc.get("list") or acc.get("pulls") or []
                if not isinstance(pulls_list, list) or not pulls_list:
                    continue
                zzz_scale = _detect_zzz_rank_scale(pulls_list) if target_game == "zzz" else "345"
                to_save = [
                    rec
                    for p in pulls_list
                    if (
                        rec := _normalize_pull_dict(
                            target_game,
                            acc_uid,
                            p,
                            fallback_gacha_type=fallback_gt,
                            zzz_rank_scale=zzz_scale,
                            catalog_by_id=by_id,
                            catalog_by_name=by_name,
                        )
                    )
                ]
                if not to_save:
                    continue
                last_uid = acc_uid
                total_parsed_all += len(to_save)
                inserted, ignored = database.save_gacha_pulls(target_game, acc_uid, to_save)
                database.recompute_gacha_pull_metrics(target_game, acc_uid, std_set)
                database.set_active_account(target_game, acc_uid)
                touched_game = True
                total_inserted_all += inserted
                total_ignored_all += ignored
                game_summaries.append(f"{target_game.upper()} ({acc_uid}): +{inserted}/{ignored} dup")

            if touched_game:
                _invalidate_analytics_cache_safe(target_game)

        if total_parsed_all == 0:
            if clean_game in GAME_TO_UIGF_KEY:
                expected_key = GAME_TO_UIGF_KEY[clean_game]
                raise ValueError(
                    f"Arquivo UIGF v4 não possui pulls válidos para {clean_game.upper()} ({expected_key}). "
                    f"Seções presentes: {', '.join(present_labels)}."
                )
            raise ValueError("Nenhum pull válido encontrado neste arquivo UIGF v4.")

        other_note = f" (Outros jogos ignorados neste import: {', '.join(other_labels)}.)" if other_labels else ""
        return ImportGachaResponse(
            success=True,
            game_id=clean_game,
            uid=str(last_uid or "multi_uid"),
            total_imported=total_inserted_all,
            total_duplicates=total_ignored_all,
            detected_format="uigf_v4",
            message=(
                f"UIGF v4 importado: {total_inserted_all} novos ({total_ignored_all} duplicados). "
                + "; ".join(game_summaries)
                + other_note
            ),
        )

    # 2. Paimon.moe
    if isinstance(raw_data, dict) and any(k.startswith("wish-counter-") for k in raw_data.keys()):
        if clean_game not in ("all", "genshin"):
            raise ValueError("Arquivo Paimon.moe pertence ao Genshin Impact. Troque o jogo no topo para importar.")
        target_game = "genshin"
        by_id, by_name, std_set = _get_catalog_indices(target_game)
        uid_guess, entries = _parse_paimon_moe_dict(raw_data)
        target_uid = uid or uid_guess or database.get_active_uid(target_game) or "default_uid"
        to_save = [
            rec
            for gt, cat, p in entries
            if (
                rec := _normalize_pull_dict(
                    target_game,
                    target_uid,
                    p,
                    fallback_gacha_type=gt,
                    fallback_cat=cat,
                    catalog_by_id=by_id,
                    catalog_by_name=by_name,
                )
            )
        ]
        if not to_save:
            raise ValueError("Nenhum pull válido encontrado no arquivo Paimon.moe.")
        inserted, ignored = database.save_gacha_pulls(target_game, target_uid, to_save)
        database.recompute_gacha_pull_metrics(target_game, target_uid, std_set)
        database.set_active_account(target_game, target_uid)
        _invalidate_analytics_cache_safe(target_game)
        return ImportGachaResponse(
            success=True,
            game_id=target_game,
            uid=target_uid,
            total_imported=inserted,
            total_duplicates=ignored,
            detected_format="paimon_moe",
            message=f"Paimon.moe importado: {inserted} novos ({ignored} duplicados).",
        )

    # 3. RNG.moe (profiles / signals)
    if isinstance(raw_data, dict) and ("signals" in raw_data or "profiles" in raw_data):
        if clean_game not in ("all", "zzz"):
            raise ValueError("Arquivo RNG.moe pertence ao Zenless Zone Zero (ZZZ). Troque o jogo no topo para importar.")
        target_game = "zzz"
        by_id, by_name, std_set = _get_catalog_indices(target_game)
        raw_signals: List[Dict[str, Any]] = []
        uid_guess = uid
        if isinstance(raw_data.get("signals"), list):
            raw_signals = raw_data["signals"]
        elif isinstance(raw_data.get("profiles"), dict):
            for p_uid, prof in raw_data["profiles"].items():
                if not uid_guess:
                    uid_guess = str(p_uid)
                if isinstance(prof, dict):
                    for key in ("signals", "pulls", "list"):
                        if isinstance(prof.get(key), list):
                            raw_signals.extend(prof[key])
        target_uid = uid_guess or database.get_active_uid(target_game) or "default_uid"
        zzz_scale = _detect_zzz_rank_scale(raw_signals)
        to_save = [
            rec
            for p in raw_signals
            if (
                rec := _normalize_pull_dict(
                    target_game,
                    target_uid,
                    p,
                    fallback_gacha_type="2",
                    zzz_rank_scale=zzz_scale,
                    catalog_by_id=by_id,
                    catalog_by_name=by_name,
                )
            )
        ]
        if not to_save:
            raise ValueError("Nenhum pull válido encontrado no arquivo RNG.moe.")
        inserted, ignored = database.save_gacha_pulls(target_game, target_uid, to_save)
        database.recompute_gacha_pull_metrics(target_game, target_uid, std_set)
        database.set_active_account(target_game, target_uid)
        _invalidate_analytics_cache_safe(target_game)
        return ImportGachaResponse(
            success=True,
            game_id=target_game,
            uid=target_uid,
            total_imported=inserted,
            total_duplicates=ignored,
            detected_format="rng_moe",
            message=f"RNG.moe importado: {inserted} novos ({ignored} duplicados).",
        )

    # 4. UIGF v2/v3, SRGF v1, StarDB/SRS (`warps`) ou lista plana
    detected_fmt = "json_list"
    target_uid = uid
    raw_list: List[Dict[str, Any]] = []
    info_block: Dict[str, Any] = {}

    if isinstance(raw_data, dict):
        info_block = raw_data.get("info") if isinstance(raw_data.get("info"), dict) else {}
        if info_block.get("srgf_version"):
            detected_fmt = "srgf_v1"
            if clean_game not in ("all", "hsr"):
                raise ValueError("Arquivo SRGF v1 pertence ao Honkai: Star Rail (HSR). Troque o jogo no topo para importar.")
            clean_game = "hsr"
        elif info_block.get("uigf_version") or info_block.get("version"):
            detected_fmt = "uigf_v2_v3"
        elif "warps" in raw_data:
            detected_fmt = "stardb_srs"
        if not target_uid and info_block.get("uid"):
            target_uid = str(info_block["uid"]).strip()

        info_game = str(info_block.get("game_id") or "").strip().lower()
        if clean_game == "all" and info_game in ("genshin", "hsr", "zzz"):
            clean_game = info_game

        if isinstance(raw_data.get("list"), list):
            raw_list = raw_data["list"]
        elif isinstance(raw_data.get("warps"), list):
            raw_list = raw_data["warps"]
            if clean_game == "all":
                clean_game = "hsr"
        elif isinstance(raw_data.get("pulls"), list):
            raw_list = raw_data["pulls"]
        elif isinstance(raw_data.get("data"), dict) and isinstance(raw_data["data"].get("list"), list):
            raw_list = raw_data["data"]["list"]
    elif isinstance(raw_data, list):
        raw_list = raw_data

    # Checa compatibilidade de UIGF v2/v3 legado (tipicamente Genshin Impact)
    if detected_fmt == "uigf_v2_v3":
        info_game = str(info_block.get("game_id") or "").strip().lower()
        if clean_game == "all":
            clean_game = info_game if info_game in ("genshin", "hsr", "zzz") else "genshin"
        elif clean_game != "genshin" and info_game != clean_game:
            genshin_gts = {"100", "200", "301", "302", "400", "500"}
            has_genshin_gt = any(
                isinstance(it, dict)
                and str(it.get("uigf_gacha_type") or it.get("gacha_type") or "").strip() in genshin_gts
                for it in raw_list[:25]
            )
            if has_genshin_gt or not info_game:
                raise ValueError(
                    "Arquivo UIGF v2/v3 legado pertence ao Genshin Impact. Troque o jogo no topo para importar."
                )

    if not clean_game or clean_game == "all":
        clean_game = "hsr"
    if not target_uid:
        for item in raw_list:
            if isinstance(item, dict) and item.get("uid"):
                target_uid = str(item["uid"]).strip()
                break
    if not target_uid:
        target_uid = database.get_active_uid(clean_game) or "default_uid"

    by_id, by_name, std_set = _get_catalog_indices(clean_game)
    fallback_gt = {"genshin": "301", "hsr": "11", "zzz": "2"}.get(clean_game, "301")
    zzz_scale = _detect_zzz_rank_scale(raw_list) if clean_game == "zzz" else "345"

    pulls_to_save = [
        rec
        for p in raw_list
        if (
            rec := _normalize_pull_dict(
                clean_game,
                target_uid,
                p,
                fallback_gacha_type=fallback_gt,
                zzz_rank_scale=zzz_scale,
                catalog_by_id=by_id,
                catalog_by_name=by_name,
            )
        )
    ]
    if not pulls_to_save:
        raise ValueError("Nenhum pull válido encontrado no arquivo para o jogo selecionado.")

    inserted, ignored = database.save_gacha_pulls(clean_game, target_uid, pulls_to_save)
    database.recompute_gacha_pull_metrics(clean_game, target_uid, std_set)
    database.set_active_account(clean_game, target_uid)
    _invalidate_analytics_cache_safe(clean_game)

    return ImportGachaResponse(
        success=True,
        game_id=clean_game,
        uid=target_uid,
        total_imported=inserted,
        total_duplicates=ignored,
        detected_format=detected_fmt,
        message=f"{inserted} novos tiros importados com sucesso! ({ignored} duplicados ignorados).",
    )


def export_gacha_log_uigf(game_id: str, uid: Optional[str] = None, fmt: str = "uigf2") -> Dict[str, Any]:
    """Exporta o histórico em UIGF v2.4 (default retrocompatível), UIGF v4.0 ou SRGF v1.0."""
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game) or "000000000"
    pulls = database.get_gacha_pulls(clean_game, uid=target_uid, limit=100000)

    def _clean_item(p: Dict[str, Any]) -> Dict[str, Any]:
        pid = str(p.get("id", ""))
        prefix = f"{clean_game}_{target_uid}_{p.get('gacha_type', '')}_"
        clean_pid = pid[len(prefix) :] if pid.startswith(prefix) else pid
        itype = p.get("item_type", "weapon")
        item_type_lbl = "Personagem" if itype == "character" else ("Bangboo" if itype == "bangboo" else "Arma")
        return {
            "id": clean_pid,
            "uid": p.get("uid", target_uid),
            "gacha_type": p.get("gacha_type", "301"),
            "item_id": p.get("item_id", ""),
            "name": p.get("item_name", ""),
            "item_type": item_type_lbl,
            "rank_type": str(p.get("rarity", 3)),
            "time": p.get("time", ""),
        }

    items = [_clean_item(p) for p in pulls]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    fmt_clean = (fmt or "uigf2").lower().strip()

    if fmt_clean in ("uigf4", "v4"):
        key = GAME_TO_UIGF_KEY.get(clean_game, "hkrpg")
        return {
            "info": {
                "export_timestamp": int(time.time()),
                "export_app": "Cabeca_de_Droid",
                "export_app_version": "v6.1",
                "version": "v4.0",
            },
            key: [{"uid": target_uid, "timezone": -3, "list": items}],
        }

    if fmt_clean in ("srgf", "srgf1"):
        return {
            "info": {
                "uid": target_uid,
                "lang": "pt-br",
                "region_time_zone": -3,
                "export_timestamp": int(time.time()),
                "export_app": "Cabeca_de_Droid",
                "export_app_version": "v6.1",
                "srgf_version": "v1.0",
            },
            "list": items,
        }

    return {
        "info": {
            "uid": target_uid,
            "lang": "pt-br",
            "export_time": now_str,
            "export_app": "Cabeca_de_Droid",
            "export_app_version": "v6.1",
            "uigf_version": "v2.4",
            "game_id": clean_game,
        },
        "list": items,
    }


def export_gacha_log_csv(game_id: str, uid: Optional[str] = None) -> str:
    """Exporta o histórico completo em CSV para planilha."""
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game) or "000000000"
    pulls = database.get_gacha_pulls(clean_game, uid=target_uid, limit=100000)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "uid", "time", "banner_category", "gacha_type", "name", "item_type", "rarity", "pity", "outcome"])
    for p in pulls:
        writer.writerow(
            [
                p.get("id", ""),
                p.get("uid", target_uid),
                p.get("time", ""),
                p.get("banner_category", ""),
                p.get("gacha_type", ""),
                p.get("item_name", ""),
                p.get("item_type", ""),
                p.get("rarity", 3),
                p.get("pity_count") or "",
                p.get("outcome") or "",
            ]
        )
    return buf.getvalue()


def import_uigf_file(file_path: str) -> ImportGachaResponse:
    """Carrega diretamente um arquivo JSON no padrão UIGF/SRGF/Paimon/StarDB/RNG do disco."""
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return import_gacha_log_data(game_id="all", raw_data=data)

import asyncio
import re
import os
import json
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from itertools import combinations
from typing import Dict, Any, List, Optional, Set, Tuple

import database
import endgame_extractor
from core.config import get_cookies, get_data_path, get_resource_path
from services.roster_service import get_roster
from services.media_service import get_raw_url, get_endgame_icon_url
from services.team_matcher_service import ENDGAME_MODE_EN_MAP
from core.atomic_io import atomic_write_json

_ENDGAME_CACHE: Dict[Tuple[str, str, str], Tuple[float, Dict[str, Any]]] = {}
_ENDGAME_ANALYTICS_CACHE: Dict[Tuple[str, str, str, int, int, str], Tuple[float, Dict[str, Any]]] = {}
_RESET_SCHEDULE_CACHE: Dict[Tuple[str, str], Tuple[float, Dict[str, Dict[str, Any]]]] = {}
_TACTICAL_ENRICH_CACHE: Dict[Tuple[str, str], float] = {}
CACHE_TTL = 60.0
RESET_SCHEDULE_TTL = 6 * 3600.0
RESET_SCHEDULE_RETRY_TTL = 600.0
_TACTICAL_SUPPORTED_MODES = frozenset(
    {
        "moc",
        "pure_fiction",
        "apocalyptic_shadow",
        "spiral_abyss",
        "imaginarium_theater",
        "shiyu_defense",
        "deadly_assault",
    }
)
_ORIGINAL_TACTICAL_MODES = frozenset({"pure_fiction", "apocalyptic_shadow", "imaginarium_theater", "deadly_assault"})

_ENDGAME_MODE_CATALOG: Dict[str, List[Dict[str, Any]]] = {
    "hsr": [
        {"id": "moc", "name_pt": "Caos da Memória (MoC)", "name_en": "Memory of Chaos (MoC)", "badge": "MoC", "cycle_days": 42},
        {"id": "pure_fiction", "name_pt": "Ficção Pura", "name_en": "Pure Fiction", "badge": "PF", "cycle_days": 42},
        {"id": "apocalyptic_shadow", "name_pt": "Sombra Apocalíptica", "name_en": "Apocalyptic Shadow", "badge": "AS", "cycle_days": 42},
    ],
    "genshin": [
        {"id": "spiral_abyss", "name_pt": "Abismo Espiral", "name_en": "Spiral Abyss", "badge": "Abyss", "reset_day": 16},
        {"id": "imaginarium_theater", "name_pt": "Teatro Imaginário", "name_en": "Imaginarium Theater", "badge": "Teatro", "reset_day": 1},
    ],
    "zzz": [
        {"id": "shiyu_defense", "name_pt": "Defesa Shiyu", "name_en": "Shiyu Defense", "badge": "Shiyu", "cycle_days": 14},
        {"id": "deadly_assault", "name_pt": "Assalto Mortal", "name_en": "Deadly Assault", "badge": "DA", "cycle_days": 14},
    ],
}

_STAGE_TRANSLATION_RULES = [
    (re.compile(r"Piso\s*(\d+)", re.IGNORECASE), r"Floor \1"),
    (re.compile(r"Câmaras\s*(\d+)\s*[–-]\s*(\d+)", re.IGNORECASE), r"Chambers \1–\2"),
    (re.compile(r"Câmara\s*(\d+)", re.IGNORECASE), r"Chamber \1"),
    (re.compile(r"Desafio Arcano\s*(\d+)", re.IGNORECASE), r"Arcane Challenge \1"),
    (re.compile(r"Temporada Atual", re.IGNORECASE), "Current Season"),
    (re.compile(r"Temporada\s*(\d+)", re.IGNORECASE), r"Season \1"),
    (re.compile(r"Cruzando o Além", re.IGNORECASE), "Crossing the Beyond"),
    (re.compile(r"Modo Estelar", re.IGNORECASE), "Star Mode"),
    (re.compile(r"Palavras Imaginadas", re.IGNORECASE), "Imagined Words"),
    (re.compile(r"Dominação do Esquecimento", re.IGNORECASE), "Dominance of Oblivion"),
    (re.compile(r"Fronteira Crítica", re.IGNORECASE), "Critical Node"),
    (re.compile(r"Fronteira Estável", re.IGNORECASE), "Stable Node"),
    (re.compile(r"Nó Crítico", re.IGNORECASE), "Critical Node"),
    (re.compile(r"Zona Disputada", re.IGNORECASE), "Disputed Node"),
    (re.compile(r"(\d+)ª\s*Fronteira", re.IGNORECASE), r"Frontier \1"),
    (re.compile(r"(\d+)\s*Chefes", re.IGNORECASE), r"\1 Bosses"),
    (re.compile(r"Ato\s*(\d+)", re.IGNORECASE), r"Act \1"),
]

_TEAM_TRANSLATION_RULES = [
    (re.compile(r"Câmara\s*(\d+)", re.IGNORECASE), r"Chamber \1"),
    (re.compile(r"1ª\s*Metade", re.IGNORECASE), "1st Half"),
    (re.compile(r"2ª\s*Metade", re.IGNORECASE), "2nd Half"),
    (re.compile(r"Lado\s*(\d+)", re.IGNORECASE), r"Side \1"),
    (re.compile(r"Primeira Metade", re.IGNORECASE), "First Half"),
    (re.compile(r"Segunda Metade", re.IGNORECASE), "Second Half"),
    (re.compile(r"Ato\s*(\d+)", re.IGNORECASE), r"Act \1"),
    (re.compile(r"Elenco Principal\s*/\s*Destaques", re.IGNORECASE), "Main Cast / Highlights"),
    (re.compile(r"Agentes da Rotação", re.IGNORECASE), "Rotation Agents"),
]


def invalidate_endgame_cache(game_id: Optional[str] = None) -> None:
    """Invalida o cache em memória do endgame e analytics para forçar atualização imediata."""
    global _ENDGAME_CACHE, _ENDGAME_ANALYTICS_CACHE, _RESET_SCHEDULE_CACHE, _TACTICAL_ENRICH_CACHE
    if game_id:
        clean_g = game_id.lower().strip()
        for k in [k for k in _ENDGAME_CACHE if k[0] == clean_g]:
            _ENDGAME_CACHE.pop(k, None)
        for k in [k for k in _ENDGAME_ANALYTICS_CACHE if k[0] == clean_g]:
            _ENDGAME_ANALYTICS_CACHE.pop(k, None)
        for k in [k for k in _RESET_SCHEDULE_CACHE if k[0] == clean_g]:
            _RESET_SCHEDULE_CACHE.pop(k, None)
        for k in [k for k in _TACTICAL_ENRICH_CACHE if k[0] == clean_g]:
            _TACTICAL_ENRICH_CACHE.pop(k, None)
    else:
        _ENDGAME_CACHE.clear()
        _ENDGAME_ANALYTICS_CACHE.clear()
        _RESET_SCHEDULE_CACHE.clear()
        _TACTICAL_ENRICH_CACHE.clear()


def _proxy_tactical_icon(icon_url: Optional[str], width: int = 64) -> str:
    """Formata URLs externas de ícones de chefes/buffs via proxy anti-CORS de forma idempotente."""
    if not icon_url or not isinstance(icon_url, str):
        return ""
    raw_url = get_raw_url(icon_url).strip()
    if raw_url.startswith("http://") or raw_url.startswith("https://"):
        return f"/api/proxy_image?url={urllib.parse.quote(raw_url, safe='')}&w={width}&format=webp"
    return icon_url.strip()


def _strip_spiral_abyss_estimated_times(modes: List[Dict[str, Any]]) -> bool:
    """Remove tempos estimados por timestamp do Abismo Espiral (mantendo apenas métricas reais)."""
    changed = False
    for mode in modes:
        if mode.get("id") != "spiral_abyss":
            continue
        for k in ("clear_time_seconds", "clear_time_display"):
            if k in mode:
                mode.pop(k, None)
                changed = True
        for t in mode.get("teams") or []:
            for k in ("clear_time_seconds", "clear_time_display"):
                if k in t:
                    t.pop(k, None)
                    changed = True
    return changed


def _needs_tactical_enrichment(modes: List[Dict[str, Any]]) -> bool:
    """Detecta se algum modo salvo está sem chefes/buffs ou sem métricas reais."""
    for mode in modes:
        mid = mode.get("id")
        if mid not in _TACTICAL_SUPPORTED_MODES:
            continue
        teams = mode.get("teams") or []
        if mid in _ORIGINAL_TACTICAL_MODES and teams:
            has_any_tactical = any(bool(t.get("boss")) or bool(t.get("buffs")) for t in teams)
            if not has_any_tactical:
                return True
        if mid in ("moc", "pure_fiction") and "cycles_used" not in mode:
            return True
        if mid == "apocalyptic_shadow" and teams and not any("score" in t for t in teams):
            return True
        if mid == "imaginarium_theater" and "clear_time_seconds" not in mode:
            return True
        if mid == "spiral_abyss" and (
            "total_battles" not in mode
            or "total_wins" not in mode
            or (0 < len(teams) <= 2)
            or "clear_time_seconds" in mode
            or any("clear_time_seconds" in t for t in teams)
        ):
            return True
        if mid == "shiyu_defense" and "clear_time_seconds" not in mode:
            return True
    return False


def _extract_act_number(team_name: str) -> Optional[int]:
    m = re.search(r"(?:Ato|Act)\s*(\d+)", str(team_name or ""), re.IGNORECASE)
    return int(m.group(1)) if m else None


def _merge_team_fields(dst: Dict[str, Any], src: Dict[str, Any]) -> bool:
    changed = False
    for key in (
        "boss",
        "buffs",
        "monsters",
        "score",
        "action_value_used",
        "clear_time_seconds",
        "clear_time_display",
        "cycles_used",
        "stars",
        "max_stars",
    ):
        val = src.get(key)
        if val is not None and val != [] and key not in dst:
            dst[key] = val
            changed = True
        elif val and not dst.get(key) and key in ("boss", "buffs", "monsters"):
            dst[key] = val
            changed = True
    return changed


def _merge_tactical_meta(modes: List[Dict[str, Any]], tactical_meta: Dict[str, Any]) -> bool:
    """Mescla chefes/buffs/tempos/ciclos nos modos já salvos sem sobrescrever equipes."""
    changed = False
    for mode in modes:
        mid = mode.get("id")
        if not mid or mid not in tactical_meta:
            continue
        raw_entry = tactical_meta[mid]
        if isinstance(raw_entry, dict):
            mode_meta = raw_entry.get("mode_meta") or {}
            src_teams = raw_entry.get("teams") or []
        elif isinstance(raw_entry, list):
            mode_meta = {}
            src_teams = raw_entry
        else:
            continue

        dst_teams = mode.get("teams") or []
        if mid == "spiral_abyss":
            if _strip_spiral_abyss_estimated_times([mode]):
                changed = True
            if len(src_teams) > len(dst_teams) and any(st.get("characters") for st in src_teams):
                mode["teams"] = src_teams
                if mode_meta.get("stage"):
                    mode["stage"] = mode_meta["stage"]
                for mkey in ("total_battles", "total_wins"):
                    if mode_meta.get(mkey) is not None:
                        mode[mkey] = mode_meta[mkey]
                changed = True
                continue

        for mkey in ("cycles_used", "clear_time_seconds", "clear_time_display", "action_value_used", "total_battles", "total_wins"):
            mval = mode_meta.get(mkey)
            if mval is not None and mkey not in mode:
                mode[mkey] = mval
                changed = True
        if mid == "moc" and mode_meta.get("cycles_used") is not None:
            if not mode.get("metric_label") or mode.get("metric_label") == "Rodadas Utilizadas":
                mode["metric_label"] = "Ciclos Gastos"
                mode["metric_value"] = str(mode_meta["cycles_used"])
                changed = True

        if not src_teams or not dst_teams:
            continue

        if mid == "imaginarium_theater":
            by_round = {int(st["round_id"]): st for st in src_teams if st.get("round_id") is not None}
            for idx, dt in enumerate(dst_teams):
                rid = _extract_act_number(dt.get("name", ""))
                st = by_round.get(rid) if rid is not None else (src_teams[idx] if idx < len(src_teams) else None)
                if st and _merge_team_fields(dt, st):
                    changed = True
        elif mid == "spiral_abyss":
            by_ch_half = {
                (int(st["chamber"]), int(st["half"])): st
                for st in src_teams
                if st.get("chamber") is not None and st.get("half") is not None
            }
            for idx, dt in enumerate(dst_teams):
                key = (
                    (int(dt["chamber"]), int(dt["half"]))
                    if dt.get("chamber") is not None and dt.get("half") is not None
                    else None
                )
                st = by_ch_half.get(key) if key else (src_teams[idx] if idx < len(src_teams) else None)
                if st and _merge_team_fields(dt, st):
                    changed = True
        else:
            for idx, dt in enumerate(dst_teams):
                if idx >= len(src_teams):
                    break
                if _merge_team_fields(dt, src_teams[idx]):
                    changed = True
    return changed


async def _enrich_endgame_tactical_meta(game_id: str, uid: str, modes: List[Dict[str, Any]]) -> None:
    """Preenche chefes e buffs sob demanda para bancos legados e persiste o resultado no SQLite."""
    # Os dados ao vivo são do ciclo atual e não podem entrar no registro de um ciclo encerrado
    now_utc = datetime.now(timezone.utc)
    open_modes = [m for m in modes if not _has_cycle_ended(m, now_utc)]
    if not open_modes or not uid or not uid.isdigit() or not _needs_tactical_enrichment(open_modes):
        return
    cache_key = (game_id, uid)
    now_ts = time.time()
    if now_ts < _TACTICAL_ENRICH_CACHE.get(cache_key, 0.0):
        return

    cookies = get_cookies()
    if not cookies:
        return

    try:
        import genshin

        client = genshin.Client(cookies, lang="pt-pt")
        kwargs: Dict[str, Any] = {}
        if game_id == "genshin":
            roster_map: Dict[str, dict] = {}
            try:
                roster_data = await get_roster(game_id)
                if isinstance(roster_data, list):
                    for rc in roster_data:
                        if rc.get("name"):
                            roster_map[rc["name"].lower().strip()] = rc
            except Exception:
                pass
            if roster_map:
                kwargs["roster_map"] = roster_map

        live_meta = await asyncio.wait_for(
            endgame_extractor.extract_endgame_tactical_meta(client, game_id, int(uid), **kwargs),
            timeout=6.0,
        )
        if live_meta and _merge_tactical_meta(open_modes, live_meta):
            _TACTICAL_ENRICH_CACHE[cache_key] = now_ts + RESET_SCHEDULE_TTL
            try:
                database.save_endgame_data(uid, game_id, modes)
            except Exception:
                pass
            return
    except Exception:
        pass

    _TACTICAL_ENRICH_CACHE[cache_key] = now_ts + RESET_SCHEDULE_RETRY_TTL


def _parse_utc_iso(iso_str: Optional[str]) -> Optional[datetime]:
    if not iso_str or not isinstance(iso_str, str):
        return None
    try:
        dt = datetime.fromisoformat(iso_str.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _is_future_iso(iso_str: Optional[str], now_utc: datetime) -> bool:
    dt = _parse_utc_iso(iso_str)
    return bool(dt and dt > now_utc)


def _has_cycle_ended(mode: Dict[str, Any], now_utc: datetime) -> bool:
    """True se o registro salvo pertence a um ciclo cujo reset já passou."""
    dt = _parse_utc_iso(mode.get("reset_at"))
    return bool(dt and dt <= now_utc)


def _compute_next_monthly_reset(reset_day: int, game_id: str, uid: str, now_utc: datetime) -> str:
    """Calcula o próximo reset mensal (dia 1 ou 16 às 04:00 do servidor) em ISO-8601 UTC."""
    srv_tz = endgame_extractor.get_server_timezone(game_id, uid)
    now_srv = now_utc.astimezone(srv_tz)
    candidate = now_srv.replace(day=reset_day, hour=4, minute=0, second=0, microsecond=0)
    if candidate <= now_srv:
        year = now_srv.year + (1 if now_srv.month == 12 else 0)
        month = 1 if now_srv.month == 12 else now_srv.month + 1
        candidate = candidate.replace(year=year, month=month, day=reset_day)
    return candidate.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _project_expired_reset(
    mode_meta: Dict[str, Any], stale_iso: Optional[str], game_id: str, uid: str, now_utc: datetime
) -> Optional[str]:
    """Projeta o próximo reset caso o timestamp salvo já tenha expirado (ou via calendário mensal no Genshin)."""
    if mode_meta.get("reset_day"):
        return _compute_next_monthly_reset(int(mode_meta["reset_day"]), game_id, uid, now_utc)
    cycle_days = mode_meta.get("cycle_days")
    dt = _parse_utc_iso(stale_iso)
    if dt and cycle_days:
        step = timedelta(days=int(cycle_days))
        while dt <= now_utc:
            dt += step
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def _schedules_disk_path() -> str:
    return get_data_path(os.path.join("static_data", "endgame_schedules.json"))


def _server_region_key(game_id: str, uid: str) -> str:
    srv_tz = endgame_extractor.get_server_timezone(game_id, uid)
    offset = srv_tz.utcoffset(None)
    hours = int(offset.total_seconds() // 3600) if offset is not None else -5
    return f"utc{hours:+d}"


def _load_disk_schedules(game_id: str, uid: str) -> Dict[str, Dict[str, Any]]:
    path = _schedules_disk_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        if isinstance(payload, dict):
            game_bucket = payload.get(game_id, {})
            if isinstance(game_bucket, dict):
                region_key = _server_region_key(game_id, uid)
                bucket = game_bucket.get(region_key) or game_bucket.get("_default") or {}
                if isinstance(bucket, dict):
                    return bucket
    except Exception:
        pass
    return {}


def _save_disk_schedules(game_id: str, uid: str, schedules: Dict[str, Dict[str, Any]]) -> None:
    if not schedules:
        return
    path = _schedules_disk_path()
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        payload: Dict[str, Any] = {}
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as rf:
                    loaded = json.load(rf)
                    if isinstance(loaded, dict):
                        payload = loaded
            except Exception:
                payload = {}
        payload.setdefault(game_id, {})
        payload[game_id][_server_region_key(game_id, uid)] = schedules
        atomic_write_json(path, payload)
    except Exception:
        pass


async def _fetch_live_reset_schedules(game_id: str, uid: str) -> Dict[str, Dict[str, Any]]:
    """Busca horários oficiais de reset na HoYoLAB sob demanda com cache em memória e disco."""
    cache_key = (game_id, uid)
    now_ts = time.time()
    cached = _RESET_SCHEDULE_CACHE.get(cache_key)
    if cached and now_ts < cached[0]:
        return cached[1]

    if not uid or not uid.isdigit():
        return {}

    cookies = get_cookies()
    if not cookies:
        return {}

    try:
        import genshin

        client = genshin.Client(cookies, lang="pt-pt")
        live = await asyncio.wait_for(
            endgame_extractor.extract_endgame_schedules(client, game_id, int(uid)),
            timeout=6.0,
        )
        if live:
            _RESET_SCHEDULE_CACHE[cache_key] = (now_ts + RESET_SCHEDULE_TTL, live)
            _save_disk_schedules(game_id, uid, live)
            return live
    except Exception:
        pass

    _RESET_SCHEDULE_CACHE[cache_key] = (now_ts + RESET_SCHEDULE_RETRY_TTL, {})
    return {}


async def _resolve_reset_schedules(
    game_id: str, uid: str, modes: List[Dict[str, Any]], lang: str
) -> List[Dict[str, Any]]:
    """Enriquece cada modo com reset_at e retorna o cronograma completo de todos os modos do jogo."""
    catalog = _ENDGAME_MODE_CATALOG.get(game_id, [])
    now_utc = datetime.now(timezone.utc)

    # 1. Coleta timestamps já presentes nos modos salvos e no cache em disco
    by_mode: Dict[str, Dict[str, Any]] = {}
    disk_scheds = _load_disk_schedules(game_id, uid)
    for mid, info in disk_scheds.items():
        if isinstance(info, dict) and info.get("reset_at"):
            by_mode[mid] = {
                "begin_at": info.get("begin_at"),
                "reset_at": info.get("reset_at"),
                "source": "hoyolab",
            }

    for m in modes:
        mid = m.get("id")
        # Marcado antes do passo 4, que troca reset_at pelo prazo do ciclo novo
        m["cycle_ended"] = _has_cycle_ended(m, now_utc)
        if mid and m.get("reset_at"):
            if _is_future_iso(m.get("reset_at"), now_utc) or mid not in by_mode:
                by_mode[mid] = {
                    "begin_at": m.get("begin_at"),
                    "reset_at": m.get("reset_at"),
                    "source": "hoyolab",
                }

    # 2. Se algum modo do catálogo estiver sem reset_at futuro, consulta HoYoLAB (com cache 6h)
    missing_or_expired = any(not _is_future_iso(by_mode.get(c["id"], {}).get("reset_at"), now_utc) for c in catalog)
    if missing_or_expired and uid and uid.isdigit():
        live_scheds = await _fetch_live_reset_schedules(game_id, uid)
        for mid, info in live_scheds.items():
            if info.get("reset_at"):
                by_mode[mid] = {
                    "begin_at": info.get("begin_at"),
                    "reset_at": info.get("reset_at"),
                    "source": "hoyolab",
                }

    # 3. Constrói lista final de cronogramas (com fallback determinístico offline se expirado/sem cookies)
    reset_schedules: List[Dict[str, Any]] = []
    for c_meta in catalog:
        mid = c_meta["id"]
        entry = by_mode.get(mid, {})
        reset_at = entry.get("reset_at")
        begin_at = entry.get("begin_at")
        source = entry.get("source", "hoyolab")

        if not _is_future_iso(reset_at, now_utc):
            projected = _project_expired_reset(c_meta, reset_at, game_id, uid, now_utc)
            if projected:
                reset_at = projected
                source = "estimated"

        reset_schedules.append(
            {
                "id": mid,
                "name": c_meta["name_en"] if lang == "en" else c_meta["name_pt"],
                "badge": c_meta["badge"],
                "icon": get_endgame_icon_url(game_id, mid) or None,
                "begin_at": begin_at,
                "reset_at": reset_at,
                "source": source,
            }
        )

    # 4. Aplica reset_at/begin_at e ícone oficial nos modos retornados para exibição nos cards individuais
    sched_lookup = {item["id"]: item for item in reset_schedules}
    for m in modes:
        mid = m.get("id")
        if mid and mid in sched_lookup:
            m["reset_at"] = sched_lookup[mid]["reset_at"]
            if sched_lookup[mid].get("begin_at") and not m.get("begin_at"):
                m["begin_at"] = sched_lookup[mid]["begin_at"]
            m["reset_source"] = sched_lookup[mid]["source"]
            if sched_lookup[mid].get("icon"):
                m["icon"] = sched_lookup[mid]["icon"]

    return reset_schedules


def _score_to_rv_grade(score: float) -> str:
    """Converte nota numérica RV (0..100+) para letra oficial usada em roster_service.py."""
    if score >= 90.0:
        return "SSS"
    if score >= 75.0:
        return "SS"
    if score >= 60.0:
        return "S"
    if score >= 45.0:
        return "A"
    if score >= 30.0:
        return "B"
    if score >= 15.0:
        return "C"
    return "D"


def _is_protagonist(char_id: str, char_name_norm: str) -> bool:
    cid = str(char_id or "").strip()
    if cid in ("10000005", "10000007") or cid.startswith("800") or cid.startswith("801"):
        return True
    return any(
        tok in char_name_norm
        for tok in ("traveler", "viajante", "aether", "lumine", "trailblazer", "desbravador", "caelus", "stelle")
    )


def _is_five_star_rarity(rarity_val: Any) -> bool:
    if rarity_val is None:
        return False
    s = str(rarity_val).upper().strip()
    return s == "5" or s.startswith("5") or s == "S"


def _parse_rank_number(rank_str: Any) -> int:
    if not rank_str:
        return 0
    m = re.search(r"(\d+)", str(rank_str))
    if not m:
        return 0
    try:
        return max(0, min(6, int(m.group(1))))
    except (TypeError, ValueError):
        return 0


def _build_cost_context(game_id: str, uid: str = "") -> Dict[str, Any]:
    """Constrói conjuntos dinâmicos de 5★ padrão (zero hardcoding) via static_data/ e gacha_pulls_history."""
    from scrapers.gacha_catalog_scraper import load_gacha_catalog, normalize_lookup_key
    from services.gacha_tracker_service import get_standard_5stars_set

    std_chars: Set[str] = set()
    try:
        std_chars = set(get_standard_5stars_set(game_id))
    except Exception:
        std_chars = set()

    std_weapons: Set[str] = set()
    weap_catalog_map: Dict[str, Dict[str, Any]] = {}
    try:
        catalog = load_gacha_catalog(game_id) or {}
        for entry in (catalog.get("items") or {}).values():
            if not isinstance(entry, dict):
                continue
            item_type = str(entry.get("item_type") or "").lower()
            is_std = bool(entry.get("is_standard", False))
            item_id_str = str(entry.get("item_id") or "")
            # Nomes normalizados para busca rápida
            keys = [
                normalize_lookup_key(str(entry.get("name_pt") or "")),
                normalize_lookup_key(str(entry.get("name_en") or "")),
            ] + [normalize_lookup_key(str(al)) for al in (entry.get("aliases") or [])]
            keys = [k for k in keys if k]
            if item_type == "character" and is_std:
                std_chars.update(keys)
            elif item_type == "weapon":
                for k in keys:
                    weap_catalog_map[k] = entry
                # Itens marcados como standard ou cones gratuitos/loja no catálogo (HSR 24xxx)
                if is_std or (game_id == "hsr" and item_id_str.isdigit() and 24000 <= int(item_id_str) < 25000):
                    std_weapons.update(keys)
    except Exception:
        pass

    # Armas 5★ efetivamente obtidas no banner standard do próprio histórico de gacha
    try:
        with database.get_connection() as conn:
            sql = """
                SELECT DISTINCT item_name FROM gacha_pulls_history
                WHERE game_id = ? AND banner_category = 'standard' AND rarity = 5
                  AND lower(COALESCE(item_type, '')) != 'character'
            """
            params: List[Any] = [game_id]
            if uid:
                sql += " AND uid = ?"
                params.append(str(uid))
            for row in conn.execute(sql, params).fetchall():
                nk = normalize_lookup_key(str(row["item_name"] or ""))
                if nk:
                    std_weapons.add(nk)
    except Exception:
        pass

    return {
        "std_chars": std_chars,
        "std_weapons": std_weapons,
        "weap_catalog_map": weap_catalog_map,
        "normalize": normalize_lookup_key,
    }


def _compute_char_cost(
    char_obj: Dict[str, Any],
    roster_match: Optional[Dict[str, Any]],
    cost_ctx: Dict[str, Any],
) -> Tuple[int, str, str, int, int]:
    """Calcula (cost_contribution, weapon_name, weapon_icon_url, weapon_rarity, weapon_rank)."""
    norm_fn = cost_ctx["normalize"]
    std_chars: Set[str] = cost_ctx["std_chars"]
    std_weapons: Set[str] = cost_ctx["std_weapons"]

    merged = roster_match or char_obj
    cid = str(merged.get("id") or char_obj.get("id") or "")
    cname = str(merged.get("name") or char_obj.get("name") or "")
    c_norm = norm_fn(cname)
    rarity_val = merged.get("rarity", char_obj.get("rarity", 4))
    rank_str = char_obj.get("rank_str") or merged.get("rank_str") or ""
    if "bangboo" in str(char_obj.get("element") or "").lower() or "(bangboo)" in cname.lower():
        return 0, "", "", 4, 1

    cost = 0
    if _is_five_star_rarity(rarity_val) and not _is_protagonist(cid, c_norm) and c_norm not in std_chars:
        cost += 1 + _parse_rank_number(rank_str)

    # Arma/Cone/Motor-W do roster
    w_info = (roster_match or {}).get("weapon") if isinstance((roster_match or {}).get("weapon"), dict) else {}
    w_name = str(w_info.get("name") or (roster_match or {}).get("weapon_name") or "").strip()
    if w_name.lower() in ("não informado", "nao informado", "none", "nenhum", "nenhuma"):
        w_name = ""
    w_icon_raw = str(w_info.get("icon") or (roster_match or {}).get("weapon_icon") or "").strip()
    if w_icon_raw.startswith("/assets/"):
        rel_asset = w_icon_raw.split("?", 1)[0].lstrip("/").replace("/", os.sep)
        if not (os.path.exists(get_data_path(rel_asset)) or os.path.exists(get_resource_path(rel_asset))):
            w_norm_fb = norm_fn(w_name) if w_name else ""
            cat_entry = (cost_ctx.get("weap_catalog_map") or {}).get(w_norm_fb) if w_norm_fb else None
            w_icon_raw = str((cat_entry or {}).get("icon_url") or "").strip()
    w_icon = _proxy_tactical_icon(w_icon_raw, width=48) if w_icon_raw else ""
    try:
        w_rarity = int(w_info.get("rarity") or (roster_match or {}).get("weapon_rarity") or 4)
    except (TypeError, ValueError):
        w_rarity = 4
    try:
        w_rank = max(1, min(5, int(w_info.get("rank") or (roster_match or {}).get("weapon_rank") or 1)))
    except (TypeError, ValueError):
        w_rank = 1

    if w_name and w_rarity == 5:
        w_norm = norm_fn(w_name)
        if w_norm and w_norm not in std_weapons:
            cost += w_rank

    return cost, w_name, w_icon, w_rarity, w_rank


def _enrich_team_with_roster_telemetry(
    team: Dict[str, Any],
    roster_map: Dict[str, Dict[str, Any]],
    roster_norm_map: Dict[str, Dict[str, Any]],
    cost_ctx: Dict[str, Any],
) -> None:
    """Anexa team_cost, avg_rv_score, avg_rv_grade e metadados inline de arma/RV nos personagens."""
    norm_fn = cost_ctx["normalize"]
    team_cost = 0
    rv_scores: List[float] = []

    for char in team.get("characters", []):
        cname = str(char.get("name") or "").strip()
        c_lower = cname.lower()
        c_norm = norm_fn(cname)
        rm = roster_map.get(c_lower) or roster_norm_map.get(c_norm)

        cost_contrib, w_name, w_icon, w_rarity, w_rank = _compute_char_cost(char, rm, cost_ctx)
        team_cost += cost_contrib
        char["cost_contribution"] = cost_contrib
        if w_name:
            char["weapon_name"] = w_name
        if w_icon:
            char["weapon_icon"] = w_icon
        char["weapon_rarity"] = w_rarity
        char["weapon_rank"] = w_rank

        if rm:
            rv_sc = float(rm.get("overall_score") or 0.0)
            rv_gr = str(rm.get("overall_grade") or "").strip().upper()
            if not rv_gr and rv_sc > 0:
                rv_gr = _score_to_rv_grade(rv_sc)
            char["rv_score"] = round(rv_sc, 1)
            char["rv_grade"] = rv_gr or "N/A"
            if rv_sc > 0:
                rv_scores.append(rv_sc)
        else:
            char.setdefault("rv_score", 0.0)
            char.setdefault("rv_grade", "N/A")

    team["team_cost"] = team_cost
    if rv_scores:
        avg_rv = round(sum(rv_scores) / len(rv_scores), 1)
        team["avg_rv_score"] = avg_rv
        team["avg_rv_grade"] = _score_to_rv_grade(avg_rv)
    else:
        team["avg_rv_score"] = 0.0
        team["avg_rv_grade"] = "N/A"


def _build_roster_lookups(
    roster_data: Optional[List[Dict[str, Any]]],
    norm_fn: Any,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    roster_map: Dict[str, Dict[str, Any]] = {}
    roster_norm_map: Dict[str, Dict[str, Any]] = {}
    if isinstance(roster_data, list):
        for c in roster_data:
            cname = str(c.get("name") or "").strip()
            if not cname:
                continue
            roster_map[cname.lower()] = c
            nk = norm_fn(cname)
            if nk:
                roster_norm_map[nk] = c
    return roster_map, roster_norm_map


async def get_endgame(game_id: str, lang: str = "pt") -> Dict[str, Any]:
    """Retorna os dados estruturados de Endgame (MoC, Ficção Pura, Sombra, Abismo, Teatro, Shiyu) de um jogo."""
    game_id = game_id.lower().strip()
    if game_id not in ["hsr", "genshin", "zzz"]:
        raise ValueError("Jogo inválido. Escolha 'hsr', 'genshin' ou 'zzz'.")

    # Verifica cache em memória (incluindo active_uid para evitar dados obsoletos ao trocar de conta)
    active_uid = str(database.get_active_uid(game_id) or "")
    cache_key = (game_id, lang, active_uid)
    now = time.time()
    if cache_key in _ENDGAME_CACHE:
        cached_time, cached_val = _ENDGAME_CACHE[cache_key]
        if now - cached_time < CACHE_TTL:
            return cached_val

    modes = []
    updated_at = ""
    uid = ""

    # 1. Tenta carregar do SQLite
    try:
        db_endgame = database.get_endgame_data(game_id)
        if db_endgame and db_endgame.get("modes"):
            modes = db_endgame["modes"]
            updated_at = db_endgame.get("updated_at", "")
            uid = db_endgame.get("uid", "")
    except Exception as e:
        print(f"[Aviso] Erro ao ler endgame do SQLite para {game_id}: {e}")

    # 2. Se não encontrou no SQLite, tenta carregar do JSON salvo
    if not modes:
        rel_json = f"{game_id}/endgame_data_{game_id}.json"
        json_path = rel_json if os.path.exists(rel_json) else get_data_path(rel_json)
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as ejf:
                    modes = json.load(ejf)
            except Exception as je:
                print(f"[Aviso] Erro ao ler {json_path}: {je}")

    # 3. Fallback retrocompatível: lê do Markdown de roster
    if not modes:
        rel_md = f"{game_id}/roster_{game_id}.md"
        md_path = rel_md if os.path.exists(rel_md) else get_data_path(rel_md)
        if os.path.exists(md_path):
            try:
                with open(md_path, "r", encoding="utf-8") as mf:
                    md_text = mf.read()
                roster_data = None
                try:
                    roster_data = await get_roster(game_id)
                except Exception:
                    pass
                modes = endgame_extractor.parse_endgame_from_markdown(game_id, md_text, roster_data or [])
            except Exception as me:
                print(f"[Aviso] Erro ao fazer parse de endgame do MD para {game_id}: {me}")

    effective_uid = str(uid or active_uid or "").strip()

    # 3.5. Backfill tático (chefes/buffs/métricas reais) para dados legados e limpeza de tempos estimados do Abismo
    if modes and effective_uid:
        await _enrich_endgame_tactical_meta(game_id, effective_uid, modes)
    if modes and game_id == "genshin" and _strip_spiral_abyss_estimated_times(modes):
        if effective_uid:
            try:
                database.save_endgame_data(effective_uid, game_id, modes)
            except Exception:
                pass

    # 4. Enriquece todos os personagens dos times com ícones seguros (via proxy), raridade, elemento e rank
    if modes:
        roster_data = None
        try:
            roster_data = await get_roster(game_id)
        except Exception:
            pass

        cost_ctx = _build_cost_context(game_id, effective_uid)
        roster_map, roster_norm_map = _build_roster_lookups(roster_data, cost_ctx["normalize"])

        for mode in modes:
            for team in mode.get("teams", []):
                # Proxy seguro para ícone de chefe, buffs/bênçãos e monstros
                boss = team.get("boss")
                if isinstance(boss, dict) and boss.get("icon"):
                    boss["icon"] = _proxy_tactical_icon(boss["icon"], width=64)
                for buff in team.get("buffs") or []:
                    if isinstance(buff, dict) and buff.get("icon"):
                        buff["icon"] = _proxy_tactical_icon(buff["icon"], width=64)
                for mon in team.get("monsters") or []:
                    if isinstance(mon, dict) and mon.get("icon"):
                        mon["icon"] = _proxy_tactical_icon(mon["icon"], width=48)

                for char in team.get("characters", []):
                    cname = char.get("name", "").strip()
                    cid = str(char.get("id", "")).strip()

                    # Normalização proativa de IDs do Trailblazer e Traveler
                    if not cname or "desconhecido" in cname.lower() or "avatar" in cname.lower():
                        if cid.startswith("800") or cid.startswith("801") or "8009" in cname or "800" in cname:
                            cname = "Desbravador(a)"
                            char["name"] = cname
                            if not char.get("element"):
                                char["element"] = "ice"
                            char["rarity"] = 5
                        elif cid in ["10000005", "10000007"] or "1000000" in cname:
                            cname = "Viajante"
                            char["name"] = cname
                            char["rarity"] = 5

                    c_lower = cname.lower()

                    rm = roster_map.get(c_lower) or roster_norm_map.get(cost_ctx["normalize"](cname))
                    if rm:
                        if rm.get("icon"):
                            char["icon"] = rm["icon"]
                        if not char.get("element") and rm.get("element"):
                            char["element"] = rm["element"]
                        if rm.get("rarity"):
                            char["rarity"] = rm["rarity"]
                        if not char.get("rank_str") and rm.get("rank_str"):
                            char["rank_str"] = rm["rank_str"]
                        if rm.get("id"):
                            char["id"] = rm["id"]

                    # Sanitiza URLs de Genshin (eliminando .png.png e ide_)
                    if game_id == "genshin" and char.get("icon"):
                        try:
                            from extractor import sanitize_genshin_url

                            raw_c_icon = get_raw_url(char["icon"])
                            char["icon"] = sanitize_genshin_url(raw_c_icon)
                        except Exception:
                            pass

                    # Fallbacks especiais para personagens sem ícone (ex: Traveler / Desbravador)
                    if not char.get("icon") or char.get("icon").strip() == "":
                        if "desbravador" in c_lower or "trailblazer" in c_lower:
                            char["icon"] = "/assets/hsr_icon.png"
                        elif "traveler" in c_lower or "viajante" in c_lower:
                            char["icon"] = "/assets/genshin_icon.png"
                        elif "bangboo" in c_lower:
                            char["icon"] = "/assets/zzz_icon.png"

                    # Formata URL do ícone com proxy anti-CORS
                    if char.get("icon"):
                        raw_c_icon = get_raw_url(char["icon"])
                        if raw_c_icon.startswith("http"):
                            char["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_c_icon, safe='')}"

                _enrich_team_with_roster_telemetry(team, roster_map, roster_norm_map, cost_ctx)

    if lang == "en" and modes:
        for mode in modes:
            m_name = mode.get("name", "")
            if m_name == "Assalto Mortal":
                mode["name"] = "Deadly Assault"
            elif m_name in ENDGAME_MODE_EN_MAP:
                mode["name"] = ENDGAME_MODE_EN_MAP[m_name]
            stg = mode.get("stage", "")
            if stg:
                for pat, repl in _STAGE_TRANSLATION_RULES:
                    stg = pat.sub(repl, stg)
                mode["stage"] = stg
            ml = mode.get("metric_label", "")
            if ml:
                ml = ml.replace("Rodadas Utilizadas", "Cycles Used")
                ml = ml.replace("Ciclos Gastos", "Cycles Used")
                ml = ml.replace("Pontuação", "Score")
                ml = ml.replace("Estrelas do Piso", "Floor Stars")
                ml = ml.replace("Atos Concluídos", "Acts Completed")
                mode["metric_label"] = ml
            for team in mode.get("teams", []):
                t_name = team.get("name", "")
                if t_name:
                    for pat, repl in _TEAM_TRANSLATION_RULES:
                        t_name = pat.sub(repl, t_name)
                    team["name"] = t_name
                for m in team.get("monsters", []):
                    if m.get("name") == "Inimigo":
                        m["name"] = "Enemy"

    reset_schedules = await _resolve_reset_schedules(game_id, effective_uid, modes or [], lang)

    res = {
        "status": "success",
        "game_id": game_id,
        "has_data": bool(modes and len(modes) > 0),
        "updated_at": updated_at,
        "uid": uid,
        "modes": modes or [],
        "reset_schedules": reset_schedules,
    }
    _ENDGAME_CACHE[cache_key] = (now, res)
    return res


_GAME_SHORT_LABELS: Dict[str, str] = {
    "hsr": "HSR",
    "genshin": "Genshin",
    "zzz": "ZZZ",
}
URGENT_PENDING_THRESHOLD_SECONDS = 72 * 3600
BANNER_ENDING_SOON_THRESHOLD_SECONDS = 48 * 3600


def _build_active_banner_resets(now_utc: datetime) -> List[Dict[str, Any]]:
    """Agrupa e ordena os banners ativos de personagem dos 3 jogos pela data/hora real de virada."""
    try:
        from services import gacha_service
    except Exception:
        return []

    grouped: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for gid in ("genshin", "hsr", "zzz"):
        try:
            defaults = gacha_service.get_gacha_simulator_defaults(gid, banner_type="character")
        except Exception:
            continue

        for banner in defaults.get("available_banners") or []:
            if not isinstance(banner, dict):
                continue
            end_at = banner.get("end_at")
            duration_type = str(banner.get("duration_type") or "phase_1").lower()
            if not end_at or duration_type == "collab":
                continue

            dt_end = _parse_utc_iso(end_at)
            if dt_end is None:
                continue
            secs_rem = max(0, int((dt_end - now_utc).total_seconds()))

            char_name = str(banner.get("character_name") or "").strip()
            if not char_name:
                continue
            c_info = banner.get("character_info") if isinstance(banner.get("character_info"), dict) else {}
            c_icon = str(c_info.get("icon") or banner.get("banner_image") or "").strip()

            g_key = (gid, end_at, duration_type)
            if g_key not in grouped:
                grouped[g_key] = {
                    "game_id": gid,
                    "game_label": _GAME_SHORT_LABELS.get(gid, gid.upper()),
                    "primary_character": char_name,
                    "characters": [],
                    "patch_label": str(banner.get("patch_label") or defaults.get("patch_info") or "").strip(),
                    "duration_type": duration_type,
                    "phase": banner.get("phase"),
                    "banner_time": str(banner.get("banner_time") or defaults.get("banner_time") or "23:30"),
                    "end_date": banner.get("end_date"),
                    "end_at": end_at,
                    "seconds_remaining": secs_rem,
                    "is_ending_soon": secs_rem <= BANNER_ENDING_SOON_THRESHOLD_SECONDS,
                }

            bucket = grouped[g_key]
            existing_names = {c["name"].lower() for c in bucket["characters"]}
            if char_name.lower() not in existing_names:
                bucket["characters"].append({"name": char_name, "icon": c_icon})
                if banner.get("is_primary"):
                    bucket["primary_character"] = char_name

    banner_items: List[Dict[str, Any]] = []
    for bucket in grouped.values():
        chars = bucket["characters"]
        # Mantém o personagem principal em 1º lugar na lista visual
        prim_lower = bucket["primary_character"].lower()
        chars.sort(key=lambda c: 0 if c["name"].lower() == prim_lower else 1)
        bucket["title"] = " · ".join(c["name"] for c in chars[:3]) + (
            f" +{len(chars) - 3}" if len(chars) > 3 else ""
        )
        banner_items.append(bucket)

    banner_items.sort(
        key=lambda b: (
            b["seconds_remaining"] if b["seconds_remaining"] is not None else 10**12,
            b["game_id"],
            b["title"],
        )
    )
    return banner_items


def _detect_primary_server_timezone(lang: str = "pt") -> Tuple[timezone, str]:
    """Infere o fuso do servidor HoYoverse a partir dos UIDs ativos (padrão América UTC-5)."""
    chosen_game = "genshin"
    chosen_uid = "600000000"
    for g in ("genshin", "hsr", "zzz"):
        uid_val = str(database.get_active_uid(g) or "").strip()
        if uid_val and uid_val.isdigit():
            chosen_game = g
            chosen_uid = uid_val
            break

    srv_tz = endgame_extractor.get_server_timezone(chosen_game, chosen_uid)
    offset = srv_tz.utcoffset(None)
    hours = int(offset.total_seconds() // 3600) if offset is not None else -5
    if hours == -5:
        region = "America" if lang == "en" else "América"
    elif hours == 1:
        region = "Europe" if lang == "en" else "Europa"
    else:
        region = "Asia" if lang == "en" else "Ásia"
    return srv_tz, f"UTC{hours:+d} ({region})"


def server_game_date(now_utc: Optional[datetime] = None) -> date:
    """Dia de jogo corrente: vira às 04:00 do servidor, junto do reset diário."""
    srv_tz, _ = _detect_primary_server_timezone()
    now_srv = (now_utc or datetime.now(timezone.utc)).astimezone(srv_tz)
    return (now_srv - timedelta(hours=4)).date()


def compute_server_cycle_resets(
    now_utc: Optional[datetime] = None,
    lang: str = "pt",
    server_tz: Optional[timezone] = None,
    tz_label: Optional[str] = None,
) -> Dict[str, str]:
    """Calcula os próximos resets Diário (04:00) e Semanal (Segunda 04:00) no horário do servidor."""
    ref_utc = now_utc.astimezone(timezone.utc) if now_utc else datetime.now(timezone.utc)
    if server_tz is None:
        srv_tz, auto_label = _detect_primary_server_timezone(lang=lang)
        label = tz_label or auto_label
    else:
        srv_tz = server_tz
        if tz_label:
            label = tz_label
        else:
            offset = srv_tz.utcoffset(None)
            hours = int(offset.total_seconds() // 3600) if offset is not None else -5
            label = f"UTC{hours:+d}"

    now_srv = ref_utc.astimezone(srv_tz)

    # Reset Diário: 04:00 do servidor
    daily_target = now_srv.replace(hour=4, minute=0, second=0, microsecond=0)
    if daily_target <= now_srv:
        daily_target += timedelta(days=1)

    # Reset Semanal: Segunda-feira (weekday == 0) às 04:00 do servidor
    days_until_monday = (7 - now_srv.weekday()) % 7
    weekly_target = (now_srv + timedelta(days=days_until_monday)).replace(hour=4, minute=0, second=0, microsecond=0)
    if weekly_target <= now_srv:
        weekly_target += timedelta(days=7)

    return {
        "daily_reset_at": daily_target.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "weekly_reset_at": weekly_target.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "server_tz_label": label,
    }


def _evaluate_mode_completion(
    mode_data: Optional[Dict[str, Any]],
) -> Tuple[str, Optional[int], Optional[int], Optional[str], bool]:
    """Avalia se um modo endgame está 'completed', 'in_progress' ou 'pending' com base nos registros salvos."""
    if not isinstance(mode_data, dict):
        return ("pending", None, None, None, False)
    if mode_data.get("cycle_ended"):
        # Resultado do ciclo anterior: o atual ainda não tem registro
        return ("pending", None, None, None, False)

    teams = mode_data.get("teams") or []
    stars_raw = mode_data.get("stars")
    max_stars_raw = mode_data.get("max_stars")
    metric_val = str(mode_data.get("metric_value") or "").strip() or None

    stars: Optional[int] = None
    max_stars: Optional[int] = None
    try:
        if stars_raw is not None and str(stars_raw).strip() != "":
            stars = int(stars_raw)
    except (TypeError, ValueError):
        stars = None
    try:
        if max_stars_raw is not None and str(max_stars_raw).strip() != "":
            max_stars = int(max_stars_raw)
    except (TypeError, ValueError):
        max_stars = None

    has_record = bool(teams) or (stars is not None and stars > 0) or bool(metric_val and metric_val not in ("None", "?"))

    if stars is not None and max_stars is not None and max_stars > 0:
        if stars >= max_stars:
            return ("completed", stars, max_stars, metric_val, True)
        if stars > 0 or bool(teams):
            return ("in_progress", stars, max_stars, metric_val, True)
        return ("pending", stars, max_stars, metric_val, has_record)

    # Modos sem contagem numérica de estrelas (ex.: Defesa Shiyu com classificação S/A/B)
    if metric_val:
        mv_up = metric_val.upper().strip()
        if mv_up in ("S", "S+", "CONCLUÍDO", "CONCLUIDO", "COMPLETED") or mv_up.startswith("RANK S"):
            return ("completed", stars, max_stars, metric_val, True)
        if has_record:
            return ("in_progress", stars, max_stars, metric_val, True)

    if teams:
        return ("in_progress", stars, max_stars, metric_val, True)

    return ("pending", stars, max_stars, metric_val, False)


async def get_unified_reset_radar(lang: str = "pt") -> Dict[str, Any]:
    """Agrega os 7 modos de endgame dos 3 jogos ordenados por urgência + resets Diário e Semanal."""
    clean_lang = "en" if str(lang or "pt").lower().startswith("en") else "pt"
    now_utc = datetime.now(timezone.utc)
    server_resets = compute_server_cycle_resets(now_utc=now_utc, lang=clean_lang)

    game_ids = ("hsr", "genshin", "zzz")
    results = await asyncio.gather(
        *(get_endgame(gid, lang=clean_lang) for gid in game_ids),
        return_exceptions=True,
    )

    items: List[Dict[str, Any]] = []
    for gid, payload in zip(game_ids, results):
        catalog = _ENDGAME_MODE_CATALOG.get(gid, [])
        modes_by_id: Dict[str, Dict[str, Any]] = {}
        sched_by_id: Dict[str, Dict[str, Any]] = {}

        if isinstance(payload, dict):
            for m in payload.get("modes") or []:
                if isinstance(m, dict) and m.get("id"):
                    modes_by_id[m["id"]] = m
            for sc in payload.get("reset_schedules") or []:
                if isinstance(sc, dict) and sc.get("id"):
                    sched_by_id[sc["id"]] = sc

        for c_meta in catalog:
            mid = c_meta["id"]
            sched = sched_by_id.get(mid, {})
            mode_data = modes_by_id.get(mid)

            reset_at = sched.get("reset_at") or (mode_data.get("reset_at") if isinstance(mode_data, dict) else None)
            begin_at = sched.get("begin_at") or (mode_data.get("begin_at") if isinstance(mode_data, dict) else None)
            source = sched.get("source") or "estimated"
            icon_url = sched.get("icon") or get_endgame_icon_url(gid, mid) or None
            display_name = sched.get("name") or (c_meta["name_en"] if clean_lang == "en" else c_meta["name_pt"])

            status, stars, max_stars, metric_value, has_record = _evaluate_mode_completion(mode_data)

            dt_reset = _parse_utc_iso(reset_at)
            seconds_remaining: Optional[int] = None
            if dt_reset is not None:
                seconds_remaining = max(0, int((dt_reset - now_utc).total_seconds()))

            is_urgent_pending = (
                status != "completed"
                and seconds_remaining is not None
                and seconds_remaining <= URGENT_PENDING_THRESHOLD_SECONDS
            )

            items.append(
                {
                    "game_id": gid,
                    "game_label": _GAME_SHORT_LABELS.get(gid, gid.upper()),
                    "id": mid,
                    "name": display_name,
                    "badge": c_meta["badge"],
                    "icon": icon_url,
                    "begin_at": begin_at,
                    "reset_at": reset_at,
                    "source": source,
                    "status": status,
                    "stars": stars,
                    "max_stars": max_stars,
                    "metric_value": metric_value,
                    "has_record": has_record,
                    "seconds_remaining": seconds_remaining,
                    "is_urgent_pending": is_urgent_pending,
                }
            )

    # Ordenação por urgência:
    # 1º Pendências próximas do reset (<= 72h), 2º Menor tempo restante até o reset, 3º Pendente antes de concluído
    items.sort(
        key=lambda it: (
            0 if it["is_urgent_pending"] else 1,
            it["seconds_remaining"] if it["seconds_remaining"] is not None else 10**12,
            0 if it["status"] != "completed" else 1,
            it["game_id"],
            it["id"],
        )
    )

    completed_count = sum(1 for it in items if it["status"] == "completed")
    urgent_pending_count = sum(1 for it in items if it["is_urgent_pending"])
    pending_count = len(items) - completed_count
    banner_items = _build_active_banner_resets(now_utc)
    banners_ending_soon_count = sum(1 for b in banner_items if b.get("is_ending_soon"))

    return {
        "status": "success",
        "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "server_resets": server_resets,
        "summary": {
            "total_modes": len(items),
            "completed_count": completed_count,
            "pending_count": pending_count,
            "urgent_pending_count": urgent_pending_count,
            "banners_count": len(banner_items),
            "banners_ending_soon_count": banners_ending_soon_count,
        },
        "items": items,
        "banners": banner_items,
    }


def _avg_opt(values: List[float]) -> Optional[float]:
    return round(sum(values) / len(values), 1) if values else None


def _avg_same_mode(values: List[Tuple[str, float]]) -> Optional[float]:
    """Média de (modo, valor). Cada modo tem sua escala, então valores de modos diferentes não viram média."""
    if len({mode for mode, _ in values}) > 1:
        return None
    return _avg_opt([value for _, value in values])


def _proxy_avatar(icon_url: str, width: int = 80) -> str:
    if not icon_url:
        return ""
    raw = get_raw_url(icon_url).strip()
    if raw.startswith("http://") or raw.startswith("https://"):
        return f"/api/proxy_image?url={urllib.parse.quote(raw, safe='')}&w={width}&format=webp"
    return icon_url


def _extract_gacha_costs_map(game_id: str, uid: str, norm_fn: Any) -> Tuple[Dict[str, int], bool]:
    """Lê custo total em tiros (true_cost_pulls) por personagem de gacha_pulls_history sem falhar se vazio."""
    try:
        from services.gacha_analytics_service import get_gacha_cross_analysis

        cross = get_gacha_cross_analysis(game_id, uid=uid or None, use_cache=True)
        cost_map: Dict[str, int] = {}
        for item in cross.character_roi or []:
            nk = norm_fn(item.name)
            if nk:
                cost_map[nk] = max(cost_map.get(nk, 0), int(item.true_cost_pulls or 0))
        return cost_map, bool(cross.character_roi)
    except Exception:
        return {}, False


async def get_endgame_analytics(
    game_id: str,
    mode_id: str = "all",
    limit: int = 30,
    offset: int = 0,
    lang: str = "pt",
) -> Dict[str, Any]:
    """Agrega histórico de ciclos, diff, Cost/RV por lado, MVPs, núcleos, banco de reservas e chefes."""
    clean_game = (game_id or "").lower().strip()
    if clean_game not in ("hsr", "genshin", "zzz"):
        raise ValueError("Jogo inválido. Escolha 'hsr', 'genshin' ou 'zzz'.")

    clean_mode = (mode_id or "all").lower().strip() or "all"
    clean_lang = "en" if str(lang or "pt").lower().startswith("en") else "pt"
    eff_limit = max(1, min(200, int(limit or 30)))
    eff_offset = max(0, int(offset or 0))
    active_uid = str(database.get_active_uid(clean_game) or "").strip()

    cache_key = (clean_game, active_uid, clean_mode, eff_limit, eff_offset, clean_lang)
    now = time.time()
    cached = _ENDGAME_ANALYTICS_CACHE.get(cache_key)
    if cached and (now - cached[0]) < CACHE_TTL:
        return cached[1]

    # Garante backfill idempotente se o histórico estiver vazio mas existir endgame_records
    _, existing_total = database.get_endgame_cycle_history(
        clean_game, uid=active_uid or None, mode_id=None, limit=1, offset=0
    )
    if existing_total == 0:
        database.backfill_endgame_cycle_history()

    filter_mode = None if clean_mode == "all" else clean_mode
    page_rows, total_history = database.get_endgame_cycle_history(
        clean_game, uid=active_uid or None, mode_id=filter_mode, limit=eff_limit, offset=eff_offset
    )
    agg_rows, _ = database.get_endgame_cycle_history(
        clean_game, uid=active_uid or None, mode_id=filter_mode, limit=200, offset=0
    )

    try:
        roster_data = await get_roster(clean_game)
    except Exception:
        roster_data = []
    if not isinstance(roster_data, list):
        roster_data = []

    current_eg = await get_endgame(clean_game, lang=clean_lang)
    effective_uid = str(current_eg.get("uid") or active_uid or "").strip()
    cost_ctx = _build_cost_context(clean_game, effective_uid)
    norm_fn = cost_ctx["normalize"]
    roster_map, roster_norm_map = _build_roster_lookups(roster_data, norm_fn)

    # 1. Timeline cronológica (mais antigo -> mais recente para o gráfico)
    cycle_timeline: List[Dict[str, Any]] = []
    for row in reversed(page_rows):
        battles = row.get("battles")
        wins = row.get("wins")
        no_reset = round((wins / battles) * 100.0, 1) if (battles and battles > 0 and wins is not None) else None
        side_costs = []
        for side in row.get("sides") or []:
            if isinstance(side, dict) and side.get("characters"):
                sc_val = 0
                for ch in side.get("characters") or []:
                    if not isinstance(ch, dict):
                        continue
                    rm = roster_map.get(str(ch.get("name") or "").lower()) or roster_norm_map.get(
                        norm_fn(str(ch.get("name") or ""))
                    )
                    cc, _, _, _, _ = _compute_char_cost(ch, rm, cost_ctx)
                    sc_val += cc
                side_costs.append(sc_val)
        cycle_timeline.append(
            {
                "schedule_id": row["schedule_id"],
                "mode_id": row["mode_id"],
                "season_name": row.get("season_name") or row["mode_id"],
                "start_time": row.get("start_time"),
                "end_time": row.get("end_time"),
                "stars": row.get("stars"),
                "max_stars": row.get("max_stars"),
                "cycles": row.get("total_cycles"),
                "score": row.get("total_score"),
                "av": row.get("total_av"),
                "clear_time_sec": row.get("clear_time_sec"),
                "battles": battles,
                "wins": wins,
                "no_reset_rate": no_reset,
                "team_cost_avg": _avg_opt([float(x) for x in side_costs]),
                "synced_at": row.get("synced_at") or "",
            }
        )

    # 1.1 Diff: Ciclo Atual vs Ciclo Anterior do mesmo modo
    cycle_diff: Optional[Dict[str, Any]] = None
    if agg_rows:
        cur_row = agg_rows[0]
        prev_row = next(
            (r for r in agg_rows[1:] if r["mode_id"] == cur_row["mode_id"] and r["schedule_id"] != cur_row["schedule_id"]),
            None,
        )

        def _chars_set(r: Dict[str, Any]) -> Dict[str, str]:
            out: Dict[str, str] = {}
            for s in r.get("sides") or []:
                for ch in (s.get("characters") or []) if isinstance(s, dict) else []:
                    if not isinstance(ch, dict):
                        continue
                    nm = str(ch.get("name") or "").strip()
                    if not nm or "bangboo" in str(ch.get("element") or "").lower() or "(bangboo)" in nm.lower():
                        continue
                    out[norm_fn(nm)] = nm
            return out

        cur_chars = _chars_set(cur_row)
        if prev_row:
            prev_chars = _chars_set(prev_row)
            new_c = [v for k, v in cur_chars.items() if k not in prev_chars]
            drop_c = [v for k, v in prev_chars.items() if k not in cur_chars]
            d_stars = (
                (cur_row["stars"] - prev_row["stars"])
                if (cur_row.get("stars") is not None and prev_row.get("stars") is not None)
                else None
            )
            d_cycles = (
                (cur_row["total_cycles"] - prev_row["total_cycles"])
                if (cur_row.get("total_cycles") is not None and prev_row.get("total_cycles") is not None)
                else None
            )
            d_score = (
                (cur_row["total_score"] - prev_row["total_score"])
                if (cur_row.get("total_score") is not None and prev_row.get("total_score") is not None)
                else None
            )
            d_av = (
                (cur_row["total_av"] - prev_row["total_av"])
                if (cur_row.get("total_av") is not None and prev_row.get("total_av") is not None)
                else None
            )
            d_time = (
                (cur_row["clear_time_sec"] - prev_row["clear_time_sec"])
                if (cur_row.get("clear_time_sec") is not None and prev_row.get("clear_time_sec") is not None)
                else None
            )
            cur_side_sigs = {
                tuple(sorted(norm_fn(str(c.get("name") or "")) for c in (s.get("characters") or [])))
                for s in (cur_row.get("sides") or [])
                if isinstance(s, dict)
            }
            prev_side_sigs = {
                tuple(sorted(norm_fn(str(c.get("name") or "")) for c in (s.get("characters") or [])))
                for s in (prev_row.get("sides") or [])
                if isinstance(s, dict)
            }
            cycle_diff = {
                "mode_id": cur_row["mode_id"],
                "current_schedule_id": cur_row["schedule_id"],
                "previous_schedule_id": prev_row["schedule_id"],
                "has_previous": True,
                "delta_stars": d_stars,
                "delta_cycles": d_cycles,
                "delta_score": d_score,
                "delta_av": d_av,
                "delta_clear_time_sec": d_time,
                "teams_changed": len(cur_side_sigs - prev_side_sigs),
                "new_characters": sorted(new_c),
                "dropped_characters": sorted(drop_c),
            }
        else:
            cycle_diff = {
                "mode_id": cur_row["mode_id"],
                "current_schedule_id": cur_row["schedule_id"],
                "previous_schedule_id": None,
                "has_previous": False,
                "teams_changed": 0,
                "new_characters": [],
                "dropped_characters": [],
            }

    # 2. Cost & RV por lado do ciclo atual
    side_telemetry: List[Dict[str, Any]] = []
    cur_stars_sum = 0
    cur_max_stars_sum = 0
    all_side_costs: List[float] = []
    all_side_rvs: List[float] = []
    latest_no_reset: Optional[float] = None

    for mode in current_eg.get("modes") or []:
        mid = str(mode.get("id") or "")
        if filter_mode and mid != filter_mode:
            continue
        if isinstance(mode.get("stars"), int) and not mode.get("cycle_ended"):
            cur_stars_sum += mode["stars"]
        if isinstance(mode.get("max_stars"), int):
            cur_max_stars_sum += mode["max_stars"]
        if mode.get("total_battles") and mode.get("total_wins") is not None:
            latest_no_reset = round((float(mode["total_wins"]) / max(1.0, float(mode["total_battles"]))) * 100.0, 1)

        for team in mode.get("teams") or []:
            chars_out: List[Dict[str, Any]] = []
            for ch in team.get("characters") or []:
                chars_out.append(
                    {
                        "name": str(ch.get("name") or ""),
                        "id": str(ch.get("id") or ""),
                        "icon_url": _proxy_avatar(str(ch.get("icon") or "")),
                        "element": str(ch.get("element") or ""),
                        "rarity": 5 if _is_five_star_rarity(ch.get("rarity", 4)) else 4,
                        "rank_str": str(ch.get("rank_str") or ""),
                        "level": int(ch.get("level") or 80),
                        "rv_score": float(ch.get("rv_score") or 0.0),
                        "rv_grade": str(ch.get("rv_grade") or "N/A"),
                        "weapon_name": str(ch.get("weapon_name") or ""),
                        "weapon_icon_url": str(ch.get("weapon_icon") or ""),
                        "weapon_rarity": int(ch.get("weapon_rarity") or 4),
                        "weapon_rank": int(ch.get("weapon_rank") or 1),
                        "cost_contribution": int(ch.get("cost_contribution") or 0),
                    }
                )
            t_cost = int(team.get("team_cost") or 0)
            t_rv = float(team.get("avg_rv_score") or 0.0)
            all_side_costs.append(float(t_cost))
            if t_rv > 0:
                all_side_rvs.append(t_rv)
            boss = team.get("boss") if isinstance(team.get("boss"), dict) else {}
            side_telemetry.append(
                {
                    "mode_id": mid,
                    "side_name": str(team.get("name") or ""),
                    "team_cost": t_cost,
                    "avg_rv_score": t_rv,
                    "avg_rv_grade": str(team.get("avg_rv_grade") or "N/A"),
                    "cycles": team.get("cycles_used") if team.get("cycles_used") is not None else mode.get("cycles_used"),
                    "score": team.get("score"),
                    "av": team.get("action_value_used"),
                    "clear_time_sec": team.get("clear_time_seconds"),
                    "boss_name": boss.get("name"),
                    "boss_icon_url": str(boss.get("icon") or ""),
                    "characters": chars_out,
                }
            )

    # 3, 4 & 6. MVPs, Núcleos & Mapa de Chefes sobre os ciclos arquivados
    mvp_agg: Dict[str, Dict[str, Any]] = {}
    core_agg: Dict[Tuple[str, ...], Dict[str, Any]] = {}
    boss_agg: Dict[str, Dict[str, Any]] = {}
    used_recent_keys: Set[str] = set()
    total_sides = 0
    total_cycle_records = len(agg_rows)

    for r_idx, row in enumerate(agg_rows):
        mid = row["mode_id"]
        row_cycles = row.get("total_cycles")
        row_score = row.get("total_score")
        row_av = row.get("total_av")
        seen_in_row: Set[str] = set()

        for side in row.get("sides") or []:
            if not isinstance(side, dict):
                continue
            total_sides += 1
            side_cycles = side.get("cycles_used") if side.get("cycles_used") is not None else row_cycles
            side_score = side.get("score") if side.get("score") is not None else row_score
            side_av = side.get("action_value_used") if side.get("action_value_used") is not None else row_av

            # Chefes
            boss = side.get("boss") if isinstance(side.get("boss"), dict) else None
            b_name = str(boss.get("name") or "").strip() if boss else ""
            if b_name:
                b_key = norm_fn(b_name) or b_name.lower()
                ba = boss_agg.setdefault(
                    b_key,
                    {
                        "name": b_name,
                        "icon_url": _proxy_tactical_icon(str(boss.get("icon") or ""), width=64),
                        "appearances": 0,
                        "modes": set(),
                        "cycles": [],
                        "scores": [],
                        "avs": [],
                    },
                )
                ba["appearances"] += 1
                ba["modes"].add(mid)
                if not ba["icon_url"] and boss.get("icon"):
                    ba["icon_url"] = _proxy_tactical_icon(str(boss.get("icon") or ""), width=64)
                if side_cycles is not None:
                    ba["cycles"].append((mid, float(side_cycles)))
                if side_score is not None:
                    ba["scores"].append((mid, float(side_score)))
                if side_av is not None:
                    ba["avs"].append((mid, float(side_av)))

            # Membros do lado (exclui Bangboo para MVPs e núcleos)
            side_members: Dict[str, Dict[str, Any]] = {}
            for ch in side.get("characters") or []:
                if not isinstance(ch, dict):
                    continue
                nm = str(ch.get("name") or "").strip()
                if not nm or "bangboo" in str(ch.get("element") or "").lower() or "(bangboo)" in nm.lower():
                    continue
                nk = norm_fn(nm)
                if not nk:
                    continue
                rm = roster_map.get(nm.lower()) or roster_norm_map.get(nk)
                display_name = str((rm or {}).get("name") or nm)
                icon_url = _proxy_avatar(str((rm or {}).get("icon") or ch.get("icon") or ""))
                elem = str((rm or {}).get("element") or ch.get("element") or "")
                side_members[nk] = {
                    "name": display_name,
                    "icon_url": icon_url,
                    "element": elem,
                    "id": str((rm or {}).get("id") or ch.get("id") or ""),
                    "rarity": 5 if _is_five_star_rarity((rm or {}).get("rarity", ch.get("rarity", 4))) else 4,
                    "rank_str": str((rm or {}).get("rank_str") or ch.get("rank_str") or ""),
                    "rv_score": float((rm or {}).get("overall_score") or 0.0),
                    "rv_grade": str((rm or {}).get("overall_grade") or "N/A"),
                }

            if r_idx < 6:
                used_recent_keys.update(side_members.keys())

            for nk, meta in side_members.items():
                ma = mvp_agg.setdefault(
                    nk,
                    {
                        **meta,
                        "appearances": 0,
                        "cycle_hits": 0,
                        "modes": set(),
                        "cycles": [],
                        "scores": [],
                        "avs": [],
                    },
                )
                ma["appearances"] += 1
                if nk not in seen_in_row:
                    ma["cycle_hits"] += 1
                    seen_in_row.add(nk)
                ma["modes"].add(mid)
                if side_cycles is not None:
                    ma["cycles"].append((mid, float(side_cycles)))
                if side_score is not None:
                    ma["scores"].append((mid, float(side_score)))
                if side_av is not None:
                    ma["avs"].append((mid, float(side_av)))

            # Pares e trios (núcleos)
            member_keys = sorted(side_members.keys())
            for k_size in (2, 3):
                if len(member_keys) < k_size:
                    continue
                for combo in combinations(member_keys, k_size):
                    ca = core_agg.setdefault(
                        combo,
                        {
                            "size": k_size,
                            "members": [
                                {
                                    "name": side_members[ck]["name"],
                                    "icon_url": side_members[ck]["icon_url"],
                                    "element": side_members[ck]["element"],
                                }
                                for ck in combo
                            ],
                            "appearances": 0,
                            "cycles": [],
                            "scores": [],
                            "avs": [],
                        },
                    )
                    ca["appearances"] += 1
                    if side_cycles is not None:
                        ca["cycles"].append((mid, float(side_cycles)))
                    if side_score is not None:
                        ca["scores"].append((mid, float(side_score)))
                    if side_av is not None:
                        ca["avs"].append((mid, float(side_av)))

    character_usage: List[Dict[str, Any]] = []
    denom_cycles = max(1, total_cycle_records)
    for ma in mvp_agg.values():
        usage_pct = round(min(100.0, (ma["cycle_hits"] / denom_cycles) * 100.0), 1)
        character_usage.append(
            {
                "name": ma["name"],
                "id": ma["id"],
                "icon_url": ma["icon_url"],
                "element": ma["element"],
                "rarity": ma["rarity"],
                "rank_str": ma["rank_str"],
                "appearances": ma["appearances"],
                "usage_rate_pct": usage_pct,
                "modes": sorted(ma["modes"]),
                "avg_cycles": _avg_same_mode(ma["cycles"]),
                "avg_score": _avg_same_mode(ma["scores"]),
                "avg_av": _avg_same_mode(ma["avs"]),
                "rv_score": round(ma["rv_score"], 1),
                "rv_grade": ma["rv_grade"],
            }
        )
    character_usage.sort(key=lambda x: (-x["appearances"], -x["usage_rate_pct"], x["name"].lower()))

    synergy_cores: List[Dict[str, Any]] = []
    for ca in core_agg.values():
        if ca["appearances"] < 2:
            continue
        synergy_cores.append(
            {
                "size": ca["size"],
                "members": ca["members"],
                "appearances": ca["appearances"],
                "avg_cycles": _avg_same_mode(ca["cycles"]),
                "avg_score": _avg_same_mode(ca["scores"]),
                "avg_av": _avg_same_mode(ca["avs"]),
            }
        )
    synergy_cores.sort(key=lambda x: (-x["appearances"], -x["size"]))
    synergy_cores = synergy_cores[:12]

    boss_history: List[Dict[str, Any]] = []
    for ba in boss_agg.values():
        boss_history.append(
            {
                "name": ba["name"],
                "icon_url": ba["icon_url"],
                "appearances": ba["appearances"],
                "modes": sorted(ba["modes"]),
                "avg_cycles": _avg_same_mode(ba["cycles"]),
                "avg_score": _avg_same_mode(ba["scores"]),
                "avg_av": _avg_same_mode(ba["avs"]),
            }
        )
    boss_history.sort(key=lambda x: (-x["appearances"], x["name"].lower()))

    # 5. Banco de Reservas (5★/Rank S forte >= A ou alto custo em tiros fora dos clears recentes)
    gacha_costs, has_gacha = _extract_gacha_costs_map(clean_game, effective_uid, norm_fn)
    strong_grades = {"SSS", "SS", "S", "A"}
    benched_report: List[Dict[str, Any]] = []
    for rc in roster_data:
        if not isinstance(rc, dict):
            continue
        r_name = str(rc.get("name") or "").strip()
        if not r_name:
            continue
        r_norm = norm_fn(r_name)
        if r_norm in used_recent_keys:
            continue
        if not _is_five_star_rarity(rc.get("rarity", 4)):
            continue
        rv_sc = float(rc.get("overall_score") or 0.0)
        rv_gr = str(rc.get("overall_grade") or (_score_to_rv_grade(rv_sc) if rv_sc > 0 else "N/A")).upper().strip()
        pulls_spent = int(gacha_costs.get(r_norm, 0))
        is_strong = rv_gr in strong_grades
        is_expensive = pulls_spent >= 90
        if not (is_strong or is_expensive):
            continue
        reasons = []
        if is_strong:
            reasons.append(f"Build {rv_gr} ({rv_sc:.0f}%)")
        if is_expensive:
            reasons.append(f"{pulls_spent} tiros" if clean_lang == "pt" else f"{pulls_spent} pulls")
        benched_report.append(
            {
                "name": r_name,
                "id": str(rc.get("id") or ""),
                "icon_url": _proxy_avatar(str(rc.get("icon") or "")),
                "element": str(rc.get("element") or ""),
                "rank_str": str(rc.get("rank_str") or ""),
                "level": int(rc.get("level") or 1),
                "rv_score": round(rv_sc, 1),
                "rv_grade": rv_gr,
                "true_cost_pulls": pulls_spent,
                "reason": " • ".join(reasons),
            }
        )
    benched_report.sort(key=lambda x: (-x["rv_score"], -x["true_cost_pulls"], x["name"].lower()))

    avg_rv_all = _avg_opt(all_side_rvs) or 0.0
    res = {
        "status": "success",
        "game_id": clean_game,
        "uid": effective_uid,
        "mode_filter": clean_mode,
        "total_history_records": total_history,
        "limit": eff_limit,
        "offset": eff_offset,
        "summary": {
            "current_stars": cur_stars_sum,
            "current_max_stars": cur_max_stars_sum,
            "avg_team_cost": _avg_opt(all_side_costs) or 0.0,
            "avg_rv_score": avg_rv_all,
            "avg_rv_grade": _score_to_rv_grade(avg_rv_all) if avg_rv_all > 0 else "N/A",
            "archived_cycles": total_history,
            "no_reset_rate": latest_no_reset,
            "total_sides_analyzed": total_sides,
        },
        "cycle_timeline": cycle_timeline,
        "cycle_diff": cycle_diff,
        "side_telemetry": side_telemetry,
        "character_usage": character_usage[:24],
        "synergy_cores": synergy_cores,
        "benched_report": benched_report[:18],
        "boss_history": boss_history[:16],
        "has_gacha_data": has_gacha,
    }
    _ENDGAME_ANALYTICS_CACHE[cache_key] = (now, res)
    return res

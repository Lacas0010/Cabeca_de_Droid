import asyncio
import re
from datetime import datetime, timedelta, timezone
import genshin
from genshin.models.model import parse_timestamp
from typing import Optional, Dict, List, Any, Tuple


def get_server_timezone(game_id: str, uid: Any) -> timezone:
    """Retorna o fuso horário do servidor HoYoverse com base no prefixo do UID."""
    g = (game_id or "").lower().strip()
    uid_str = str(uid or "").strip()
    if g == "zzz":
        if uid_str.startswith("10"):
            return timezone(timedelta(hours=-5))  # America
        if uid_str.startswith("15"):
            return timezone(timedelta(hours=1))   # Europe
        return timezone(timedelta(hours=8))       # Asia / TW / HK / MO
    # Genshin & HSR
    if uid_str.startswith("6"):
        return timezone(timedelta(hours=-5))      # America
    if uid_str.startswith("7"):
        return timezone(timedelta(hours=1))       # Europe
    return timezone(timedelta(hours=8))           # Asia / SAR / CN


def to_utc_iso(time_obj: Any, game_id: str, uid: Any) -> Optional[str]:
    """Converte datetime, PartialTime ou timestamp Unix da HoYoLAB para ISO-8601 UTC (...Z)."""
    if time_obj is None:
        return None
    try:
        if isinstance(time_obj, (int, float)):
            if time_obj <= 0:
                return None
            dt = datetime.fromtimestamp(float(time_obj), tz=timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        if isinstance(time_obj, str):
            raw = time_obj.strip()
            if not raw:
                return None
            if raw.isdigit():
                dt = datetime.fromtimestamp(float(raw), tz=timezone.utc)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=get_server_timezone(game_id, uid))
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        if isinstance(time_obj, datetime):
            dt = time_obj
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=get_server_timezone(game_id, uid))
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        dt_attr = getattr(time_obj, "datetime", None)
        if isinstance(dt_attr, datetime):
            dt = dt_attr
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=get_server_timezone(game_id, uid))
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        year = getattr(time_obj, "year", None)
        month = getattr(time_obj, "month", None)
        day = getattr(time_obj, "day", None)
        if year and month and day:
            hour = int(getattr(time_obj, "hour", 0) or 0)
            minute = int(getattr(time_obj, "minute", 0) or 0)
            second = int(getattr(time_obj, "second", 0) or 0)
            dt = datetime(int(year), int(month), int(day), hour, minute, second, tzinfo=get_server_timezone(game_id, uid))
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None
    return None


def _unix_field_to_utc_iso(value: Any, game_id: str, uid: Any) -> Optional[str]:
    """
    Converte um campo UnixDateTime do genshin.py em ISO UTC.

    A biblioteca devolve a hora local da máquina marcada como UTC. A releitura do mesmo epoch confirma o desvio;
    se uma versão futura corrigir isso, o valor passa sem mudança.
    """
    if isinstance(value, datetime) and value.tzinfo is not None:
        real = value.replace(tzinfo=None).astimezone(timezone.utc)
        if parse_timestamp(int(real.timestamp())) == value:
            value = real
    return to_utc_iso(value, game_id, uid)


def _coerce_non_neg_int(val: Any) -> Optional[int]:
    """Converte inteiros ou strings numéricas em int >= 0, preservando explicitamente o valor 0."""
    if val is None or isinstance(val, bool):
        return None
    try:
        if isinstance(val, (int, float)):
            iv = int(val)
            return iv if iv >= 0 else None
        raw = str(val).strip()
        if not raw:
            return None
        cleaned = raw.replace(".", "").replace(",", "")
        if cleaned.isdigit():
            return int(cleaned)
        return None
    except (TypeError, ValueError):
        return None


def _coerce_duration_seconds(val: Any) -> Optional[int]:
    """Converte timedelta, int, float ou string numérica em duração positiva em segundos."""
    if val is None or isinstance(val, bool):
        return None
    try:
        if isinstance(val, timedelta):
            secs = int(round(val.total_seconds()))
            return secs if secs > 0 else None
        if isinstance(val, (int, float)):
            secs = int(round(float(val)))
            return secs if secs > 0 else None
        raw = str(val).strip()
        if not raw:
            return None
        secs = int(round(float(raw)))
        return secs if secs > 0 else None
    except (TypeError, ValueError):
        return None


def format_duration_seconds(seconds: Any) -> Optional[str]:
    """Formata uma duração positiva em segundos para string compacta (ex.: '58s', '7m 31s')."""
    secs = _coerce_duration_seconds(seconds)
    if secs is None:
        return None
    if secs < 60:
        return f"{secs}s"
    mins, rem_s = divmod(secs, 60)
    if mins < 60:
        return f"{mins}m {rem_s:02d}s"
    hours, rem_m = divmod(mins, 60)
    return f"{hours}h {rem_m:02d}m {rem_s:02d}s"


def _parse_duration_to_seconds(text: Any) -> Optional[int]:
    """Converte texto de duração ('7m 31s', '58s', '1h 02m 05s') de volta para segundos."""
    if not text:
        return None
    raw = str(text).strip()
    m = re.match(r"^(?:(\d+)\s*h\s*)?(?:(\d+)\s*m\s*)?(?:(\d+)\s*s)?$", raw, re.IGNORECASE)
    if not m or not any(m.groups()):
        return _coerce_duration_seconds(raw)
    h = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    total = h * 3600 + mins * 60 + s
    return total if total > 0 else None


def _extract_schedule_id(payload: Any) -> Optional[str]:
    """Extrai schedule_id oficial da temporada ativa (HSR/Genshin/ZZZ) como string."""
    seasons = getattr(payload, "seasons", None) or []
    s0 = seasons[0] if seasons else None
    for candidate in (
        getattr(s0, "id", None) if s0 else None,
        getattr(payload, "schedule_id", None),
        getattr(payload, "season", None),
        getattr(payload, "zone_id", None),
        getattr(payload, "hadal_begin_time", None),
    ):
        if candidate is not None and str(candidate).strip():
            return str(candidate).strip()
    return None


def _extract_hsr_season_times(payload: Any, uid: Any) -> Tuple[Optional[str], Optional[str]]:
    """Extrai (begin_at, reset_at) em UTC ISO da temporada ativa de um modo endgame de HSR."""
    seasons = getattr(payload, "seasons", None) or []
    s0 = seasons[0] if seasons else None
    raw_begin = getattr(s0, "begin_time", None) if s0 else None
    raw_end = getattr(s0, "end_time", None) if s0 else None
    if raw_begin is None:
        raw_begin = getattr(payload, "begin_time", None)
    if raw_end is None:
        raw_end = getattr(payload, "end_time", None)
    return to_utc_iso(raw_begin, "hsr", uid), to_utc_iso(raw_end, "hsr", uid)


def _extract_theater_schedule_times(it_payload: Any, uid: Any) -> Tuple[Optional[str], Optional[str]]:
    """Extrai (begin_at, reset_at) da temporada ATUAL do Teatro Imaginário (datas[0].schedule)."""
    datas = getattr(it_payload, "datas", None) or []
    if not datas:
        return None, None
    return _theater_season_times(datas[0], uid)


def _theater_season_times(season: Any, uid: Any) -> Tuple[Optional[str], Optional[str]]:
    sched = getattr(season, "schedule", None)
    if not sched:
        return None, None
    # Prefere epoch Unix (int) pois é UTC exato, evitando offset fixo +08:00 do end_datetime
    raw_start = getattr(sched, "start_time", None)
    raw_end = getattr(sched, "end_time", None)
    if raw_start is None:
        raw_start = getattr(sched, "start_datetime", None)
    if raw_end is None:
        raw_end = getattr(sched, "end_datetime", None)
    return to_utc_iso(raw_start, "genshin", uid), to_utc_iso(raw_end, "genshin", uid)


async def extract_endgame_schedules(client: genshin.Client, game_id: str, uid: int) -> Dict[str, Dict[str, Optional[str]]]:
    """Busca apenas os horários oficiais de início/reset da temporada ativa de cada modo endgame na HoYoLAB."""
    g = (game_id or "").lower().strip()
    schedules: Dict[str, Dict[str, Optional[str]]] = {}

    if g == "hsr":
        fetchers = [
            ("moc", getattr(client, "get_starrail_challenge", None)),
            ("pure_fiction", getattr(client, "get_starrail_pure_fiction", None)),
            ("apocalyptic_shadow", getattr(client, "get_starrail_apc_shadow", None)),
        ]
        for mode_id, fn in fetchers:
            if not callable(fn):
                continue
            try:
                res = await fn(uid)
                begin_iso, end_iso = _extract_hsr_season_times(res, uid)
                if end_iso:
                    schedules[mode_id] = {"begin_at": begin_iso, "reset_at": end_iso}
            except Exception:
                pass
    elif g == "genshin":
        try:
            abyss = await client.get_genshin_spiral_abyss(uid)
            begin_iso = _unix_field_to_utc_iso(getattr(abyss, "start_time", None), "genshin", uid)
            end_iso = _unix_field_to_utc_iso(getattr(abyss, "end_time", None), "genshin", uid)
            if end_iso:
                schedules["spiral_abyss"] = {"begin_at": begin_iso, "reset_at": end_iso}
        except Exception:
            pass
        try:
            it = await client.get_imaginarium_theater(uid)
            begin_iso, end_iso = _extract_theater_schedule_times(it, uid)
            if end_iso:
                schedules["imaginarium_theater"] = {"begin_at": begin_iso, "reset_at": end_iso}
        except Exception:
            pass
    elif g == "zzz":
        try:
            shiyu = await client.get_shiyu_defense(uid)
            begin_iso = to_utc_iso(getattr(shiyu, "begin_time", None), "zzz", uid)
            end_iso = to_utc_iso(getattr(shiyu, "end_time", None), "zzz", uid)
            if end_iso:
                schedules["shiyu_defense"] = {"begin_at": begin_iso, "reset_at": end_iso}
        except Exception:
            pass
        da_fn = getattr(client, "get_deadly_assault", None)
        if callable(da_fn):
            try:
                da = await da_fn(uid)
                begin_iso = to_utc_iso(getattr(da, "start_time", None), "zzz", uid)
                end_iso = to_utc_iso(getattr(da, "end_time", None), "zzz", uid)
                if end_iso:
                    schedules["deadly_assault"] = {"begin_at": begin_iso, "reset_at": end_iso}
            except Exception:
                pass

    return schedules


def format_team_node(
    node_name: str,
    characters: list,
    monsters: list = None,
    char_map: Dict[str, str] = None,
    perf_parts: Optional[List[str]] = None,
) -> str:
    """Formata os detalhes de uma metade/nó do endgame para texto Markdown."""
    if not characters:
        return ""

    lines = [f"    - **{node_name}:**"]
    # Formata personagens
    char_names = []
    for c in characters:
        name = getattr(c, "name", None)
        if not name and hasattr(c, "id"):
            cid = str(c.id)
            name = char_map.get(cid, f"Desconhecido (ID: {cid})") if char_map else f"Avatar {cid}"
        elif not name:
            name = "Desconhecido"

        level = getattr(c, "level", "?")
        char_names.append(f"{name} (Nv.{level})")
    lines.append(f"      • Equipe: {', '.join(char_names)}")

    clean_perf = [str(p).strip() for p in (perf_parts or []) if p is not None and str(p).strip()]
    if clean_perf:
        lines.append(f"      • Desempenho: {' | '.join(clean_perf)}")

    # Formata monstros (se disponível)
    if monsters:
        monster_names = []
        for m in monsters:
            m_name = getattr(m, "name", "Inimigo")
            m_level = getattr(m, "level", "?")
            monster_names.append(f"{m_name} (Nv.{m_level})")
        lines.append(f"      • Inimigos: {', '.join(monster_names)}")

    return "\n".join(lines)


_RE_IDE_URL = re.compile(r"/(UI_AvatarIcon_|UI_Gacha_AvatarImg_|UI_Costume_)ide_")
_RE_HOYO_TAGS = re.compile(r"</?(?:color(?:=[^>]*)?|i|b|u|size(?:=[^>]*)?)>", re.IGNORECASE)
_RE_HOYO_LINKS = re.compile(r"\{/?LINK(?:#[^}]*)?\}", re.IGNORECASE)
_RE_MULTI_SPACE = re.compile(r"[ \t]{2,}")


def _clean_hoyolab_markup(text: Any) -> str:
    """Remove marcações proprietárias da HoYoLAB (<color>, {LINK#...}) para exibição limpa em tooltips."""
    if not text:
        return ""
    cleaned = str(text)
    cleaned = cleaned.replace("\\n", "\n")
    cleaned = _RE_HOYO_TAGS.sub("", cleaned)
    cleaned = _RE_HOYO_LINKS.sub("", cleaned)
    lines = [_RE_MULTI_SPACE.sub(" ", ln).strip() for ln in cleaned.splitlines()]
    return "\n".join(ln for ln in lines if ln).strip()


def _field_val(obj: Any, *keys: str, default: Any = None) -> Any:
    """Lê o primeiro campo disponível em um objeto Pydantic/dataclass ou dict."""
    if obj is None:
        return default
    is_dict = isinstance(obj, dict)
    for key in keys:
        val = obj.get(key) if is_dict else getattr(obj, key, None)
        if val is not None and val != "":
            return val
    return default


def _extract_boss_entry(boss_obj: Any) -> Optional[Dict[str, Any]]:
    """Normaliza metadados de chefe (nome, ícone e nível opcional) a partir de objeto ou dict."""
    if not boss_obj:
        return None
    name = _clean_hoyolab_markup(_field_val(boss_obj, "name", "name_mi18n", default=""))
    icon = str(_field_val(boss_obj, "icon", "badge_icon", default="") or "").strip()
    level = _field_val(boss_obj, "level", default=None)
    if not name and not icon:
        return None
    entry: Dict[str, Any] = {
        "name": name or "Chefe",
        "icon": icon,
    }
    if level is not None and str(level).strip() != "":
        entry["level"] = level
    return entry


def _extract_buff_entry(
    buff_obj: Any,
    kind: str = "buff",
    level: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """Normaliza metadados de buff/bênção/evento para exibição nos cards de endgame."""
    if not buff_obj:
        return None
    name = _clean_hoyolab_markup(_field_val(buff_obj, "name", "name_mi18n", default=""))
    icon = str(_field_val(buff_obj, "icon", default="") or "").strip()
    desc = _clean_hoyolab_markup(_field_val(buff_obj, "description", "desc", "desc_mi18n", default=""))
    simple_desc = _clean_hoyolab_markup(
        _field_val(buff_obj, "simple_description", "simple_desc", "simple_desc_mi18m", default="")
    )
    eff_level = level if level is not None else _field_val(buff_obj, "level", default=None)

    # Bênçãos Brilhantes (Teatro Imaginário) armazenam descrições detalhadas em level_effect[]
    if not desc:
        level_effects = _field_val(buff_obj, "level_effect", default=None)
        if isinstance(level_effects, list) and level_effects:
            effect_lines = []
            for le in level_effects:
                le_name = _clean_hoyolab_markup(_field_val(le, "name", default=""))
                le_desc = _clean_hoyolab_markup(_field_val(le, "desc", "description", default=""))
                if le_desc:
                    effect_lines.append(f"{le_name}: {le_desc}" if le_name and le_name != name else le_desc)
            if effect_lines:
                desc = "\n".join(effect_lines)

    if not name and not icon:
        return None
    entry: Dict[str, Any] = {
        "name": name or "Buff",
        "icon": icon,
        "desc": desc or simple_desc,
        "kind": kind,
    }
    if simple_desc and simple_desc != entry["desc"]:
        entry["simple_desc"] = simple_desc
    if eff_level is not None:
        try:
            lvl_int = int(eff_level)
            if lvl_int > 0:
                entry["level"] = lvl_int
        except (TypeError, ValueError):
            pass
    return entry


def _extract_apc_season_bosses(apc_payload: Any) -> Dict[int, Dict[str, Any]]:
    """Mapeia os chefes da temporada ativa da Sombra Apocalíptica para os lados 1, 2 e 3."""
    bosses_by_side: Dict[int, Dict[str, Any]] = {}
    seasons = getattr(apc_payload, "seasons", None) or []
    s0 = seasons[0] if seasons else None
    if not s0:
        return bosses_by_side
    side_attrs = [
        (1, ("upper_boss",)),
        (2, ("lower_boss",)),
        (3, ("starward_boss", "tierce_boss")),
    ]
    for side_idx, attrs in side_attrs:
        for attr in attrs:
            raw_boss = getattr(s0, attr, None)
            if raw_boss is None and hasattr(s0, "model_extra") and isinstance(s0.model_extra, dict):
                raw_boss = s0.model_extra.get(attr)
            parsed = _extract_boss_entry(raw_boss)
            if parsed:
                bosses_by_side[side_idx] = parsed
                break
    return bosses_by_side


def _extract_theater_act_tactical(
    act: Any,
    raw_act: Optional[dict] = None,
) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Extrai chefe/inimigos e buffs (Bênçãos Brilhantes, Bônus Maravilhosos e Cartas) de um Ato do Teatro."""
    boss: Optional[Dict[str, Any]] = None
    monsters: List[Dict[str, Any]] = []
    raw_enemies = None
    if raw_act and isinstance(raw_act, dict):
        raw_enemies = raw_act.get("enemies")
    if not raw_enemies:
        raw_enemies = getattr(act, "enemies", None)
    if isinstance(raw_enemies, list) and raw_enemies:
        for e in raw_enemies:
            e_name = _clean_hoyolab_markup(_field_val(e, "name", default="Inimigo"))
            e_icon = str(_field_val(e, "icon", default="") or "").strip()
            e_lvl = _field_val(e, "level", default=None)
            m_item: Dict[str, Any] = {"name": e_name or "Inimigo"}
            if e_lvl is not None:
                m_item["level"] = e_lvl
            if e_icon:
                m_item["icon"] = e_icon
            monsters.append(m_item)
        round_id = getattr(act, "round_id", None) or (raw_act.get("round_id") if isinstance(raw_act, dict) else None)
        if len(monsters) == 1 and monsters[0].get("icon"):
            boss = _extract_boss_entry(monsters[0])
        elif round_id in (3, 6, 8, 10) and monsters and monsters[0].get("icon"):
            boss = _extract_boss_entry(monsters[0])

    buffs: List[Dict[str, Any]] = []
    seen_keys = set()

    def _add_buff(entry: Optional[Dict[str, Any]]) -> None:
        if not entry:
            return
        dedup_key = (entry.get("name", "").lower(), entry.get("icon", ""), entry.get("kind", ""))
        if dedup_key in seen_keys:
            return
        seen_keys.add(dedup_key)
        buffs.append(entry)

    # 1. Bênçãos Brilhantes (splendour_buff.buffs do payload bruto ou atributo direto)
    splendour = None
    if raw_act and isinstance(raw_act, dict):
        splendour = raw_act.get("splendour_buff")
    if not splendour:
        splendour = getattr(act, "splendour_buff", None)
    splendour_list = _field_val(splendour, "buffs", default=None) if splendour else None
    if isinstance(splendour_list, list):
        for sb in splendour_list:
            _add_buff(_extract_buff_entry(sb, kind="blessing"))

    # 2. Bônus Maravilhosos (wondroud_booms / buffs)
    wondrous_list = getattr(act, "wondroud_booms", None) or (
        raw_act.get("buffs") if isinstance(raw_act, dict) else None
    )
    if isinstance(wondrous_list, list):
        for wb in wondrous_list:
            _add_buff(_extract_buff_entry(wb, kind="buff"))

    # 3. Eventos / Cartas Misteriosas (mystery_caches / choice_cards)
    cards_list = getattr(act, "mystery_caches", None) or (
        raw_act.get("choice_cards") if isinstance(raw_act, dict) else None
    )
    if isinstance(cards_list, list):
        for cc in cards_list:
            _add_buff(_extract_buff_entry(cc, kind="card"))

    return boss, buffs, monsters


async def _fetch_theater_raw_detail(
    client: genshin.Client, uid: int, target_schedule_id: Any = None
) -> Tuple[Dict[int, dict], Optional[int]]:
    """Obtém mapa {round_id: raw_act_dict} e total_use_time do Teatro Imaginário via payload bruto."""
    try:
        raw_payload = await client.get_imaginarium_theater(uid, raw=True)
    except TypeError:
        return {}, None
    except Exception:
        return {}, None

    if not isinstance(raw_payload, dict):
        return {}, None
    data_list = raw_payload.get("data") or []
    if not isinstance(data_list, list) or not data_list:
        return {}, None

    selected = None
    if target_schedule_id is not None:
        for item in data_list:
            sched = item.get("schedule") if isinstance(item, dict) else None
            if isinstance(sched, dict) and str(sched.get("schedule_id", "")) == str(target_schedule_id):
                selected = item
                break
    if selected is None:
        for item in data_list:
            if isinstance(item, dict) and item.get("has_detail_data"):
                selected = item
                break
    if selected is None:
        selected = data_list[0] if isinstance(data_list[0], dict) else None
    if not isinstance(selected, dict):
        return {}, None

    detail = selected.get("detail") or {}
    raw_total_time: Optional[int] = None
    if isinstance(detail, dict):
        fight_stat = detail.get("fight_statisic") or detail.get("fight_statistic") or {}
        if isinstance(fight_stat, dict):
            raw_total_time = _coerce_duration_seconds(fight_stat.get("total_use_time"))

    rounds_data = detail.get("rounds_data") if isinstance(detail, dict) else None
    if not isinstance(rounds_data, list):
        return {}, raw_total_time

    out: Dict[int, dict] = {}
    for rd in rounds_data:
        if isinstance(rd, dict) and rd.get("round_id") is not None:
            try:
                out[int(rd["round_id"])] = rd
            except (TypeError, ValueError):
                pass
    return out, raw_total_time


async def _fetch_theater_raw_rounds_map(client: genshin.Client, uid: int, target_schedule_id: Any = None) -> Dict[int, dict]:
    """Obtém mapa {round_id: raw_act_dict} do Teatro Imaginário para enriquecer Bênçãos Brilhantes e Chefes."""
    rounds_map, _ = await _fetch_theater_raw_detail(client, uid, target_schedule_id)
    return rounds_map


def _build_abyss_floor_payload(
    abyss: Any, floor: Any, roster_map: Optional[Dict[str, dict]] = None
) -> Dict[str, Any]:
    """Constrói estágio, métricas reais (batalhas/vitórias/estrelas) e equipes de todas as câmaras do Abismo Espiral."""
    chambers = sorted(getattr(floor, "chambers", None) or [], key=lambda c: getattr(c, "chamber", 0) or 0)
    if len(chambers) > 1:
        stage_name = f"Piso {floor.floor} (Câmaras {chambers[0].chamber}–{chambers[-1].chamber})"
    elif len(chambers) == 1:
        stage_name = f"Piso {floor.floor} (Câmara {chambers[0].chamber})"
    else:
        stage_name = f"Piso {floor.floor}"

    total_battles = _coerce_non_neg_int(getattr(abyss, "total_battles", None))
    total_wins = _coerce_non_neg_int(getattr(abyss, "total_wins", None))

    teams: List[Dict[str, Any]] = []
    md_nodes: List[str] = []
    multi_chamber = len(chambers) > 1

    for idx, ch in enumerate(chambers, 1):
        raw_ch_num = getattr(ch, "chamber", None)
        ch_num = int(raw_ch_num) if raw_ch_num is not None else idx
        ch_stars = _coerce_non_neg_int(getattr(ch, "stars", None))
        ch_max_stars = _coerce_non_neg_int(getattr(ch, "max_stars", None))
        perf = [f"Estrelas: {ch_stars}/{ch_max_stars}"] if (ch_stars is not None and ch_max_stars is not None) else None

        battles = sorted(getattr(ch, "battles", None) or [], key=lambda b: getattr(b, "half", 0) or 0)
        for b in battles:
            half_num = int(getattr(b, "half", 1) or 1)
            if multi_chamber:
                node_name = f"Câmara {ch_num} — {'1ª Metade' if half_num == 1 else '2ª Metade'}"
            else:
                node_name = "Primeira Metade" if half_num == 1 else "Segunda Metade"

            monsters = []
            if half_num == 1 and hasattr(ch, "first_half_enemies"):
                monsters = ch.first_half_enemies or []
            elif half_num == 2 and hasattr(ch, "second_half_enemies"):
                monsters = ch.second_half_enemies or []

            raw_chars = getattr(b, "characters", []) or []
            node_md = format_team_node(node_name, raw_chars, monsters, perf_parts=perf)
            if node_md:
                md_nodes.append(node_md)

            n_chars = [_build_char_node_data(c, roster_map=roster_map) for c in raw_chars]
            n_monsters = []
            for m in monsters:
                m_item = {"name": getattr(m, "name", "Inimigo"), "level": getattr(m, "level", 100)}
                m_icon = str(getattr(m, "icon", "") or "").strip()
                if m_icon:
                    m_item["icon"] = m_icon
                n_monsters.append(m_item)

            team_entry: Dict[str, Any] = {
                "name": node_name,
                "chamber": ch_num,
                "half": half_num,
                "characters": n_chars,
                "monsters": n_monsters,
            }
            if ch_stars is not None:
                team_entry["stars"] = ch_stars
            if ch_max_stars is not None:
                team_entry["max_stars"] = ch_max_stars
            teams.append(team_entry)

    return {
        "stage_name": stage_name,
        "total_battles": total_battles,
        "total_wins": total_wins,
        "teams": teams,
        "md_nodes": md_nodes,
    }


async def extract_endgame_tactical_meta(
    client: genshin.Client,
    game_id: str,
    uid: int,
    roster_map: Optional[Dict[str, dict]] = None,
) -> Dict[str, Any]:
    """Busca metadados táticos (chefes, buffs, tempos, ciclos e pontuações) para enriquecer cards salvos."""
    g = (game_id or "").lower().strip()
    meta: Dict[str, Any] = {}

    if g == "hsr":
        try:
            moc = await client.get_starrail_challenge(uid)
            if getattr(moc, "floors", None):
                floor = moc.floors[0]
                cycles_used = _coerce_non_neg_int(getattr(floor, "round_num", None))
                moc_meta: Dict[str, Any] = {}
                if cycles_used is not None:
                    moc_meta["cycles_used"] = cycles_used
                    moc_meta["metric_label"] = "Ciclos Gastos"
                    moc_meta["metric_value"] = str(cycles_used)
                if moc_meta:
                    meta["moc"] = {"mode_meta": moc_meta, "teams": []}
        except Exception:
            pass

        try:
            pf = await client.get_starrail_pure_fiction(uid)
            if getattr(pf, "floors", None):
                floor = pf.floors[0]
                pf_cycles = _coerce_non_neg_int(getattr(floor, "round_num", None))
                pf_teams = []
                for n_idx, n_obj in enumerate([floor.node_1, floor.node_2, getattr(floor, "node_3", None)], 1):
                    if not n_obj:
                        continue
                    buff_entry = _extract_buff_entry(getattr(n_obj, "buff", None), kind="buff")
                    n_score = _coerce_non_neg_int(getattr(n_obj, "score", None))
                    t_item: Dict[str, Any] = {
                        "name": f"Lado {n_idx}",
                        "boss": None,
                        "buffs": [buff_entry] if buff_entry else [],
                    }
                    if n_score is not None:
                        t_item["score"] = n_score
                    pf_teams.append(t_item)
                if pf_teams or pf_cycles is not None:
                    mode_meta = {"cycles_used": pf_cycles} if pf_cycles is not None else {}
                    meta["pure_fiction"] = {"mode_meta": mode_meta, "teams": pf_teams}
        except Exception:
            pass

        try:
            apc = await client.get_starrail_apc_shadow(uid)
            if getattr(apc, "floors", None):
                floor = apc.floors[0]
                boss_map = _extract_apc_season_bosses(apc)
                apc_teams = []
                av_vals: List[int] = []
                all_have_av = True
                for n_idx, n_obj in enumerate([floor.node_1, floor.node_2, getattr(floor, "node_3", None)], 1):
                    if not n_obj:
                        continue
                    buff_entry = _extract_buff_entry(getattr(n_obj, "buff", None), kind="buff")
                    n_score = _coerce_non_neg_int(getattr(n_obj, "score", None))
                    boss_def = bool(getattr(n_obj, "boss_defeated", False))
                    av_used = (4000 - n_score) if (boss_def and n_score is not None and 2000 <= n_score <= 4000) else None
                    t_item: Dict[str, Any] = {
                        "name": f"Lado {n_idx}",
                        "boss": boss_map.get(n_idx),
                        "buffs": [buff_entry] if buff_entry else [],
                    }
                    if n_score is not None:
                        t_item["score"] = n_score
                    if av_used is not None:
                        t_item["action_value_used"] = av_used
                        av_vals.append(av_used)
                    else:
                        all_have_av = False
                    apc_teams.append(t_item)
                if apc_teams:
                    mode_meta = {"action_value_used": sum(av_vals)} if (all_have_av and av_vals) else {}
                    meta["apocalyptic_shadow"] = {"mode_meta": mode_meta, "teams": apc_teams}
        except Exception:
            pass

    elif g == "genshin":
        try:
            abyss = await client.get_genshin_spiral_abyss(uid)
            if not getattr(abyss, "floors", None):
                try:
                    abyss = await client.get_genshin_spiral_abyss(uid, previous=True)
                except Exception:
                    pass
            if getattr(abyss, "floors", None):
                floor = abyss.floors[-1]
                payload = _build_abyss_floor_payload(abyss, floor, roster_map=roster_map)
                abyss_meta: Dict[str, Any] = {"stage": payload["stage_name"]}
                if payload["total_battles"] is not None:
                    abyss_meta["total_battles"] = payload["total_battles"]
                if payload["total_wins"] is not None:
                    abyss_meta["total_wins"] = payload["total_wins"]
                abyss_teams = payload["teams"]
                if abyss_meta or abyss_teams:
                    meta["spiral_abyss"] = {"mode_meta": abyss_meta, "teams": abyss_teams}
        except Exception:
            pass

        try:
            it = await client.get_imaginarium_theater(uid)
            datas = getattr(it, "datas", None) or []
            target_data = next((d for d in datas if getattr(d, "has_data", False)), datas[0] if datas else None)
            if target_data and getattr(target_data, "acts", None):
                sched_id = getattr(getattr(target_data, "schedule", None), "id", None)
                raw_rounds, raw_total_time = await _fetch_theater_raw_detail(client, uid, sched_id)
                total_secs = _coerce_duration_seconds(
                    getattr(getattr(target_data, "battle_stats", None), "total_cast_seconds", None)
                ) or raw_total_time
                it_teams = []
                for act in target_data.acts:
                    if not getattr(act, "characters", None):
                        continue
                    rid = getattr(act, "round_id", None)
                    raw_act = raw_rounds.get(int(rid)) if rid is not None else None
                    boss_entry, act_buffs, act_monsters = _extract_theater_act_tactical(act, raw_act)
                    it_teams.append(
                        {
                            "round_id": rid,
                            "name": f"Ato {rid}",
                            "boss": boss_entry,
                            "buffs": act_buffs,
                            "monsters": act_monsters,
                        }
                    )
                it_meta: Dict[str, Any] = {}
                if total_secs is not None:
                    it_meta["clear_time_seconds"] = total_secs
                    it_meta["clear_time_display"] = format_duration_seconds(total_secs)
                if it_teams or it_meta:
                    meta["imaginarium_theater"] = {"mode_meta": it_meta, "teams": it_teams}
        except Exception:
            pass

    elif g == "zzz":
        try:
            shiyu = await client.get_shiyu_defense(uid)
            floors = getattr(shiyu, "floors", None) or getattr(shiyu, "datas", None) or []
            shiyu_meta: Dict[str, Any] = {}
            shiyu_teams: List[Dict[str, Any]] = []
            if floors:
                floor = floors[-1]
                side_secs: List[int] = []
                for n_idx, node_attr in enumerate(["node_1", "node_2"], 1):
                    node = getattr(floor, node_attr, None)
                    if not node:
                        continue
                    n_secs = _coerce_duration_seconds(getattr(node, "battle_time", None))
                    t_item: Dict[str, Any] = {"name": f"Lado {n_idx}"}
                    if n_secs is not None:
                        side_secs.append(n_secs)
                        t_item["clear_time_seconds"] = n_secs
                        t_item["clear_time_display"] = format_duration_seconds(n_secs)
                    shiyu_teams.append(t_item)
                tot = sum(side_secs) if side_secs else _coerce_duration_seconds(getattr(shiyu, "fastest_clear_time", None))
                if tot is not None:
                    shiyu_meta["clear_time_seconds"] = tot
                    shiyu_meta["clear_time_display"] = format_duration_seconds(tot)
            else:
                v2_floor = getattr(shiyu, "fifth_frontier", None) or getattr(shiyu, "fourth_frontier", None)
                brief = getattr(shiyu, "brief_info", None)
                layers = getattr(v2_floor, "layers", None) or [] if v2_floor else []
                side_secs_v2: List[int] = []
                for idx_l, layer in enumerate(layers, 1):
                    l_secs = _coerce_duration_seconds(getattr(layer, "clear_time", None))
                    l_score = _coerce_non_neg_int(getattr(layer, "score", None))
                    t_item = {"name": f"Lado {idx_l}"}
                    if l_secs is not None:
                        side_secs_v2.append(l_secs)
                        t_item["clear_time_seconds"] = l_secs
                        t_item["clear_time_display"] = format_duration_seconds(l_secs)
                    if l_score is not None:
                        t_item["score"] = l_score
                    shiyu_teams.append(t_item)
                tot = _coerce_duration_seconds(getattr(brief, "total_clear_time", None)) or (
                    sum(side_secs_v2) if side_secs_v2 else None
                )
                if tot is not None:
                    shiyu_meta["clear_time_seconds"] = tot
                    shiyu_meta["clear_time_display"] = format_duration_seconds(tot)
            if shiyu_meta or shiyu_teams:
                meta["shiyu_defense"] = {"mode_meta": shiyu_meta, "teams": shiyu_teams}
        except Exception:
            pass

        da_fn = getattr(client, "get_deadly_assault", None)
        if callable(da_fn):
            try:
                da = await da_fn(uid)
                challenges = getattr(da, "challenges", None) or []
                da_teams = []
                for idx_c, ch in enumerate(challenges, 1):
                    boss_list = getattr(ch, "boss", None) or []
                    boss_entry = _extract_boss_entry(boss_list[0]) if boss_list else None
                    ch_buffs = [
                        b for b in (_extract_buff_entry(raw_b, kind="buff") for raw_b in (getattr(ch, "buffs", None) or []))
                        if b
                    ]
                    ch_score = _coerce_non_neg_int(getattr(ch, "score", None))
                    t_item = {
                        "name": boss_entry["name"] if boss_entry else f"Chefe {idx_c}",
                        "boss": boss_entry,
                        "buffs": ch_buffs,
                    }
                    if ch_score is not None:
                        t_item["score"] = ch_score
                    da_teams.append(t_item)
                if da_teams:
                    meta["deadly_assault"] = {"mode_meta": {}, "teams": da_teams}
            except Exception:
                pass

    return meta


def sanitize_genshin_url(url_str: str) -> str:
    """Sanitiza URLs de ícones e splash art do Genshin eliminando .png.png e ide_ de URLs do Enka/Yatta."""
    if not url_str:
        return ""
    clean = str(url_str).strip()
    while clean.endswith(".png.png"):
        clean = clean[:-4]
    clean = _RE_IDE_URL.sub(r"/\1", clean)
    if "gi.yatta.moe/assets/UI/" in clean:
        clean = clean.replace("https://gi.yatta.moe/assets/UI/", "https://enka.network/ui/")
    return clean


def _build_char_node_data(c: Any, char_map: Dict[str, str] = None, roster_map: Dict[str, dict] = None) -> dict:
    """Cria o dicionário estruturado com metadados para um personagem de endgame."""
    c_name = getattr(c, "name", None)
    c_id = str(getattr(c, "id", ""))
    if not c_name and c_id:
        if (
            c_id.startswith("800")
            or c_id.startswith("801")
            or c_id in ["8001", "8002", "8003", "8004", "8005", "8006", "8007", "8008", "8009", "8010"]
        ):
            c_name = "Desbravador(a)"
        elif c_id in ["10000005", "10000007"]:
            c_name = "Viajante"
        else:
            c_name = char_map.get(c_id, f"Desconhecido (ID: {c_id})") if char_map else f"Avatar {c_id}"
    elif c_name and ("8009" in c_name or "800" in c_name and "desconhecido" in c_name.lower()):
        c_name = "Desbravador(a)"
    elif not c_name:
        c_name = "Desconhecido"

    c_lvl = getattr(c, "level", 80)
    raw_icon = getattr(c, "icon", "")
    c_icon = sanitize_genshin_url(raw_icon) if raw_icon else ""
    c_elem = getattr(c, "element", "")
    c_rarity = getattr(c, "rarity", 5)
    c_rank = getattr(c, "rank", getattr(c, "mindscape", getattr(c, "constellation", None)))
    rank_str = f"E{c_rank}" if c_rank is not None else ""
    if hasattr(c, "constellation") and getattr(c, "constellation", None) is not None:
        rank_str = f"C{c.constellation}"

    # Enriquece com o roster se disponível
    if roster_map and c_name.lower() in roster_map:
        rm = roster_map[c_name.lower()]
        if rm.get("icon"):
            c_icon = sanitize_genshin_url(rm["icon"])
        if not c_elem and rm.get("element"):
            c_elem = rm["element"]
        if rm.get("rarity"):
            c_rarity = rm["rarity"]
        if not rank_str and rm.get("rank_str"):
            rank_str = rm["rank_str"]

    return {
        "id": c_id,
        "name": c_name,
        "level": c_lvl,
        "icon": c_icon,
        "element": str(c_elem).lower() if c_elem else "",
        "rarity": c_rarity,
        "rank_str": rank_str,
    }


# ==============================================================================
# EXTRAÇÃO HONKAI: STAR RAIL
# ==============================================================================
async def extrair_endgame_hsr_data(client: genshin.Client, uid: int) -> Tuple[str, List[dict]]:
    """Extrai os dados de Endgame de HSR retornando texto formatado e lista estruturada."""
    text = "=== HONKAI: STAR RAIL - ENDGAME ===\n"
    modes = []

    char_map = {}
    try:
        chars = await client.get_starrail_characters(uid)
        for c in chars.avatar_list:
            char_map[str(c.id)] = c.name
    except Exception:
        pass

    # 1. Caos da Memória (MoC)
    try:
        moc = await client.get_starrail_challenge(uid)
        moc_begin, moc_reset = _extract_hsr_season_times(moc, uid)
        if moc.floors:
            floor = moc.floors[0]
            has_node_3 = hasattr(floor, "node_3") and floor.node_3 is not None
            max_stars = 4 if has_node_3 else 3
            star_num = getattr(floor, "star_num", getattr(floor, "stars", max_stars))
            cycles_used = _coerce_non_neg_int(getattr(floor, "round_num", None))

            text += f" **Caos da Memória (MoC)** - {floor.name}\n"
            cycles_md = f" | Ciclos Gastos: {cycles_used}" if cycles_used is not None else ""
            text += f"  • Estrelas: {star_num}/{max_stars}{cycles_md}\n"
            text += (
                format_team_node(
                    "Lado 1", getattr(floor.node_1, "avatars", []), getattr(floor.node_1, "monsters", []), char_map
                )
                + "\n"
            )
            text += (
                format_team_node(
                    "Lado 2", getattr(floor.node_2, "avatars", []), getattr(floor.node_2, "monsters", []), char_map
                )
                + "\n"
            )
            if has_node_3:
                text += (
                    format_team_node(
                        "Lado 3", getattr(floor.node_3, "avatars", []), getattr(floor.node_3, "monsters", []), char_map
                    )
                    + "\n"
                )

            teams = []
            for n_idx, n_obj in enumerate([floor.node_1, floor.node_2, getattr(floor, "node_3", None)], 1):
                if not n_obj:
                    continue
                n_chars = [_build_char_node_data(a, char_map) for a in getattr(n_obj, "avatars", [])]
                n_monsters = []
                for m in getattr(n_obj, "monsters", []):
                    m_item = {"name": getattr(m, "name", "Inimigo"), "level": getattr(m, "level", "?")}
                    m_icon = str(getattr(m, "icon", "") or "").strip()
                    if m_icon:
                        m_item["icon"] = m_icon
                    n_monsters.append(m_item)
                teams.append({"name": f"Lado {n_idx}", "characters": n_chars, "monsters": n_monsters})

            moc_mode: Dict[str, Any] = {
                "id": "moc",
                "name": "Caos da Memória (MoC)",
                "badge": "MoC",
                "stage": floor.name,
                "stars": star_num,
                "max_stars": max_stars,
                "metric_label": "Ciclos Gastos" if cycles_used is not None else "",
                "metric_value": str(cycles_used) if cycles_used is not None else "",
                "begin_at": moc_begin,
                "reset_at": moc_reset,
                "teams": teams,
            }
            moc_sid = _extract_schedule_id(moc)
            if moc_sid:
                moc_mode["schedule_id"] = moc_sid
            if cycles_used is not None:
                moc_mode["cycles_used"] = cycles_used
            modes.append(moc_mode)
    except Exception as e:
        print(f"[Aviso] Erro ao extrair MoC HSR: {e}")

    # 2. Ficção Pura (Pure Fiction)
    try:
        pf = await client.get_starrail_pure_fiction(uid)
        pf_begin, pf_reset = _extract_hsr_season_times(pf, uid)
        if pf.floors:
            floor = pf.floors[0]
            has_node_3 = hasattr(floor, "node_3") and floor.node_3 is not None
            max_stars = 4 if has_node_3 else 3
            star_num = getattr(floor, "star_num", getattr(floor, "stars", max_stars))
            pf_cycles = _coerce_non_neg_int(getattr(floor, "round_num", None))

            text += f" **Ficção Pura** - {floor.name}\n"
            pf_cycles_md = f" | Ciclos Gastos: {pf_cycles}" if pf_cycles is not None else ""
            text += f"  • Estrelas: {star_num}/{max_stars} | Pontuação: {floor.score}{pf_cycles_md}\n"

            teams = []
            for n_idx, n_obj in enumerate([floor.node_1, floor.node_2, getattr(floor, "node_3", None)], 1):
                if not n_obj:
                    continue
                node_score = _coerce_non_neg_int(getattr(n_obj, "score", None))
                perf = [f"Pontuação: {node_score:,}".replace(",", ".")] if node_score is not None else None
                node_md = format_team_node(
                    f"Lado {n_idx}",
                    getattr(n_obj, "avatars", []),
                    getattr(n_obj, "monsters", []),
                    char_map,
                    perf_parts=perf,
                )
                if node_md:
                    text += node_md + "\n"

                n_chars = [_build_char_node_data(a, char_map) for a in getattr(n_obj, "avatars", [])]
                n_monsters = []
                for m in getattr(n_obj, "monsters", []):
                    m_item = {"name": getattr(m, "name", "Inimigo"), "level": getattr(m, "level", "?")}
                    m_icon = str(getattr(m, "icon", "") or "").strip()
                    if m_icon:
                        m_item["icon"] = m_icon
                    n_monsters.append(m_item)
                node_buff = _extract_buff_entry(getattr(n_obj, "buff", None), kind="buff")
                team_entry: Dict[str, Any] = {
                    "name": f"Lado {n_idx}",
                    "characters": n_chars,
                    "monsters": n_monsters,
                    "buffs": [node_buff] if node_buff else [],
                }
                if node_score is not None:
                    team_entry["score"] = node_score
                teams.append(team_entry)

            pf_mode: Dict[str, Any] = {
                "id": "pure_fiction",
                "name": "Ficção Pura",
                "badge": "PF",
                "stage": floor.name,
                "stars": star_num,
                "max_stars": max_stars,
                "metric_label": "Pontuação",
                "metric_value": f"{floor.score:,}".replace(",", "."),
                "begin_at": pf_begin,
                "reset_at": pf_reset,
                "teams": teams,
            }
            pf_sid = _extract_schedule_id(pf)
            if pf_sid:
                pf_mode["schedule_id"] = pf_sid
            if pf_cycles is not None:
                pf_mode["cycles_used"] = pf_cycles
            modes.append(pf_mode)
    except Exception as e:
        print(f"[Aviso] Erro ao extrair Ficção Pura HSR: {e}")

    # 3. Sombra Apocalíptica (Apocalyptic Shadow)
    try:
        apc = await client.get_starrail_apc_shadow(uid)
        apc_begin, apc_reset = _extract_hsr_season_times(apc, uid)
        if apc.floors:
            floor = apc.floors[0]
            has_node_3 = hasattr(floor, "node_3") and floor.node_3 is not None
            max_stars = 4 if has_node_3 else 3
            star_num = getattr(floor, "star_num", getattr(floor, "stars", max_stars))

            apc_boss_map = _extract_apc_season_bosses(apc)
            teams = []
            team_md_blocks: List[str] = []
            av_values: List[int] = []
            all_have_av = True
            for n_idx, n_obj in enumerate([floor.node_1, floor.node_2, getattr(floor, "node_3", None)], 1):
                if not n_obj:
                    continue
                node_score = _coerce_non_neg_int(getattr(n_obj, "score", None))
                boss_defeated = bool(getattr(n_obj, "boss_defeated", False))
                av_used = (
                    (4000 - node_score) if (boss_defeated and node_score is not None and 2000 <= node_score <= 4000) else None
                )
                perf_parts: List[str] = []
                if node_score is not None:
                    perf_parts.append(f"Pontuação: {node_score:,}".replace(",", "."))
                if av_used is not None:
                    perf_parts.append(f"AV Gasto: {av_used}")
                    av_values.append(av_used)
                else:
                    all_have_av = False

                node_md = format_team_node(
                    f"Lado {n_idx}",
                    getattr(n_obj, "avatars", []),
                    getattr(n_obj, "monsters", []),
                    char_map,
                    perf_parts=perf_parts,
                )
                if node_md:
                    team_md_blocks.append(node_md)

                n_chars = [_build_char_node_data(a, char_map) for a in getattr(n_obj, "avatars", [])]
                n_monsters = []
                for m in getattr(n_obj, "monsters", []):
                    m_item = {"name": getattr(m, "name", "Inimigo"), "level": getattr(m, "level", "?")}
                    m_icon = str(getattr(m, "icon", "") or "").strip()
                    if m_icon:
                        m_item["icon"] = m_icon
                    n_monsters.append(m_item)
                node_buff = _extract_buff_entry(getattr(n_obj, "buff", None), kind="buff")
                team_entry: Dict[str, Any] = {
                    "name": f"Lado {n_idx}",
                    "characters": n_chars,
                    "monsters": n_monsters,
                    "buffs": [node_buff] if node_buff else [],
                }
                if node_score is not None:
                    team_entry["score"] = node_score
                if av_used is not None:
                    team_entry["action_value_used"] = av_used
                if apc_boss_map.get(n_idx):
                    team_entry["boss"] = apc_boss_map[n_idx]
                teams.append(team_entry)

            total_av = sum(av_values) if (all_have_av and av_values) else None
            av_md = f" | AV Gasto: {total_av}" if total_av is not None else ""
            text += f" **Sombra Apocalíptica** - {floor.name}\n"
            text += f"  • Estrelas: {star_num}/{max_stars} | Pontuação: {floor.score}{av_md}\n"
            if team_md_blocks:
                text += "\n".join(team_md_blocks) + "\n"

            apc_mode: Dict[str, Any] = {
                "id": "apocalyptic_shadow",
                "name": "Sombra Apocalíptica",
                "badge": "AS",
                "stage": floor.name,
                "stars": star_num,
                "max_stars": max_stars,
                "metric_label": "Pontuação",
                "metric_value": f"{floor.score:,}".replace(",", "."),
                "begin_at": apc_begin,
                "reset_at": apc_reset,
                "teams": teams,
            }
            apc_sid = _extract_schedule_id(apc)
            if apc_sid:
                apc_mode["schedule_id"] = apc_sid
            if total_av is not None:
                apc_mode["action_value_used"] = total_av
            modes.append(apc_mode)
    except Exception as e:
        print(f"[Aviso] Erro ao extrair Sombra Apocalíptica HSR: {e}")

    return (text if modes else "", modes)


async def extrair_endgame_hsr(client: genshin.Client, uid: int) -> str:
    text, _ = await extrair_endgame_hsr_data(client, uid)
    return text


# ==============================================================================
# EXTRAÇÃO GENSHIN IMPACT
# ==============================================================================
async def extrair_endgame_genshin_data(client: genshin.Client, uid: int) -> Tuple[str, List[dict]]:
    """Extrai os dados de Endgame de Genshin retornando texto formatado e lista estruturada."""
    text = "=== GENSHIN IMPACT - ENDGAME ===\n"
    modes = []

    roster_map = {}
    try:
        import os, json

        roster_json_path = "genshin/roster_data_genshin.json"
        if os.path.exists(roster_json_path):
            with open(roster_json_path, "r", encoding="utf-8") as rf:
                r_list = json.load(rf)
                if isinstance(r_list, list):
                    for rc in r_list:
                        if rc.get("name"):
                            roster_map[rc["name"].lower().strip()] = rc
    except Exception:
        pass

    # 1. Abismo Espiral
    try:
        abyss = await client.get_genshin_spiral_abyss(uid)
        if not abyss.floors:
            try:
                abyss = await client.get_genshin_spiral_abyss(uid, previous=True)
            except Exception:
                pass
        # As datas são as da temporada dos pisos exibidos, não as da atual
        abyss_begin = _unix_field_to_utc_iso(getattr(abyss, "start_time", None), "genshin", uid)
        abyss_reset = _unix_field_to_utc_iso(getattr(abyss, "end_time", None), "genshin", uid)
        if abyss.floors:
            floor = abyss.floors[-1]
            payload = _build_abyss_floor_payload(abyss, floor, roster_map=roster_map)
            stage_name = payload["stage_name"]
            total_battles = payload["total_battles"]
            total_wins = payload["total_wins"]

            text += f" **Abismo Espiral** - {stage_name}\n"
            summary_extras = []
            if total_battles is not None:
                summary_extras.append(f"Batalhas: {total_battles}")
            if total_wins is not None:
                summary_extras.append(f"Vitórias: {total_wins}")
            extra_md = (" | " + " | ".join(summary_extras)) if summary_extras else ""
            text += f"  • Estrelas do Piso: {floor.stars}/{floor.max_stars}{extra_md}\n"
            if payload["md_nodes"]:
                text += "\n".join(payload["md_nodes"]) + "\n"

            abyss_mode: Dict[str, Any] = {
                "id": "spiral_abyss",
                "name": "Abismo Espiral",
                "badge": "Abyss",
                "stage": stage_name,
                "stars": floor.stars,
                "max_stars": floor.max_stars,
                "metric_label": "Estrelas do Piso",
                "metric_value": f"{floor.stars}/{floor.max_stars} ⭐",
                "begin_at": abyss_begin,
                "reset_at": abyss_reset,
                "teams": payload["teams"],
            }
            abyss_sid = _extract_schedule_id(abyss)
            if abyss_sid:
                abyss_mode["schedule_id"] = abyss_sid
            if total_battles is not None:
                abyss_mode["total_battles"] = total_battles
            if total_wins is not None:
                abyss_mode["total_wins"] = total_wins
            modes.append(abyss_mode)
    except Exception as e:
        print(f"[Aviso] Erro ao extrair Abismo Genshin: {e}")

    # 2. Teatro Imaginário
    try:
        it = await client.get_imaginarium_theater(uid)
        target_data = None
        is_current = True

        if hasattr(it, "datas") and it.datas:
            if it.datas[0].has_data:
                target_data = it.datas[0]
                is_current = True
            else:
                for d in it.datas:
                    if d.has_data:
                        target_data = d
                        is_current = False
                        break
                if not target_data and it.datas:
                    target_data = it.datas[0]

        if target_data and (target_data.has_data or getattr(target_data, "acts", [])):
            it_begin, it_reset = _theater_season_times(target_data, uid)
            stat = getattr(target_data, "stats", None)
            medals = getattr(stat, "medal_num", 0) if stat else 0
            best_act = getattr(stat, "best_record", 0) if stat else 0
            if not best_act and hasattr(target_data, "acts") and target_data.acts:
                best_act = len(target_data.acts)

            diff_obj = getattr(stat, "difficulty", None) if stat else None
            diff_val = getattr(diff_obj, "value", diff_obj)

            DIFF_NAMES = {1: "Fácil", 2: "Normal", 3: "Difícil", 4: "Visionário", 5: "Desafio Arcano"}
            diff_name = DIFF_NAMES.get(diff_val, f"Dificuldade {diff_val}" if diff_val else "Normal")

            DIFF_MAX_ACTS = {1: 3, 2: 6, 3: 8, 4: 10, 5: 10}
            max_acts = DIFF_MAX_ACTS.get(diff_val, 10 if best_act > 8 else (8 if best_act > 6 else 6))

            season_id = (
                getattr(target_data.schedule, "id", None)
                if hasattr(target_data, "schedule") and target_data.schedule
                else None
            )
            season_type = (
                getattr(target_data.schedule, "schedule_type", 1)
                if hasattr(target_data, "schedule") and target_data.schedule
                else 1
            )
            season_str = "Temporada Atual" if is_current and season_type == 1 else "Temporada Anterior"
            stage_name = f"{diff_name}" + (f" (Temporada #{season_id})" if season_id else "")

            raw_rounds_map: Dict[int, dict] = {}
            raw_total_use_time: Optional[int] = None
            if hasattr(target_data, "acts") and target_data.acts:
                raw_rounds_map, raw_total_use_time = await _fetch_theater_raw_detail(client, uid, season_id)

            total_secs = _coerce_duration_seconds(
                getattr(getattr(target_data, "battle_stats", None), "total_cast_seconds", None)
            ) or raw_total_use_time
            total_disp = format_duration_seconds(total_secs) if total_secs else None

            text += f" **Teatro Imaginário** - {stage_name} ({season_str})\n"
            time_md = f" | Tempo Total: {total_disp}" if total_disp else ""
            text += f"  • Medalhas: {medals}/{max_acts} | Atos Concluídos: {best_act}/{max_acts}{time_md}\n"

            teams = []
            if hasattr(target_data, "acts") and target_data.acts:
                for act in target_data.acts:
                    act_chars = getattr(act, "characters", [])
                    if not act_chars:
                        continue
                    n_chars = [_build_char_node_data(c, roster_map=roster_map) for c in act_chars]
                    medal_mark = " (Medalha ⭐)" if getattr(act, "medal_obtained", False) else ""
                    node_title = f"Ato {act.round_id}{medal_mark}"
                    raw_act = raw_rounds_map.get(int(act.round_id)) if getattr(act, "round_id", None) is not None else None
                    act_boss, act_buffs, act_monsters = _extract_theater_act_tactical(act, raw_act)

                    text += format_team_node(node_title, act_chars, None) + "\n"
                    team_entry: Dict[str, Any] = {
                        "name": node_title,
                        "characters": n_chars,
                        "monsters": act_monsters,
                        "buffs": act_buffs,
                    }
                    if act_boss:
                        team_entry["boss"] = act_boss
                    teams.append(team_entry)

            it_mode: Dict[str, Any] = {
                "id": "imaginarium_theater",
                "name": "Teatro Imaginário",
                "badge": "Teatro",
                "stage": stage_name,
                "stars": medals,
                "max_stars": max_acts,
                "metric_label": "Atos Concluídos",
                "metric_value": f"{best_act}/{max_acts} Atos ({medals}★)",
                "begin_at": it_begin,
                "reset_at": it_reset,
                "teams": teams,
            }
            if season_id is not None and str(season_id).strip():
                it_mode["schedule_id"] = str(season_id).strip()
            if total_secs is not None and total_disp:
                it_mode["clear_time_seconds"] = total_secs
                it_mode["clear_time_display"] = total_disp
            modes.append(it_mode)
    except Exception as e:
        print(f"[Aviso] Erro ao extrair Teatro Imaginário Genshin: {e}")

    return (text if modes else "", modes)


async def extrair_endgame_genshin(client: genshin.Client, uid: int) -> str:
    text, _ = await extrair_endgame_genshin_data(client, uid)
    return text


# ==============================================================================
# EXTRAÇÃO ZENLESS ZONE ZERO
# ==============================================================================
async def extrair_endgame_zzz_data(client: genshin.Client, uid: int) -> Tuple[str, List[dict]]:
    """Extrai os dados de Endgame de ZZZ retornando texto formatado e lista estruturada."""
    text = "=== ZENLESS ZONE ZERO - ENDGAME ===\n"
    modes = []

    # 1. Defesa Shiyu (V1 Critical Node ou V2 Frontier)
    try:
        shiyu = await client.get_shiyu_defense(uid)
        shiyu_begin = to_utc_iso(getattr(shiyu, "begin_time", None), "zzz", uid)
        shiyu_reset = to_utc_iso(getattr(shiyu, "end_time", None), "zzz", uid)
        floors = getattr(shiyu, "floors", None) or []
        if not floors and hasattr(shiyu, "datas"):
            floors = getattr(shiyu, "datas", None) or []

        if floors:
            floor = floors[-1]
            level_name = getattr(floor, "name", getattr(floor, "layer", f"Nó {getattr(floor, 'index', len(floors))}"))
            rating = getattr(floor, "rating", "Concluído")

            teams = []
            team_md_blocks: List[str] = []
            side_secs: List[int] = []
            for n_idx, node_attr in enumerate(["node_1", "node_2"], 1):
                node = getattr(floor, node_attr, None)
                if not node:
                    continue

                node_secs = _coerce_duration_seconds(getattr(node, "battle_time", None))
                node_disp = format_duration_seconds(node_secs) if node_secs else None
                if node_secs is not None:
                    side_secs.append(node_secs)

                node_chars = getattr(node, "characters", [])
                if node_chars:
                    char_names = [f"{getattr(c, 'name', '?')} (Nv.{getattr(c, 'level', '?')})" for c in node_chars]
                    blk = f"    - **Lado {n_idx}:**\n      • Equipe: {', '.join(char_names)}"
                    if node_disp:
                        blk += f"\n      • Desempenho: Tempo: {node_disp}"
                    team_md_blocks.append(blk)

                n_chars = [_build_char_node_data(c) for c in node_chars]
                bangboo = getattr(node, "bangboo", None)
                if bangboo:
                    b_name = getattr(bangboo, "name", "Bangboo")
                    b_lvl = getattr(bangboo, "level", 60)
                    n_chars.append(
                        {
                            "id": str(getattr(bangboo, "id", "")),
                            "name": f"{b_name} (Bangboo)",
                            "level": b_lvl,
                            "icon": getattr(bangboo, "icon", ""),
                            "element": "bangboo",
                            "rarity": getattr(bangboo, "rarity", 4),
                            "rank_str": "",
                        }
                    )

                n_monsters = [
                    {"name": getattr(m, "name", "Inimigo"), "level": getattr(m, "level", 60)}
                    for m in getattr(node, "enemies", [])
                ]

                team_entry: Dict[str, Any] = {"name": f"Lado {n_idx}", "characters": n_chars, "monsters": n_monsters}
                if node_secs is not None and node_disp:
                    team_entry["clear_time_seconds"] = node_secs
                    team_entry["clear_time_display"] = node_disp
                teams.append(team_entry)

            total_secs = sum(side_secs) if side_secs else _coerce_duration_seconds(getattr(shiyu, "fastest_clear_time", None))
            total_disp = format_duration_seconds(total_secs) if total_secs else None
            text += f" **Defesa Shiyu** - {level_name}\n"
            time_md = f" | Tempo: {total_disp}" if total_disp else ""
            text += f"  • Classificação: {rating}{time_md}\n"
            if team_md_blocks:
                text += "\n".join(team_md_blocks) + "\n"

            shiyu_mode: Dict[str, Any] = {
                "id": "shiyu_defense",
                "name": "Defesa Shiyu (Shiyu Defense)",
                "badge": "Shiyu",
                "stage": level_name,
                "stars": None,
                "max_stars": None,
                "metric_label": "Classificação",
                "metric_value": rating if rating and rating != "None" else "Concluído",
                "begin_at": shiyu_begin,
                "reset_at": shiyu_reset,
                "teams": teams,
            }
            shiyu_sid = _extract_schedule_id(shiyu)
            if shiyu_sid:
                shiyu_mode["schedule_id"] = shiyu_sid
            if total_secs is not None and total_disp:
                shiyu_mode["clear_time_seconds"] = total_secs
                shiyu_mode["clear_time_display"] = total_disp
            modes.append(shiyu_mode)
        else:
            fifth = getattr(shiyu, "fifth_frontier", None)
            fourth = getattr(shiyu, "fourth_frontier", None)
            fifth_layers = getattr(fifth, "layers", None) or [] if fifth else []
            fourth_layers = getattr(fourth, "layers", None) or [] if fourth else []
            use_fifth = any(getattr(ly, "characters", None) for ly in fifth_layers)
            v2_floor = fifth if use_fifth else (fourth if any(getattr(ly, "characters", None) for ly in fourth_layers) else None)
            if v2_floor:
                layers = getattr(v2_floor, "layers", None) or []
                brief = getattr(shiyu, "brief_info", None)
                rating = getattr(v2_floor, "rating", None) or (getattr(brief, "rating", None) if brief else None) or "Concluído"
                level_name = "5ª Fronteira" if use_fifth else "4ª Fronteira"
                teams = []
                team_md_blocks = []
                side_secs_v2: List[int] = []
                for idx_l, layer in enumerate(layers, 1):
                    l_chars = getattr(layer, "characters", None) or []
                    l_secs = _coerce_duration_seconds(getattr(layer, "clear_time", None))
                    l_disp = format_duration_seconds(l_secs) if l_secs else None
                    l_score = _coerce_non_neg_int(getattr(layer, "score", None))
                    if l_secs is not None:
                        side_secs_v2.append(l_secs)

                    perf_parts: List[str] = []
                    if l_disp:
                        perf_parts.append(f"Tempo: {l_disp}")
                    if l_score is not None:
                        perf_parts.append(f"Pontuação: {l_score:,}".replace(",", "."))

                    if l_chars:
                        char_names = [f"{getattr(c, 'name', '?')} (Nv.{getattr(c, 'level', '?')})" for c in l_chars]
                        blk = f"    - **Lado {idx_l}:**\n      • Equipe: {', '.join(char_names)}"
                        if perf_parts:
                            blk += f"\n      • Desempenho: {' | '.join(perf_parts)}"
                        team_md_blocks.append(blk)

                    n_chars = [_build_char_node_data(c) for c in l_chars]
                    bangboo = getattr(layer, "bangboo", None)
                    if bangboo:
                        n_chars.append(
                            {
                                "id": str(getattr(bangboo, "id", "")),
                                "name": f"{getattr(bangboo, 'name', 'Bangboo')} (Bangboo)",
                                "level": getattr(bangboo, "level", 60),
                                "icon": getattr(bangboo, "icon", ""),
                                "element": "bangboo",
                                "rarity": getattr(bangboo, "rarity", 4),
                                "rank_str": "",
                            }
                        )
                    t_item: Dict[str, Any] = {"name": f"Lado {idx_l}", "characters": n_chars, "monsters": []}
                    if l_secs is not None and l_disp:
                        t_item["clear_time_seconds"] = l_secs
                        t_item["clear_time_display"] = l_disp
                    if l_score is not None:
                        t_item["score"] = l_score
                    b_icon = str(getattr(layer, "boss_icon", "") or "").strip()
                    if b_icon:
                        t_item["boss"] = {"name": f"Chefe Lado {idx_l}", "icon": b_icon}
                    l_buff = _extract_buff_entry(getattr(layer, "buff", None), kind="buff")
                    if l_buff:
                        t_item["buffs"] = [l_buff]
                    teams.append(t_item)

                total_secs = _coerce_duration_seconds(getattr(brief, "total_clear_time", None)) or (
                    sum(side_secs_v2) if side_secs_v2 else None
                )
                total_disp = format_duration_seconds(total_secs) if total_secs else None
                text += f" **Defesa Shiyu** - {level_name}\n"
                time_md = f" | Tempo: {total_disp}" if total_disp else ""
                text += f"  • Classificação: {rating}{time_md}\n"
                if team_md_blocks:
                    text += "\n".join(team_md_blocks) + "\n"

                shiyu_v2_mode: Dict[str, Any] = {
                    "id": "shiyu_defense",
                    "name": "Defesa Shiyu (Shiyu Defense)",
                    "badge": "Shiyu",
                    "stage": level_name,
                    "stars": None,
                    "max_stars": None,
                    "metric_label": "Classificação",
                    "metric_value": rating if rating and rating != "None" else "Concluído",
                    "begin_at": shiyu_begin,
                    "reset_at": shiyu_reset,
                    "teams": teams,
                }
                shiyu_v2_sid = _extract_schedule_id(shiyu)
                if shiyu_v2_sid:
                    shiyu_v2_mode["schedule_id"] = shiyu_v2_sid
                if total_secs is not None and total_disp:
                    shiyu_v2_mode["clear_time_seconds"] = total_secs
                    shiyu_v2_mode["clear_time_display"] = total_disp
                modes.append(shiyu_v2_mode)
    except Exception as e:
        print(f"[Aviso] Erro ao extrair Defesa Shiyu ZZZ: {e}")

    # 2. Assalto Mortal (Deadly Assault)
    da_fn = getattr(client, "get_deadly_assault", None)
    if callable(da_fn):
        try:
            da = await da_fn(uid)
            da_begin = to_utc_iso(getattr(da, "start_time", None), "zzz", uid)
            da_reset = to_utc_iso(getattr(da, "end_time", None), "zzz", uid)
            challenges = getattr(da, "challenges", None) or []
            if challenges:
                total_stars = int(getattr(da, "total_star", 0) or 0)
                max_stars = max(9, len(challenges) * 3)
                total_score = int(getattr(da, "total_score", 0) or 0)
                text += " **Assalto Mortal**\n"
                text += f"  • Estrelas: {total_stars}/{max_stars} | Pontuação: {total_score}\n"
                teams = []
                for idx_c, ch in enumerate(challenges, 1):
                    boss_list = getattr(ch, "boss", None) or []
                    boss_entry = _extract_boss_entry(boss_list[0]) if boss_list else None
                    boss_name = boss_entry["name"] if boss_entry else f"Chefe {idx_c}"
                    ch_buffs = [
                        b for b in (_extract_buff_entry(raw_b, kind="buff") for raw_b in (getattr(ch, "buffs", None) or []))
                        if b
                    ]
                    ch_agents = getattr(ch, "agents", None) or []
                    n_chars = [_build_char_node_data(a) for a in ch_agents]
                    bangboo = getattr(ch, "bangboo", None)
                    if bangboo:
                        n_chars.append(
                            {
                                "id": str(getattr(bangboo, "id", "")),
                                "name": f"{getattr(bangboo, 'name', 'Bangboo')} (Bangboo)",
                                "level": getattr(bangboo, "level", 60),
                                "icon": getattr(bangboo, "icon", ""),
                                "element": "bangboo",
                                "rarity": getattr(bangboo, "rarity", 4),
                                "rank_str": "",
                            }
                        )
                    ch_score = int(getattr(ch, "score", 0) or 0)
                    ch_stars = int(getattr(ch, "star", 0) or 0)
                    node_title = f"{boss_name} ({ch_stars}★ • {ch_score:,})".replace(",", ".")
                    perf = [f"Estrelas: {ch_stars}★", f"Pontuação: {ch_score:,}".replace(",", ".")]
                    node_md = format_team_node(node_title, ch_agents, None, perf_parts=perf)
                    if node_md:
                        text += node_md + "\n"
                    da_team: Dict[str, Any] = {
                        "name": node_title,
                        "characters": n_chars,
                        "monsters": [],
                        "buffs": ch_buffs,
                        "score": ch_score,
                        "stars": ch_stars,
                    }
                    if boss_entry:
                        da_team["boss"] = boss_entry
                    teams.append(da_team)
                da_mode_item: Dict[str, Any] = {
                    "id": "deadly_assault",
                    "name": "Assalto Mortal",
                    "badge": "DA",
                    "stage": f"{len(challenges)} Chefes",
                    "stars": total_stars,
                    "max_stars": max_stars,
                    "metric_label": "Pontuação",
                    "metric_value": f"{total_score:,}".replace(",", "."),
                    "begin_at": da_begin,
                    "reset_at": da_reset,
                    "teams": teams,
                }
                da_sid = _extract_schedule_id(da)
                if da_sid:
                    da_mode_item["schedule_id"] = da_sid
                modes.append(da_mode_item)
        except Exception as e:
            print(f"[Aviso] Erro ao extrair Assalto Mortal ZZZ: {e}")

    return (text if modes else "", modes)


async def extrair_endgame_zzz(client: genshin.Client, uid: int) -> str:
    text, _ = await extrair_endgame_zzz_data(client, uid)
    return text


# ==============================================================================
# PARSER ROBUSTO DE MARKDOWN (RETROCOMPATIBILIDADE PARA DADOS JÁ SALVOS)
# ==============================================================================
def _parse_perf_line(content: str) -> Dict[str, Any]:
    """Extrai métricas de desempenho por equipe da linha '• Desempenho: ...' no Markdown."""
    out: Dict[str, Any] = {}
    perf_m = re.search(r"Desempenho:\s*(.*?)(?=\n|$)", content)
    if not perf_m:
        return out
    perf_str = perf_m.group(1)
    t_m = re.search(r"Tempo:\s*([^|\n]+)", perf_str, re.I)
    if t_m:
        disp = t_m.group(1).strip()
        secs = _parse_duration_to_seconds(disp)
        out["clear_time_display"] = disp
        if secs is not None:
            out["clear_time_seconds"] = secs
    s_m = re.search(r"Pontuação:\s*([\d\.]+)", perf_str, re.I)
    if s_m:
        sv = _coerce_non_neg_int(s_m.group(1))
        if sv is not None:
            out["score"] = sv
    av_m = re.search(r"AV Gasto:\s*(\d+)", perf_str, re.I)
    if av_m:
        out["action_value_used"] = int(av_m.group(1))
    cy_m = re.search(r"(?:Ciclos Gastos|Rodadas Utilizadas):\s*(\d+)", perf_str, re.I)
    if cy_m:
        out["cycles_used"] = int(cy_m.group(1))
    st_m = re.search(r"Estrelas:\s*(\d+)/(\d+)", perf_str, re.I)
    if st_m:
        out["stars"] = int(st_m.group(1))
        out["max_stars"] = int(st_m.group(2))
    return out


def parse_endgame_from_markdown(game_id: str, md_text: str, roster_list: List[dict] = None) -> List[dict]:
    """
    Analisa os blocos de texto salvos em roster_<game>.md e converte em
    uma lista estruturada de modos de endgame enriquecida com os dados do Roster.
    """
    if not md_text:
        return []

    game_id_clean = (game_id or "hsr").lower().strip()
    roster_map = {}
    if roster_list:
        for c in roster_list:
            name = c.get("name", "")
            if name:
                roster_map[name.lower()] = c

    modes = []

    # 1. HONKAI: STAR RAIL
    if game_id_clean == "hsr":
        block_m = re.search(
            r"===\s*HONKAI:\s*STAR RAIL\s*-\s*ENDGAME\s*===(.*?)(?=\n## |\Z)", md_text, re.DOTALL | re.I
        )
        if not block_m:
            return []
        block = block_m.group(1)

        # Divide por modos (iniciados com **Caos / **Ficção / **Sombra)
        mode_sections = re.split(r"\n\s*\*\*", block)
        for sec in mode_sections:
            if not sec.strip():
                continue
            full_sec = "**" + sec if not sec.startswith("**") else sec

            m_header = re.search(r"\*\*(.*?)\*\*\s*-\s*(.*?)\n", full_sec)
            if not m_header:
                m_header = re.search(r"\*\*(.*?)\*\*\n", full_sec)
                if not m_header:
                    continue
                m_name = m_header.group(1).strip()
                stage = ""
            else:
                m_name = m_header.group(1).strip()
                stage = m_header.group(2).strip()

            mode_id = (
                "moc"
                if "caos" in m_name.lower() or "moc" in m_name.lower()
                else (
                    "pure_fiction"
                    if "ficção" in m_name.lower() or "fiction" in m_name.lower()
                    else "apocalyptic_shadow"
                )
            )
            badge = "MoC" if mode_id == "moc" else ("PF" if mode_id == "pure_fiction" else "AS")

            stars_m = re.search(r"Estrelas:\s*(\d+)/(\d+)", full_sec)
            stars = int(stars_m.group(1)) if stars_m else None
            max_stars = int(stars_m.group(2)) if stars_m else None

            cycles_m = re.search(r"(?:Ciclos Gastos|Rodadas Utilizadas):\s*(\d+)", full_sec)
            score_m = re.search(r"Pontuação:\s*([\d\.]+)", full_sec)
            av_m = re.search(r"AV Gasto:\s*(\d+)", full_sec)
            cycles_val = int(cycles_m.group(1)) if cycles_m else None
            score_val = _coerce_non_neg_int(score_m.group(1)) if score_m else None

            if mode_id == "moc" and cycles_val is not None:
                metric_label = "Ciclos Gastos"
                metric_val = str(cycles_val)
            elif score_val is not None:
                metric_label = "Pontuação"
                metric_val = f"{score_val:,}".replace(",", ".")
            elif cycles_val is not None:
                metric_label = "Ciclos Gastos"
                metric_val = str(cycles_val)
            else:
                metric_label = ""
                metric_val = ""

            teams = []
            side_blocks = re.findall(
                r"-\s*\*\*(Lado \d+|Primeira Metade|Segunda Metade):\*\*(.*?)(?=\n\s*-\s*\*\*|\Z)", full_sec, re.DOTALL
            )
            for side_name, side_content in side_blocks:
                team_chars = []
                team_m = re.search(r"Equipe:\s*(.*?)(?=\n|$)", side_content)
                if team_m:
                    for ci in team_m.group(1).split(","):
                        ci = ci.strip()
                        if not ci:
                            continue
                        cm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", ci)
                        if cm:
                            cname, clvl = cm.group(1).strip(), int(cm.group(2))
                        else:
                            cname, clvl = ci, 80

                        c_meta = roster_map.get(cname.lower(), {})
                        team_chars.append(
                            {
                                "id": c_meta.get("id", ""),
                                "name": cname,
                                "level": clvl,
                                "element": c_meta.get("element", "fire"),
                                "rarity": c_meta.get("rarity", 5),
                                "icon": c_meta.get("icon", ""),
                                "rank_str": c_meta.get("rank_str", "E0"),
                            }
                        )

                team_obj: Dict[str, Any] = {"name": side_name.strip(), "characters": team_chars, "monsters": []}
                team_obj.update(_parse_perf_line(side_content))
                teams.append(team_obj)

            mode_obj: Dict[str, Any] = {
                "id": mode_id,
                "name": m_name,
                "badge": badge,
                "stage": stage,
                "stars": stars,
                "max_stars": max_stars,
                "metric_label": metric_label,
                "metric_value": metric_val,
                "teams": teams,
            }
            if cycles_val is not None:
                mode_obj["cycles_used"] = cycles_val
            if av_m:
                mode_obj["action_value_used"] = int(av_m.group(1))
            modes.append(mode_obj)

    # 2. GENSHIN IMPACT
    elif game_id_clean == "genshin":
        block_m = re.search(r"===\s*GENSHIN IMPACT\s*-\s*ENDGAME\s*===(.*?)(?=\n## |\Z)", md_text, re.DOTALL | re.I)
        if not block_m:
            return []
        block = block_m.group(1)

        # 2a. Abismo Espiral
        abyss_m = re.search(
            r"\*\*Abismo Espiral\*\*\s*-\s*(.*?)\n\s*•\s*Estrelas do Piso:\s*(\d+)/(\d+)([^\n]*)(.*?)(?=\n\s*\*\*|\Z)",
            block,
            re.DOTALL | re.I,
        )
        if abyss_m:
            stage = abyss_m.group(1).strip()
            stars = int(abyss_m.group(2))
            max_stars = int(abyss_m.group(3))
            abyss_header_tail = abyss_m.group(4) or ""
            abyss_content = abyss_m.group(5)

            teams = []
            sides = re.findall(
                r"-\s*\*\*((?:Câmara\s*\d+\s*[—-]\s*)?(?:1ª Metade|2ª Metade|Primeira Metade|Segunda Metade)|Lado \d+):\*\*(.*?)(?=\n\s*-\s*\*\*|\Z)",
                abyss_content,
                re.DOTALL,
            )
            for side_name, side_content in sides:
                team_chars = []
                eq_m = re.search(r"Equipe:\s*(.*?)(?=\n|$)", side_content)
                if eq_m:
                    for ci in eq_m.group(1).split(","):
                        ci = ci.strip()
                        if not ci:
                            continue
                        cm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", ci)
                        if cm:
                            cname, clvl = cm.group(1).strip(), int(cm.group(2))
                        else:
                            cname, clvl = ci, 90
                        c_meta = roster_map.get(cname.lower(), {})
                        team_chars.append(
                            {
                                "id": c_meta.get("id", ""),
                                "name": cname,
                                "level": clvl,
                                "element": c_meta.get("element", "Anemo"),
                                "rarity": c_meta.get("rarity", 5),
                                "icon": c_meta.get("icon", ""),
                                "rank_str": c_meta.get("rank_str", "C0"),
                            }
                        )
                monsters = []
                inim_m = re.search(r"Inimigos:\s*(.*?)(?=\n|$)", side_content)
                if inim_m:
                    for mi in inim_m.group(1).split(","):
                        mi = mi.strip()
                        if not mi:
                            continue
                        mm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", mi)
                        if mm:
                            monsters.append({"name": mm.group(1).strip(), "level": int(mm.group(2))})
                        else:
                            monsters.append({"name": mi, "level": 100})

                clean_side_name = side_name.strip()
                team_obj: Dict[str, Any] = {"name": clean_side_name, "characters": team_chars, "monsters": monsters}
                ch_m = re.search(r"Câmara\s*(\d+)", clean_side_name, re.IGNORECASE)
                if ch_m:
                    team_obj["chamber"] = int(ch_m.group(1))
                if re.search(r"1ª\s*Metade|Primeira\s*Metade", clean_side_name, re.IGNORECASE):
                    team_obj["half"] = 1
                elif re.search(r"2ª\s*Metade|Segunda\s*Metade", clean_side_name, re.IGNORECASE):
                    team_obj["half"] = 2
                team_obj.update(_parse_perf_line(side_content))
                team_obj.pop("clear_time_seconds", None)
                team_obj.pop("clear_time_display", None)
                teams.append(team_obj)

            abyss_obj: Dict[str, Any] = {
                "id": "spiral_abyss",
                "name": "Abismo Espiral",
                "badge": "Abyss",
                "stage": stage,
                "stars": stars,
                "max_stars": max_stars,
                "metric_label": "Estrelas do Piso",
                "metric_value": f"{stars}/{max_stars} ⭐",
                "teams": teams,
            }
            ab_bat_m = re.search(r"Batalhas:\s*(\d+)", abyss_header_tail, re.I)
            if ab_bat_m:
                abyss_obj["total_battles"] = int(ab_bat_m.group(1))
            ab_win_m = re.search(r"Vitórias:\s*(\d+)", abyss_header_tail, re.I)
            if ab_win_m:
                abyss_obj["total_wins"] = int(ab_win_m.group(1))
            modes.append(abyss_obj)

        # 2b. Teatro Imaginário
        it_m = re.search(
            r"\*\*Teatro Imaginário\*\*\s*-\s*(.*?)\n\s*•\s*Medalhas:\s*(\d+)/(\d+)\s*\|\s*Atos Concluídos:\s*(\d+)/(\d+)([^\n]*)(.*?)(?=\n\s*\*\*|\Z)",
            block,
            re.DOTALL | re.I,
        )
        if it_m:
            stage = it_m.group(1).strip()
            medals = int(it_m.group(2))
            max_medals = int(it_m.group(3))
            acts = int(it_m.group(4))
            max_acts = int(it_m.group(5))
            it_header_tail = it_m.group(6) or ""
            it_content = it_m.group(7)

            teams = []
            act_nodes = re.findall(r"-\s*\*\*(Ato \d+.*?):\*\*(.*?)(?=\n\s*-\s*\*\*|\Z)", it_content, re.DOTALL)
            for act_name, act_content in act_nodes:
                team_chars = []
                eq_m = re.search(r"Equipe:\s*(.*?)(?=\n|$)", act_content)
                if eq_m:
                    for ci in eq_m.group(1).split(","):
                        ci = ci.strip()
                        if not ci:
                            continue
                        cm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", ci)
                        if cm:
                            cname, clvl = cm.group(1).strip(), int(cm.group(2))
                        else:
                            cname, clvl = ci, 90
                        c_meta = roster_map.get(cname.lower(), {})
                        team_chars.append(
                            {
                                "id": c_meta.get("id", ""),
                                "name": cname,
                                "level": clvl,
                                "element": c_meta.get("element", "Anemo"),
                                "rarity": c_meta.get("rarity", 5),
                                "icon": c_meta.get("icon", ""),
                                "rank_str": c_meta.get("rank_str", "C0"),
                            }
                        )
                teams.append({"name": act_name.strip(), "characters": team_chars, "monsters": []})

            it_obj: Dict[str, Any] = {
                "id": "imaginarium_theater",
                "name": "Teatro Imaginário",
                "badge": "Teatro",
                "stage": stage,
                "stars": medals,
                "max_stars": max_acts,
                "metric_label": "Atos Concluídos",
                "metric_value": f"{acts}/{max_acts} Atos ({medals}★)",
                "teams": teams,
            }
            it_time_m = re.search(r"Tempo(?: Total)?:\s*([^|\n]+)", it_header_tail, re.I)
            if it_time_m:
                disp = it_time_m.group(1).strip()
                secs = _parse_duration_to_seconds(disp)
                it_obj["clear_time_display"] = disp
                if secs is not None:
                    it_obj["clear_time_seconds"] = secs
            modes.append(it_obj)
        else:
            # Fallback para formato antigo ou simplificado
            old_it_m = re.search(r"\*\*Teatro Imaginário\*\*(.*?)(?=\n\s*\*\*|\Z)", block, re.DOTALL | re.I)
            if old_it_m:
                it_c = old_it_m.group(1)
                medals_m = re.search(r"Medalhas:\s*([^\s\|]+)", it_c)
                acts_m = re.search(r"Atos Concluídos:\s*([^\s\n\|]+)", it_c)
                medals_str = medals_m.group(1) if medals_m else "?"
                acts_str = acts_m.group(1) if acts_m else "?"
                medals_val = int(medals_str) if medals_str.isdigit() else None

                teams = []
                dest_m = re.search(r"Personagens Principais/Destaques:\s*(.*?)(?=\n|$)", it_c)
                if dest_m:
                    dest_chars = []
                    for ci in dest_m.group(1).split(","):
                        ci = ci.strip()
                        if not ci:
                            continue
                        cm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", ci)
                        if cm:
                            cname, clvl = cm.group(1).strip(), int(cm.group(2))
                        else:
                            cname, clvl = ci, 90
                        c_meta = roster_map.get(cname.lower(), {})
                        dest_chars.append(
                            {
                                "id": c_meta.get("id", ""),
                                "name": cname,
                                "level": clvl,
                                "element": c_meta.get("element", "Anemo"),
                                "rarity": c_meta.get("rarity", 5),
                                "icon": c_meta.get("icon", ""),
                                "rank_str": c_meta.get("rank_str", "C0"),
                            }
                        )
                    teams.append({"name": "Elenco Principal / Destaques", "characters": dest_chars, "monsters": []})

                modes.append(
                    {
                        "id": "imaginarium_theater",
                        "name": "Teatro Imaginário",
                        "badge": "Teatro",
                        "stage": "Temporada Atual",
                        "stars": medals_val,
                        "max_stars": None,
                        "metric_label": "Progresso",
                        "metric_value": f"{acts_str} Atos ({medals_str} Medalhas)"
                        if acts_str != "?" and acts_str != "None"
                        else "Concluído",
                        "teams": teams,
                    }
                )

    # 3. ZENLESS ZONE ZERO
    elif game_id_clean == "zzz":
        block_m = re.search(r"===\s*ZENLESS ZONE ZERO\s*-\s*ENDGAME\s*===(.*?)(?=\n## |\Z)", md_text, re.DOTALL | re.I)
        if not block_m:
            return []
        block = block_m.group(1)

        shiyu_m = re.search(
            r"\*\*Defesa Shiyu\*\*\s*-\s*(.*?)\n\s*•\s*Classificação:\s*([^\|\n]+)(?:[^\n]*)(.*?)(?=\n\s*\*\*|\Z)",
            block,
            re.DOTALL | re.I,
        )
        if shiyu_m:
            stage = shiyu_m.group(1).strip()
            rating = shiyu_m.group(2).strip()
            shiyu_full = shiyu_m.group(0)
            shiyu_header_line = shiyu_full.splitlines()[1] if len(shiyu_full.splitlines()) > 1 else ""
            rest_c = shiyu_m.group(3) if len(shiyu_m.groups()) >= 3 else ""

            teams = []
            side_blocks = re.findall(r"-\s*\*\*(Lado \d+):\*\*(.*?)(?=\n\s*-\s*\*\*|\Z)", rest_c, re.DOTALL)
            if side_blocks:
                for side_name, side_content in side_blocks:
                    team_chars = []
                    eq_m = re.search(r"Equipe:\s*(.*?)(?=\n|$)", side_content)
                    if eq_m:
                        for ci in eq_m.group(1).split(","):
                            ci = ci.strip()
                            if not ci:
                                continue
                            cm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", ci)
                            if cm:
                                cname, clvl = cm.group(1).strip(), int(cm.group(2))
                            else:
                                cname, clvl = ci, 60
                            c_meta = roster_map.get(cname.lower(), {})
                            team_chars.append(
                                {
                                    "id": c_meta.get("id", ""),
                                    "name": cname,
                                    "level": clvl,
                                    "element": c_meta.get("element", "physical"),
                                    "rarity": c_meta.get("rarity", 5),
                                    "icon": c_meta.get("icon", ""),
                                    "rank_str": c_meta.get("rank_str", "M0"),
                                }
                            )
                    t_obj: Dict[str, Any] = {"name": side_name.strip(), "characters": team_chars, "monsters": []}
                    t_obj.update(_parse_perf_line(side_content))
                    teams.append(t_obj)
            else:
                agents_m = re.search(r"Agentes Utilizados:\s*(.*?)(?=\n|$)", rest_c)
                if agents_m:
                    team_chars = []
                    for ci in agents_m.group(1).split(","):
                        ci = ci.strip()
                        if not ci:
                            continue
                        cm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", ci)
                        if cm:
                            cname, clvl = cm.group(1).strip(), int(cm.group(2))
                        else:
                            cname, clvl = ci, 60
                        c_meta = roster_map.get(cname.lower(), {})
                        team_chars.append(
                            {
                                "id": c_meta.get("id", ""),
                                "name": cname,
                                "level": clvl,
                                "element": c_meta.get("element", "physical"),
                                "rarity": c_meta.get("rarity", 5),
                                "icon": c_meta.get("icon", ""),
                                "rank_str": c_meta.get("rank_str", "M0"),
                            }
                        )
                    teams.append({"name": "Agentes da Rotação", "characters": team_chars, "monsters": []})

            shiyu_obj: Dict[str, Any] = {
                "id": "shiyu_defense",
                "name": "Defesa Shiyu (Shiyu Defense)",
                "badge": "Shiyu",
                "stage": stage if stage != "?" else "Nó Crítico",
                "stars": None,
                "max_stars": None,
                "metric_label": "Classificação",
                "metric_value": rating if rating and rating != "None" else "Aguardando sincronização",
                "teams": teams,
            }
            sh_time_m = re.search(r"Tempo:\s*([^|\n]+)", shiyu_header_line, re.I)
            if sh_time_m:
                disp = sh_time_m.group(1).strip()
                secs = _parse_duration_to_seconds(disp)
                shiyu_obj["clear_time_display"] = disp
                if secs is not None:
                    shiyu_obj["clear_time_seconds"] = secs
            modes.append(shiyu_obj)

        da_m = re.search(
            r"\*\*Assalto Mortal\*\*\s*\n\s*•\s*Estrelas:\s*(\d+)/(\d+)\s*\|\s*Pontuação:\s*([\d\.]+)(.*?)(?=\n\s*\*\*|\Z)",
            block,
            re.DOTALL | re.I,
        )
        if da_m:
            da_stars = int(da_m.group(1))
            da_max_stars = int(da_m.group(2))
            da_score = _coerce_non_neg_int(da_m.group(3)) or 0
            da_content = da_m.group(4) or ""
            da_teams = []
            boss_blocks = re.findall(r"-\s*\*\*(.*?):\*\*(.*?)(?=\n\s*-\s*\*\*|\Z)", da_content, re.DOTALL)
            for b_title, b_content in boss_blocks:
                team_chars = []
                eq_m = re.search(r"Equipe:\s*(.*?)(?=\n|$)", b_content)
                if eq_m:
                    for ci in eq_m.group(1).split(","):
                        ci = ci.strip()
                        if not ci:
                            continue
                        cm = re.search(r"^(.*?)\s*\(Nv\.(\d+)\)$", ci)
                        cname, clvl = (cm.group(1).strip(), int(cm.group(2))) if cm else (ci, 60)
                        c_meta = roster_map.get(cname.lower(), {})
                        team_chars.append(
                            {
                                "id": c_meta.get("id", ""),
                                "name": cname,
                                "level": clvl,
                                "element": c_meta.get("element", "physical"),
                                "rarity": c_meta.get("rarity", 5),
                                "icon": c_meta.get("icon", ""),
                                "rank_str": c_meta.get("rank_str", "M0"),
                            }
                        )
                t_obj = {"name": b_title.strip(), "characters": team_chars, "monsters": []}
                t_obj.update(_parse_perf_line(b_content))
                da_teams.append(t_obj)
            modes.append(
                {
                    "id": "deadly_assault",
                    "name": "Assalto Mortal",
                    "badge": "DA",
                    "stage": f"{len(da_teams)} Chefes" if da_teams else "Assalto Mortal",
                    "stars": da_stars,
                    "max_stars": da_max_stars,
                    "metric_label": "Pontuação",
                    "metric_value": f"{da_score:,}".replace(",", "."),
                    "teams": da_teams,
                }
            )

    return modes


# ==============================================================================
# CONTEXTO RAG PARA LLM
# ==============================================================================
async def gerar_contexto_endgame_rag(
    client: genshin.Client,
    uid_hsr: Optional[int] = None,
    uid_genshin: Optional[int] = None,
    uid_zzz: Optional[int] = None,
) -> str:
    """
    Função principal que orquestra a extração do endgame real de todos os jogos,
    focando estritamente nos últimos andares/estágios para alimentar a LLM.
    """
    blocos = []

    if uid_hsr:
        hsr_data = await extrair_endgame_hsr(client, uid_hsr)
        if hsr_data:
            blocos.append(hsr_data)

    if uid_genshin:
        gen_data = await extrair_endgame_genshin(client, uid_genshin)
        if gen_data:
            blocos.append(gen_data)

    if uid_zzz:
        zzz_data = await extrair_endgame_zzz(client, uid_zzz)
        if zzz_data:
            blocos.append(zzz_data)

    return "\n".join(blocos)

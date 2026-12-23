"""Leitura única de status: toda tela interpreta nome, `%` e flat com `normalize_stat_name`."""

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from calculators.benchmark_radar import parse_stat_number

# Atributos do personagem cujo `%` incide sobre a base (personagem + arma)
PCT_OF_BASE = {"hp_pct": "hp_flat", "atk_pct": "atk_flat", "def_pct": "def_flat", "spd_pct": "spd"}
# No ZZZ estes mains também são % da base; o HoYoLAB mostra o total em valor plano
ZZZ_PCT_OF_BASE = {"impact": "impact", "anomaly_mastery": "anomaly_mastery", "err": "err"}

FLAT_KEYS = frozenset({"hp_flat", "atk_flat", "def_flat", "spd", "em", "anomaly_prof", "anomaly_mastery", "impact", "pen_flat"})

_RE_LINE_VALUE = re.compile(r"[\s:(+]*\d[\d.,]*\s*%?\s*\)?\s*$")
_RE_BONUS_PLUS = re.compile(r"^(?P<stat>[^\d+]+?)\s*\+\s*(?P<val>\d[\d.,]*)\s*(?P<pct>%?)$")
_RE_BONUS_LEAD = re.compile(
    r"^(?:aumenta|obt[eé]m)\s+(?:em\s+)?(?P<val>\d[\d.,]*)\s*(?P<pct>%)\s+(?:d?[aeo]s?\s+)?(?P<stat>[^\d]+)$", re.I
)
_RE_BONUS_TAIL = re.compile(r"^aumenta\s+(?:[aeo]s?\s+)?(?P<stat>[^\d]+?)\s+em\s+(?P<val>\d[\d.,]*)\s*(?P<pct>%?)$", re.I)
_RE_BONUS_NOISE = re.compile(r"\s+do\s+(?:usu[aá]rio|portador)|\s+m[aá]xim[oa]s?", re.I)


def _known_stats() -> frozenset:
    from build_calculator import ELEMENTAL_DMG_STATS, VALID_SUBSTATS

    return VALID_SUBSTATS | ELEMENTAL_DMG_STATS | {"healing_bonus"}


def canonical_stat(name: Any, value: Any = "", game_id: str = "") -> str:
    """Chave canônica do status ou '' quando o nome não é um status conhecido."""
    from build_calculator import normalize_stat_name

    key = normalize_stat_name(str(name or ""), has_percent="%" in str(value))
    if game_id in ("hsr", "zzz") and key == "er":
        key = "err"
    elif game_id == "genshin" and key == "err":
        key = "er"
    return key if key in _known_stats() else ""


def parse_stat_line(line: Any, game_id: str = "") -> Tuple[Optional[str], float, bool]:
    """'ATQ: 14.6%' -> ('atk_pct', 14.6, True). Linha sem status reconhecido devolve (None, 0.0, False)."""
    text = str(line or "").strip()
    match = _RE_LINE_VALUE.search(text)
    if not match:
        return None, 0.0, False
    # O '%' pode vir colado no nome ('ATK%: 4.3')
    is_pct = "%" in text
    key = canonical_stat(text[: match.start()], "%" if is_pct else "", game_id)
    value = parse_stat_number(match.group(0))
    if not key or value is None:
        return None, 0.0, False
    return key, value, is_pct


def read_final_stats(stats: Optional[Dict[str, Any]], game_id: str = "") -> Dict[str, float]:
    """Status finais da tela por chave canônica. Status ausente não entra no dicionário."""
    result: Dict[str, float] = {}
    for name, raw in (stats or {}).items():
        value = parse_stat_number(raw)
        if value is None:
            continue
        key = canonical_stat(name, raw, game_id)
        if key:
            result.setdefault(key, value)
    return result


def iter_piece_lines(main_stat: Any, sub_stats: Any) -> Iterable[str]:
    if main_stat:
        yield str(main_stat)
    if isinstance(sub_stats, str):
        sub_stats = sub_stats.split(",")
    for item in sub_stats or []:
        yield f"{item.get('name', '')}: {item.get('val', '')}" if isinstance(item, dict) else str(item)


def piece_contribution(main_stat: Any, sub_stats: Any, game_id: str = "") -> Dict[Tuple[str, bool], float]:
    """Soma main + subs por (status, é percentual)."""
    total: Dict[Tuple[str, bool], float] = {}
    for line in iter_piece_lines(main_stat, sub_stats):
        key, value, is_pct = parse_stat_line(line, game_id)
        if key:
            total[(key, is_pct)] = total.get((key, is_pct), 0.0) + value
    return total


def parse_set_bonus(text: str, game_id: str = "") -> Optional[Tuple[str, float, bool]]:
    """Bônus de 2 peças que soma direto na ficha ('ATQ +18%'). Efeito condicional ou de dano devolve None."""
    sentence = re.split(r"\.\s+(?=[A-ZÀ-Ý])|\.$", str(text or "").strip())[0].strip()
    sentence = _RE_BONUS_NOISE.sub("", sentence)
    for pattern in (_RE_BONUS_PLUS, _RE_BONUS_LEAD, _RE_BONUS_TAIL):
        match = pattern.match(sentence)
        if not match:
            continue
        is_pct = bool(match.group("pct"))
        key = canonical_stat(match.group("stat"), "%" if is_pct else "", game_id)
        value = parse_stat_number(match.group("val"))
        if key and value:
            return ("spd_pct" if key == "spd" and is_pct else key), value, is_pct
    return None


def base_key_for(key: str, is_pct: bool, game_id: str) -> Optional[str]:
    """Status final que recebe esse `%` multiplicado pela base; None quando o valor soma direto."""
    if key in PCT_OF_BASE:
        return PCT_OF_BASE[key]
    if game_id == "zzz" and is_pct:
        return ZZZ_PCT_OF_BASE.get(key)
    return None


def split_bonus(lines: List[Tuple[str, float, bool]], game_id: str) -> Tuple[Dict[str, float], Dict[str, float]]:
    """Separa contribuições em `%` da base e valores somados direto, ambos pela chave do status final."""
    percent: Dict[str, float] = {}
    flat: Dict[str, float] = {}
    for key, value, is_pct in lines:
        target = base_key_for(key, is_pct, game_id)
        bucket, final_key = (percent, target) if target else (flat, key)
        bucket[final_key] = bucket.get(final_key, 0.0) + value
    return percent, flat


def estimate_base(final_value: float, percent: float, flat: float) -> float:
    """Base aproximada quando o sync ainda não gravou a do HoYoLAB (não enxerga rastros e passivas)."""
    return max(0.0, (final_value - flat) / (1.0 + percent / 100.0))


def split_speed(char: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Divide a VEL final do HSR em base e flat. Sem a base do HoYoLAB, desconta o que as peças colocam."""
    total = read_final_stats(char.get("stats"), "hsr").get("spd")
    if not total:
        return None
    base = read_final_stats(char.get("base_stats"), "hsr").get("spd")
    estimated = not base
    if not base:
        lines = [
            (key, value, is_pct)
            for piece in char.get("relics") or []
            for (key, is_pct), value in piece_contribution(
                piece.get("main") or piece.get("main_stat"), piece.get("sub") or piece.get("sub_stats"), "hsr"
            ).items()
        ]
        for effect in char.get("sets_detail") or []:
            bonus = parse_set_bonus(effect.get("two_pc"), "hsr") if isinstance(effect, dict) else None
            if bonus and int(effect.get("pieces") or 0) >= 2:
                lines.append(bonus)
        percent, flat = split_bonus(lines, "hsr")
        base = estimate_base(total, percent.get("spd", 0.0), flat.get("spd", 0.0))
    base = min(round(base, 1), total)
    return {"base": base, "flat": round(total - base, 1), "estimated": estimated}

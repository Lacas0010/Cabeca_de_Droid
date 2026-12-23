"""Fraquezas dos inimigos por lado, temporada a temporada, para HSR e ZZZ.

O HoYoLAB devolve só nome e ícone dos chefes. O Genshin não publica fraqueza por elemento, então não tem entrada.
"""

import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from curl_cffi import requests

from core.atomic_io import atomic_write_json
from core.config import get_data_path, get_resource_path

logger = logging.getLogger(__name__)

CYCLES_FILE = os.path.join("static_data", "endgame_cycles.json")
_BASE = "https://static.nanoka.cc"
# modo do app -> (índice de temporadas, pasta do detalhe)
_MODES = {
    "hsr": {"moc": ("maze", "maze"), "pure_fiction": ("maze_extra", "story"), "apocalyptic_shadow": ("maze_boss", "boss")},
    "zzz": {"shiyu_defense": ("shiyu", "shiyu"), "deadly_assault": ("boss", "boss")},
}
_ELEMENT = {"Thunder": "lightning"}
_ZZZ_BOSS_ZONE = 1001


def load_endgame_cycles() -> Dict[str, Any]:
    for path in (get_data_path(CYCLES_FILE), get_resource_path(CYCLES_FILE)):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
    return {}


def _elements(names: Any) -> List[str]:
    values = names.values() if isinstance(names, dict) else (names or [])
    return sorted({_ELEMENT.get(str(n), str(n)).lower() for n in values if n})


def parse_hsr_sides(detail: Any) -> List[Dict[str, List[str]]]:
    """Lados do estágio mais difícil: os dois do último estágio duplo e o terceiro, quando existe."""
    stages = detail if isinstance(detail, list) else (detail.get("level") or [])
    doubles = [s for s in stages if s.get("damage_type1") and s.get("damage_type2")]
    if not doubles:
        return []
    sides = [doubles[-1]["damage_type1"], doubles[-1]["damage_type2"]]
    if stages[-1].get("damage_type"):
        sides.append(stages[-1]["damage_type"])
    return [{"weak": _elements(s), "resist": []} for s in sides]


def _zzz_side(room: Dict[str, Any]) -> Dict[str, List[str]]:
    return {"weak": _elements(room.get("monster_weakness")), "resist": _elements(room.get("monster_resistance"))}


def parse_shiyu_sides(detail: Dict[str, Any]) -> List[Dict[str, List[str]]]:
    zones = detail.get("zone") or {}
    if not zones:
        return []
    parents = [z for z in zones.values() if z.get("child")]
    # A última fronteira é dividida em salas; sem ela, vale a última zona com inimigos
    last = [zones[str(c)] for c in parents[-1]["child"] if str(c) in zones] if parents else [list(zones.values())[-1]]
    return [_zzz_side(room) for zone in last for room in (zone.get("layer_room") or {}).values()]


def parse_assault_sides(detail: Dict[str, Any]) -> List[Dict[str, List[str]]]:
    return [
        _zzz_side(room)
        for mode in detail.get("modes") or []
        if mode.get("zone_type") == _ZZZ_BOSS_ZONE
        for zone in (mode.get("zone") or {}).values()
        for room in (zone.get("layer_room") or {}).values()
    ]


_PARSERS: Dict[str, Callable[[Any], List[Dict[str, List[str]]]]] = {
    "moc": parse_hsr_sides,
    "pure_fiction": parse_hsr_sides,
    "apocalyptic_shadow": parse_hsr_sides,
    "shiyu_defense": parse_shiyu_sides,
    "deadly_assault": parse_assault_sides,
}


def _get(path: str) -> Any:
    resp = requests.get(f"{_BASE}/{path}", impersonate="chrome", timeout=30)
    resp.raise_for_status()
    return resp.json()


def _fetch_mode(base: str, mode: str, index: str, folder: str, today: str) -> List[Dict[str, Any]]:
    rows = {
        key: row for key, row in _get(f"{base}/{index}.json").items() if row.get("begin") and str(row.get("end"))[:10] >= today
    }
    with ThreadPoolExecutor(max_workers=4) as pool:
        details = list(pool.map(lambda key: _get(f"{base}/en/{folder}/{key}.json"), rows))
    seasons = []
    for (key, row), detail in zip(rows.items(), details):
        sides = _PARSERS[mode](detail)
        if sides and all(s["weak"] for s in sides):
            seasons.append({"id": key, "name": row.get("en") or "", "begin": row["begin"], "end": row["end"], "sides": sides})
    return sorted(seasons, key=lambda s: s["begin"])


def sync_endgame_cycles(games: Optional[List[str]] = None) -> Dict[str, Any]:
    """Atualiza `endgame_cycles.json`. Modo que falhar mantém as temporadas já salvas."""
    payload = load_endgame_cycles()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    summary: Dict[str, Any] = {}
    changed = False
    try:
        manifest = _get("manifest.json")
    except Exception as exc:  # rede externa
        logger.warning("[CICLOS] Versões indisponíveis: %s", exc)
        return {game_id: "kept" for game_id in games or _MODES if game_id in _MODES}
    for game_id in games or list(_MODES):
        for mode, (index, folder) in (_MODES.get(game_id) or {}).items():
            try:
                version = manifest[game_id]
                base = f"{game_id}/{version.get('live') or version['latest']}"
                seasons = _fetch_mode(base, mode, index, folder, today)
            except Exception as exc:  # rede ou estrutura externa
                logger.warning("[CICLOS] %s não atualizado: %s", mode, exc)
                seasons = []
            if not seasons:
                summary[mode] = "kept"
                continue
            payload.setdefault(game_id, {})[mode] = seasons
            summary[mode] = len(seasons)
            changed = True
    if changed:
        payload["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        atomic_write_json(get_data_path(CYCLES_FILE), payload, indent=1)
    return summary

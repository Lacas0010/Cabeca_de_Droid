"""Função, arquétipo e elemento de um personagem, lidos de static_data/."""

import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any, Dict, FrozenSet, List, NamedTuple, Optional

from core.paths import get_data_path, get_resource_path

# Nomes que HoYoLAB, manifestos e datamine usam para o mesmo elemento
ELEMENT_ALIASES = {
    "genshin": {
        "pyro": {"fogo", "fire"},
        "hydro": {"agua", "water"},
        "dendro": {"planta", "grass"},
        "electro": {"eletrico", "raio", "lightning", "electric"},
        "anemo": {"vento", "wind"},
        "cryo": {"gelo", "ice"},
        "geo": {"terra", "rock"},
    },
    "hsr": {
        "physical": {"fisico"},
        "fire": {"fogo", "pyro"},
        "ice": {"gelo", "cryo"},
        "lightning": {"raio", "electro", "electric", "eletrico", "thunder"},
        "wind": {"vento", "anemo"},
        "quantum": {"quantico"},
        "imaginary": {"imaginario"},
    },
    "zzz": {
        "physical": {"fisico", "physics"},
        "fire": {"fogo", "pyro"},
        "ice": {"gelo", "cryo", "frost"},
        "electric": {"eletrico", "lightning", "raio", "electro", "elec"},
        "ether": {"eter"},
        "wind": {"vento", "anemo"},
        "lumiflux": {"element300"},
    },
}
_ELEMENT_LOOKUP = {
    game: {alias: name for name, aliases in table.items() for alias in {name, *aliases}}
    for game, table in ELEMENT_ALIASES.items()
}

# Caminho/Especialidade definem a função quando a tier list ainda não tem o personagem
_CLASS_ROLE = {
    "harmony": "support",
    "nihility": "sub_dps",
    "preservation": "sustain",
    "abundance": "sustain",
    "destruction": "dps",
    "hunt": "dps",
    "erudition": "dps",
    "remembrance": "dps",
    "elation": "dps",
    "stun": "stun",
    "support": "support",
    "defense": "support",
    "attack": "dps",
    "anomaly": "dps",
    "rupture": "dps",
    "armorer": "dps",
}

_CACHE: Dict[str, Any] = {}


class Profile(NamedTuple):
    roles: FrozenSet[str]
    tags: FrozenSet[str]
    path: str


def normalize(text: Any) -> str:
    raw = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", raw)


def canonical_element(game_id: str, raw: Any) -> str:
    """Nome único do elemento, ou "" quando não é conhecido."""
    return _ELEMENT_LOOKUP.get(game_id, {}).get(normalize(raw), "")


def _load(filename: str) -> Dict[str, Any]:
    if filename not in _CACHE:
        _CACHE[filename] = {}
        rel = os.path.join("static_data", filename)
        for path in (get_data_path(rel), get_resource_path(rel)):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    _CACHE[filename] = json.load(fh)
                break
            except (OSError, json.JSONDecodeError):
                continue
    return _CACHE[filename]


def clear_cache() -> None:
    _CACHE.clear()


def _index(game_id: str) -> Dict[str, Any]:
    key = f"index:{game_id}"
    if key not in _CACHE:
        listed: Dict[str, Profile] = {}
        for slug, row in (_load("character_roles.json").get(game_id) or {}).items():
            path = row.get("class") or ""
            # No ZZZ a tier list põe Atordoadores entre os suportes; a Especialidade separa
            roles = {"stun"} if path == "stun" else set(row.get("roles") or ())
            profile = Profile(frozenset(roles), frozenset(row.get("tags") or ()), path)
            listed[normalize(slug)] = listed[normalize(row.get("name"))] = profile
        by_id: Dict[str, Dict[str, Any]] = {}
        by_name: Dict[str, Dict[str, Any]] = {}
        for slug, info in (_load(f"{game_id}_manifest.json").get("characters") or {}).items():
            entry = {
                "names": (slug, info.get("name") or ""),
                "path": str(info.get("path") or info.get("specialty") or "").lower(),
            }
            for field in ("hoyolab_id", "enka_id", "id"):
                by_id.setdefault(str(info.get(field) or ""), entry)
            for name in entry["names"]:
                by_name.setdefault(normalize(name), entry)
        by_id.pop("", None)
        _CACHE[key] = {"listed": listed, "by_id": by_id, "by_name": by_name}
    return _CACHE[key]


def character_profile(game_id: str, name: str, char_id: Any = None) -> Optional[Profile]:
    """Perfil do personagem pelo ID ou pelo nome exato, sem casar por pedaço do nome."""
    from build_calculator import normalize_char_name

    index = _index(game_id)
    entry = index["by_id"].get(str(char_id or "")) or index["by_name"].get(normalize(name))
    path = entry["path"] if entry else ""
    for candidate in (*(entry["names"] if entry else ()), name):
        for key in (normalize(candidate), normalize(normalize_char_name(candidate))):
            found = index["listed"].get(key)
            # "7 de Março" existe em dois Caminhos: o nome igual não basta
            if found and (not path or not found.path or found.path == path):
                return found
    role = _CLASS_ROLE.get(path)
    return Profile(frozenset({role}), frozenset(), path) if role else None


def current_cycle(game_id: str, mode_id: str, now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    """Temporada vigente com fraquezas por lado; None se o arquivo não cobre a data de hoje."""
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M:%S")
    seasons: List[Dict[str, Any]] = (_load("endgame_cycles.json").get(game_id) or {}).get(mode_id) or []
    active = [s for s in seasons if s["begin"] <= stamp < s["end"]]
    # Temporadas de modos do HSR se sobrepõem por alguns dias: vale a mais recente
    return max(active, key=lambda s: s["begin"]) if active else None

"""Porta de entrada dos manifestos de personagens: um ID oficial por entrada, sem nome de teste ou versão."""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# 'Phoenix3.x', 'RoxyNew', 'KafkaHSR', 'Hutao (Teste)': rascunhos publicados pelas fontes
_RE_DRAFT_NAME = re.compile(r"\d+\.(?:x|\d+)\b|(?<=[a-z])(?:New|HSR)$|\((?:teste?|trial)\)", re.IGNORECASE)
_RE_DRAFT_CAMEL = re.compile(r"(?<=[a-z])(?:New|HSR)$")
_RE_NON_ALNUM = re.compile(r"[^a-z0-9]")

# Datamines e HoYoLAB nomeiam elementos de formas diferentes
_ELEMENT_NAMES = {
    "ice": "Cryo",
    "fire": "Pyro",
    "electric": "Electro",
    "water": "Hydro",
    "wind": "Anemo",
    "rock": "Geo",
    "grass": "Dendro",
}
_ZZZ_ELEMENT_NAMES = {
    "elec": "Electric",
    "physics": "Physical",
    "lumen": "Lumiflux",
    "element_300": "Lumiflux",
}


def normalize_element(game_id: str, raw: Any) -> str:
    """Elemento oficial do jogo ('ELEMENT_300' -> 'Lumiflux', 'Grass' -> 'Dendro', 'Thunder' -> 'Lightning')."""
    text = str(raw or "").strip()
    key = text.lower()
    if game_id == "genshin":
        return _ELEMENT_NAMES.get(key, text.capitalize())
    if game_id == "zzz":
        return _ZZZ_ELEMENT_NAMES.get(key, text.capitalize())
    return "Lightning" if key == "thunder" else text.capitalize()


def is_draft_name(name: str) -> bool:
    text = str(name or "").strip()
    match = _RE_DRAFT_NAME.search(text)
    if not match:
        return False
    # Só 'RoxyNew'/'KafkaHSR' (sufixo colado com maiúscula) é rascunho; 'Andrew' não
    return match.group(0).lower() not in ("new", "hsr") or bool(_RE_DRAFT_CAMEL.search(text))


def is_official_id(game_id: str, raw_id: Any) -> bool:
    text = str(raw_id or "").strip()
    if not text.isdigit() or text == "9999":
        return False
    # Faixas do Genshin reservadas a avatares de história e teste
    return not (game_id == "genshin" and not 10000000 < int(text) < 10000900)


def _richness(entry: Dict[str, Any], key: str, preferred_key: str) -> Tuple[int, int]:
    return (key == preferred_key, sum(1 for v in entry.values() if v not in (None, "", [], {})))


def validate_characters(
    game_id: str,
    characters: Dict[str, Dict[str, Any]],
    official: Optional[Dict[str, Dict[str, Any]]] = None,
    preferred_keys: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """
    Devolve (personagens válidos, chaves rejeitadas).

    - Rejeita nome de teste/versão e entrada sem ID oficial. Formas do Viajante dividem o ID e ficam marcadas.
    - Um ID vira uma entrada só; as outras chaves viram `aliases`.
    - Elemento, raridade e especialidade seguem `official` ({id: {...}}), montado com HoYoLAB e datamines.
    """
    official = official or {}
    preferred_keys = preferred_keys or {}
    clean: Dict[str, Dict[str, Any]] = {}
    rejected: List[str] = []
    key_by_id: Dict[str, str] = {}

    for key, raw_entry in (characters or {}).items():
        if not isinstance(raw_entry, dict):
            continue
        entry = dict(raw_entry)
        if is_draft_name(entry.get("name") or key) or is_draft_name(key):
            rejected.append(key)
            continue
        char_id = str(entry.get("hoyolab_id") or entry.get("enka_id") or "").strip()
        if not is_official_id(game_id, char_id):
            if game_id == "genshin" and str(key).startswith("traveler_"):
                entry["form_of"] = "traveler"
                clean[key] = entry
            else:
                rejected.append(key)
            continue

        facts = official.get(char_id) or {}
        for field in ("element", "rarity", "specialty", "path", "weapon"):
            if facts.get(field):
                entry[field] = facts[field]

        twin_key = key_by_id.get(char_id)
        if twin_key is None:
            key_by_id[char_id] = key
            clean[key] = entry
            continue

        twin = clean[twin_key]
        preferred = preferred_keys.get(char_id, "")
        keep_new = _richness(entry, key, preferred) > _richness(twin, twin_key, preferred)
        winner_key, winner, loser_key, loser = (
            (key, entry, twin_key, twin) if keep_new else (twin_key, twin, key, entry)
        )
        aliases = {*winner.get("aliases", []), *loser.get("aliases", []), loser_key, str(loser.get("name") or "")}
        winner["aliases"] = sorted(a for a in aliases if a and a not in (winner_key, winner.get("name")))
        for field, value in loser.items():
            winner.setdefault(field, value)
        if keep_new:
            del clean[twin_key]
            clean[key] = winner
            key_by_id[char_id] = key

    if rejected:
        logger.info("[MANIFESTO] %s: %s entradas rejeitadas (sem ID oficial ou de teste): %s", game_id, len(rejected), rejected)
    return clean, rejected


def match_name_tokens(name: str) -> frozenset:
    """Nome comparável sem depender da ordem ('Anby: Soldier 0' = 'Soldier 0 - Anby')."""
    return frozenset(t for t in _RE_NON_ALNUM.sub(" ", str(name or "").lower()).split() if t)


def assign_ids_by_name(characters: Dict[str, Dict[str, Any]], names_by_id: Dict[str, List[str]]) -> None:
    """
    Liga cada entrada ao ID oficial pelo nome completo. Primeiro ou último nome só vale quando o ID
    ainda não tem dono exato e nenhum outro candidato disputa a palavra.
    """
    exact = {match_name_tokens(name): cid for cid, names in names_by_id.items() for name in names if name}
    pending = {}
    taken = set()
    for key, entry in characters.items():
        found = exact.get(match_name_tokens(entry.get("name") or key)) or exact.get(match_name_tokens(key.replace("_", " ")))
        if found:
            entry["hoyolab_id"] = found
            taken.add(found)
        else:
            pending[key] = entry

    for key, entry in pending.items():
        tokens = {t for t in match_name_tokens(entry.get("name") or key) if len(t) >= 3}
        hits = {cid for names, cid in exact.items() if cid not in taken and tokens and (names <= tokens or tokens <= names)}
        if len(hits) == 1:
            entry["hoyolab_id"] = hits.pop()
            taken.add(entry["hoyolab_id"])
        elif str(entry.get("hoyolab_id") or "") in taken:
            entry.pop("hoyolab_id", None)

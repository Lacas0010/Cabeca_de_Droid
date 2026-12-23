"""Prioridade de substats do Genshin para quem a Prydwen não tem guia de build.

Fonte: builds curadas do paimon.moe (MIT), uma por função. A escolha da função compara os
atributos principais com os do guia local, para não dar os subs de Freeze a uma Ganyu de Melt.
"""

import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from curl_cffi import requests

from core.atomic_io import atomic_write_json
from core.config import get_data_path, get_resource_path

logger = logging.getLogger(__name__)

SUBS_FILE = os.path.join("static_data", "genshin_substats.json")
_SOURCE_URL = "https://raw.githubusercontent.com/MadeBaruna/paimon-moe/main/src/data/build.js"
_MIN_KEPT_RATIO = 0.8
_MIN_CHARACTERS = 20

_RE_CHARACTER = re.compile(r"^  (\w+): \{\n(.*?)^  \},?$", re.MULTILINE | re.DOTALL)
_RE_ROLE = re.compile(r"^      (?:'((?:[^'\\]|\\.)*)'|\"([^\"]*)\"|([\w-]+)): \{\n(.*?)^      \},?$", re.MULTILINE | re.DOTALL)
_RE_STRING = re.compile(r"'((?:[^'\\]|\\.)*)'|\"([^\"]*)\"")
_SLOTS = ("sands", "goblet", "circlet")


def _string_list(block: str, field: str) -> List[str]:
    found = re.search(rf"\b{field}: \[(.*?)\]", block, re.DOTALL)
    return [a or b for a, b in _RE_STRING.findall(found.group(1))] if found else []


def _sub_order(raw: List[str]) -> str:
    """['Energy Recharge', 'HP% ~= Crit Rate / DMG'] → 'Energy Recharge > HP% = CRIT Rate = CRIT DMG'."""
    steps = []
    for item in raw:
        text = re.sub(r"\([^)]*\)", "", item)
        text = re.sub(r"Crit Rate\s*/\s*(?:Crit )?DMG", "CRIT Rate = CRIT DMG", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*(?:~=|/)\s*", " = ", text)
        text = re.sub(r"(Rate|Recharge)%", r"\1", text).strip()
        if text:
            steps.append(text)
    return " > ".join(steps)


def parse_builds(source: str) -> Dict[str, List[Dict[str, Any]]]:
    """Personagem → funções com atributos principais e ordem de subs."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for slug, body in _RE_CHARACTER.findall(source.replace("\r\n", "\n")):
        roles = []
        for quoted, double, bare, block in _RE_ROLE.findall(body):
            subs = _sub_order(_string_list(block, "subStats"))
            if not subs:
                continue
            roles.append(
                {
                    "role": " ".join((quoted or double or bare).replace("\\n", " ").split()),
                    "recommended": "recommended: true" in block,
                    "main_stats": {slot: _string_list(block, slot) for slot in _SLOTS},
                    "substats": subs,
                }
            )
        if roles:
            out[slug] = roles
    return out


def load_curated_substats() -> Dict[str, List[Dict[str, Any]]]:
    for path in (get_data_path(SUBS_FILE), get_resource_path(SUBS_FILE)):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh).get("characters") or {}
        except (OSError, json.JSONDecodeError, AttributeError):
            continue
    return {}


def pick_role(roles: List[Dict[str, Any]], main_stats: Dict[str, List[str]]) -> Optional[Dict[str, Any]]:
    """Função cujos atributos principais mais batem com os do guia; empate fica com a recomendada."""
    from build_calculator import normalize_stat_name

    def _score(role: Dict[str, Any]) -> tuple:
        agreement = 0
        for slot, options in (role.get("main_stats") or {}).items():
            own = [normalize_stat_name(o) for o in options]
            wanted = [s for s in (main_stats or {}).get(slot) or [] if s != "any"]
            if wanted and own:
                agreement += 2 * (wanted[0] == own[0]) + bool(set(wanted) & set(own))
        return agreement, bool(role.get("recommended"))

    return max(roles, key=_score) if roles else None


def sync_genshin_substats() -> Dict[str, Any]:
    """Atualiza static_data/genshin_substats.json; página vazia ou parcial mantém o arquivo salvo."""
    current = load_curated_substats()
    try:
        response = requests.get(_SOURCE_URL, impersonate="chrome", timeout=30)
        response.raise_for_status()
        characters = parse_builds(response.text)
    except Exception as exc:
        logger.warning("[GUIA] Subs curados do Genshin não atualizados: %s", exc)
        return {"status": "kept", "characters": len(current)}
    if len(characters) < max(_MIN_CHARACTERS, int(len(current) * _MIN_KEPT_RATIO)):
        logger.warning("[GUIA] Subs curados do Genshin incompletos (%d); arquivo mantido", len(characters))
        return {"status": "kept", "characters": len(current)}
    if characters != current:
        atomic_write_json(
            get_data_path(SUBS_FILE),
            {
                "source": "paimon.moe (MIT) - https://github.com/MadeBaruna/paimon-moe",
                "last_updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "characters": characters,
            },
        )
    return {"status": "ok", "characters": len(characters)}

"""Função de cada personagem (DPS, sub-DPS, suporte, sustentação) publicada nas tier lists da Prydwen.

O Genshin não tem Caminho nem Especialidade no manifesto e o guia de atributos não diz a função:
"Vida alta sem CRIT" descreve tanto a Nilou quanto o Zhongli. A tier list classifica cada um.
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

ROLES_FILE = os.path.join("static_data", "character_roles.json")
_PAGES = {
    "genshin": "https://www.prydwen.gg/genshin-impact/tier-list",
    "hsr": "https://www.prydwen.gg/star-rail/tier-list",
    "zzz": "https://www.prydwen.gg/zenless/tier-list",
}
_CATEGORY_ROLE = {
    "DPS": "dps",
    "CritDPS": "dps",
    "AnoDPS": "dps",
    "Sub-DPS": "sub_dps",
    "Specialist": "sub_dps",
    "Support": "support",
    "Amplifier": "support",
    "Sustain": "sustain",
}
# Página parcial não pode apagar a classificação salva
_MIN_KEPT_RATIO = 0.8
_MIN_CHARACTERS = 20

_RE_UNIT = re.compile(r'"slug":"([^"]+)","name":"([^"]+)"')
_RE_RATINGS = re.compile(r'"_?tierRatings":\[')
_RE_CLASS = re.compile(r'"(?:path|style)":"([^"]+)"')
_TAG_FIELDS = ("tags", "moc_tags", "pure_tags", "apo_tags")

_RE_HEAL = re.compile(r"(regener|recuper|restaur)\w*.*\bvida\b|\bcura(m|r|ndo)?\b", re.IGNORECASE)
_RE_PARTY = re.compile(r"personage(m|ns) (ativo|pr[óo]xim|dentro|aliad|na |no |da )|equipe|membros|aliad", re.IGNORECASE)
_RE_SHIELD = re.compile(r"\b(escudo|barreira)\b", re.IGNORECASE)
# Escudo de postura protege só quem carrega o golpe (Beidou, Candace, Yun Jin)
_RE_STANCE = re.compile(r"\b(levanta|ergue|assume a posi|carregamento)", re.IGNORECASE)


def load_character_roles() -> Dict[str, Any]:
    for path in (get_data_path(ROLES_FILE), get_resource_path(ROLES_FILE)):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
    return {}


def parse_tier_page(html: str) -> Dict[str, Dict[str, Any]]:
    """Lê o JSON embutido na página: slug -> nome, funções e etiquetas."""
    text = (html or "").replace('\\"', '"').replace("\\\\u0026", "&").replace("\\u0026", "&")
    decoder = json.JSONDecoder()
    found: Dict[str, Dict[str, Any]] = {}
    units = list(_RE_UNIT.finditer(text))
    for unit, following in zip(units, [*units[1:], None]):
        if unit[1] in found:
            continue
        ratings = _RE_RATINGS.search(text, unit.end(), following.start() if following else len(text))
        if not ratings:
            continue
        try:
            rows, _end = decoder.raw_decode(text[ratings.end() - 1 :])
        except ValueError:
            continue
        roles = sorted({_CATEGORY_ROLE[r["category"]] for r in rows if r.get("category") in _CATEGORY_ROLE})
        if not roles:
            continue
        tags = {t.strip().lower() for r in rows for f in _TAG_FIELDS for t in (r.get(f) or "").split(",")}
        found[unit[1]] = {"name": unit[2], "roles": roles, "tags": sorted(t for t in tags if t)}
        class_match = _RE_CLASS.search(text, unit.end(), ratings.start())
        if class_match:
            found[unit[1]]["class"] = class_match[1].lower().replace("defence", "defense")
    return found


def keeps_team_alive(skill_texts: List[str]) -> bool:
    """Texto oficial de Habilidade/Explosão que cura a equipe ou protege quem está em campo."""
    text = "\n".join(skill_texts)
    if any(_RE_HEAL.search(s) and _RE_PARTY.search(s) for s in re.split(r"[\n.;]", text)):
        return True
    return bool(_RE_SHIELD.search(text)) and not _RE_STANCE.search(text)


def _genshin_skill_texts() -> Dict[str, List[str]]:
    texts: Dict[str, List[str]] = {}
    rel = os.path.join("static_data", "genshin_skills.json")
    for path in (get_data_path(rel), get_resource_path(rel)):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                rows = json.load(fh).get("by_name") or {}
        except (OSError, json.JSONDecodeError):
            continue
        for row in rows.values():
            if row.get("type") in ("Habilidade Elemental", "Explosão Elemental"):
                texts.setdefault(row.get("character") or "", []).append(row.get("desc") or "")
        break
    return texts


def _fetch(game_id: str) -> str:
    resp = requests.get(_PAGES[game_id], impersonate="chrome", timeout=30)
    resp.raise_for_status()
    return resp.text


def sync_character_roles(games: Optional[List[str]] = None) -> Dict[str, Any]:
    """Atualiza `character_roles.json`. Página fora do ar ou incompleta mantém o que já estava salvo."""
    payload = load_character_roles()
    summary: Dict[str, Any] = {}
    for game_id in games or list(_PAGES):
        if game_id not in _PAGES:
            continue
        saved = payload.get(game_id) or {}
        try:
            fresh = parse_tier_page(_fetch(game_id))
        except Exception as exc:  # rede externa
            logger.warning("[FUNÇÕES] %s não atualizado: %s", game_id, exc)
            summary[game_id] = "kept"
            continue
        if len(fresh) < max(_MIN_CHARACTERS, len(saved) * _MIN_KEPT_RATIO):
            logger.warning("[FUNÇÕES] %s veio incompleto (%d); mantido o salvo.", game_id, len(fresh))
            summary[game_id] = "kept"
            continue
        if game_id == "genshin":
            # Lá "Support" junta buffer e sustentação; o texto oficial separa os dois
            texts = _genshin_skill_texts()
            for row in fresh.values():
                if "support" in row["roles"] and keeps_team_alive(texts.get(row["name"], [])):
                    row["roles"] = sorted({*row["roles"], "sustain"})
        payload[game_id] = dict(sorted(fresh.items()))
        summary[game_id] = len(fresh)
    if any(isinstance(v, int) for v in summary.values()):
        payload["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        atomic_write_json(get_data_path(ROLES_FILE), payload, indent=1)
    return summary

"""Custo real de nível, talento e arma a partir de `static_data/progression_{jogo}.json`.

Todo material sai do ID oficial do personagem ou da arma. Sem registro no arquivo, a função devolve `None`
e quem chama mostra `UNKNOWN_MATERIAL`; nada é estimado por elemento, Caminho ou nome parecido.
"""

import json
import logging
import math
import os
import re
import time
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from core.config import get_resource_path
from core.paths import get_data_path

logger = logging.getLogger(__name__)

UNKNOWN_MATERIAL = "Material não identificado"
UNKNOWN_MATERIAL_EN = "Unidentified material"

# Papéis farmados com energia; inimigos, gemas e especialidades saem de mundo aberto ou de brinde do chefe
_ENERGY_KINDS = {"talent": "talent", "weapon": "weapon", "boss": "boss", "seal": "seal"}
_MAIN_SKILLS = {"genshin": 3, "hsr": 4, "zzz": 6}
_cache: Dict[str, Tuple[str, float, Dict[str, Any]]] = {}
_checked_at: Dict[str, float] = {}
_CHECK_INTERVAL = 2.0  # o arquivo só muda no sync; consultar o disco a cada item custava 0,5 s por tela


def load_progression(game_id: str) -> Dict[str, Any]:
    """Arquivo de custos do jogo, com cache por data de modificação. Vazio quando ainda não existe."""
    now = time.monotonic()
    if game_id in _cache and now - _checked_at.get(game_id, 0) < _CHECK_INTERVAL:
        return _cache[game_id][2]
    _checked_at[game_id] = now
    name = os.path.join("static_data", f"progression_{game_id}.json")
    for path in (get_data_path(name), get_resource_path(name)):
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            continue
        cached = _cache.get(game_id)
        if cached and cached[0] == path and cached[1] == mtime:
            return cached[2]
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("[PROGRESSO] %s ilegível: %s", path, exc)
            continue
        data["_names"] = {
            kind: _index_names(data.get(kind) or {}) for kind in ("characters", "weapons")
        }
        _cache[game_id] = (path, mtime, data)
        return data
    return {}


def _plain(text: Any) -> str:
    ascii_text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_text.lower())


def _index_names(entries: Dict[str, Any]) -> Dict[str, str]:
    """Nome oficial -> ID, só quando o nome pertence a um único registro (Desbravador fica de fora)."""
    owners: Dict[str, set] = {}
    for entry_id, entry in entries.items():
        for name in (entry.get("name"), entry.get("name_en")):
            if _plain(name):
                owners.setdefault(_plain(name), set()).add(entry_id)
    return {name: next(iter(ids)) for name, ids in owners.items() if len(ids) == 1}


def find_character(game_id: str, char_id: Any, name: str = "", element: str = "") -> Optional[Dict[str, Any]]:
    """Registro do personagem pelo ID oficial. O Viajante tem um registro por elemento."""
    data = load_progression(game_id)
    entries = data.get("characters") or {}
    key = str(char_id or "").strip()
    entry = entries.get(key) or entries.get(f"{key}-{_plain(element)}")
    if not entry and not key.isdigit():
        entry = entries.get((data.get("_names") or {}).get("characters", {}).get(_plain(name), ""))
    return entry or None


def find_weapon(game_id: str, name: str, weapon_id: Any = None) -> Optional[Dict[str, Any]]:
    data = load_progression(game_id)
    entries = data.get("weapons") or {}
    return entries.get(str(weapon_id or "")) or entries.get(
        (data.get("_names") or {}).get("weapons", {}).get(_plain(name), "")
    )


def item_info(game_id: str, item_id: Any) -> Dict[str, Any]:
    return (load_progression(game_id).get("items") or {}).get(str(item_id)) or {}


def _add(total: Dict[str, int], mats: Dict[str, int], tokens: Dict[str, str]) -> None:
    for token, amount in mats.items():
        item_id = tokens.get(token)
        if item_id:
            total[item_id] = total.get(item_id, 0) + amount


def materials_view(game_id: str, mats: Dict[str, int]) -> List[Dict[str, Any]]:
    """Lista pronta para a tela: nome oficial, ícone, raridade e quantidade, do mais raro ao mais comum."""
    rows = []
    for item_id, count in mats.items():
        info = item_info(game_id, item_id)
        rows.append(
            {
                "id": str(item_id),
                "name": info.get("name") or UNKNOWN_MATERIAL,
                "name_en": info.get("name_en") or info.get("name") or UNKNOWN_MATERIAL_EN,
                "icon": info.get("icon") or "",
                "rarity": int(info.get("rarity") or 0),
                "kind": info.get("role") or "other",
                "count": int(count),
            }
        )
    order = {"boss": 0, "seal": 0, "weekly": 1, "talent": 2, "weapon": 2, "crown": 3, "gem": 4, "enemy": 5, "specialty": 6}
    return sorted(rows, key=lambda r: (order.get(r["kind"], 9), -r["rarity"], r["id"]))


def exp_between(game_id: str, current: int, target: int, kind: str = "character", rarity: int = 0) -> Optional[int]:
    table = (load_progression(game_id).get("exp") or {}).get(kind)
    if kind == "weapon":
        table = (table or {}).get(str(rarity))
    if not table:
        return None
    return sum(table[max(1, int(current)) - 1 : max(1, int(target)) - 1])


def exp_items_needed(game_id: str, exp: int, kind: str = "character") -> List[Dict[str, Any]]:
    """Livros para cobrir o EXP, do maior para o menor; a sobra do menor arredonda para cima."""
    rows = sorted((load_progression(game_id).get("exp_items") or {}).get(kind) or [], key=lambda r: -r[1])
    out, left = [], int(exp)
    for index, (item_id, value) in enumerate(rows):
        count = math.ceil(left / value) if index == len(rows) - 1 else left // value
        if count > 0:
            info = item_info(game_id, item_id)
            out.append({"id": str(item_id), "name": info.get("name") or "", "name_en": info.get("name_en") or "",
                        "icon": info.get("icon") or "", "count": int(count), "value": value})
            left -= count * value
    return out


def top_exp_item(game_id: str, kind: str = "character") -> Tuple[int, Dict[str, Any]]:
    """Maior item de EXP do jogo: (valor, dados do item). Zero quando o arquivo não existe."""
    rows = (load_progression(game_id).get("exp_items") or {}).get(kind) or []
    if not rows:
        return 0, {}
    item_id, value = max(rows, key=lambda r: r[1])
    return int(value), item_info(game_id, item_id)


def _phases(game_id: str, entry: Dict[str, Any], current: int, target: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Separa as fases certas da que é incerta.

    Quem está exatamente no teto de uma fase (Nv. 80 em Genshin) pode já ter ascendido: o HoYoLAB não informa.
    """
    sure: Dict[str, Any] = {"coin": 0, "mats": {}}
    unsure: Dict[str, Any] = {"coin": 0, "mats": {}}
    tokens = entry.get("mats") or {}
    for phase in (load_progression(game_id).get("templates") or {}).get(entry.get("ascension") or "") or []:
        if not current <= phase["cap"] < target:
            continue
        bucket = unsure if phase["cap"] == current else sure
        bucket["coin"] += phase["coin"]
        _add(bucket["mats"], phase["mats"], tokens)
    return sure, unsure


def level_cost(
    game_id: str, entry: Optional[Dict[str, Any]], current: int, target: int, kind: str = "character"
) -> Optional[Dict[str, Any]]:
    """EXP, moeda e materiais entre dois níveis. Sem `entry`, só EXP e moeda do EXP, que não dependem de quem é."""
    data = load_progression(game_id)
    rarity = int((entry or {}).get("rarity") or 0)
    exp = exp_between(game_id, current, target, kind, rarity)
    if not data or exp is None:
        return None
    sure, unsure = _phases(game_id, entry, int(current), int(target)) if entry else ({"coin": 0, "mats": {}},) * 2
    exp_coin = math.ceil(exp * float((data.get("coin") or {}).get("per_exp", {}).get(kind) or 0) - 1e-6)
    return {
        "exp": exp,
        "exp_items": exp_items_needed(game_id, exp, kind),
        "coin": sure["coin"] + exp_coin,
        "mats": sure["mats"],
        "unsure_mats": unsure["mats"],
        "unsure_coin": unsure["coin"],
        "known": bool(entry and entry.get("mats")),
    }


def _bonus_levels(entry: Dict[str, Any], rank: int) -> Dict[int, int]:
    """Níveis extras de Constelação, Eidolon ou Mindscape: entram na ficha, mas não custam material."""
    extra: Dict[int, int] = {}
    for needed, targets in (entry.get("bonus") or {}).items():
        if rank >= int(needed):
            for index, amount in targets.items():
                extra[int(index)] = extra.get(int(index), 0) + int(amount)
    return extra


def match_skills(game_id: str, entry: Dict[str, Any], skills: List[Dict[str, Any]]) -> List[Tuple[int, int]]:
    """Liga cada habilidade da ficha à do arquivo: (posição na ficha, posição no arquivo).

    A ficha usa os nomes oficiais em PT-BR. No ZZZ vale a ordem, que é fixa. Traços de status do HSR repetem o nome;
    os bloqueados ficam com os mais caros, porque a árvore abre do mais barato para o mais caro.
    """
    known = entry.get("skills") or []
    if game_id == "zzz":
        return [(i, i) for i in range(min(len(known), len(skills)))]
    templates = load_progression(game_id).get("templates") or {}

    def price(index: int) -> int:
        return sum(level["coin"] for level in templates.get(known[index]["cost"], {}).values())

    by_name: Dict[str, List[int]] = {}
    for index, skill in enumerate(known):
        by_name.setdefault(_plain(skill["name"]), []).append(index)
    pairs: List[Tuple[int, int]] = []
    rows: Dict[str, List[int]] = {}
    for position, skill in enumerate(skills):
        rows.setdefault(_plain(skill.get("name")), []).append(position)
    for name, positions in rows.items():
        options = sorted(by_name.get(name, []), key=price)
        ordered = sorted(positions, key=lambda p: -int(skills[p].get("level") or 0))
        pairs.extend(zip(ordered, options))
    if not pairs:
        # Ficha antiga ou em outro idioma: só as habilidades principais têm posição garantida
        main = _MAIN_SKILLS.get(game_id, 0)
        pairs = [(i, i) for i in range(min(main, len(known), len(skills)))]
    return sorted(pairs)


def skill_costs(
    game_id: str, entry: Optional[Dict[str, Any]], skills: List[Dict[str, Any]], rank: int = 0
) -> List[Dict[str, Any]]:
    """O que falta em cada habilidade até o teto real dela (Passiva Principal do ZZZ é 7, básico do HSR é 6)."""
    if not entry:
        return []
    templates = load_progression(game_id).get("templates") or {}
    extra = _bonus_levels(entry, rank)
    out = []
    for position, index in match_skills(game_id, entry, skills):
        known, skill = entry["skills"][index], skills[position]
        cap = int(known["max"])
        shown = int(skill.get("level") or 0)
        current = max(0 if cap == 1 else 1, shown - (extra.get(index, 0) if cap > 1 else 0))
        cost: Dict[str, Any] = {"coin": 0, "mats": {}}
        for level, step in (templates.get(known["cost"]) or {}).items():
            if current < int(level) <= cap:
                cost["coin"] += step["coin"]
                _add(cost["mats"], step["mats"], entry.get("mats") or {})
        out.append(
            {
                "position": position,
                "name": skill.get("name") or known["name"],
                "icon": skill.get("icon") or "",
                "current": min(current, cap),
                "target": cap,
                **cost,
            }
        )
    return out


def energy_plan(game_id: str, mats: Dict[str, int], exp: int = 0, coin: int = 0) -> Dict[str, Any]:
    """Corridas e energia por tipo de domínio. O drop médio é estimativa da comunidade, não dado oficial."""
    energy = load_progression(game_id).get("energy") or {}
    per_unit, run_cost = energy.get("per_unit") or {}, energy.get("run_cost") or {}
    spent: Dict[str, float] = {}
    for item_id, count in mats.items():
        info = item_info(game_id, item_id)
        kind = _ENERGY_KINDS.get(info.get("role") or "")
        if not kind:
            continue
        # Cones do HSR usam o mesmo Cálice dos traços, que já entram como 'talent'
        price = per_unit.get(f"{kind}{info.get('rarity')}") or per_unit.get(kind)
        if price and run_cost.get(kind):
            spent[kind] = spent.get(kind, 0.0) + price * count
    for kind, amount in (("exp", exp), ("coin", coin)):
        if amount > 0 and per_unit.get(kind) and run_cost.get(kind):
            spent[kind] = per_unit[kind] * amount
    parts = {}
    for kind, value in spent.items():
        runs = math.ceil(round(value / run_cost[kind], 6))
        parts[kind] = {"runs": runs, "energy": runs * run_cost[kind], "run_cost": run_cost[kind]}
    return {"total": sum(p["energy"] for p in parts.values()), "parts": parts, "estimated": True}


def material_open_days(game_id: str, item_ids: List[str]) -> List[int]:
    """Dias em que algum dos materiais cai (0 = segunda). Só Genshin tem rotação; nos outros a lista vem vazia."""
    days = load_progression(game_id).get("days") or {}
    return sorted({day for item_id in item_ids for day in days.get(str(item_id), [])})


def domain_of(game_id: str, item_id: Any) -> Dict[str, Any]:
    for domain in load_progression(game_id).get("domains") or []:
        if str(item_id) in domain["items"]:
            return domain
    return {}


def character_materials(game_id: str, entry: Optional[Dict[str, Any]]) -> Dict[str, List[str]]:
    """IDs dos materiais do personagem agrupados por papel, em ordem de raridade."""
    out: Dict[str, List[str]] = {}
    for item_id in dict.fromkeys(((entry or {}).get("mats") or {}).values()):
        out.setdefault(item_info(game_id, item_id).get("role") or "other", []).append(item_id)
    for ids in out.values():
        ids.sort(key=lambda i: (int(item_info(game_id, i).get("rarity") or 0), int(i)))
    return out

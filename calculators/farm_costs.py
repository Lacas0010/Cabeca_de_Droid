"""Custo de evolução de um personagem da conta: ascensão, talentos e arma, com materiais oficiais e energia."""

import logging
import re
from typing import Any, Dict, List, Optional

from calculators import progression
from calculators.progression import UNKNOWN_MATERIAL

logger = logging.getLogger(__name__)

_TALENT_CATEGORY = {
    "genshin": ("Talentos", "Talents"),
    "hsr": ("Rastros", "Traces"),
    "zzz": ("Habilidades", "Skills"),
}
_BASIC_WORDS = ("normal", "básico", "basico", "basic")


def farm_terms(game_id: str) -> Dict[str, str]:
    """Nomes e ícones oficiais de moeda e item de EXP usados pela tela de Farm."""
    coin = progression.item_info(game_id, (progression.load_progression(game_id).get("coin") or {}).get("item"))
    _value, book = progression.top_exp_item(game_id)
    category = _TALENT_CATEGORY.get(game_id, _TALENT_CATEGORY["genshin"])
    return {
        "talent_category": category[0],
        "talent_category_en": category[1],
        "currency_name": coin.get("name") or "Moeda",
        "currency_name_en": coin.get("name_en") or "Currency",
        "currency_icon": coin.get("icon") or "",
        "xp_book_name": book.get("name") or "Item de EXP",
        "xp_book_name_en": book.get("name_en") or "EXP item",
        "xp_book_icon": book.get("icon") or "",
    }


def _daily_energy(game_id: str) -> int:
    from build_calculator import farm_energy_config

    return int(24 * 60 / farm_energy_config(game_id)["regen_minutes"])


def calculate_ascension(
    game_id: str,
    current_lvl: int,
    target_lvl: int,
    char_name: Optional[str] = None,
    char_profile: Optional[Dict[str, Any]] = None,
    char_id: Any = None,
    element: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Recursos entre o nível atual e o alvo. EXP e a moeda do EXP valem para qualquer personagem; chefe, inimigo e
    especialidade saem do ID oficial. Personagem sem registro fica com `UNKNOWN_MATERIAL` e fora da conta de energia.
    """
    game_id = (game_id or "").lower().strip()
    if not progression.load_progression(game_id):
        return None
    if char_profile is None and char_name:
        try:
            from static_data_manager import static_data_manager

            char_profile = static_data_manager.get_character_profile(game_id, char_name)
        except (ImportError, KeyError, TypeError, AttributeError) as exc:
            logger.debug("[CALC] Perfil estático indisponível para %s (%s): %s", char_name, game_id, exc)
    profile = char_profile or {}
    entry = progression.find_character(
        game_id, char_id or profile.get("hoyolab_id"), char_name or "", element or profile.get("element") or ""
    )
    cost = progression.level_cost(game_id, entry, current_lvl, target_lvl)
    if cost is None:
        return None

    terms = farm_terms(game_id)
    materials = progression.materials_view(game_id, cost["mats"])
    groups = progression.character_materials(game_id, entry)
    # No ZZZ a promoção de nível gasta selo; o dado de chefe é da Passiva Principal
    boss_role = "seal" if game_id == "zzz" else "boss"
    boss_ids = groups.get(boss_role) or []
    boss = progression.item_info(game_id, boss_ids[-1]) if boss_ids else {}
    specialty = next((progression.item_info(game_id, i) for i in groups.get("specialty") or []), {})
    weekly = next((progression.item_info(game_id, i) for i in groups.get("weekly") or []), {})
    books = groups.get("talent") or []
    top_value, _item = progression.top_exp_item(game_id)
    energy = progression.energy_plan(game_id, cost["mats"], cost["exp"], cost["coin"])
    daily = _daily_energy(game_id)
    return {
        "xp_needed": cost["exp"],
        "xp_books_purple": -(-cost["exp"] // top_value) if top_value else 0,
        "xp_book_name": terms["xp_book_name"],
        "xp_book_name_en": terms["xp_book_name_en"],
        "xp_items": cost["exp_items"],
        "currency_needed": cost["coin"],
        "currency_name": terms["currency_name"],
        "currency_name_en": terms["currency_name_en"],
        "boss_items_needed": sum(m["count"] for m in materials if m["kind"] == boss_role),
        "boss_item_name": boss.get("name") or UNKNOWN_MATERIAL,
        "boss_item_icon": boss.get("icon") or "",
        "local_specialty": specialty.get("name"),
        "specialty_icon": specialty.get("icon") or "",
        "talent_material": progression.item_info(game_id, books[-1]).get("name") if books else None,
        "weekly_boss_material": weekly.get("name"),
        "domain_days": progression.material_open_days(game_id, books),
        "materials": materials,
        # Personagem parado no teto de uma fase: o HoYoLAB não diz se ele já ascendeu
        "unsure_materials": progression.materials_view(game_id, cost["unsure_mats"]),
        "unsure_level": int(current_lvl) if cost["unsure_mats"] else None,
        "materials_known": cost["known"],
        "energy_needed": energy["total"],
        "energy_breakdown": energy["parts"],
        "energy_estimated": True,
        "daily_energy_limit": daily,
        "estimated_farming_days": round(energy["total"] / daily, 1) if daily else 0.0,
    }


def rank_of(char: Dict[str, Any]) -> int:
    """Constelação, Eidolon ou Mindscape liberado ('C6', 'E3', 'M2')."""
    found = re.search(r"\d+", str(char.get("rank_str") or ""))
    return int(found.group()) if found else 0


def talent_details(game_id: str, char: Dict[str, Any], talent_priority: str = "") -> List[Dict[str, Any]]:
    """Habilidades abaixo do teto real, com o custo exato de cada uma."""
    skills = [s for s in char.get("skills") or [] if isinstance(s, dict)]
    entry = progression.find_character(game_id, char.get("id"), char.get("name") or "", char.get("element") or "")
    if entry:
        rows = progression.skill_costs(game_id, entry, skills, rank_of(char))
    else:
        rows = [
            {
                "position": i,
                "name": s.get("name") or "Habilidade",
                "icon": s.get("icon") or "",
                "current": int(s.get("level") or 1),
                "target": int(s.get("max_level") or 1),
                "coin": 0,
                "mats": {},
            }
            for i, s in enumerate(skills)
        ]
    skips_basic = bool(talent_priority) and not any(w in talent_priority.lower() for w in _BASIC_WORDS)
    details = []
    for row in rows:
        if row["current"] >= row["target"]:
            continue
        # Ataque básico no nível 1 que o guia nem cita é escolha do jogador, não pendência
        if skips_basic and row["position"] == 0 and row["current"] == 1:
            continue
        details.append(
            {
                "skill_name": row["name"],
                "skill_icon": row["icon"],
                "current_level": row["current"],
                "target_level": row["target"],
                "currency_needed": row["coin"],
                "materials": progression.materials_view(game_id, row["mats"]),
                "materials_known": bool(entry),
            }
        )
    return details


def weapon_details(game_id: str, weapon: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Custo da arma equipada até o nível máximo da raridade dela. `None` quando já está no teto."""
    if not isinstance(weapon, dict) or not weapon.get("name"):
        return None
    data = progression.load_progression(game_id)
    entry = progression.find_weapon(game_id, weapon["name"], weapon.get("id"))
    rarity = int((entry or {}).get("rarity") or weapon.get("rarity") or 0)
    steps = ((data.get("exp") or {}).get("weapon") or {}).get(str(rarity)) or []
    cap = len(steps) + 1 if steps else int(data.get("max_level") or 0)
    current = int(weapon.get("level") or 1)
    if current >= cap:
        return None
    cost = progression.level_cost(game_id, entry, current, cap, "weapon") if entry else None
    cost = cost or {"exp": 0, "exp_items": [], "coin": 0, "mats": {}, "unsure_mats": {}, "known": False}
    top_value, ore = progression.top_exp_item(game_id, "weapon")
    return {
        "weapon_name": weapon["name"],
        "weapon_icon": weapon.get("icon") or "",
        "current_level": current,
        "target_level": cap,
        "xp_needed": cost["exp"],
        "ores_needed": -(-cost["exp"] // top_value) if top_value else 0,
        "ore_name": ore.get("name") or "",
        "ore_icon": ore.get("icon") or "",
        "currency_needed": cost["coin"],
        "currency_name": farm_terms(game_id)["currency_name"],
        "materials": progression.materials_view(game_id, cost["mats"]),
        "unsure_materials": progression.materials_view(game_id, cost["unsure_mats"]),
        "materials_known": cost["known"],
    }


def target_energy(game_id: str, ascension: Optional[Dict[str, Any]], talents: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Energia estimada para levar o personagem e os talentos ao teto. A arma fica fora: o EXP dela é grátis."""
    mats: Dict[str, int] = {}
    for block in [ascension or {}, *talents]:
        for row in block.get("materials") or []:
            mats[row["id"]] = mats.get(row["id"], 0) + row["count"]
    coin = int((ascension or {}).get("currency_needed") or 0) + sum(t["currency_needed"] for t in talents)
    return progression.energy_plan(game_id, mats, int((ascension or {}).get("xp_needed") or 0), coin)


# Energia que uma ida ao domínio costuma gastar: 4 ondas de Cálice, 2 domínios, 1 chefe
VISIT_ENERGY = 40
_FARM_KINDS = ("talent", "boss", "seal")
_WEAK_GRADES = ("D", "C", "B", "A")
_GRADE_ORDER = {grade: i for i, grade in enumerate(("D", "C", "B", "A", "S", "SS", "SSS"))}
# Abaixo desta fração do nível máximo o personagem ainda não está em uso de verdade
_INVESTED_LEVEL = 0.6


def farm_run_cost(game_id: str, kind: str) -> int:
    """Energia por corrida de um tipo de domínio; 0 quando o arquivo de custos não conhece o tipo."""
    return int(((progression.load_progression(game_id).get("energy") or {}).get("run_cost") or {}).get(kind) or 0)


def visit_runs(run_cost: int) -> int:
    return max(1, VISIT_ENERGY // run_cost) if run_cost else 1


def needs_gear(grade: Any) -> bool:
    return str(grade or "").upper() in _WEAK_GRADES


def farm_needs(
    game_id: str,
    entry: Optional[Dict[str, Any]],
    ascension: Optional[Dict[str, Any]],
    talents: List[Dict[str, Any]],
    weekday: int,
) -> List[Dict[str, Any]]:
    """
    O que falta farmar com energia, um item por fonte real (domínio, sombra ou chefe), com as corridas estimadas
    pela quantidade que falta e pelo drop médio. Material sem registro não entra.
    """
    families = progression.character_materials(game_id, entry)
    groups: Dict[tuple, Dict[str, Any]] = {}
    for block in [ascension or {}, *talents]:
        for row in block.get("materials") or []:
            kind = row["kind"]
            if kind not in _FARM_KINDS:
                continue
            domain = progression.domain_of(game_id, row["id"])
            if domain:
                top = domain["items"][-1]
            else:
                # Tiers do mesmo material caem juntos; chefe diferente é outro lugar
                top = row["id"] if kind == "boss" else (families.get(kind) or [row["id"]])[-1]
            info = progression.item_info(game_id, top)
            group = groups.setdefault(
                (kind, str(top)),
                {
                    "kind": kind,
                    "material_id": str(top),
                    "material": info.get("name") or row["name"],
                    "material_en": info.get("name_en") or row["name_en"],
                    "domain": domain.get("name") or "",
                    "open_today": weekday in domain["days"] if domain else game_id != "genshin" or kind != "talent",
                    "missing": {},
                },
            )
            group["missing"][row["id"]] = group["missing"].get(row["id"], 0) + row["count"]
    needs = []
    for (kind, _top), group in groups.items():
        part = progression.energy_plan(game_id, group["missing"])["parts"].get(kind)
        if not part:
            continue
        group["missing"] = sum(group["missing"].values())
        needs.append({**group, "runs": part["runs"], "run_cost": part["run_cost"]})
    return needs


def farm_sort_key(target: Dict[str, Any], focus: set) -> tuple:
    """Endgame recente primeiro, depois quem está em uso; dentro disso, pior nota e maior déficit de energia."""
    grade = str(target.get("grade") or "").upper()
    in_use = grade in _GRADE_ORDER and target["level"] >= target["max_level"] * _INVESTED_LEVEL
    return (
        target["name"] not in focus,
        not in_use,
        _GRADE_ORDER.get(grade, len(_GRADE_ORDER)),
        -int(target.get("energy_needed") or 0),
        target["name"],
    )

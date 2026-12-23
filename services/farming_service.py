"""Serviço de planejamento diário de farm, materiais de ascensão e despacho de notificações."""

import sys
from typing import Any, Dict, List, Optional

import build_calculator
import database
from core.config import get_config
from notifications import notifier
from schemas.farming import FarmBeneficiary, FarmDomain, FarmDomainPlan, FarmEnergy, FarmFocus
from services.translation_service import localize_farm_items


def calculate_ascension_materials(
    game_id: str, current_level: int, target_level: int, char_name: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    return build_calculator.calculate_ascension(game_id, current_level, target_level, char_name)


ENDGAME_FOCUS = "__endgame__"
ENDGAME_FOCUS_LIMIT = 12
# Peça não tem quantidade que falta: duas corridas por personagem seguram a fila sem engolir a energia
GEAR_RUNS_PER_CHARACTER = 2


def get_endgame_focus_names(game_id: str, roster: List[Dict[str, Any]]) -> List[str]:
    """Personagens do último ciclo de cada modo de endgame, dos mais usados para os menos (máx. 12)."""
    history, _ = database.get_endgame_cycle_history(game_id, limit=20)
    owned = {c.get("name") for c in roster or []}
    uses: Dict[str, int] = {}
    seen_modes = set()
    for cycle in history:
        if cycle["mode_id"] in seen_modes:
            continue
        cycle_names = [
            char.get("name")
            for side in cycle["sides"]
            if isinstance(side, dict)
            for char in side.get("characters") or []
            if isinstance(char, dict)
        ]
        if not cycle_names:
            continue
        seen_modes.add(cycle["mode_id"])
        for name in cycle_names:
            if name in owned:
                uses[name] = uses.get(name, 0) + 1
    return sorted(uses, key=lambda name: -uses[name])[:ENDGAME_FOCUS_LIMIT]


def _current_energy(game_id: str, energy_name: str) -> Optional[FarmEnergy]:
    notes = (database.get_cached_daily_notes() or {}).get(game_id) or {}
    current, maximum = notes.get("current_energy"), notes.get("max_energy")
    if current is None or not maximum:
        return None
    return FarmEnergy(current=int(current), max=int(maximum), name=energy_name)


def _recommended_set(game_id: str, char_name: str, lang: str) -> str:
    from calculators.equipment_comparator import localize_equipment_name
    from meta_comparator import find_best_guide_file, parse_meta_target

    if not find_best_guide_file(game_id, char_name):
        return ""
    sets = [str(s) for s in (parse_meta_target(game_id, char_name) or {}).get("sets") or []]
    sets = [s for s in sets if s and "não informado" not in s.lower()]
    return localize_equipment_name(game_id, "sets", sets[0], lang=lang) if sets else ""


def build_domain_plan(game_id: str, targets: List[Dict[str, Any]], lang: str = "pt") -> FarmDomainPlan:
    """Agrupa as metas por domínio, na prioridade dos alvos, e distribui a energia de agora pelo que falta em cada um."""
    from calculators.farm_costs import VISIT_ENERGY, needs_gear
    from services.endgame_service import server_game_date
    from static_data_manager import static_data_manager

    is_en = lang == "en"
    done = set(database.get_completed_farm_tasks(server_game_date().isoformat(), game_id))
    cfg = build_calculator.farm_energy_config(game_id, lang)
    relic_place = {
        "genshin": ("Domínio de Artefatos", "Artifact Domain"),
        "hsr": ("Caverna da Corrosão", "Cavern of Corrosion"),
        "zzz": ("Limpeza de Rotina", "Routine Cleanup"),
    }[game_id][is_en]
    domains: Dict[tuple, FarmDomain] = {}

    def add(
        kind: str, title: str, material: str, key: str, cost: int, target: Dict[str, Any], runs: int, open_today: bool = True
    ) -> None:
        task_id = f"domain:{kind}:{key or title}"
        domain = domains.setdefault(
            (kind, title, key),
            FarmDomain(
                task_id=task_id,
                completed=task_id in done,
                kind=kind,
                title=title,
                material=material,
                cost_per_run=cost,
                open_today=open_today,
            ),
        )
        domain.runs_needed += runs
        grade = str(target.get("grade") or "")
        domain.beneficiaries.append(
            FarmBeneficiary(
                name=target["name"],
                icon=target.get("icon") or "",
                grade="" if grade.upper() == "N/A" else grade,
                runs_needed=runs,
            )
        )

    for target in targets:
        needs = target.get("farm_needs") or []
        profile = (static_data_manager.get_character_profile(game_id, target["name"]) or {}) if needs else {}
        for need in needs:
            place = build_calculator.farm_place(game_id, need, profile, lang)
            # O chip do ZZZ depende do elemento, não da especialidade: um local só para todos
            title = place.split(" (")[0] if game_id == "zzz" else place
            add(
                "talent" if need["kind"] == "talent" else "boss",
                title,
                need["material_en" if is_en else "material"],
                need["material"],
                need["run_cost"],
                target,
                need["runs"],
                need["open_today"],
            )
        if target.get("level", 1) >= target.get("max_level", cfg["max_level"]) and needs_gear(target.get("grade")):
            add(
                "relic",
                relic_place,
                _recommended_set(game_id, target["name"], lang),
                _recommended_set(game_id, target["name"], "pt"),
                cfg["relic_run_cost"],
                target,
                GEAR_RUNS_PER_CHARACTER,
            )

    # `targets` já vem por prioridade e os domínios guardam a ordem de quem apareceu primeiro
    ordered = sorted(domains.values(), key=lambda d: (d.completed, not d.open_today))
    energy = _current_energy(game_id, cfg["energy_name"])
    left = energy.current if energy else 0
    # Uma ida por domínio a cada volta: ninguém consome tudo antes dos demais nem passa do que falta
    open_domains = [d for d in ordered if d.open_today and not d.completed]
    progressed = True
    while progressed:
        progressed = False
        for domain in open_domains:
            runs = min(
                max(1, VISIT_ENERGY // domain.cost_per_run),
                left // domain.cost_per_run,
                domain.runs_needed - domain.runs,
            )
            if runs > 0:
                domain.runs += runs
                left -= runs * domain.cost_per_run
                progressed = True
    return FarmDomainPlan(energy=energy, leftover=left, domains=ordered)


def get_craft_recommendations(game_id: str, roster: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Alvos de Síntese com a nota da peça atual; personagens do endgame recente vêm primeiro."""
    return build_calculator.recommend_relic_crafting(
        game_id, roster, focus_names=get_endgame_focus_names(game_id, roster)
    )


def get_today_farming_plan(
    game_id: str, roster: List[Dict[str, Any]], selected_chars: Optional[str] = None, lang: str = "pt"
) -> Dict[str, Any]:
    if selected_chars == ENDGAME_FOCUS:
        selected_list = get_endgame_focus_names(game_id, roster) or None
        source = "endgame" if selected_list else "all"
    else:
        selected_list = [s.strip() for s in selected_chars.split(",") if s.strip()] if selected_chars else None
        owned = {c.get("name") for c in roster or []}
        source = "custom" if selected_list and not owned <= set(selected_list) else "all"
    plan = build_calculator.get_daily_farm_recommendations(
        game_id=game_id,
        roster=roster,
        selected_chars=selected_list,
        lang=lang or "pt",
        focus_names=get_endgame_focus_names(game_id, roster),
    )
    names = [n for n in plan.get("all_roster_names") or [] if not selected_list or n in set(selected_list)]
    plan["focus"] = FarmFocus(source=source, names=names).model_dump()
    plan["domain_plan"] = build_domain_plan(game_id, plan.get("priority_targets") or [], lang or "pt").model_dump()
    if lang == "en":
        for target in plan.get("priority_targets") or []:
            target["items_needed"] = localize_farm_items(game_id, target.get("items_needed") or {})
    return plan


def generate_daily_farm_order_for_game(
    game_id: str, roster_data: List[Dict[str, Any]], selected_chars: Optional[str] = None, lang: str = "pt"
) -> Dict[str, Any]:
    selected_list = [s.strip() for s in selected_chars.split(",") if s.strip()] if selected_chars else None
    meta_data = build_calculator.get_meta_data(game_id)
    return build_calculator.generate_daily_farm_order(
        game_id=game_id,
        roster=roster_data,
        meta_data=meta_data,
        selected_chars=selected_list,
        lang=lang or "pt",
        focus_names=get_endgame_focus_names(game_id, roster_data),
    )


def toggle_farm_order_task(game_id: str, task_id: str, completed: bool) -> Dict[str, Any]:
    from services.endgame_service import server_game_date

    new_state = database.set_farm_task_completed(
        date_str=server_game_date().isoformat(),
        game_id=game_id,
        task_id=task_id,
        completed=completed,
    )
    return {"status": "success", "game_id": game_id, "task_id": task_id, "completed": new_state}


def send_daily_farm_order_notification(game_id: str, roster_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Gera a Ordem Diária e envia o resumo para Discord/Telegram sem emojis decorativos."""
    order = generate_daily_farm_order_for_game(game_id, roster_data, None, "pt")
    server_mod = sys.modules.get("server")
    cfg_fn = server_mod.get_config if (server_mod and hasattr(server_mod, "get_config")) else get_config
    notif = server_mod.notifier if (server_mod and hasattr(server_mod, "notifier")) else notifier
    cfg = cfg_fn()

    fields = []
    for t in order.get("tasks", []):
        status_tag = "[OK]" if t.get("completed") else "[Pendente]"
        status_label = "Disponível Agora" if t.get("available_now") else t.get("time_estimate")
        fields.append(
            {
                "name": f"{status_tag} Passo {t.get('step')}: {t.get('type_label')} ({t.get('target_character')})",
                "value": (
                    f"**Material:** {t.get('material_name')}\n"
                    f"**Local:** {t.get('location')}\n"
                    f"**Custo:** {t.get('cost_energy')} {t.get('energy_name')} ({status_label})"
                ),
                "inline": False,
            }
        )

    energy_info = order.get("energy", {})
    header_desc = (
        f"**Energia:** {energy_info.get('current')}/{energy_info.get('max')} {energy_info.get('name')}\n"
        f"**Dia:** {order.get('weekday_name')} ({order.get('date')})\n"
        f"**Progresso:** {order.get('completed_count')}/{order.get('total_tasks')} ({order.get('completion_percentage')}%)"
    )

    res = notif.send_notification(
        title=f"Ordem de Farm Diário • {order.get('game_name')}",
        message=header_desc,
        config=cfg,
        color=0x10B981,
        fields=fields,
    )
    return {"status": "success", "results": res, "quick_summary_text": order.get("quick_summary_text")}

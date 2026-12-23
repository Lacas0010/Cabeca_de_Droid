"""Breakpoints de combate a partir das metas que o guia do personagem traz.

Sem meta no guia (ou na tabela de referência, quando o guia não traz números) não há cobrança: caminho,
especialidade e jogo não bastam para exigir EHR, Impacto, AP ou VEL.
"""

from typing import Any, Dict, List, Optional, Tuple

from calculators.benchmark_radar import PERCENT_TOLERANCE, canonicalize_benchmark_key, parse_benchmark_spec
from calculators.stat_reader import read_final_stats

# Taxa CRIT mínima para o proc de Favonius (só ativa em CRIT) sair em quase toda rotação
FAVONIUS_CRIT_RATE = 40.0

SPD_TIERS = (
    (120.0, "120.0 SPD", "Ativa Planares (Frota, Penacony, Vonwacq)"),
    (134.0, "134.0 SPD", "2 ações no Ciclo 0 (150 AV) do MoC"),
    (142.9, "143.0 SPD", "5 ações nos 3 primeiros ciclos"),
    (160.1, "160.1 SPD", "4 ações em 2 ciclos (suportes hyperspeed)"),
    (200.0, "200.0 SPD", "2 ações por ciclo (50 AV)"),
)


def _get_guide_context(game_id: str, char_name: str) -> Dict[str, Any]:
    """Metas, origem delas, conjuntos e ordem de subs do guia que o Radar também usa."""
    from build_calculator import get_meta_data, normalize_char_name
    from services.roster_service import parse_meta_target

    target: Dict[str, Any] = {}
    try:
        target = parse_meta_target(game_id, char_name) or {}
    except (OSError, ValueError, KeyError, TypeError):
        target = {}
    meta_db = get_meta_data(game_id)
    meta = meta_db.get(char_name) or meta_db.get(normalize_char_name(char_name)) or {}
    source = target.get("endgame_source") or "derived"
    goals = dict(target.get("endgame_stats") or {})
    from_guide = [k for k in target.get("guide_goals") or [] if k in goals]
    if source == "derived":
        # Meta estimada não vira cobrança; a que o guia publicou, sim
        goals = {k: goals[k] for k in from_guide}
        source = "guide" if goals else "derived"
    return {
        "goals": goals,
        "guide_goals": from_guide,
        "source": source,
        "sets": list(target.get("all_sets_raw") or target.get("all_sets") or []),
        "sub_priority": list(meta.get("substats_priority") or []),
    }


def _find_goal(goals: Dict[str, str], stat_key: str, game_id: str) -> Optional[Dict[str, Any]]:
    """Meta numérica e obrigatória do guia para o atributo, na leitura do Radar."""
    for raw_key, raw_value in (goals or {}).items():
        if canonicalize_benchmark_key(raw_key, game_id=game_id) != stat_key:
            continue
        spec = parse_benchmark_spec(stat_key, raw_value, game_id=game_id)
        if spec["target_min"] and not spec["is_optional"]:
            return spec
    return None


def _progress(value: float, target: float) -> float:
    return min(100.0, round((value / target) * 100.0, 1)) if target > 0 else 100.0


def _goal_entry(
    title: str, unit: str, value: float, goal: Dict[str, Any], category: str, source_label: str, tip: str
) -> Dict[str, Any]:
    """Item padrão: valor atual contra a meta mínima do guia."""
    target = goal["target_min"]
    is_percent = unit == "%"
    reached = value + (PERCENT_TOLERANCE if is_percent else 0.0) >= target
    digits = 1 if is_percent else 0
    unit_text = "%" if is_percent else f" {unit}"
    missing = f"+{max(0.0, target - value):.{digits}f}{unit_text}"
    return {
        "stat": title,
        "current": f"{value:.{digits}f}{unit_text}",
        "status": f"{'Fechou a' if reached else 'Abaixo da'} {source_label} ({target:.0f}{unit_text})",
        "next_goal": "Meta fechada" if reached else missing,
        "is_reached": reached,
        "tier_progress": _progress(value, target),
        "category": category,
        "speed_tuning_tip": tip,
    }


def _spd_tuning_tip(goal: Dict[str, Any], sets_text: str) -> Optional[str]:
    target = goal["target_min"]
    if goal["operator"] in ("<", "<="):
        return "Kit de VEL baixa: rolls de VEL são desperdício."
    if "relative" in goal["tags"]:
        return "Setup -1 SPD: deixe 1–2 SPD abaixo do carry para dobrar turnos logo após o DPS."
    if target >= 160.0:
        return "Hyperspeed (160.1+ SPD): libera Bota de ATQ% no DPS sem perder turnos."
    if "vonwacq" in sets_text and 118.0 <= target <= 126.0:
        return "120–125 SPD + Vonwacq para puxar o primeiro turno e abrir o buff de equipe cedo."
    if target >= 133.4:
        return "134 SPD fecha 2 ações no Ciclo 0. Buffers e debuffers agem antes do carry."
    return None


def _speed_entry(speed: float, speed_av: float, goal: Dict[str, Any], source_label: str, sets_text: str) -> Dict[str, Any]:
    """VEL contra a meta do guia: teto (<95), VEL base aceita, relativa ao carry ou mínimo."""
    target = goal["target_min"]
    entry = {
        "stat": "Velocidade & Ciclos MoC (SPD)",
        "current": f"{speed:.1f} SPD ({speed_av} AV)",
        "action_value": speed_av,
        "category": "speed",
        "speed_tuning_tip": _spd_tuning_tip(goal, sets_text),
    }
    if goal["operator"] in ("<", "<="):
        reached = speed <= target if goal["operator"] == "<=" else speed < target
        return {
            **entry,
            "status": f"{'Dentro' if reached else 'Acima'} do teto do guia ({goal['operator']}{target:.0f} SPD)",
            "next_goal": "Não precisa de VEL" if reached else f"-{speed - target:.1f} SPD",
            "is_reached": reached,
            "tier_progress": 100.0 if reached else _progress(target, speed),
        }
    if speed < target:
        entry["next_goal"] = f"+{target - speed:.1f} SPD para {target:.0f}"
        if goal["has_base_option"]:
            return {
                **entry,
                "status": f"Guia aceita VEL base ou {target:.0f} SPD",
                "is_reached": True,
                "tier_progress": 100.0,
            }
        if "relative" in goal["tags"]:
            return {
                **entry,
                "status": f"Guia aceita 1–2 SPD abaixo do carry ou {target:.0f} SPD",
                "is_reached": True,
                "tier_progress": 100.0,
            }
        return {
            **entry,
            "status": f"Abaixo da {source_label} ({target:.0f} SPD)",
            "is_reached": False,
            "tier_progress": _progress(speed, target),
        }

    reached_desc = f"Fechou a {source_label} ({target:.0f} SPD)"
    if speed < SPD_TIERS[0][0]:
        return {**entry, "status": reached_desc, "next_goal": "Meta fechada", "is_reached": True, "tier_progress": 100.0}
    next_goal, progress = "Breakpoint máximo atingido", 100.0
    previous = target
    for value, title, desc in SPD_TIERS:
        if speed >= value:
            reached_desc = f"{title}: {desc}"
            previous = value
        else:
            next_goal = f"+{value - speed:.1f} SPD para {title} ({desc})"
            span = value - min(previous, speed)
            progress = max(0.0, round(((speed - min(previous, speed)) / span) * 100.0, 1))
            break
    return {**entry, "status": reached_desc, "next_goal": next_goal, "is_reached": True, "tier_progress": progress}


def _crit_ratio_entry(
    crit_rate: float,
    crit_dmg: float,
    sub_priority: List[str],
    rate_goal: Optional[Dict[str, Any]],
    dmg_goal: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Proporção 1:2, só para quem tem os dois CRIT entre os três primeiros subs do guia."""
    if not crit_rate or not crit_dmg or not {"crit_rate", "crit_dmg"} <= set(sub_priority[:3]):
        return None
    # Kit que converte Taxa CRIT acima de 100% não segue 1:2
    if rate_goal and rate_goal["target_min"] > 100.0:
        return None
    ratio = round(crit_dmg / max(1.0, crit_rate), 2)
    closed = bool(
        rate_goal and dmg_goal and crit_rate >= rate_goal["target_min"] and crit_dmg >= dmg_goal["target_min"]
    )
    ok = 1.7 <= ratio <= 2.3
    if closed and not ok:
        ok = True
        status = f"Proporção 1:{ratio} (metas de CRIT do guia fechadas)"
    else:
        status = f"Proporção 1:{ratio} ({'dentro' if ok else 'fora'} da faixa 1:2)"
    return {
        "stat": "Proporção CRIT (1:2)",
        "current": f"{crit_rate:.1f}% CR / {crit_dmg:.1f}% CD",
        "status": status,
        "next_goal": "CRIT equilibrado" if ok else ("Falta Taxa CRIT" if ratio > 2.3 else "Falta Dano CRIT"),
        "is_reached": ok,
        "tier_progress": 100.0 if ok else 65.0,
        "category": "crit",
        "speed_tuning_tip": "Conte os buffs de CRIT em combate (sets e passivas) antes de fechar 1:2.",
    }


def _cycle_actions(speed: float) -> Tuple[int, float]:
    action_value = round(10000.0 / speed, 1)
    return (3 if speed >= 200.0 else (2 if speed >= 133.4 else 1)), action_value


def calculate_stat_breakpoints(game_id: str, char_name: str, stats: dict, weapon_name: str = "") -> dict:
    """
    Compara os status do personagem com as metas do próprio guia.

    `weapon_name` é a arma equipada: o proc de Favonius só é cobrado de quem está com uma.
    """
    game_id = (game_id or "hsr").lower().strip()
    context = _get_guide_context(game_id, char_name)
    goals = context["goals"]
    guide_keys = {canonicalize_benchmark_key(k, game_id=game_id) for k in context.get("guide_goals") or []}

    def label_of(stat_key: str) -> str:
        from_guide = context["source"] == "guide" or stat_key in guide_keys
        return "meta do guia" if from_guide else "meta de referência"

    breakpoints: List[Dict[str, Any]] = []

    # Status que a tela não enviou fica None e não gera breakpoint
    read = read_final_stats(stats, game_id)
    crit_rate = read.get("crit_rate") or 0.0
    crit_dmg = read.get("crit_dmg") or 0.0

    def check(stat_key: str, title: str, unit: str, category: str, tip: str) -> None:
        value, goal = read.get(stat_key), _find_goal(goals, stat_key, game_id)
        if value is not None and goal:
            breakpoints.append(_goal_entry(title, unit, value, goal, category, label_of(stat_key), tip))

    speed_av = cycles_summary = None
    if game_id == "hsr":
        speed = read.get("spd") or 0.0
        if speed > 0:
            actions, speed_av = _cycle_actions(speed)
            cycles_summary = f"{speed_av} AV/turno • Ciclo 0: {actions} ação(ões)"
            goal = _find_goal(goals, "spd", game_id)
            if goal:
                sets_text = " ".join(str(s).lower() for s in context["sets"])
                breakpoints.append(_speed_entry(speed, speed_av, goal, label_of("spd"), sets_text))
        check(
            "ehr",
            "Efetividade de Acerto (EHR)",
            "%",
            "debuff",
            "Sem o cap de EHR, debuffs podem falhar em chefes com 40% Effect RES.",
        )
    elif game_id == "genshin":
        check(
            "er",
            "Recarga de Energia (ER)",
            "%",
            "energy",
            "Falta de ER estende a rotação e derruba mais DPS que perder rolls de CRIT.",
        )
        if "favonius" in str(weapon_name or "").lower() and 0 < crit_rate < FAVONIUS_CRIT_RATE:
            breakpoints.append(
                {
                    "stat": "Proc de Favonius",
                    "current": f"{crit_rate:.1f}% Taxa CRIT",
                    "status": "Taxa CRIT baixa para procar Favonius (alvo: 40–50%)",
                    "next_goal": f"+{FAVONIUS_CRIT_RATE - crit_rate:.1f}% Taxa CRIT para proc estável",
                    "is_reached": False,
                    "tier_progress": _progress(crit_rate, FAVONIUS_CRIT_RATE),
                    "category": "energy",
                    "speed_tuning_tip": "Favonius só proca em CRIT em campo.",
                }
            )
    elif game_id == "zzz":
        check(
            "anomaly_prof",
            "Proficiência em Anomalia (AP)",
            "AP",
            "anomaly",
            "AP escala o dano de Anomalia e de Desordem.",
        )
        check(
            "impact",
            "Impacto (Stun)",
            "Impacto",
            "impact",
            "Disco 6 de Impacto% acelera a janela de Stun e Chain Attack.",
        )

    ratio = _crit_ratio_entry(
        crit_rate,
        crit_dmg,
        context["sub_priority"],
        _find_goal(goals, "crit_rate", game_id),
        _find_goal(goals, "crit_dmg", game_id),
    )
    if ratio:
        breakpoints.append(ratio)

    return {
        "char_name": char_name,
        "game_id": game_id,
        "speed_action_value": speed_av,
        "cycles_summary": cycles_summary,
        "breakpoints": breakpoints,
    }

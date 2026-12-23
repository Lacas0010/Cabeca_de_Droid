"""Calculadora pura de Action Value (AV) e Speed Tuning para Honkai: Star Rail.

Sem dependências de rede ou I/O. Regras oficiais de ciclos do MoC / Endgame:
- Ciclo 0: 150 AV (0..150)
- Ciclos seguintes: 100 AV cada (150..250, 250..350, ...)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

CYCLE_0_AV = 150.0
NEXT_CYCLE_AV = 100.0
VONWACQ_ADVANCE = 0.40
VONWACQ_MIN_SPD = 120.0
EAGLE_4PC_ADVANCE = 0.25
DDD_ADVANCE_BY_SI: Dict[int, float] = {
    0: 0.0,
    1: 0.16,
    2: 0.18,
    3: 0.20,
    4: 0.22,
    5: 0.24,
}
_EPS = 1e-6
_MAX_SIM_EVENTS = 200
_MAX_BREAKPOINT_DELTA = 35.0


def _resolve_cycle_info(av: float) -> Tuple[int, float]:
    """Retorna (cycle_number, av_remaining_in_cycle) para um timestamp AV."""
    if av <= CYCLE_0_AV + _EPS:
        return 0, round(max(0.0, CYCLE_0_AV - av), 2)
    cycle_num = int((av - CYCLE_0_AV - _EPS) // NEXT_CYCLE_AV) + 1
    cycle_end = CYCLE_0_AV + cycle_num * NEXT_CYCLE_AV
    return cycle_num, round(max(0.0, cycle_end - av), 2)


def _clamp_int(val: Any, low: int, high: int, default: int) -> int:
    try:
        iv = int(val)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, iv))


def _clamp_float(val: Any, low: float, high: float, default: float) -> float:
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, fv))


def effective_speed(base_spd: float, buff_pct: float, flat_spd: float) -> float:
    """VEL em combate: buffs em % incidem só sobre a base; botas, subs e buffs fixos somam direto."""
    return max(1.0, base_spd * (1.0 + buff_pct / 100.0) + flat_spd)


def _first_turn_av(actor: Dict[str, Any]) -> float:
    """AV do primeiro turno; o Vonwacq só adianta quem entra em batalha com 120 de VEL (antes de buffs em %)."""
    entry_spd = actor["base_spd"] + actor["spd_buff_flat"]
    if actor["vonwacq"] and entry_spd + _EPS >= VONWACQ_MIN_SPD:
        return actor["base_av"] * (1.0 - VONWACQ_ADVANCE)
    return actor["base_av"]


def _normalize_actors(characters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    actors: List[Dict[str, Any]] = []
    for idx, raw in enumerate(characters[:4]):
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or f"Slot {idx + 1}").strip() or f"Slot {idx + 1}"
        base_spd = _clamp_float(raw.get("base_spd", raw.get("spd", 100.0)), 1.0, 500.0, 100.0)
        spd_buff_pct = _clamp_float(raw.get("spd_buff_pct", 0.0), -50.0, 300.0, 0.0)
        spd_buff_flat = _clamp_float(raw.get("spd_buff_flat", 0.0), -50.0, 300.0, 0.0)
        eff_spd = effective_speed(base_spd, spd_buff_pct, spd_buff_flat)
        base_av = 10000.0 / eff_spd
        vonwacq = bool(raw.get("vonwacq", False))
        eagle_4pc = bool(raw.get("eagle_4pc", False))
        ddd_raw = raw.get("ddd_level", raw.get("ddd_si", 0))
        ddd_level = _clamp_int(ddd_raw, 0, 5, 0)
        ult_every = _clamp_int(raw.get("ult_every", 3), 1, 6, 3)
        ult_on_action_1 = bool(raw.get("ult_on_action_1", False))
        icon_url = str(raw.get("icon_url") or raw.get("icon") or "").strip()

        actors.append(
            {
                "actor_index": idx,
                "name": name,
                "icon_url": icon_url,
                "base_spd": round(base_spd, 2),
                "spd_buff_pct": round(spd_buff_pct, 2),
                "spd_buff_flat": round(spd_buff_flat, 2),
                "effective_spd": round(eff_spd, 2),
                "base_av": base_av,
                "vonwacq": vonwacq,
                "eagle_4pc": eagle_4pc,
                "ddd_level": ddd_level,
                "ult_every": ult_every,
                "ult_on_action_1": ult_on_action_1,
            }
        )
    return actors


def _run_timeline(actors: List[Dict[str, Any]], max_av: float) -> Tuple[List[Dict[str, Any]], List[Dict[str, int]]]:
    """Executa simulação discreta de turnos e retorna (eventos, contagens_por_ciclo)."""
    n = len(actors)
    if n == 0:
        return [], []

    next_av = [_first_turn_av(a) for a in actors]
    action_counts = [0] * n
    cycle_counts: List[Dict[str, int]] = [{0: 0, 1: 0, 2: 0} for _ in range(n)]
    timeline: List[Dict[str, Any]] = []

    for _ in range(_MAX_SIM_EVENTS):
        best_idx = 0
        best_av = next_av[0]
        for i in range(1, n):
            if next_av[i] < best_av - 1e-9:
                best_av = next_av[i]
                best_idx = i

        if best_av > max_av + _EPS:
            break

        actor = actors[best_idx]
        action_counts[best_idx] += 1
        act_idx = action_counts[best_idx]
        cycle_num, av_rem = _resolve_cycle_info(best_av)
        if cycle_num in cycle_counts[best_idx]:
            cycle_counts[best_idx][cycle_num] += 1

        triggers_ult = (actor["ult_on_action_1"] and act_idx == 1) or (
            act_idx % actor["ult_every"] == 0
        )
        ddd_level = actor["ddd_level"] if triggers_ult else 0
        eagle_triggered = bool(actor["eagle_4pc"] and triggers_ult)

        tags: List[str] = []
        if act_idx == 1 and _first_turn_av(actor) < actor["base_av"]:
            tags.append("Vonwacq")
        if eagle_triggered:
            tags.append("Águia 4p")
        if ddd_level > 0:
            tags.append(f"DDD S{ddd_level}")

        timeline.append(
            {
                "actor": actor["name"],
                "actor_index": best_idx,
                "icon_url": actor["icon_url"],
                "action_index": act_idx,
                "av_timestamp": round(best_av, 2),
                "cycle_number": cycle_num,
                "av_remaining_in_cycle": av_rem,
                "triggered_ult": triggers_ult,
                "advance_tags": tags,
            }
        )

        # Próximo turno do ator atual
        next_interval = actor["base_av"]
        if eagle_triggered:
            next_interval = max(0.0, next_interval - actor["base_av"] * EAGLE_4PC_ADVANCE)
        next_av[best_idx] = best_av + next_interval

        # Avanço em equipe via Dançar! Dançar! Dançar! (S1..S5)
        if ddd_level > 0:
            ddd_pct = DDD_ADVANCE_BY_SI.get(ddd_level, 0.0)
            if ddd_pct > 0.0:
                for j in range(n):
                    delta = actors[j]["base_av"] * ddd_pct
                    next_av[j] = max(best_av, next_av[j] - delta)

    return timeline, cycle_counts


def _find_next_breakpoint(
    base_actors: List[Dict[str, Any]],
    target_idx: int,
    base_cycle_counts: List[Dict[str, int]],
    cycles: int,
    max_av: float,
    lang: str,
) -> Tuple[Optional[float], Optional[int], Optional[int], str]:
    """Busca binária do menor delta de VEL (<= 35) para ganhar +1 ação no Ciclo 0 (ou 1)."""
    is_en = (lang or "pt").lower().startswith("en")
    c0_base = base_cycle_counts[target_idx][0]
    c1_base = base_cycle_counts[target_idx][1]

    goals: List[Tuple[int, int]] = []
    if c0_base < 3:
        goals.append((0, c0_base + 1))
    if cycles >= 1 and c1_base < 3:
        goals.append((1, c1_base + 1))
    if not goals:
        msg = "Cycle 0/1 breakpoints reached" if is_en else "Breakpoints de Ciclo 0/1 fechados"
        return None, None, None, msg

    def _with_delta(delta: float) -> Dict[int, int]:
        cloned = [dict(a) for a in base_actors]
        a = cloned[target_idx]
        # Quem falta VEL ganha em bota e sub, que são flat
        a["spd_buff_flat"] += delta
        new_eff = effective_speed(a["base_spd"], a["spd_buff_pct"], a["spd_buff_flat"])
        a["effective_spd"] = new_eff
        a["base_av"] = 10000.0 / new_eff
        _, cc = _run_timeline(cloned, max_av)
        return cc[target_idx]

    for cycle_goal, target_actions in goals:
        high_cc = _with_delta(_MAX_BREAKPOINT_DELTA)
        if high_cc[cycle_goal] < target_actions:
            continue
        lo, hi = 0.0, _MAX_BREAKPOINT_DELTA
        for _ in range(18):
            mid = (lo + hi) / 2.0
            mid_cc = _with_delta(mid)
            if mid_cc[cycle_goal] >= target_actions:
                hi = mid
            else:
                lo = mid
        needed = round(hi, 1)
        if needed <= 0.0:
            needed = 0.1
        if is_en:
            msg = f"+{needed:.1f} SPD needed for action #{target_actions} in Cycle {cycle_goal}"
        else:
            msg = f"Falta +{needed:.1f} VEL para fechar {target_actions}ª ação no Ciclo {cycle_goal}"
        return needed, target_actions, cycle_goal, msg

    msg = "No extra action within +35.0 SPD" if is_en else "Sem turno extra até +35.0 VEL"
    return None, None, None, msg


def simulate_hsr_action_value(
    characters: List[Dict[str, Any]],
    cycles: int = 1,
    lang: str = "pt",
) -> Dict[str, Any]:
    """Simula a linha do tempo de Action Value do HSR para até 4 personagens em 0..2 ciclos."""
    eff_cycles = _clamp_int(cycles, 0, 2, 1)
    max_av = CYCLE_0_AV + eff_cycles * NEXT_CYCLE_AV
    actors = _normalize_actors(characters or [])

    timeline, cycle_counts = _run_timeline(actors, max_av)

    boundaries = [
        {"cycle": 0, "start_av": 0.0, "end_av": CYCLE_0_AV},
    ]
    for c in range(1, eff_cycles + 1):
        boundaries.append(
            {
                "cycle": c,
                "start_av": CYCLE_0_AV + (c - 1) * NEXT_CYCLE_AV,
                "end_av": CYCLE_0_AV + c * NEXT_CYCLE_AV,
            }
        )

    summaries: List[Dict[str, Any]] = []
    alerts: List[str] = []
    for i, a in enumerate(actors):
        needed, target_act, target_cycle, msg = _find_next_breakpoint(
            actors, i, cycle_counts, eff_cycles, max_av, lang
        )
        summaries.append(
            {
                "actor": a["name"],
                "actor_index": i,
                "icon_url": a["icon_url"],
                "base_spd": a["base_spd"],
                "effective_spd": a["effective_spd"],
                "base_av": round(a["base_av"], 2),
                "actions_cycle_0": cycle_counts[i][0],
                "actions_cycle_1": cycle_counts[i][1],
                "actions_cycle_2": cycle_counts[i][2],
                "total_actions": sum(
                    cycle_counts[i][c] for c in range(eff_cycles + 1)
                ),
                "needed_spd_delta": needed,
                "next_target_action": target_act,
                "next_target_cycle": target_cycle,
                "breakpoint_alert": msg,
            }
        )
        if needed is not None and needed <= 12.0:
            alerts.append(f"{a['name']}: {msg}")

    return {
        "cycles": eff_cycles,
        "max_av": max_av,
        "cycle_boundaries": boundaries,
        "timeline": timeline,
        "characters": summaries,
        "alerts": alerts,
    }

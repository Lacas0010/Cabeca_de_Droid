import re
from typing import Any, Dict, List, Optional, Tuple, Union

import database
from build_calculator import calculate_stat_breakpoints, normalize_slot_name, score_relic
from calculators.stat_reader import (
    FLAT_KEYS,
    estimate_base,
    parse_set_bonus,
    piece_contribution,
    read_final_stats,
    split_bonus,
)
from schemas.simulation import (
    RelicPieceModel,
    SimulatedFinalStat,
    SimulatedSetChange,
    SimulatedStatDiff,
    SimulateSwapRequest,
    SimulateSwapResponse,
)

_RE_DISC_NUMBER = re.compile(r"\s*\[\d\]\s*$")

# Ordem de exibição e rótulo de cada status
_STAT_LABELS = {
    "hp_flat": "PV",
    "hp_pct": "PV%",
    "atk_flat": "ATQ",
    "atk_pct": "ATQ%",
    "def_flat": "DEF",
    "def_pct": "DEF%",
    "spd": "VEL",
    "crit_rate": "Taxa CRIT",
    "crit_dmg": "Dano CRIT",
    "break_effect": "Quebra",
    "ehr": "Acerto de Efeito",
    "res": "RES a Efeito",
    "er": "Recarga de Energia",
    "err": "Regen. de Energia",
    "em": "Prof. Elemental",
    "anomaly_prof": "Prof. de Anomalia (AP)",
    "anomaly_mastery": "Maestria de Anomalia",
    "impact": "Impacto",
    "pen_flat": "Perfuração",
    "pen_pct": "Perfuração%",
    "healing_bonus": "Bônus de Cura",
    "pyro_dmg": "Dano Pyro",
    "hydro_dmg": "Dano Hydro",
    "electro_dmg": "Dano Electro",
    "cryo_dmg": "Dano Cryo",
    "anemo_dmg": "Dano Anemo",
    "geo_dmg": "Dano Geo",
    "dendro_dmg": "Dano Dendro",
    "physical_dmg": "Dano Físico",
    "fire_dmg": "Dano Fogo",
    "ice_dmg": "Dano Gelo",
    "lightning_dmg": "Dano Raio",
    "electric_dmg": "Dano Elétrico",
    "wind_dmg": "Dano Vento",
    "ether_dmg": "Dano Éter",
    "quantum_dmg": "Dano Quântico",
    "imaginary_dmg": "Dano Imaginário",
}


def extract_stats_from_relic(main_stat: str, sub_stats: Union[str, List[Any]], game_id: str = "") -> Dict[str, float]:
    """Mapeia os atributos numéricos contidos no Main Stat e Substatus de uma peça."""
    stats: Dict[str, float] = {}
    for (key, _is_pct), value in piece_contribution(main_stat, sub_stats, game_id).items():
        stats[key] = stats.get(key, 0.0) + value
    return stats


def _lookup_piece_set(game_id: str, piece: RelicPieceModel) -> Tuple[str, Dict[str, Any]]:
    """Conjunto da peça pelo catálogo oficial: set gravado no sync ou nome da peça (alias)."""
    from services.roster_service import lookup_set_effect

    for candidate in (piece.set_name, _RE_DISC_NUMBER.sub("", piece.name or "")):
        if candidate:
            effect = lookup_set_effect(game_id, candidate)
            if effect:
                return effect["name"], effect
    return "", {}


def _active_sets(game_id: str, pieces: List[RelicPieceModel]) -> Dict[Tuple[str, int], str]:
    """Bônus ativos: {(conjunto, 2|4): texto do efeito}."""
    counts: Dict[str, int] = {}
    effects: Dict[str, Dict[str, Any]] = {}
    for piece in pieces:
        name, effect = _lookup_piece_set(game_id, piece)
        if name:
            counts[name] = counts.get(name, 0) + 1
            effects[name] = effect
    active = {}
    for name, count in counts.items():
        if count >= 2 and effects[name].get("two_pc"):
            active[(name, 2)] = effects[name]["two_pc"]
        if count >= 4 and effects[name].get("four_pc"):
            active[(name, 4)] = effects[name]["four_pc"]
    return active


def _build_bonus(
    game_id: str, pieces: List[RelicPieceModel], active_sets: Dict[Tuple[str, int], str]
) -> Tuple[Dict[str, float], Dict[str, float]]:
    """Soma o que as peças e os bônus de 2 peças colocam na ficha: (% da base, valor direto)."""
    lines = []
    for piece in pieces:
        for (key, is_pct), value in piece_contribution(piece.main_stat, piece.sub_stats, game_id).items():
            lines.append((key, value, is_pct))
    for (_name, count), text in active_sets.items():
        bonus = parse_set_bonus(text, game_id) if count == 2 else None
        if bonus:
            lines.append(bonus)
    return split_bonus(lines, game_id)


def _project_final_stats(
    game_id: str,
    current: Dict[str, float],
    base_stats: Dict[str, float],
    before: Tuple[Dict[str, float], Dict[str, float]],
    after: Tuple[Dict[str, float], Dict[str, float]],
) -> Tuple[Dict[str, float], bool]:
    """Troca as contribuições antigas pelas novas; todo `%` incide sobre a base de personagem + arma."""
    final = dict(current)
    estimated = False
    pct_before, flat_before = before
    pct_after, flat_after = after
    for key in {*pct_before, *flat_before, *pct_after, *flat_after}:
        delta_pct = pct_after.get(key, 0.0) - pct_before.get(key, 0.0)
        delta = flat_after.get(key, 0.0) - flat_before.get(key, 0.0)
        if key not in current and key in FLAT_KEYS:
            # Sem o valor atual não há total confiável para projetar
            continue
        if abs(delta_pct) > 1e-6:
            base = base_stats.get(key)
            if not base:
                base = estimate_base(current[key], pct_before.get(key, 0.0), flat_before.get(key, 0.0))
                estimated = True
            delta += base * delta_pct / 100.0
        if abs(delta) > 1e-6:
            final[key] = round(final.get(key, 0.0) + delta, 2)
    return final, estimated


def format_substats_to_str(sub_stats: Union[str, List[Any]]) -> str:
    """Padroniza a lista de substatus para string separada por vírgula."""
    if isinstance(sub_stats, list):
        parts = []
        for s in sub_stats:
            if isinstance(s, dict):
                parts.append(f"{s.get('name', '')}: {s.get('val', '')}")
            else:
                parts.append(str(s))
        return ", ".join(parts)
    return str(sub_stats or "")


def map_score_to_grade(score: float) -> str:
    """Mapeia uma pontuação percentual (0..100) para nota de SSS a D."""
    if score >= 90.0:
        return "SS"
    if score >= 80.0:
        return "S+"
    if score >= 70.0:
        return "S"
    if score >= 60.0:
        return "A"
    if score >= 50.0:
        return "B"
    if score >= 40.0:
        return "C"
    return "D"


def simulate_relic_swap(req: SimulateSwapRequest) -> SimulateSwapResponse:
    """
    Simula a substituição de uma relíquia equipada por uma peça nova/candidata e calcula:
    - Delta de pontuação da peça e da build inteira.
    - Delta de atributos numéricos (CR, CD, VEL, ER, AP, etc.).
    - Alterações de Breakpoints vitais e recomendações.
    """
    game_clean = (req.game_id or "hsr").lower().strip()
    char_name = req.char_name.strip()
    target_slot_norm = normalize_slot_name(req.target_slot, game_clean)

    # 1. Recupera as relíquias atuais se não enviadas na requisição
    current_relics = req.current_relics
    base_stats = read_final_stats(req.base_stats, game_clean)
    if current_relics is None:
        roster = database.get_roster_data(game_clean)
        char_obj = next((c for c in roster if c.get("name", "").lower() == char_name.lower()), None)
        if char_obj and not base_stats:
            base_stats = read_final_stats(char_obj.get("base_stats"), game_clean)
        if char_obj and char_obj.get("relics"):
            current_relics = [
                RelicPieceModel(
                    slot=r.get("slot", ""),
                    name=r.get("name", "Relíquia"),
                    main_stat=r.get("main", r.get("main_stat", "")),
                    sub_stats=r.get("sub", r.get("sub_stats", "")),
                    icon=r.get("icon", ""),
                    set_name=r.get("set_name", ""),
                )
                for r in char_obj["relics"]
            ]
        else:
            current_relics = []

    # 2. Localiza a peça antiga no slot alvo
    old_piece: Optional[RelicPieceModel] = None
    other_pieces: List[RelicPieceModel] = []

    for r in current_relics:
        if normalize_slot_name(r.slot, game_clean) == target_slot_norm and old_piece is None:
            old_piece = r
        else:
            other_pieces.append(r)

    # Se a peça antiga não existia, cria uma peça neutra vazia
    if not old_piece:
        old_piece = RelicPieceModel(slot=req.target_slot, name="Vazio", main_stat="", sub_stats="")

    # 3. Avalia a Peça Antiga
    old_sub_str = format_substats_to_str(old_piece.sub_stats)
    old_piece_grade, old_piece_score = score_relic(
        game_clean, char_name, target_slot_norm, old_piece.main_stat, old_sub_str
    )

    # 4. Avalia a Nova Peça Candidata
    new_sub_str = format_substats_to_str(req.replacement_relic.sub_stats)
    new_piece_grade, new_piece_score = score_relic(
        game_clean, char_name, target_slot_norm, req.replacement_relic.main_stat, new_sub_str
    )

    # 5. Avalia todas as outras peças para compor o score total da build antes e depois
    all_old_scores = [old_piece_score]
    all_new_scores = [new_piece_score]

    for p in other_pieces:
        p_slot_norm = normalize_slot_name(p.slot, game_clean)
        p_sub_str = format_substats_to_str(p.sub_stats)
        _, p_score = score_relic(game_clean, char_name, p_slot_norm, p.main_stat, p_sub_str)
        all_old_scores.append(p_score)
        all_new_scores.append(p_score)

    max_slots = 5 if game_clean == "genshin" else 6
    old_build_score = round(sum(all_old_scores) / max_slots, 1)
    new_build_score = round(sum(all_new_scores) / max_slots, 1)
    score_diff = round(new_build_score - old_build_score, 1)

    old_build_grade = map_score_to_grade(old_build_score)
    new_build_grade = map_score_to_grade(new_build_score)
    grade_changed = old_build_grade != new_build_grade
    is_upgrade = score_diff > 0

    # 6. Atributos da peça antiga x nova
    old_piece_stats = extract_stats_from_relic(old_piece.main_stat, old_piece.sub_stats, game_clean)
    new_piece_stats = extract_stats_from_relic(
        req.replacement_relic.main_stat, req.replacement_relic.sub_stats, game_clean
    )

    stat_diffs: List[SimulatedStatDiff] = []
    for k, label in _STAT_LABELS.items():
        if k not in old_piece_stats and k not in new_piece_stats:
            continue
        o_val = round(old_piece_stats.get(k, 0.0), 1)
        n_val = round(new_piece_stats.get(k, 0.0), 1)
        delta = round(n_val - o_val, 1)
        sign = "+" if delta > 0 else ""
        unit = "" if k in FLAT_KEYS else "%"
        stat_diffs.append(
            SimulatedStatDiff(
                stat_name=label,
                old_val=o_val,
                new_val=n_val,
                diff=delta,
                formatted_diff=f"{sign}{delta}{unit}",
            )
        )

    # 7. Bônus de conjunto e status finais com % sobre a base
    old_pieces = [p for p in (*other_pieces, old_piece) if p.main_stat or p.sub_stats or p.set_name]
    new_pieces = [*other_pieces, req.replacement_relic]
    sets_before = _active_sets(game_clean, old_pieces)
    sets_after = _active_sets(game_clean, new_pieces)
    set_changes = [
        SimulatedSetChange(
            set_name=name,
            pieces=count,
            change=change,
            effect=text,
            counted=count == 2 and parse_set_bonus(text, game_clean) is not None,
        )
        for change, items, other in (("lost", sets_before, sets_after), ("gained", sets_after, sets_before))
        for (name, count), text in items.items()
        if (name, count) not in other
    ]

    current_stats = read_final_stats(req.current_stats, game_clean)
    final_stats, base_estimated = _project_final_stats(
        game_clean,
        current_stats,
        base_stats,
        _build_bonus(game_clean, old_pieces, sets_before),
        _build_bonus(game_clean, new_pieces, sets_after),
    )
    changed_stats = [
        SimulatedFinalStat(
            stat_name=label,
            before=round(current_stats.get(k, 0.0), 1),
            after=round(final_stats[k], 1),
            unit="" if k in FLAT_KEYS or (game_clean == "zzz" and k == "err") else "%",
        )
        for k, label in _STAT_LABELS.items()
        if k in final_stats and abs(final_stats[k] - current_stats.get(k, 0.0)) >= 0.05
    ]

    # Breakpoints com os status projetados
    breakpoint_feedback = []
    if final_stats:
        bp_res = calculate_stat_breakpoints(game_clean, char_name, final_stats)
        if bp_res.get("cycles_summary"):
            breakpoint_feedback.append(f"✓ {bp_res['cycles_summary']}")
        for bp in bp_res.get("breakpoints", []):
            reached = bp.get("is_reached") or bp.get("achieved")
            stat_label = bp.get("stat", "")
            desc = bp.get("status") or bp.get("feedback") or ""
            tip = f" — {bp['speed_tuning_tip']}" if bp.get("speed_tuning_tip") else ""
            if reached:
                breakpoint_feedback.append(f"✓ {stat_label}: {desc}{tip}")
            else:
                next_goal = f" ({bp.get('next_goal')})" if bp.get("next_goal") else ""
                breakpoint_feedback.append(f"✗ {stat_label}: {desc}{next_goal}")

    # 8. Veredito do Simulador
    if score_diff > 2.0:
        verdict = (
            f"Upgrade (+{score_diff}%): {old_build_grade} -> {new_build_grade}."
            if old_build_grade != new_build_grade
            else f"Upgrade (+{score_diff}%)."
        )
    elif score_diff > 0:
        verdict = f"Upgrade leve (+{score_diff}%), sem mudança de tier."
    elif score_diff == 0:
        verdict = "Neutro: mesmo RV. Escolha pelo substat que falta (CRIT, SPD ou ER)."
    elif score_diff > -3.0:
        verdict = f"Downgrade leve ({score_diff}%): só compensa se fechar breakpoint (SPD/ER/EHR)."
    else:
        verdict = (
            f"Downgrade ({score_diff}%): {old_build_grade} -> {new_build_grade}."
            if old_build_grade != new_build_grade
            else f"Downgrade ({score_diff}%)."
        )
    broken = [f"{c.pieces}p {c.set_name}" for c in set_changes if c.change == "lost"]
    if broken:
        verdict += f" Quebra {' e '.join(broken)}."

    return SimulateSwapResponse(
        character_name=char_name,
        game_id=game_clean,
        target_slot=target_slot_norm,
        old_piece_score=old_piece_score,
        old_piece_grade=old_piece_grade,
        new_piece_score=new_piece_score,
        new_piece_grade=new_piece_grade,
        old_build_score=old_build_score,
        old_build_grade=old_build_grade,
        new_build_score=new_build_score,
        new_build_grade=new_build_grade,
        score_diff=score_diff,
        grade_changed=grade_changed,
        is_upgrade=is_upgrade,
        stat_diffs=stat_diffs,
        breakpoint_feedback=breakpoint_feedback,
        final_stats=changed_stats,
        set_changes=set_changes,
        base_stats_estimated=base_estimated,
        verdict_summary=verdict,
    )

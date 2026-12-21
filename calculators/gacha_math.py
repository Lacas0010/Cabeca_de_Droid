"""Simulador estocástico Monte Carlo, projeção de acumulação e percentis exatos para Gacha."""

import math
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional


def simulate_gacha_probabilities(
    game_id: str,
    current_pity: int,
    is_guaranteed: bool,
    pulls_available: int,
    target_copies: int = 1,
    current_copies: int = 0,
    current_rank: Optional[int] = None,
    target_rank: Optional[int] = None,
    banner_type: str = "character",
    num_simulations: int = 10000,
) -> dict:
    """
    Executa uma Simulação Monte Carlo para calcular a chance real (%) de obter N cópias do personagem ou arma alvo
    com base no Pity atual, Garantido (50/50 ou 75/25), Desejos/Tiros disponíveis e o nível de Constelação/Eidolon/Refinamento já possuído.
    """
    game_id = (game_id or "genshin").lower().strip()
    is_weapon = str(banner_type).lower().strip() in ["weapon", "light_cone", "w_engine", "arma", "cone"]
    max_pity_cap = 79 if is_weapon else 89
    current_pity = max(0, min(current_pity, max_pity_cap))
    pulls_available = max(0, pulls_available)

    # Determina o prefixo e terminologia de acordo com o jogo e tipo de banner
    if is_weapon:
        if game_id == "genshin":
            prefix = "R"
            term = "Refinamento"
        elif game_id == "hsr":
            prefix = "S"
            term = "Sobreposição"
        else:  # zzz
            prefix = "★"
            term = "Refinamento de Motor-W"
        max_rank_limit = 4  # R1 (0) a R5 (4)
    else:
        if game_id == "genshin":
            prefix = "C"
            term = "Constelação"
        elif game_id == "hsr":
            prefix = "E"
            term = "Eidolon"
        else:  # zzz
            prefix = "M"
            term = "Mindscape Cinema"
        max_rank_limit = 6  # C0/E0/M0 (0) a C6/E6/M6 (6)

    # Converter current_rank e target_rank com suporte a fallback de current_copies / target_copies
    if current_rank is not None:
        curr_r = max(-1, min(current_rank, max_rank_limit))
    elif current_copies > 0:
        curr_r = max(-1, min(current_copies - 1, max_rank_limit))
    else:
        curr_r = -1

    if target_rank is not None:
        tgt_r = max(0, min(target_rank, max_rank_limit))
    elif target_copies > 0:
        tgt_r = max(0, min(curr_r + target_copies, max_rank_limit))
    else:
        tgt_r = max(0, curr_r)

    # Total de cópias já possuídas vs total necessário para a meta
    owned_pulls = 0 if curr_r < 0 else (curr_r + 1)
    target_pulls = tgt_r + 1
    needed_new_copies = max(0, target_pulls - owned_pulls)

    rank_display_offset = 1 if is_weapon else 0
    curr_rank_label = "Não Possui" if curr_r < 0 else f"{prefix}{curr_r + rank_display_offset}"
    target_rank_label = f"{prefix}{tgt_r + rank_display_offset}"

    # Se a meta já foi alcançada ou superada
    if needed_new_copies == 0:
        dist_meta = {f"Já possui {curr_rank_label} (Meta {target_rank_label} já alcançada)": 100.0}
        return {
            "success_rate": 100.0,
            "target_copies": 0,
            "needed_new_copies": 0,
            "current_rank": curr_r,
            "target_rank": tgt_r,
            "current_rank_str": curr_rank_label,
            "target_rank_str": target_rank_label,
            "term": term,
            "banner_type": "weapon" if is_weapon else "character",
            "pulls_available": pulls_available,
            "current_pity": current_pity,
            "is_guaranteed": is_guaranteed,
            "avg_pulls_spent": 0,
            "distribution": dist_meta,
            "num_simulations": num_simulations,
            "game_id": game_id,
        }

    # Parâmetros da mecânica de Gacha por jogo e tipo de banner
    if is_weapon:
        if game_id == "genshin":
            soft_pity_start = 63
            base_rate = 0.007  # 0.7%
            soft_pity_increment = 0.07
            promo_chance = 0.75  # 75% rate up
            fate_point_cap = 1  # Limite oficial de 1 ponto de destino na v5.0+
        elif game_id == "hsr":
            soft_pity_start = 65
            base_rate = 0.008  # 0.8%
            soft_pity_increment = 0.065
            promo_chance = 0.75  # 75/25
            fate_point_cap = 0
        else:  # zzz
            soft_pity_start = 65
            base_rate = 0.010  # 1.0%
            soft_pity_increment = 0.065
            promo_chance = 0.75  # 75/25
            fate_point_cap = 0
    else:
        soft_pity_start = 74 if game_id in ["genshin", "hsr"] else 75
        base_rate = 0.006  # 0.6%
        soft_pity_increment = 0.06
        promo_chance = 0.50  # 50/50
        fate_point_cap = 0

    if num_simulations <= 0:
        return {
            "success_rate": 0.0,
            "target_copies": needed_new_copies,
            "needed_new_copies": needed_new_copies,
            "current_rank": curr_r,
            "target_rank": tgt_r,
            "current_rank_str": curr_rank_label,
            "target_rank_str": target_rank_label,
            "term": term,
            "banner_type": "weapon" if is_weapon else "character",
            "pulls_available": pulls_available,
            "current_pity": current_pity,
            "is_guaranteed": is_guaranteed,
            "avg_pulls_spent": None,
            "percentiles": None,
            "distribution": {},
            "num_simulations": 0,
            "game_id": game_id,
        }

    hard_pity = 80 if is_weapon else 90
    successful_runs = 0
    total_pulls_spent_list = []
    copies_obtained_distribution = {i: 0 for i in range(needed_new_copies + 1)}

    for _ in range(num_simulations):
        pity = current_pity
        guaranteed = is_guaranteed
        fate_points = 0
        copies = 0
        pulls_left = pulls_available
        pulls_spent = 0

        while pulls_left > 0 and copies < needed_new_copies:
            pulls_left -= 1
            pulls_spent += 1
            pity += 1

            # Cálculo de probabilidade do tiro atual com soft pity e hard pity absoluto
            if pity >= hard_pity:
                chance = 1.0
            elif pity < soft_pity_start:
                chance = base_rate
            else:
                chance = min(1.0, base_rate + (pity - soft_pity_start + 1) * soft_pity_increment)

            if random.random() < chance:
                # Tirou um 5★ / Rank S
                pity = 0
                if is_weapon:
                    # Mecânica de Armas / Cones / Motores
                    if game_id == "genshin":
                        # Genshin Caminho Divino (Fate Points máx 1)
                        if fate_points >= fate_point_cap:
                            copies += 1
                            fate_points = 0
                            guaranteed = False
                        elif guaranteed:
                            # 50% de vir a arma alvo específica entre as 2 promocionais
                            if random.random() < 0.5:
                                copies += 1
                                fate_points = 0
                                guaranteed = False
                            else:
                                fate_points += 1
                                guaranteed = False
                        else:
                            # 75% promocional
                            if random.random() < 0.75:
                                if random.random() < 0.5:
                                    copies += 1
                                    fate_points = 0
                                    guaranteed = False
                                else:
                                    fate_points += 1
                                    guaranteed = False
                            else:
                                # Perdeu para mochileiro
                                guaranteed = True
                                fate_points += 1
                    else:
                        # HSR e ZZZ (75/25 garantido puro)
                        if guaranteed or random.random() < 0.75:
                            copies += 1
                            guaranteed = False
                        else:
                            guaranteed = True
                else:
                    # Mecânica de Personagens (50/50)
                    if guaranteed or random.random() < 0.5:
                        copies += 1
                        guaranteed = False
                    else:
                        guaranteed = True

        copies_obtained_distribution[copies] = copies_obtained_distribution.get(copies, 0) + 1
        if copies >= needed_new_copies:
            successful_runs += 1
            total_pulls_spent_list.append(pulls_spent)

    success_rate = (successful_runs / num_simulations) * 100.0
    avg_pulls_needed = (
        round(sum(total_pulls_spent_list) / len(total_pulls_spent_list), 1) if total_pulls_spent_list else None
    )
    percentiles = None
    if total_pulls_spent_list:
        sorted_spent = sorted(total_pulls_spent_list)
        n_spent = len(sorted_spent)

        def _pct(q: float) -> int:
            idx = int(round((n_spent - 1) * q))
            idx = max(0, min(n_spent - 1, idx))
            return int(sorted_spent[idx])

        percentiles = {
            "p25": _pct(0.25),
            "p50": _pct(0.50),
            "p75": _pct(0.75),
            "p90": _pct(0.90),
        }

    # Converter distribuição em porcentagens com nomenclaturas reais dos jogos
    dist_pct = {}
    for k in range(needed_new_copies + 1):
        count = copies_obtained_distribution.get(k, 0)
        pct = round((count / num_simulations) * 100.0, 1)

        if k == 0:
            if curr_r < 0:
                lbl = "0 cópias (Não obtém o item alvo)"
            else:
                lbl = f"0 novas cópias (Mantém {prefix}{curr_r + rank_display_offset})"
        else:
            final_r = (curr_r if curr_r >= 0 else -1) + k
            final_str = f"{prefix}{final_r + rank_display_offset}"
            if final_r >= tgt_r:
                lbl = f"+{k} cópia(s) (Alcança {final_str} — Meta Batida)"
            else:
                lbl = f"+{k} cópia(s) (Alcança {final_str})"
        dist_pct[lbl] = pct

    return {
        "success_rate": round(success_rate, 1),
        "target_copies": needed_new_copies,
        "needed_new_copies": needed_new_copies,
        "current_rank": curr_r,
        "target_rank": tgt_r,
        "current_rank_str": curr_rank_label,
        "target_rank_str": target_rank_label,
        "term": term,
        "banner_type": "weapon" if is_weapon else "character",
        "pulls_available": pulls_available,
        "current_pity": current_pity,
        "is_guaranteed": is_guaranteed,
        "avg_pulls_spent": avg_pulls_needed,
        "percentiles": percentiles,
        "distribution": dist_pct,
        "num_simulations": num_simulations,
        "game_id": game_id,
    }


def calculate_gacha_forecast(
    game_id: str,
    current_pulls: int,
    current_pity: int,
    is_guaranteed: bool,
    target_rank: int = 0,
    current_rank: int = -1,
    target_days: int = 21,
    has_daily_pass: bool = False,
    has_battle_pass: bool = False,
    include_shop_resets: bool = True,
    include_events_estimate: bool = True,
    include_endgame_resets: bool = True,
    character_name: str = "",
    banner_type: str = "character",
    num_simulations: int = 10000,
) -> dict:
    """
    Calcula a projeção completa de acúmulo de tiros/gemas futuras (diárias, passe, eventos, resets)
    e executa simulação Monte Carlo conectada para prever a probabilidade de bater a meta de banner de personagem ou arma.
    """
    game_id = (game_id or "genshin").lower().strip()
    is_weapon = str(banner_type).lower().strip() in ["weapon", "light_cone", "w_engine", "arma", "cone"]
    target_days = max(1, min(int(target_days), 180))
    current_pulls = max(0, int(current_pulls))
    max_pity_cap = 79 if is_weapon else 89
    max_rank_cap = 4 if is_weapon else 6
    current_pity = max(0, min(int(current_pity), max_pity_cap))
    target_rank = max(0, min(int(target_rank), max_rank_cap))
    current_rank = max(-1, min(int(current_rank), max_rank_cap))

    # Nomenclaturas oficiais por jogo e tipo de banner
    if is_weapon:
        if game_id == "genshin":
            term = "Refinamento"
            prefix = "R"
            currency = "Gemas Essenciais"
            pass_name = "Bênção da Lua Nova"
        elif game_id == "hsr":
            term = "Sobreposição"
            prefix = "S"
            currency = "Jades Estelares"
            pass_name = "Passe de Suprimentos do Expresso"
        else:  # zzz
            term = "Refinamento de Motor-W"
            prefix = "★"
            currency = "Policromos"
            pass_name = "Associação Inter-Nó"
        t_info = {
            "term": term,
            "prefix": prefix,
            "currency": currency,
            "pass_name": pass_name,
        }
    else:
        game_terms = {
            "genshin": {
                "term": "Constelação",
                "prefix": "C",
                "currency": "Gemas Essenciais",
                "pass_name": "Bênção da Lua Nova",
            },
            "hsr": {
                "term": "Eidolon",
                "prefix": "E",
                "currency": "Jades Estelares",
                "pass_name": "Passe de Suprimentos do Expresso",
            },
            "zzz": {
                "term": "Mindscape Cinema",
                "prefix": "M",
                "currency": "Policromos",
                "pass_name": "Associação Inter-Nó",
            },
        }
        t_info = game_terms.get(game_id, game_terms["genshin"])
        term = t_info["term"]
        prefix = t_info["prefix"]
        currency = t_info["currency"]
        pass_name = t_info["pass_name"]

    # 1. Projeção de Renda Diária F2P (60 gemas/dia em todos os 3 jogos)
    daily_gems = target_days * 60
    daily_pulls = daily_gems / 160.0

    # 2. Passe Diário (+90 gemas/dia)
    pass_gems = (target_days * 90) if has_daily_pass else 0
    pass_pulls = pass_gems / 160.0

    # 3. Resets Mensais da Loja (5 tiros no dia 1º de cada mês)
    shop_resets_count = 0
    if include_shop_resets:
        now = datetime.now()
        for d in range(1, target_days + 1):
            future_day = now + timedelta(days=d)
            if future_day.day == 1:
                shop_resets_count += 1
    shop_pulls = shop_resets_count * 5

    # 4. Projeção de Eventos da Versão (~52.4 gemas/dia de média de eventos)
    events_gems = int(target_days * 52.4) if include_events_estimate else 0
    events_pulls = events_gems / 160.0

    # 5. Endgame Quinzenal/Mensal (Abismo/Teatro/MoC/PF/AS/Shiyu - ~800 gemas por ciclo de 15 dias)
    endgame_cycles = (target_days // 15) if include_endgame_resets else 0
    endgame_gems = endgame_cycles * 800
    endgame_pulls = endgame_gems / 160.0

    # 6. Passe de Batalha (4 tiros especiais + 680 gemas por patch de 42 dias -> ~8.25 tiros)
    bp_pulls = round((target_days / 42.0) * 8.25, 1) if has_battle_pass else 0.0

    # Total de Tiros Futuros Acumulados
    future_pulls_total = round(daily_pulls + pass_pulls + shop_pulls + events_pulls + endgame_pulls + bp_pulls, 1)
    total_projected_pulls = int(current_pulls + future_pulls_total)

    # 7. Simulação Monte Carlo com o Total Projetado
    sim_result = simulate_gacha_probabilities(
        game_id=game_id,
        current_pity=current_pity,
        is_guaranteed=is_guaranteed,
        pulls_available=total_projected_pulls,
        current_rank=current_rank,
        target_rank=target_rank,
        banner_type=banner_type,
        num_simulations=num_simulations,
    )

    # Simulação de Comparação F2P (Apenas Saldo Atual + Diárias Puras)
    f2p_pure_pulls = int(current_pulls + daily_pulls + shop_pulls)
    f2p_sim_result = simulate_gacha_probabilities(
        game_id=game_id,
        current_pity=current_pity,
        is_guaranteed=is_guaranteed,
        pulls_available=f2p_pure_pulls,
        current_rank=current_rank,
        target_rank=target_rank,
        banner_type=banner_type,
        num_simulations=3000,
    )

    # 8. Cálculo Matemático de Pior Cenário (Worst-case para 100% de Garantia)
    needed_new_copies = sim_result.get("needed_new_copies", 1)
    hard_pity_val = 80 if is_weapon else 90
    max_guarantee_multiplier = 160 if is_weapon else 180

    if needed_new_copies <= 0:
        worst_case_pulls = 0
    elif needed_new_copies == 1:
        worst_case_pulls = (
            (hard_pity_val - current_pity) if is_guaranteed else (max_guarantee_multiplier - current_pity)
        )
    else:
        first_copy_worst = (
            (hard_pity_val - current_pity) if is_guaranteed else (max_guarantee_multiplier - current_pity)
        )
        remaining_copies_worst = (needed_new_copies - 1) * max_guarantee_multiplier
        worst_case_pulls = first_copy_worst + remaining_copies_worst

    pulls_needed_for_guarantee = max(0, worst_case_pulls - total_projected_pulls)
    gems_needed_for_guarantee = pulls_needed_for_guarantee * 160

    # 9. Parecer Estratégico Textual & Classificação
    success_rate = sim_result.get("success_rate", 0.0)
    target_rank_display = target_rank + (1 if is_weapon else 0)
    if needed_new_copies <= 0:
        verdict_status = "ACQUIRED"
        verdict_badge = "Meta Já Alcançada"
        verdict_color = "#34d399"
        verdict_text = f"Você já possui o nível desejado ({prefix}{target_rank_display}) no seu Roster!"
    elif success_rate >= 95.0:
        verdict_status = "SAFE"
        verdict_badge = "Garantia Praticamente Assegurada"
        verdict_color = "#34d399"
        verdict_text = f"Excelente planejamento! Sua probabilidade de sucesso é de {success_rate}%. Com ~{total_projected_pulls} tiros projetados, o risco de não bater a meta é quase nulo."
    elif success_rate >= 75.0:
        verdict_status = "FAVORABLE"
        verdict_badge = "Cenário Muito Favorável"
        verdict_color = "#10b981"
        verdict_text = f"Probabilidade Alta ({success_rate}%). Você acumulará cerca de {int(future_pulls_total)} novos tiros em {target_days} dias. Mantenha as diárias e eventos em dia."
    elif success_rate >= 50.0:
        verdict_status = "MODERATE"
        verdict_badge = "Cenário Competitivo (50/50)"
        verdict_color = "#fbbf24"
        verdict_text = f"Probabilidade Moderada ({success_rate}%). Você terá ~{total_projected_pulls} tiros até o fim do banner. Faltam {pulls_needed_for_guarantee} tiros para 100% de garantia matemática."
    elif success_rate >= 25.0:
        verdict_status = "RISKY"
        verdict_badge = "Cenário de Alto Risco"
        verdict_color = "#f97316"
        verdict_text = f"Probabilidade Baixa ({success_rate}%). O saldo projetado de {total_projected_pulls} tiros pode não ser suficiente caso perca o 50/50. Faltam {pulls_needed_for_guarantee} tiros para garantir."
    else:
        verdict_status = "CRITICAL"
        verdict_badge = "Cenário Crítico"
        verdict_color = "#ef4444"
        verdict_text = f"Probabilidade Crítica ({success_rate}%). Recomenda-se economizar mais recursos ou focar no C0/E0/M0 antes de arriscar cópias adicionais."

    income_breakdown = {
        "current_pulls": current_pulls,
        "current_gems_equiv": current_pulls * 160,
        "daily_f2p": {
            "days": target_days,
            "gems": daily_gems,
            "pulls": round(daily_pulls, 1),
            "label": f"Missões Diárias ({target_days}d × 60)",
        },
        "daily_pass": {
            "active": has_daily_pass,
            "gems": pass_gems,
            "pulls": round(pass_pulls, 1),
            "label": f"{pass_name} ({target_days}d × 90)" if has_daily_pass else f"{pass_name} (Inativo)",
        },
        "battle_pass": {
            "active": has_battle_pass,
            "pulls": round(bp_pulls, 1),
            "label": "Passe de Batalha (Prorrateado)" if has_battle_pass else "Passe de Batalha (Inativo)",
        },
        "shop_resets": {
            "count": shop_resets_count,
            "pulls": shop_pulls,
            "label": f"Reset de Loja ({shop_resets_count} mês(es) × 5)",
        },
        "events": {
            "active": include_events_estimate,
            "gems": events_gems,
            "pulls": round(events_pulls, 1),
            "label": f"Eventos de Versão (~{events_gems} gemas)",
        },
        "endgame": {
            "cycles": endgame_cycles,
            "gems": endgame_gems,
            "pulls": round(endgame_pulls, 1),
            "label": f"Endgame ({endgame_cycles} ciclos × 800 gemas)",
        },
        "total_future_pulls": future_pulls_total,
        "total_projected_pulls": total_projected_pulls,
        "total_projected_gems_equiv": total_projected_pulls * 160,
    }

    return {
        "game_id": game_id,
        "banner_type": banner_type,
        "character_name": character_name or "Personagem 5★ Alvo",
        "target_days": target_days,
        "current_pulls": current_pulls,
        "current_pity": current_pity,
        "is_guaranteed": is_guaranteed,
        "current_rank": current_rank,
        "target_rank": target_rank,
        "current_rank_str": sim_result["current_rank_str"],
        "target_rank_str": sim_result["target_rank_str"],
        "term": t_info["term"],
        "needed_new_copies": needed_new_copies,
        "total_projected_pulls": total_projected_pulls,
        "income_breakdown": income_breakdown,
        "success_rate": success_rate,
        "f2p_pure_success_rate": f2p_sim_result.get("success_rate", 0.0),
        "f2p_pure_pulls": f2p_pure_pulls,
        "avg_pulls_spent": sim_result.get("avg_pulls_spent"),
        "worst_case_pulls": worst_case_pulls,
        "pulls_needed_for_guarantee": pulls_needed_for_guarantee,
        "gems_needed_for_guarantee": gems_needed_for_guarantee,
        "distribution": sim_result.get("distribution", {}),
        "verdict": {"status": verdict_status, "badge": verdict_badge, "color": verdict_color, "text": verdict_text},
    }


def _classify_luck_tier(top_pct: float) -> tuple[str, str, str]:
    """Classifica o percentil de sorte (menor top_pct = mais sortudo)."""
    if top_pct <= 15.0:
        return "godlike", f"Top {top_pct:.1f}% mais sortudo", f"Top {top_pct:.1f}% luckiest"
    if top_pct <= 40.0:
        return "lucky", f"Top {top_pct:.1f}% (acima da média)", f"Top {top_pct:.1f}% (above avg)"
    if top_pct <= 65.0:
        return "average", f"Percentil médio ({top_pct:.1f}%)", f"Average ({top_pct:.1f}%)"
    bottom_pct = max(0.1, 100.0 - top_pct)
    return "unlucky", f"Bottom {bottom_pct:.1f}% (abaixo da média)", f"Bottom {bottom_pct:.1f}% (below avg)"


def compute_five_star_pity_pmf(game_id: str, banner_category: str = "character") -> List[float]:
    """
    Calcula a PMF exata P(primeiro 5★ sai no tiro k) para k = 1..hard_pity.
    """
    g = (game_id or "genshin").lower().strip()
    cat = (banner_category or "character").lower().strip()

    if cat == "weapon":
        hard_pity = 80
        if g == "genshin":
            base_rate, soft_start, soft_inc = 0.007, 63, 0.07
        elif g == "hsr":
            base_rate, soft_start, soft_inc = 0.008, 65, 0.065
        else:
            base_rate, soft_start, soft_inc = 0.010, 65, 0.065
    elif cat == "bangboo":
        hard_pity = 80
        base_rate, soft_start, soft_inc = 0.010, 65, 0.065
    elif cat == "beginner":
        hard_pity = 20 if g == "genshin" else 50
        base_rate, soft_start, soft_inc = 0.006, hard_pity, 0.0
    else:
        hard_pity = 90
        base_rate = 0.006
        soft_start = 74 if g in ("genshin", "hsr") else 75
        soft_inc = 0.06

    pmf: List[float] = []
    surv = 1.0
    for pity in range(1, hard_pity + 1):
        if pity >= hard_pity:
            rate = 1.0
        elif pity < soft_start:
            rate = base_rate
        else:
            rate = min(1.0, base_rate + (pity - soft_start + 1) * soft_inc)
        prob = surv * rate
        pmf.append(prob)
        surv *= (1.0 - rate)
    total = sum(pmf)
    if total > 0:
        pmf = [p / total for p in pmf]
    return pmf


def compute_pity_luck_percentile(
    game_id: str,
    banner_category: str,
    pity_values: List[int],
) -> Optional[Dict[str, Any]]:
    """
    Calcula o percentil exato de sorte na soma dos pities 5★ obtidos usando convolução discreta
    (ou aproximação normal quando N > 40 para manter <1ms).
    Menor soma = mais sortudo.
    """
    valid = [int(p) for p in pity_values if p is not None and int(p) >= 1]
    n = len(valid)
    if n == 0:
        return None

    pmf = compute_five_star_pity_pmf(game_id, banner_category)
    hard_pity = len(pmf)
    clamped_sum = sum(min(max(1, v), hard_pity) for v in valid)

    if n <= 40:
        # Convolução discreta exata
        dist: Dict[int, float] = {0: 1.0}
        for _ in range(n):
            next_dist: Dict[int, float] = {}
            for s, ps in dist.items():
                if ps < 1e-12:
                    continue
                for idx, pk in enumerate(pmf):
                    ns = s + idx + 1
                    next_dist[ns] = next_dist.get(ns, 0.0) + ps * pk
            dist = next_dist
        # CDF com correção de continuidade (metade da massa no valor exato)
        cdf_le = sum(p for s, p in dist.items() if s < clamped_sum) + 0.5 * dist.get(clamped_sum, 0.0)
    else:
        mean_1 = sum((idx + 1) * p for idx, p in enumerate(pmf))
        var_1 = sum((((idx + 1) - mean_1) ** 2) * p for idx, p in enumerate(pmf))
        mu = n * mean_1
        sigma = math.sqrt(max(1e-9, n * var_1))
        z = (clamped_sum - mu) / sigma
        cdf_le = 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))

    top_pct = round(max(0.1, min(99.9, cdf_le * 100.0)), 1)
    tier, lbl_pt, lbl_en = _classify_luck_tier(top_pct)
    expected_avg = round(sum((idx + 1) * p for idx, p in enumerate(pmf)), 1)

    return {
        "sample_size": n,
        "observed_avg": round(sum(valid) / n, 1),
        "expected_avg": expected_avg,
        "top_pct": top_pct,
        "percentile": round(100.0 - top_pct, 1),
        "tier": tier,
        "label_pt": lbl_pt,
        "label_en": lbl_en,
    }


def compute_5050_luck_percentile(
    wins: int,
    total_coinflips: int,
    p_win: float = 0.5,
) -> Optional[Dict[str, Any]]:
    """Calcula percentil exato de sorte em disputas 50/50 (ou 75/25) via CDF binomial exata."""
    if total_coinflips <= 0:
        return None
    w = max(0, min(int(wins), int(total_coinflips)))
    n = int(total_coinflips)
    q = 1.0 - p_win

    prob_gt = sum(math.comb(n, k) * (p_win**k) * (q ** (n - k)) for k in range(w + 1, n + 1))
    prob_eq = math.comb(n, w) * (p_win**w) * (q ** (n - w))
    # Menor top_pct = mais sortudo (mais vitórias)
    top_pct = round(max(0.1, min(99.9, (prob_gt + 0.5 * prob_eq) * 100.0)), 1)
    tier, lbl_pt, lbl_en = _classify_luck_tier(top_pct)

    return {
        "sample_size": n,
        "wins": w,
        "losses": n - w,
        "win_rate": round((w / n) * 100.0, 1),
        "expected_rate": round(p_win * 100.0, 1),
        "top_pct": top_pct,
        "percentile": round(100.0 - top_pct, 1),
        "tier": tier,
        "label_pt": lbl_pt,
        "label_en": lbl_en,
    }


def compute_theoretical_benchmarks(game_id: str, banner_category: str = "character") -> Dict[str, float]:
    """Calcula expectativas matemáticas exatas para comparação Real vs. Esperado."""
    g = (game_id or "genshin").lower().strip()
    cat = (banner_category or "character").lower().strip()
    if cat == "all":
        cat = "character"

    pmf = compute_five_star_pity_pmf(g, cat)
    expected_pity = sum((idx + 1) * p for idx, p in enumerate(pmf))
    expected_rate = (100.0 / expected_pity) if expected_pity > 0 else 1.6

    if cat == "bangboo":
        expected_win = 100.0
        soft_start = 65
    elif cat == "weapon":
        expected_win = 75.0
        soft_start = 63 if g == "genshin" else 65
    elif cat in ("character", "collab"):
        if g == "hsr":
            expected_win = 56.25
        elif g == "genshin":
            expected_win = 55.0
        else:
            expected_win = 50.0
        soft_start = 74 if g in ("genshin", "hsr") else 75
    else:
        expected_win = 50.0
        soft_start = 74

    early_pct = sum(p for idx, p in enumerate(pmf) if (idx + 1) <= 30) * 100.0
    hard_pct = sum(p for idx, p in enumerate(pmf) if (idx + 1) >= soft_start) * 100.0
    return {
        "expected_5star_pity": round(expected_pity, 1),
        "expected_5star_rate_pct": round(expected_rate, 2),
        "expected_win_rate_pct": round(expected_win, 2),
        "expected_4star_rate_pct": 13.0,
        "expected_early_pct": round(early_pct, 1),
        "expected_hard_pct": round(hard_pct, 1),
        "soft_pity_start": float(soft_start),
        "hard_pity_cap": float(len(pmf)),
    }


def _norm_cashback_key(name: str) -> str:
    return " ".join(str(name or "").strip().lower().split())


def estimate_cashback_pulls(game_id: str, pulls: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Estima tiros recuperados via moeda de cashback (Brilho Estelar / Luz Estelar / Sinal Residual)
    rastreando cópias repetidas ao longo da cronologia.
    """
    g = (game_id or "hsr").lower().strip()
    divisor = 5 if g == "genshin" else 20
    c4_dup = 2 if g == "genshin" else 8
    c4_max = 5 if g == "genshin" else 20
    w4 = 2 if g == "genshin" else 8
    c5_dup = 10 if g == "genshin" else 40
    c5_max = 25 if g == "genshin" else 100
    w5 = 10 if g == "genshin" else 40

    seen_chars: Dict[str, int] = {}
    total_curr = 0
    by_month_curr: Dict[str, int] = {}

    for p in pulls:
        r = int(p.get("rarity") or 3)
        if r not in (4, 5):
            continue
        itype = str(p.get("item_type") or "weapon").lower().strip()
        if itype == "bangboo":
            continue
        t_str = str(p.get("time") or "")
        ym = t_str[:7] if len(t_str) >= 7 and t_str[4] == "-" else ""
        gain = 0
        if itype == "character":
            ck = _norm_cashback_key(p.get("item_name") or p.get("name") or "")
            prev = seen_chars.get(ck, 0)
            seen_chars[ck] = prev + 1
            if r == 4:
                gain = 0 if prev == 0 else (c4_max if prev >= 7 else c4_dup)
            else:
                gain = 0 if prev == 0 else (c5_max if prev >= 7 else c5_dup)
        else:
            gain = w4 if r == 4 else w5

        total_curr += gain
        if ym:
            by_month_curr[ym] = by_month_curr.get(ym, 0) + gain

    return {
        "cashback_currency": total_curr,
        "cashback_pulls": round(total_curr / divisor, 1),
        "divisor": divisor,
        "by_month": {k: round(v / divisor, 1) for k, v in sorted(by_month_curr.items())},
    }


def simulate_gacha_roadmap(
    game_id: str,
    initial_pulls: int,
    targets: List[Dict[str, Any]],
    char_pity: int = 0,
    char_guaranteed: bool = False,
    weapon_pity: int = 0,
    weapon_guaranteed: bool = False,
    monthly_income_pulls: float = 0.0,
    include_cashback: bool = True,
    num_simulations: int = 10000,
) -> Dict[str, Any]:
    """
    Monte Carlo sequencial (10k iterações) propagando pity, garantido, renda temporal e
    cashback entre 2 a 4 alvos de banner em fila.
    """
    g = (game_id or "genshin").lower().strip()
    clean_targets = list(targets or [])[:4]
    if not clean_targets:
        return {
            "game_id": g,
            "num_simulations": 0,
            "include_cashback": include_cashback,
            "combined_success_rate": 0.0,
            "cashback_extra_pulls_avg": 0.0,
            "cashback_rate_boost_pct": 0.0,
            "total_available_pulls_est": float(initial_pulls),
            "remaining_pulls_percentiles": {"p50": 0, "p75": 0, "p90": 0},
            "stages": [],
        }

    # Parâmetros por tipo de banner
    char_soft = 74 if g in ("genshin", "hsr") else 75
    weap_soft = 63 if g == "genshin" else 65
    weap_base = 0.007 if g == "genshin" else (0.008 if g == "hsr" else 0.010)
    weap_inc = 0.07 if g == "genshin" else 0.065
    divisor = 5 if g == "genshin" else 20
    cb_4 = 2 if g == "genshin" else 8
    cb_5 = 10 if g == "genshin" else 40
    # Renda adicional baseada em days_until
    daily_income = max(0.0, float(monthly_income_pulls or 0.0)) / 30.0
    max_days = max((int(t.get("days_until") or 0) for t in clean_targets), default=0)

    def _run_batch(n_runs: int, use_cb: bool) -> Dict[str, Any]:
        stage_hit_only = [0] * len(clean_targets)
        stage_cum_hit = [0] * len(clean_targets)
        stage_pulls_sum = [0.0] * len(clean_targets)
        stage_rem_sum = [0.0] * len(clean_targets)
        final_rem_list: List[int] = []
        cb_total_sum = 0.0
        combined_ok = 0

        for _ in range(n_runs):
            c_pity = max(0, min(89, int(char_pity or 0)))
            c_guar = bool(char_guaranteed)
            w_pity = max(0, min(79, int(weapon_pity or 0)))
            w_guar = bool(weapon_guaranteed)
            w_fate = 0
            pulls_pool = float(max(0, int(initial_pulls or 0)))
            prev_days = 0
            cb_curr = 0.0
            cb_pulls_generated = 0.0
            all_prev_ok = True
            pity_4_sim = 0

            for idx, tgt in enumerate(clean_targets):
                btype = str(tgt.get("banner_type") or "character").lower().strip()
                is_weap = btype in ("weapon", "light_cone", "w_engine", "arma", "cone")
                copies_needed = max(1, min(7, int(tgt.get("copies") or 1)))
                days_u = max(prev_days, int(tgt.get("days_until") or prev_days))
                pulls_pool += (days_u - prev_days) * daily_income
                prev_days = days_u

                got = 0
                spent = 0
                hard_cap = 80 if is_weap else 90
                soft_st = weap_soft if is_weap else char_soft
                base_r = weap_base if is_weap else 0.006
                soft_i = weap_inc if is_weap else 0.06

                while got < copies_needed and pulls_pool >= 1.0:
                    pulls_pool -= 1.0
                    spent += 1
                    pity_4_sim += 1

                    if is_weap:
                        w_pity += 1
                        cur_p = w_pity
                    else:
                        c_pity += 1
                        cur_p = c_pity

                    if cur_p >= hard_cap:
                        chance = 1.0
                    elif cur_p < soft_st:
                        chance = base_r
                    else:
                        chance = min(1.0, base_r + (cur_p - soft_st + 1) * soft_i)

                    if random.random() < chance:
                        pity_4_sim = 0
                        if use_cb:
                            cb_curr += cb_5
                            if cb_curr >= divisor:
                                gained = int(cb_curr // divisor)
                                cb_curr -= gained * divisor
                                pulls_pool += gained
                                cb_pulls_generated += gained
                        if is_weap:
                            w_pity = 0
                            if g == "genshin":
                                if w_fate >= 1:
                                    got += 1
                                    w_fate = 0
                                    w_guar = False
                                elif w_guar:
                                    if random.random() < 0.5:
                                        got += 1
                                        w_fate = 0
                                    else:
                                        w_fate += 1
                                    w_guar = False
                                elif random.random() < 0.75:
                                    if random.random() < 0.5:
                                        got += 1
                                        w_fate = 0
                                    else:
                                        w_fate += 1
                                    w_guar = False
                                else:
                                    w_guar = True
                                    w_fate += 1
                            else:
                                if w_guar or random.random() < 0.75:
                                    got += 1
                                    w_guar = False
                                else:
                                    w_guar = True
                        else:
                            c_pity = 0
                            if c_guar or random.random() < 0.5:
                                got += 1
                                c_guar = False
                            else:
                                c_guar = True
                    elif pity_4_sim >= 10 or random.random() < 0.051:
                        pity_4_sim = 0
                        if use_cb:
                            cb_curr += cb_4
                            if cb_curr >= divisor:
                                gained = int(cb_curr // divisor)
                                cb_curr -= gained * divisor
                                pulls_pool += gained
                                cb_pulls_generated += gained

                stage_pulls_sum[idx] += spent
                stage_rem_sum[idx] += pulls_pool
                if got >= copies_needed:
                    stage_hit_only[idx] += 1
                else:
                    all_prev_ok = False
                if all_prev_ok:
                    stage_cum_hit[idx] += 1

            if all_prev_ok:
                combined_ok += 1
            cb_total_sum += cb_pulls_generated
            final_rem_list.append(int(round(pulls_pool)))

        final_rem_list.sort()
        n = len(final_rem_list)

        def _pct(q: float) -> int:
            if not n:
                return 0
            return final_rem_list[max(0, min(n - 1, int(round((n - 1) * q))))]

        return {
            "stage_hit_only": stage_hit_only,
            "stage_cum_hit": stage_cum_hit,
            "stage_pulls_sum": stage_pulls_sum,
            "stage_rem_sum": stage_rem_sum,
            "combined_rate": round((combined_ok / n_runs) * 100.0, 1) if n_runs else 0.0,
            "cb_avg": round(cb_total_sum / n_runs, 1) if n_runs else 0.0,
            "pcts": {"p50": _pct(0.50), "p75": _pct(0.25), "p90": _pct(0.10)},
        }

    runs = max(100, int(num_simulations or 10000))
    main_res = _run_batch(runs, include_cashback)
    base_res = _run_batch(min(2000, runs), False) if include_cashback else main_res
    boost_pct = round(main_res["combined_rate"] - base_res["combined_rate"], 1) if include_cashback else 0.0

    stages_out = []
    for idx, tgt in enumerate(clean_targets):
        btype = str(tgt.get("banner_type") or "character").lower().strip()
        stages_out.append(
            {
                "index": idx + 1,
                "name": str(tgt.get("name") or f"Alvo {idx + 1}"),
                "banner_type": "weapon" if btype in ("weapon", "light_cone", "w_engine", "arma", "cone") else "character",
                "copies": max(1, min(7, int(tgt.get("copies") or 1))),
                "days_until": int(tgt.get("days_until") or 0),
                "stage_success_rate": round((main_res["stage_hit_only"][idx] / runs) * 100.0, 1),
                "cumulative_success_rate": round((main_res["stage_cum_hit"][idx] / runs) * 100.0, 1),
                "avg_pulls_used": round(main_res["stage_pulls_sum"][idx] / runs, 1),
                "avg_pulls_remaining": round(main_res["stage_rem_sum"][idx] / runs, 1),
            }
        )

    total_est = round(float(initial_pulls or 0) + max_days * daily_income + main_res["cb_avg"], 1)
    return {
        "game_id": g,
        "num_simulations": runs,
        "include_cashback": include_cashback,
        "combined_success_rate": main_res["combined_rate"],
        "cashback_extra_pulls_avg": main_res["cb_avg"],
        "cashback_rate_boost_pct": boost_pct,
        "total_available_pulls_est": total_est,
        "remaining_pulls_percentiles": main_res["pcts"],
        "stages": stages_out,
    }


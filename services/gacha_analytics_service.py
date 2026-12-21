"""Serviço de analytics profundo e cruzamento Gacha × Roster (RV) × Endgame × Lacunas."""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple

import database
from calculators.account_strategy import analyze_account_gaps
from calculators.gacha_math import (
    compute_5050_luck_percentile,
    compute_pity_luck_percentile,
    compute_theoretical_benchmarks,
    estimate_cashback_pulls,
)
from core.paths import get_data_path, get_resource_path
from schemas.gacha_tracker import (
    GachaAnalyticsResponse,
    GachaBenchmarkRow,
    GachaCharacterRoiItem,
    GachaCrossAnalysisResponse,
    GachaEconomyMonth,
    GachaFiftyFiftyBreakdown,
    GachaFourStarStats,
    GachaFourStarTopItem,
    GachaGoalGapAlignment,
    GachaHallOfFame,
    GachaHeatmapDay,
    GachaLuckBenchmark,
    GachaLuckPercentileInfo,
    GachaMultiSession,
    GachaPityPoint,
    GachaRadarAxis,
    GachaSaboteurItem,
    GachaWeekdayBucket,
)
from scrapers.gacha_catalog_scraper import load_gacha_catalog, normalize_lookup_key
from services.gacha_tracker_service import (
    _get_db_icons_map,
    get_gacha_item_icon,
    get_standard_5stars_set,
    normalize_banner_category,
)

_CACHE_LOCK = threading.Lock()
_CACHE_TTL = 120.0
_ANALYTICS_CACHE: Dict[Tuple[str, str, str, str], Tuple[float, GachaAnalyticsResponse]] = {}
_CROSS_CACHE: Dict[Tuple[str, str], Tuple[float, GachaCrossAnalysisResponse]] = {}
_ALIASES_CACHE: Optional[Dict[str, str]] = None

_WEEKDAY_PT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
_WEEKDAY_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def invalidate_gacha_analytics_cache(game_id: Optional[str] = None) -> None:
    """Invalida caches de analytics e cross-analysis após sync, import ou exclusão."""
    with _CACHE_LOCK:
        if game_id:
            cg = game_id.lower().strip()
            for k in [k for k in _ANALYTICS_CACHE if k[0] == cg]:
                _ANALYTICS_CACHE.pop(k, None)
            for k in [k for k in _CROSS_CACHE if k[0] == cg]:
                _CROSS_CACHE.pop(k, None)
        else:
            _ANALYTICS_CACHE.clear()
            _CROSS_CACHE.clear()


def _load_alias_map() -> Dict[str, str]:
    """Carrega character_aliases.json para resolver nomes entre PT-BR e EN."""
    global _ALIASES_CACHE
    if _ALIASES_CACHE is not None:
        return _ALIASES_CACHE
    alias_map: Dict[str, str] = {}
    rel = os.path.join("static_data", "character_aliases.json")
    for p in (get_data_path(rel), get_resource_path(rel)):
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    for k, v in raw.items():
                        nk = normalize_lookup_key(str(k))
                        if isinstance(v, str):
                            nv = normalize_lookup_key(v)
                            if nk and nv:
                                alias_map[nk] = nv
                        elif isinstance(v, list):
                            for al in v:
                                nal = normalize_lookup_key(str(al))
                                if nal and nk:
                                    alias_map[nal] = nk
                break
            except Exception:
                continue
    _ALIASES_CACHE = alias_map
    return alias_map


def _build_canonical_lookup(game_id: str) -> Dict[str, str]:
    """Constrói tabela alias/nome -> chave canônica a partir do catálogo dinâmico + character_aliases.json."""
    mapping: Dict[str, str] = {}
    catalog = load_gacha_catalog(game_id)
    for entry in (catalog.get("items") or {}).values():
        if not isinstance(entry, dict):
            continue
        canon = normalize_lookup_key(entry.get("name_en") or entry.get("name_pt") or "")
        if not canon:
            continue
        for raw in [entry.get("name_pt"), entry.get("name_en")] + list(entry.get("aliases") or []):
            nk = normalize_lookup_key(str(raw or ""))
            if nk:
                mapping[nk] = canon
    for k, v in _load_alias_map().items():
        if k not in mapping:
            mapping[k] = mapping.get(v, v)
    return mapping


def _canon_name(name: str, lookup: Dict[str, str]) -> str:
    nk = normalize_lookup_key(name)
    return lookup.get(nk, nk)


def _fetch_pulls_for_analytics(game_id: str, uid: str, gacha_type: str = "all") -> List[Dict[str, Any]]:
    """Consulta SQLite projetando apenas colunas necessárias (sem SELECT *)."""
    gt = (gacha_type or "all").strip().lower()
    sql = """
        SELECT id, gacha_type, banner_category, item_id, item_name, item_type,
               rarity, time, pity_count, outcome, is_up
        FROM gacha_pulls_history
        WHERE game_id = ? AND uid = ?
    """
    params: List[Any] = [game_id, uid]
    if gt not in ("", "all", "todos"):
        if gt in ("character", "weapon", "standard", "beginner", "collab", "bangboo", "chronicled"):
            sql += " AND banner_category = ?"
            params.append(gt)
        elif game_id == "genshin" and gt in ("301", "400"):
            sql += " AND gacha_type IN ('301', '400')"
        else:
            sql += " AND gacha_type = ?"
            params.append(gt)
    sql += " ORDER BY time ASC, id ASC"
    with database.get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def _clamp_score(val: float) -> float:
    return round(max(0.0, min(100.0, val)), 1)


def _resolve_filter_category(game_id: str, gacha_type: str) -> str:
    gt = (gacha_type or "all").strip().lower()
    if gt in ("", "all", "todos"):
        return "character"
    if gt in ("character", "weapon", "standard", "beginner", "collab", "bangboo", "chronicled"):
        return gt
    return normalize_banner_category(game_id, gt)


def get_gacha_deep_analytics(
    game_id: str,
    uid: Optional[str] = None,
    gacha_type: str = "all",
    year: Optional[int] = None,
) -> GachaAnalyticsResponse:
    """Agrega os 7 blocos de telemetria profunda de gacha para o jogo/UID/banner."""
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game)
    if not target_uid:
        uids = database.list_gacha_uids(clean_game)
        target_uid = uids[0]["uid"] if uids else ""
    gt_key = (gacha_type or "all").strip().lower()
    yr_key = str(year) if year else "last365"
    cache_key = (clean_game, target_uid, gt_key, yr_key)

    now = time.time()
    with _CACHE_LOCK:
        cached = _ANALYTICS_CACHE.get(cache_key)
        if cached and (now - cached[0]) < _CACHE_TTL:
            return cached[1]

    if not target_uid:
        empty = GachaAnalyticsResponse(game_id=clean_game, uid="", gacha_type=gt_key)
        return empty

    pulls = _fetch_pulls_for_analytics(clean_game, target_uid, gt_key)
    if not pulls:
        empty = GachaAnalyticsResponse(game_id=clean_game, uid=target_uid, gacha_type=gt_key)
        with _CACHE_LOCK:
            _ANALYTICS_CACHE[cache_key] = (now, empty)
        return empty

    std_set = get_standard_5stars_set(clean_game)
    db_icons = _get_db_icons_map(clean_game)
    cat_for_bench = _resolve_filter_category(clean_game, gt_key)
    bench = compute_theoretical_benchmarks(clean_game, cat_for_bench)
    soft_start = int(bench["soft_pity_start"])
    hard_cap = int(bench["hard_pity_cap"])

    # Rastreamento por categoria para não misturar pity de banners distintos
    pity5_by_cat: Dict[str, int] = {}
    pity4_by_cat: Dict[str, int] = {}
    guar_by_cat: Dict[str, bool] = {}
    cr_count = 0
    recent_5_by_cat: Dict[str, List[Tuple[int, str, str, int]]] = {}  # (idx_in_cat, time, name, pity)

    pity_timeline: List[GachaPityPoint] = []
    five_pities: List[int] = []
    four_pities: List[int] = []
    coinflip_outcomes: List[str] = []
    wins = 0
    losses = 0
    guaranteed_hits = 0
    cr_hits = 0
    saboteurs_map: Dict[str, Dict[str, Any]] = {}
    longest_dry = 0
    limited_pulls_total = 0
    limited_5_count = 0
    fastest_5: Optional[Tuple[int, str, str]] = None

    day_map: Dict[str, Dict[str, Any]] = {}
    years_set: Set[int] = set()
    weekday_buckets = [{"pulls": 0, "five_stars": 0} for _ in range(7)]
    economy_map: Dict[str, Dict[str, Any]] = {}
    four_char_cnt = 0
    four_weap_cnt = 0
    four_top_map: Dict[str, Dict[str, Any]] = {}
    multi_sessions: List[GachaMultiSession] = []
    cat_seq: Dict[str, int] = {}

    for p in pulls:
        cat = normalize_banner_category(clean_game, p.get("gacha_type", ""), p.get("banner_category", ""))
        rarity = int(p.get("rarity") or 3)
        name = str(p.get("item_name") or "Item").strip()
        item_id = str(p.get("item_id") or "")
        itype = str(p.get("item_type") or "weapon").lower().strip()
        t_str = str(p.get("time") or "")
        gt_val = str(p.get("gacha_type") or "")

        cat_seq[cat] = cat_seq.get(cat, 0) + 1
        cur_p5 = pity5_by_cat.get(cat, 0) + 1
        cur_p4 = pity4_by_cat.get(cat, 0) + 1
        pity5_by_cat[cat] = cur_p5
        pity4_by_cat[cat] = cur_p4
        if cur_p5 > longest_dry:
            longest_dry = cur_p5

        if cat in ("character", "collab"):
            limited_pulls_total += 1

        # Data / heatmap / dia da semana / economia
        day_key = t_str[:10] if len(t_str) >= 10 and t_str[4] == "-" else ""
        if day_key:
            try:
                dt = datetime.strptime(day_key, "%Y-%m-%d")
                years_set.add(dt.year)
                weekday_buckets[dt.weekday()]["pulls"] += 1
                if rarity == 5:
                    weekday_buckets[dt.weekday()]["five_stars"] += 1
            except ValueError:
                pass
            dm = day_map.setdefault(day_key, {"pulls": 0, "count_4": 0, "count_5": 0, "items_5": []})
            dm["pulls"] += 1
            if rarity == 4:
                dm["count_4"] += 1
            elif rarity == 5:
                dm["count_5"] += 1
                dm["items_5"].append(name)

        ym = t_str[:7] if len(t_str) >= 7 and t_str[4] == "-" else ""
        if ym:
            em = economy_map.setdefault(ym, {"pulls": 0, "four_stars": 0, "five_stars": 0})
            em["pulls"] += 1
            if rarity == 4:
                em["four_stars"] += 1
            elif rarity == 5:
                em["five_stars"] += 1

        if rarity == 5:
            pity5_by_cat[cat] = 0
            pity4_by_cat[cat] = 0
            five_pities.append(cur_p5)
            is_std = normalize_lookup_key(name) in std_set
            is_guar = guar_by_cat.get(cat, False)
            outcome = "standard"

            if cat in ("character", "collab"):
                if is_guar:
                    outcome = "guaranteed"
                    guar_by_cat[cat] = False
                    guaranteed_hits += 1
                    limited_5_count += 1
                elif is_std:
                    outcome = "loss"
                    guar_by_cat[cat] = True
                    losses += 1
                    coinflip_outcomes.append("loss")
                    if clean_game == "genshin" and cat == "character":
                        cr_count = min(3, cr_count + 1)
                    sab = saboteurs_map.setdefault(
                        normalize_lookup_key(name),
                        {"name": name, "item_id": item_id, "losses": 0, "drained": 0},
                    )
                    sab["losses"] += 1
                    sab["drained"] += cur_p5
                else:
                    if clean_game == "genshin" and cat == "character" and cr_count >= 3:
                        outcome = "capturing_radiance"
                        cr_count = 0
                        cr_hits += 1
                    else:
                        outcome = "win"
                        if clean_game == "genshin" and cat == "character" and cr_count > 0:
                            cr_count = max(0, cr_count - 1)
                    wins += 1
                    limited_5_count += 1
                    coinflip_outcomes.append(outcome)
            elif cat == "weapon":
                if is_guar:
                    outcome = "guaranteed"
                    guar_by_cat[cat] = False
                    guaranteed_hits += 1
                elif is_std:
                    outcome = "loss"
                    guar_by_cat[cat] = True
                    losses += 1
                    coinflip_outcomes.append("loss")
                    sab = saboteurs_map.setdefault(
                        normalize_lookup_key(name),
                        {"name": name, "item_id": item_id, "losses": 0, "drained": 0},
                    )
                    sab["losses"] += 1
                    sab["drained"] += cur_p5
                else:
                    outcome = "win"
                    wins += 1
                    coinflip_outcomes.append("win")
            elif cat == "bangboo":
                outcome = "win"
                wins += 1
            else:
                outcome = "standard"

            if fastest_5 is None or cur_p5 < fastest_5[0]:
                fastest_5 = (cur_p5, name, t_str)

            # Detecção de Double/Triple 5★ (intervalo <= 10 tiros consecutivos no mesmo banner)
            hist_c = recent_5_by_cat.setdefault(cat, [])
            hist_c.append((cat_seq[cat], t_str, name, cur_p5))
            if len(hist_c) >= 2:
                prev_idx, _, _, _ = hist_c[-2]
                if (cat_seq[cat] - prev_idx) <= 10:
                    # Agrupa se já pertence à última sessão daquele banner
                    if multi_sessions and multi_sessions[-1].banner_category == cat and (
                        cat_seq[cat] - prev_idx <= 10 and multi_sessions[-1].items[-1] == hist_c[-2][2]
                    ):
                        multi_sessions[-1].count += 1
                        multi_sessions[-1].pull_span += (cat_seq[cat] - prev_idx)
                        multi_sessions[-1].items.append(name)
                        multi_sessions[-1].pities.append(cur_p5)
                    else:
                        multi_sessions.append(
                            GachaMultiSession(
                                time=t_str,
                                banner_category=cat,
                                pull_span=(cat_seq[cat] - prev_idx),
                                count=2,
                                items=[hist_c[-2][2], name],
                                pities=[hist_c[-2][3], cur_p5],
                            )
                        )

            icon_url = get_gacha_item_icon(
                clean_game, name, itype, db_icons_map=db_icons, item_id=item_id, rarity=5
            )
            pity_timeline.append(
                GachaPityPoint(
                    seq=len(pity_timeline) + 1,
                    time=t_str,
                    name=name,
                    item_id=item_id,
                    icon_url=icon_url,
                    gacha_type=gt_val,
                    banner_category=cat,
                    pity=cur_p5,
                    outcome=outcome,
                )
            )
        elif rarity == 4:
            pity4_by_cat[cat] = 0
            four_pities.append(cur_p4)
            if itype == "character":
                four_char_cnt += 1
            else:
                four_weap_cnt += 1
            fk = normalize_lookup_key(name) or name.lower()
            entry = four_top_map.setdefault(
                fk, {"name": name, "item_type": itype, "item_id": item_id, "count": 0}
            )
            entry["count"] += 1

    # Média móvel 5 e média global na timeline
    total_5 = len(five_pities)
    global_avg = round(sum(five_pities) / total_5, 1) if total_5 else 0.0
    for idx, pt in enumerate(pity_timeline):
        window = five_pities[max(0, idx - 4) : idx + 1]
        pt.moving_avg_5 = round(sum(window) / len(window), 1)
        pt.global_avg = global_avg

    # Streaks
    cur_st_type: Optional[str] = None
    cur_st_len = 0
    best_win = 0
    worst_loss = 0
    for o in coinflip_outcomes:
        norm_o = "win" if o in ("win", "capturing_radiance") else "loss"
        if norm_o == cur_st_type:
            cur_st_len += 1
        else:
            cur_st_type = norm_o
            cur_st_len = 1
        if norm_o == "win":
            best_win = max(best_win, cur_st_len)
        else:
            worst_loss = max(worst_loss, cur_st_len)

    # Sabotadores 50/50
    saboteurs = []
    for s in sorted(saboteurs_map.values(), key=lambda x: (-x["losses"], -x["drained"])):
        s_icon = get_gacha_item_icon(clean_game, s["name"], "character", db_icons_map=db_icons, item_id=s["item_id"], rarity=5)
        saboteurs.append(
            GachaSaboteurItem(
                name=s["name"],
                item_id=s["item_id"],
                icon_url=s_icon,
                loss_count=s["losses"],
                pulls_drained=s["drained"],
                avg_pity=round(s["drained"] / s["losses"], 1) if s["losses"] else 0.0,
            )
        )

    # Cashback & economia por mês
    cashback = estimate_cashback_pulls(clean_game, pulls)
    economy_by_month = [
        GachaEconomyMonth(
            month=ym,
            pulls=vals["pulls"],
            currency_spent=vals["pulls"] * 160,
            four_stars=vals["four_stars"],
            five_stars=vals["five_stars"],
            cashback_pulls=cashback["by_month"].get(ym, 0.0),
        )
        for ym, vals in sorted(economy_map.items())
    ]

    # Radar 5 eixos + Benchmark Real vs Esperado
    total_pulls = len(pulls)
    real_5_rate = round((total_5 / total_pulls) * 100.0, 2) if total_pulls else 0.0
    total_4 = len(four_pities)
    real_4_rate = round((total_4 / total_pulls) * 100.0, 2) if total_pulls else 0.0
    coinflips = wins + losses
    real_wr = round((wins / coinflips) * 100.0, 1) if coinflips else bench["expected_win_rate_pct"]
    early_pct = round((sum(1 for x in five_pities if x <= 30) / total_5) * 100.0, 1) if total_5 else 0.0
    hard_pct = round((sum(1 for x in five_pities if x >= soft_start) / total_5) * 100.0, 1) if total_5 else 0.0

    # Consistência (desvio relativo ao esperado)
    if total_5 >= 2:
        mean_p = sum(five_pities) / total_5
        variance = sum((x - mean_p) ** 2 for x in five_pities) / total_5
        std_p = variance**0.5
        consistency_score = _clamp_score(100.0 - std_p * 2.2)
    else:
        consistency_score = 50.0

    pity_pct = compute_pity_luck_percentile(clean_game, cat_for_bench, five_pities)
    win_pct = compute_5050_luck_percentile(wins, coinflips, p_win=bench["expected_win_rate_pct"] / 100.0) if coinflips else None

    radar_axes = [
        GachaRadarAxis(
            axis="pity",
            label_pt="Pity 5★",
            label_en="5★ Pity",
            score=_clamp_score(50.0 + (bench["expected_5star_pity"] - global_avg) * 2.6) if total_5 else 50.0,
            actual_display=f"{global_avg:.1f}" if total_5 else "--",
            expected_display=f"{bench['expected_5star_pity']:.1f}",
        ),
        GachaRadarAxis(
            axis="winrate",
            label_pt="50/50",
            label_en="50/50",
            score=_clamp_score(50.0 + (real_wr - bench["expected_win_rate_pct"]) * 1.4) if coinflips else 50.0,
            actual_display=f"{real_wr:.1f}%" if coinflips else "--",
            expected_display=f"{bench['expected_win_rate_pct']:.1f}%",
        ),
        GachaRadarAxis(
            axis="earlies",
            label_pt="Earlies",
            label_en="Earlies",
            score=_clamp_score(50.0 + (early_pct - bench["expected_early_pct"]) * 2.4) if total_5 else 50.0,
            actual_display=f"{early_pct:.1f}%",
            expected_display=f"{bench['expected_early_pct']:.1f}%",
        ),
        GachaRadarAxis(
            axis="four_star",
            label_pt="Taxa 4★",
            label_en="4★ Rate",
            score=_clamp_score(50.0 + (real_4_rate - bench["expected_4star_rate_pct"]) * 8.0),
            actual_display=f"{real_4_rate:.1f}%",
            expected_display=f"{bench['expected_4star_rate_pct']:.1f}%",
        ),
        GachaRadarAxis(
            axis="consistency",
            label_pt="Consistência",
            label_en="Consistency",
            score=consistency_score,
            actual_display=f"{consistency_score:.0f}",
            expected_display="50",
        ),
    ]

    bench_rows = [
        GachaBenchmarkRow(
            metric="avg_pity_5",
            label_pt="Pity médio 5★",
            label_en="Avg 5★ pity",
            actual=global_avg,
            expected=bench["expected_5star_pity"],
            delta=round(global_avg - bench["expected_5star_pity"], 1),
            unit="",
            is_good=(global_avg <= bench["expected_5star_pity"]) if total_5 else True,
        ),
        GachaBenchmarkRow(
            metric="rate_5",
            label_pt="Taxa 5★",
            label_en="5★ rate",
            actual=real_5_rate,
            expected=bench["expected_5star_rate_pct"],
            delta=round(real_5_rate - bench["expected_5star_rate_pct"], 2),
            unit="%",
            is_good=real_5_rate >= bench["expected_5star_rate_pct"],
        ),
        GachaBenchmarkRow(
            metric="win_rate",
            label_pt="Taxa 50/50",
            label_en="50/50 rate",
            actual=real_wr,
            expected=bench["expected_win_rate_pct"],
            delta=round(real_wr - bench["expected_win_rate_pct"], 1),
            unit="%",
            is_good=real_wr >= bench["expected_win_rate_pct"],
        ),
        GachaBenchmarkRow(
            metric="rate_4",
            label_pt="Taxa 4★",
            label_en="4★ rate",
            actual=real_4_rate,
            expected=bench["expected_4star_rate_pct"],
            delta=round(real_4_rate - bench["expected_4star_rate_pct"], 2),
            unit="%",
            is_good=real_4_rate >= bench["expected_4star_rate_pct"],
        ),
        GachaBenchmarkRow(
            metric="early_pct",
            label_pt="Earlies (≤30)",
            label_en="Earlies (≤30)",
            actual=early_pct,
            expected=bench["expected_early_pct"],
            delta=round(early_pct - bench["expected_early_pct"], 1),
            unit="%",
            is_good=early_pct >= bench["expected_early_pct"],
        ),
        GachaBenchmarkRow(
            metric="hard_pct",
            label_pt=f"Soft/Hard (≥{soft_start})",
            label_en=f"Soft/Hard (≥{soft_start})",
            actual=hard_pct,
            expected=bench["expected_hard_pct"],
            delta=round(hard_pct - bench["expected_hard_pct"], 1),
            unit="%",
            is_good=hard_pct <= bench["expected_hard_pct"],
        ),
    ]

    verdict_pt = pity_pct["label_pt"] if pity_pct else "Amostra insuficiente"
    verdict_en = pity_pct["label_en"] if pity_pct else "Insufficient sample"

    # Heatmap anual (últimos 365 dias ou ano selecionado)
    available_years = sorted(years_set, reverse=True)
    if year and year in years_set:
        start_d = datetime(year, 1, 1)
        end_d = datetime(year, 12, 31)
    else:
        max_date_str = max(day_map.keys()) if day_map else datetime.now().strftime("%Y-%m-%d")
        try:
            end_d = datetime.strptime(max_date_str, "%Y-%m-%d")
        except ValueError:
            end_d = datetime.now()
        start_d = end_d - timedelta(days=364)

    heatmap: List[GachaHeatmapDay] = []
    cur_d = start_d
    while cur_d <= end_d:
        dk = cur_d.strftime("%Y-%m-%d")
        val = day_map.get(dk)
        heatmap.append(
            GachaHeatmapDay(
                date=dk,
                pulls=val["pulls"] if val else 0,
                count_4=val["count_4"] if val else 0,
                count_5=val["count_5"] if val else 0,
                items_5=list(val["items_5"]) if val else [],
            )
        )
        cur_d += timedelta(days=1)

    # Dia recorde
    big_day: Optional[Tuple[str, int]] = None
    for dk, val in day_map.items():
        if big_day is None or val["pulls"] > big_day[1]:
            big_day = (dk, val["pulls"])

    weekdays = [
        GachaWeekdayBucket(
            weekday=i,
            label_pt=_WEEKDAY_PT[i],
            label_en=_WEEKDAY_EN[i],
            pulls=weekday_buckets[i]["pulls"],
            five_stars=weekday_buckets[i]["five_stars"],
            five_star_rate=round((weekday_buckets[i]["five_stars"] / weekday_buckets[i]["pulls"]) * 100.0, 2)
            if weekday_buckets[i]["pulls"]
            else 0.0,
        )
        for i in range(7)
    ]

    # Top 10 4★
    top_4_list = []
    for entry in sorted(four_top_map.values(), key=lambda x: (-x["count"], x["name"].lower()))[:10]:
        f_icon = get_gacha_item_icon(clean_game, entry["name"], entry["item_type"], db_icons_map=db_icons, item_id=entry["item_id"], rarity=4)
        top_4_list.append(
            GachaFourStarTopItem(
                name=entry["name"],
                item_type=entry["item_type"],
                icon_url=f_icon,
                count=entry["count"],
            )
        )

    avg_cost_limited = round(limited_pulls_total / limited_5_count, 1) if limited_5_count else 0.0

    resp = GachaAnalyticsResponse(
        game_id=clean_game,
        uid=target_uid,
        gacha_type=gt_key,
        selected_year=year if (year and year in years_set) else None,
        available_years=available_years,
        total_pulls=total_pulls,
        total_5stars=total_5,
        total_cashback_pulls=cashback["cashback_pulls"],
        soft_pity_start=soft_start,
        hard_pity_cap=hard_cap,
        pity_timeline=pity_timeline,
        luck_benchmark=GachaLuckBenchmark(
            verdict_pt=verdict_pt,
            verdict_en=verdict_en,
            pity_percentile=GachaLuckPercentileInfo(**pity_pct) if pity_pct else None,
            win_percentile=GachaLuckPercentileInfo(**win_pct) if win_pct else None,
            radar_axes=radar_axes,
            rows=bench_rows,
        ),
        fifty_fifty_breakdown=GachaFiftyFiftyBreakdown(
            wins=wins,
            losses=losses,
            guaranteed=guaranteed_hits,
            capturing_radiance=cr_hits,
            current_streak_type=cur_st_type,
            current_streak_count=cur_st_len,
            best_win_streak=best_win,
            worst_loss_streak=worst_loss,
            saboteurs=saboteurs,
        ),
        calendar_heatmap=heatmap,
        weekday_distribution=weekdays,
        economy_by_month=economy_by_month,
        four_star_stats=GachaFourStarStats(
            total_4stars=total_4,
            avg_pity=round(sum(four_pities) / total_4, 1) if total_4 else 0.0,
            rate_pct=real_4_rate,
            char_count=four_char_cnt,
            weapon_count=four_weap_cnt,
            top_items=top_4_list,
        ),
        records=GachaHallOfFame(
            fastest_5star_name=fastest_5[1] if fastest_5 else None,
            fastest_5star_pity=fastest_5[0] if fastest_5 else None,
            fastest_5star_time=fastest_5[2] if fastest_5 else None,
            longest_dry_streak=longest_dry,
            biggest_single_day_date=big_day[0] if big_day else None,
            biggest_single_day_pulls=big_day[1] if big_day else 0,
            best_win_streak=best_win,
            worst_loss_streak=worst_loss,
            avg_cost_per_limited_5star=avg_cost_limited,
            multi_5star_sessions=list(reversed(multi_sessions)),
        ),
    )

    with _CACHE_LOCK:
        _ANALYTICS_CACHE[cache_key] = (now, resp)
    return resp


def _extract_endgame_usage(endgame_data: Optional[Dict[str, Any]], lookup: Dict[str, str]) -> Dict[str, Set[str]]:
    """Extrai mapa canon_char_name -> conjunto de modos onde o personagem apareceu no ciclo atual."""
    usage: Dict[str, Set[str]] = {}
    if not isinstance(endgame_data, dict):
        return usage
    modes = endgame_data.get("modes") or []
    for mode in modes:
        if not isinstance(mode, dict):
            continue
        mode_lbl = str(mode.get("badge") or mode.get("name_pt") or mode.get("id") or "Endgame").strip()
        for team in mode.get("teams") or []:
            if not isinstance(team, dict):
                continue
            members = team.get("members") or team.get("characters") or team.get("avatars") or []
            for m in members:
                raw_name = m.get("name") if isinstance(m, dict) else (m if isinstance(m, str) else "")
                if not raw_name:
                    continue
                ck = _canon_name(raw_name, lookup)
                if ck:
                    usage.setdefault(ck, set()).add(mode_lbl)
    return usage


def _format_scatter_icon_url(raw_url: str) -> str:
    """Normaliza URL de retrato para o Scatter Plot (via proxy WebP 96px quando remoto)."""
    import urllib.parse

    url = str(raw_url or "").strip()
    if not url:
        return ""
    if url.startswith("/assets/") or url.startswith("data:"):
        return url
    if url.startswith("/api/proxy_image"):
        if "w=" not in url:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}w=96&format=webp"
        elif "format=" not in url:
            url = f"{url}&format=webp"
        return url
    if url.startswith("http://") or url.startswith("https://"):
        return f"/api/proxy_image?url={urllib.parse.quote(url, safe='')}&w=96&format=webp"
    return url


def _is_svg_fallback_url(url: str) -> bool:
    u = str(url or "").strip().lower()
    return not u or u.startswith("data:image/svg+xml")


def _build_goals_alignment(
    game_id: str,
    roster: List[Dict[str, Any]],
    endgame_data: Optional[Dict[str, Any]],
    lookup: Dict[str, str],
) -> List[GachaGoalGapAlignment]:
    """Cruza metas salvas do Forecast com lacunas de conta de analyze_account_gaps."""
    try:
        goals = database.get_gacha_goals(game_id) or []
    except Exception:
        return []
    if not goals:
        return []

    gaps_info: Dict[str, Any] = {}
    try:
        gaps_info = analyze_account_gaps(game_id, roster or [], endgame_data)
    except Exception:
        gaps_info = {}

    pull_recs = gaps_info.get("pull_recommendations") or []
    crit_gaps = gaps_info.get("critical_gaps") or []
    elem_cov = gaps_info.get("elemental_coverage") or {}

    rec_by_name: Dict[str, str] = {}
    for rec in pull_recs:
        if isinstance(rec, dict):
            rn = _canon_name(str(rec.get("character") or rec.get("name") or ""), lookup)
            if rn:
                rec_by_name[rn] = str(rec.get("reason") or rec.get("role") or rec.get("priority") or "Recomendado")

    missing_elems: Set[str] = set()
    if isinstance(elem_cov, dict):
        for el_name, info in elem_cov.items():
            cnt = info.get("count", 0) if isinstance(info, dict) else (info if isinstance(info, int) else 1)
            if cnt == 0:
                missing_elems.add(str(el_name).lower().strip())

    # Descobre elemento do alvo via manifesto estático
    manifest_chars = {}
    try:
        from static_data_manager import static_data_manager

        manifest_chars = static_data_manager.get_all_characters(game_id) or []
    except Exception:
        manifest_chars = []
    char_elem_map = {
        _canon_name(str(c.get("name") or ""), lookup): str(c.get("element") or "").lower().strip()
        for c in manifest_chars
        if isinstance(c, dict)
    }

    aligned: List[GachaGoalGapAlignment] = []
    for g in goals:
        gid_val = int(g.get("id") or 0)
        cname = str(g.get("character_name") or "").strip()
        ck = _canon_name(cname, lookup)
        if ck in rec_by_name:
            aligned.append(
                GachaGoalGapAlignment(
                    goal_id=gid_val,
                    character_name=cname,
                    fills_gap=True,
                    reason=f"Cobre lacuna: {rec_by_name[ck][:56]}",
                )
            )
            continue
        el = char_elem_map.get(ck, "")
        if el and el in missing_elems:
            aligned.append(
                GachaGoalGapAlignment(
                    goal_id=gid_val,
                    character_name=cname,
                    fills_gap=True,
                    reason=f"Cobre elemento ausente: {el.upper()}",
                )
            )
            continue
        matched_gap = next(
            (
                str(cg.get("title") or cg.get("label") or "")
                for cg in crit_gaps
                if isinstance(cg, dict) and el and el in str(cg).lower()
            ),
            "",
        )
        if matched_gap:
            aligned.append(
                GachaGoalGapAlignment(
                    goal_id=gid_val,
                    character_name=cname,
                    fills_gap=True,
                    reason=f"Cobre lacuna: {matched_gap[:56]}",
                )
            )
        else:
            aligned.append(
                GachaGoalGapAlignment(
                    goal_id=gid_val,
                    character_name=cname,
                    fills_gap=False,
                    reason="Função já coberta" if gaps_info else "Sem dados de lacunas",
                )
            )
    return aligned


def get_gacha_cross_analysis(
    game_id: str,
    uid: Optional[str] = None,
    roster_override: Optional[List[Dict[str, Any]]] = None,
    use_cache: bool = True,
) -> GachaCrossAnalysisResponse:
    """Cruza histórico de pulls 5★ com notas RV do roster, clears de endgame e lacunas de conta."""
    clean_game = (game_id or "hsr").lower().strip()
    target_uid = str(uid).strip() if uid else database.get_active_uid(clean_game)
    if not target_uid:
        uids = database.list_gacha_uids(clean_game)
        target_uid = uids[0]["uid"] if uids else ""

    cache_key = (clean_game, target_uid)
    now = time.time()
    if use_cache:
        with _CACHE_LOCK:
            cached = _CROSS_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _CACHE_TTL:
                return cached[1]

    roster = roster_override if roster_override is not None else database.get_roster_data(clean_game, uid=target_uid or None)
    if not roster and roster_override is None:
        roster = database.get_roster_data(clean_game)
    endgame_data = database.get_endgame_data(clean_game, uid=target_uid or None)
    if not endgame_data:
        endgame_data = database.get_endgame_data(clean_game)

    lookup = _build_canonical_lookup(clean_game)
    endgame_usage = _extract_endgame_usage(endgame_data, lookup)
    db_icons = _get_db_icons_map(clean_game)
    std_set = get_standard_5stars_set(clean_game)

    roster_by_canon: Dict[str, Dict[str, Any]] = {}
    for ch in roster or []:
        if not isinstance(ch, dict):
            continue
        ck = _canon_name(str(ch.get("name") or ""), lookup)
        if ck:
            roster_by_canon[ck] = ch

    pulls = _fetch_pulls_for_analytics(clean_game, target_uid, "all") if target_uid else []

    # Calcula custo direto vs custo real (somando a derrota de 50/50 imediatamente anterior quando guaranteed)
    pity5_by_cat: Dict[str, int] = {}
    guar_by_cat: Dict[str, bool] = {}
    last_loss_pity_by_cat: Dict[str, int] = {}
    roi_agg: Dict[str, Dict[str, Any]] = {}

    for p in pulls:
        cat = normalize_banner_category(clean_game, p.get("gacha_type", ""), p.get("banner_category", ""))
        rarity = int(p.get("rarity") or 3)
        name = str(p.get("item_name") or "Item").strip()
        item_id = str(p.get("item_id") or "")
        itype = str(p.get("item_type") or "weapon").lower().strip()

        cur_p = pity5_by_cat.get(cat, 0) + 1
        pity5_by_cat[cat] = cur_p

        if rarity != 5:
            continue
        pity5_by_cat[cat] = 0
        ck = _canon_name(name, lookup)
        is_std = normalize_lookup_key(name) in std_set or ck in std_set

        true_cost = cur_p
        if cat in ("character", "collab"):
            if guar_by_cat.get(cat, False):
                true_cost = cur_p + last_loss_pity_by_cat.pop(cat, 0)
                guar_by_cat[cat] = False
            elif is_std:
                guar_by_cat[cat] = True
                last_loss_pity_by_cat[cat] = cur_p
            else:
                guar_by_cat[cat] = False
                last_loss_pity_by_cat.pop(cat, None)

        if itype != "character":
            continue

        entry = roi_agg.setdefault(
            ck,
            {
                "name": name,
                "item_id": item_id,
                "copies": 0,
                "direct_pulls": 0,
                "true_cost_pulls": 0,
                "is_limited": not is_std,
            },
        )
        entry["copies"] += 1
        entry["direct_pulls"] += cur_p
        entry["true_cost_pulls"] += true_cost

    roi_items: List[GachaCharacterRoiItem] = []
    for ck, info in roi_agg.items():
        r_char = roster_by_canon.get(ck) or {}
        rv_score = float(r_char.get("overall_score") or r_char.get("rv_score") or 0.0)
        grade = str(r_char.get("overall_grade") or r_char.get("rv_grade") or "N/A").upper().strip()
        eq_pieces = r_char.get("equipped_pieces")
        rank_str = str(r_char.get("rank_str") or "")
        used_modes = sorted(endgame_usage.get(ck, set()))
        used_eg = bool(used_modes)

        has_build = bool(r_char) and grade not in ("", "N/A", "NONE") and (eq_pieces is None or int(eq_pieces or 0) > 0)
        if not has_build:
            roi_tag = "unbuilt_new"
        elif grade in ("SSS", "SS", "S") and (used_eg or info["true_cost_pulls"] <= 85):
            roi_tag = "gold_carry"
        elif grade in ("SSS", "SS", "S", "A") and (info["true_cost_pulls"] >= 140 or info["copies"] >= 2 or used_eg):
            roi_tag = "heavy_investment"
        else:
            roi_tag = "benched_sink"

        roster_icon = str(r_char.get("icon") or "").strip()
        if not _is_svg_fallback_url(roster_icon):
            raw_icon = roster_icon
        else:
            raw_icon = get_gacha_item_icon(
                clean_game,
                r_char.get("name") or info["name"],
                "character",
                db_icons_map=db_icons,
                item_id=info["item_id"],
                rarity=5,
            )
            if _is_svg_fallback_url(raw_icon):
                raw_icon = get_gacha_item_icon(
                    clean_game,
                    info["name"],
                    "character",
                    db_icons_map=db_icons,
                    item_id=info["item_id"],
                    rarity=5,
                )
        icon_url = _format_scatter_icon_url(raw_icon)
        roi_items.append(
            GachaCharacterRoiItem(
                name=r_char.get("name") or info["name"],
                item_id=info["item_id"],
                icon_url=icon_url,
                copies_pulled=info["copies"],
                direct_pulls=info["direct_pulls"],
                true_cost_pulls=info["true_cost_pulls"],
                current_rank_str=rank_str,
                build_rv_score=round(rv_score, 1),
                build_grade=grade if has_build else "N/A",
                used_in_endgame=used_eg,
                endgame_modes=used_modes,
                roi_tag=roi_tag,
                is_limited=info["is_limited"],
            )
        )

    roi_items.sort(key=lambda x: (-x.true_cost_pulls, x.name.lower()))
    best_deals = sorted(
        [i for i in roi_items if i.build_rv_score > 0 or i.used_in_endgame],
        key=lambda x: (-(x.build_rv_score + (20.0 if x.used_in_endgame else 0.0)) / max(1, x.true_cost_pulls)),
    )[:3]
    costliest = sorted(roi_items, key=lambda x: (-x.true_cost_pulls, x.name.lower()))[:3]

    goals_align = _build_goals_alignment(clean_game, roster or [], endgame_data, lookup)

    resp = GachaCrossAnalysisResponse(
        game_id=clean_game,
        uid=target_uid,
        character_roi=roi_items,
        best_deals=best_deals,
        costliest_pulls=costliest,
        goals_gap_alignment=goals_align,
        has_roster_data=bool(roster),
        has_endgame_data=bool(endgame_data and (endgame_data.get("modes") or [])),
    )

    if use_cache:
        with _CACHE_LOCK:
            _CROSS_CACHE[cache_key] = (now, resp)
    return resp

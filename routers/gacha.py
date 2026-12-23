import asyncio
from fastapi import APIRouter, HTTPException, Request, Response
from typing import Optional

import database
from build_calculator import simulate_gacha_probabilities, calculate_gacha_forecast
from calculators.gacha_math import simulate_gacha_roadmap
from core.offload import run_heavy_simulation
from core.security import is_loopback_request
from schemas.gacha import (
    GachaRequest,
    GachaForecastRequest,
    GachaGoalSaveRequest,
    GachaGoalsListResponse,
    GachaSimulatorDefaultsResponse,
    GachaRoadmapRequest,
    GachaRoadmapResponse,
)
from schemas.gacha_tracker import (
    GachaTrackerOverviewResponse,
    GachaHistoryListResponse,
    GachaSummaryResponse,
    GachaPullsPageResponse,
    GachaCollectionResponse,
    GachaUrlSyncRequest,
    GachaSyncStatusResponse,
    GachaAnalyticsResponse,
    GachaCrossAnalysisResponse,
    ImportGachaRequest,
    ImportGachaResponse,
)
from services.gacha_analytics_service import (
    get_gacha_deep_analytics,
    get_gacha_cross_analysis,
    invalidate_gacha_analytics_cache,
)
from services.gacha_service import (
    get_gacha_characters,
    get_current_banners,
    get_gacha_simulator_defaults,
    get_saved_gacha_goals,
    create_saved_gacha_goal,
)
from services.gacha_tracker_service import (
    calculate_gacha_tracker_stats,
    get_gacha_pulls_history_detailed,
    get_gacha_tracker_summary,
    get_gacha_pulls_paginated_response,
    get_gacha_collection_response,
    start_url_sync,
    get_url_sync_status,
    detect_and_sync_local_cache,
    import_gacha_log_data,
    export_gacha_log_uigf,
    export_gacha_log_csv,
)

router = APIRouter(tags=["Gacha & Banners"])


@router.post("/api/gacha/calculate")
async def calculate_gacha_sim(req: GachaRequest):
    """Roda 10 mil simulações de gacha para calcular a chance de conseguir o alvo."""
    try:
        return await run_heavy_simulation(
            simulate_gacha_probabilities,
            game_id=req.game_id,
            banner_type=req.banner_type or "character",
            current_pity=req.current_pity,
            is_guaranteed=req.is_guaranteed,
            pulls_available=req.pulls_available,
            target_copies=req.target_copies or 1,
            current_copies=req.current_copies or 0,
            current_rank=req.current_rank,
            target_rank=req.target_rank,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/gacha/forecast/calculate")
async def calculate_gacha_forecast_endpoint(req: GachaForecastRequest):
    """Calcula acúmulo futuro de tiros e simula a chance de bater a meta do banner."""
    try:
        return await run_heavy_simulation(
            calculate_gacha_forecast,
            game_id=req.game_id,
            banner_type=req.banner_type or "character",
            character_name=req.character_name or "",
            current_pulls=req.current_pulls or 0,
            current_pity=req.current_pity or 0,
            is_guaranteed=bool(req.is_guaranteed),
            target_rank=req.target_rank if req.target_rank is not None else 0,
            current_rank=req.current_rank if req.current_rank is not None else -1,
            target_days=req.target_days or 21,
            has_daily_pass=bool(req.has_daily_pass),
            has_battle_pass=bool(req.has_battle_pass),
            include_shop_resets=bool(req.include_shop_resets),
            include_events_estimate=bool(req.include_events_estimate),
            include_endgame_resets=bool(req.include_endgame_resets),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/goals", response_model=GachaGoalsListResponse)
@router.get("/api/gacha/goals/{game_id}", response_model=GachaGoalsListResponse)
async def list_gacha_goals(game_id: Optional[str] = "all"):
    """Retorna a lista de metas de banners salvas no banco de dados SQLite com progresso temporal em tempo real."""
    try:
        return await asyncio.to_thread(get_saved_gacha_goals, game_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/gacha/goals")
async def save_gacha_goal_endpoint(req: GachaGoalSaveRequest):
    """Salva uma nova meta de gacha forecast no SQLite com data de criação e data alvo da atualização."""
    try:
        return await asyncio.to_thread(create_saved_gacha_goal, req.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/gacha/goals/{goal_id}")
async def delete_gacha_goal_endpoint(goal_id: int):
    """Exclui uma meta de gacha forecast pelo ID."""
    try:
        success = await asyncio.to_thread(database.delete_gacha_goal, goal_id)
        if not success:
            raise HTTPException(status_code=404, detail="Meta não encontrada.")
        return {"status": "deleted", "goal_id": goal_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/characters/{game_id}")
async def get_gacha_characters_endpoint(game_id: str):
    """Retorna a lista de personagens 5★ (Lendários / Rank S) para o simulador de gacha."""
    try:
        return await get_gacha_characters(game_id)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/defaults/{game_id}", response_model=GachaSimulatorDefaultsResponse)
async def get_gacha_simulator_defaults_endpoint(
    game_id: str, uid: Optional[str] = None, banner_type: Optional[str] = "character"
):
    """
    Retorna os valores padrão do simulador de gacha:
    - Pity atual do jogador no banner relevante (extraído do histórico real no banco de dados).
    - Status do 50/50 ou 75/25 (garantido vs disputa).
    - Personagem ou arma do banner oficial ativo no jogo com arte/imagem do banner.
    - Suporta banner_type: 'character' ou 'weapon'.
    """
    try:
        return await asyncio.to_thread(
            get_gacha_simulator_defaults, game_id=game_id, uid=uid, banner_type=banner_type or "character"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/current-banners")
@router.get("/api/gacha/current-banners/{game_id}")
async def get_current_banners_endpoint(game_id: Optional[str] = None):
    """Retorna os dados dos banners atuais de personagens extraídos do manifesto ou raspados dinamicamente."""
    try:
        return await asyncio.to_thread(get_current_banners, game_id=game_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _sync_current_banners_sync(game_id: Optional[str]):
    from scrapers.scraper_prydwen import PrydwenScraper

    return PrydwenScraper().get_current_banners(game_id=game_id)


@router.post("/api/gacha/current-banners/sync")
async def sync_current_banners_endpoint(game_id: Optional[str] = None):
    """Força a raspagem atualizada dos banners e artes oficiais de personagens no Prydwen."""
    try:
        res = await asyncio.to_thread(_sync_current_banners_sync, game_id)
        return {"status": "success", "message": "Banners atuais sincronizados com sucesso.", "data": res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================================================
# RASTREADOR REAL DE TIROS / GACHA TRACKER (ETAPA 8)
# ==========================================================================


@router.get("/api/gacha/tracker/{game_id}", response_model=GachaTrackerOverviewResponse)
async def get_gacha_tracker_overview(game_id: str, uid: Optional[str] = None):
    """
    Retorna o status exato do histórico oficial de tiros do jogador:
    - Pity Atual em cada banner (Personagem, Arma, Padrão)
    - Status do 50/50 (Garantido vs Disputa)
    - Lista dos últimos 5★ com seus respectivos pities
    - Médias e Taxa de Vitórias no 50/50
    """
    try:
        return await asyncio.to_thread(calculate_gacha_tracker_stats, game_id=game_id, uid=uid)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/tracker/history/{game_id}", response_model=GachaHistoryListResponse)
async def get_gacha_tracker_history(
    game_id: str,
    uid: Optional[str] = None,
    banner_category: Optional[str] = None,
    rarity: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
):
    """
    Retorna o histórico detalhado e paginado de puxadas com ícones oficiais de personagens, bangboos e armas.
    """
    try:
        safe_limit = max(1, min(limit, 500))
        safe_offset = max(0, offset)
        return await asyncio.to_thread(
            get_gacha_pulls_history_detailed,
            game_id=game_id,
            uid=uid,
            banner_category=banner_category,
            rarity=rarity,
            limit=safe_limit,
            offset=safe_offset,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/gacha/tracker/{game_id}/sync-url", response_model=GachaSyncStatusResponse)
async def sync_gacha_tracker_by_url(game_id: str, req: GachaUrlSyncRequest):
    """Sincroniza histórico diretamente da URL oficial da HoYoverse (allowlist anti-SSRF)."""
    try:
        return await asyncio.to_thread(start_url_sync, game_id, req.url, bool(req.incremental))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falha ao iniciar sincronização: {type(e).__name__}")


@router.get("/api/gacha/tracker/{game_id}/sync-status", response_model=GachaSyncStatusResponse)
async def get_gacha_tracker_sync_status(game_id: str):
    """Retorna progresso ao vivo da sincronização por URL oficial."""
    return await asyncio.to_thread(get_url_sync_status, game_id)


@router.post("/api/gacha/tracker/{game_id}/detect-local-url", response_model=GachaSyncStatusResponse)
async def detect_local_gacha_url_endpoint(game_id: str, request: Request, incremental: bool = True):
    """Detecta cache web local (somente leitura) apenas quando acessado via loopback (127.0.0.1 / ::1)."""
    client_host = (request.client.host if request.client else "").strip().lower()
    if client_host not in ("127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost"):
        raise HTTPException(
            status_code=403,
            detail="Auto-detecção local restrita ao computador local (loopback).",
        )
    if not is_loopback_request(request):
        raise HTTPException(status_code=403, detail="Auto-detecção local restrita ao loopback.")
    try:
        return await asyncio.to_thread(detect_and_sync_local_cache, game_id, incremental)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falha na auto-detecção local: {type(e).__name__}")


@router.get("/api/gacha/tracker/{game_id}/summary", response_model=GachaSummaryResponse)
async def get_gacha_tracker_summary_endpoint(game_id: str, uid: Optional[str] = None):
    """Retorna dashboard completo (KPIs, banners, streaks 50/50, percentis, histograma, timeline)."""
    try:
        return await asyncio.to_thread(get_gacha_tracker_summary, game_id=game_id, uid=uid)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/tracker/{game_id}/pulls", response_model=GachaPullsPageResponse)
async def get_gacha_tracker_pulls_endpoint(
    game_id: str,
    uid: Optional[str] = None,
    gacha_type: Optional[str] = None,
    banner_category: Optional[str] = None,
    rarities: Optional[str] = None,
    item_type: Optional[str] = None,
    outcome: Optional[str] = None,
    pity_band: Optional[str] = None,
    q: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 50,
):
    """Retorna histórico paginado no SQLite (3★/4★/5★) com icon_url e splash_url do catálogo."""
    try:
        return await asyncio.to_thread(
            get_gacha_pulls_paginated_response,
            game_id=game_id,
            uid=uid,
            gacha_type=gacha_type,
            banner_category=banner_category,
            rarities=rarities,
            item_type=item_type,
            outcome=outcome,
            pity_band=pity_band,
            q=q,
            sort=sort,
            page=page,
            page_size=page_size,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/tracker/{game_id}/collection", response_model=GachaCollectionResponse)
async def get_gacha_tracker_collection_endpoint(
    game_id: str,
    uid: Optional[str] = None,
    rarities: Optional[str] = None,
    item_type: Optional[str] = None,
    q: Optional[str] = None,
):
    """Retorna contagem agregada de cópias obtidas no histórico (3★/4★/5★ e Bangboos)."""
    try:
        return await asyncio.to_thread(
            get_gacha_collection_response,
            game_id=game_id,
            uid=uid,
            rarities=rarities,
            item_type=item_type,
            q=q,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/gacha/tracker/import", response_model=ImportGachaResponse)
@router.post("/api/gacha/tracker/import/{game_id}", response_model=ImportGachaResponse)
async def import_gacha_tracker_endpoint(req: ImportGachaRequest, game_id: Optional[str] = "all"):
    """
    Importa dados de histórico de tiros nos formatos UIGF v4/v3/v2, SRGF, Paimon.moe, StarDB, RNG.moe ou CSV.
    """
    try:
        raw_payload = req.raw_data if req.raw_data is not None else req.pulls_list
        return await asyncio.to_thread(
            import_gacha_log_data,
            game_id=game_id or "all",
            raw_data=raw_payload,
            uid=req.uid,
            csv_text=req.csv_text,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/tracker/export/{game_id}")
async def export_gacha_tracker_endpoint(game_id: str, uid: Optional[str] = None, format: str = "uigf2"):
    """
    Exporta o histórico de tiros em UIGF v2.4 (padrão), UIGF v4.0, SRGF v1.0 ou CSV.
    """
    try:
        fmt_clean = (format or "uigf2").lower().strip()
        if fmt_clean == "csv":
            csv_body = await asyncio.to_thread(export_gacha_log_csv, game_id=game_id, uid=uid)
            filename = f"gacha_{game_id}_{uid or 'export'}.csv"
            return Response(
                content=csv_body,
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        return await asyncio.to_thread(export_gacha_log_uigf, game_id=game_id, uid=uid, fmt=fmt_clean)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/gacha/simulate-roadmap", response_model=GachaRoadmapResponse)
async def simulate_gacha_roadmap_endpoint(req: GachaRoadmapRequest):
    """Simula uma fila sequencial de 2 a 4 alvos propagando pity, garantido, renda e cashback."""
    try:
        return await run_heavy_simulation(
            simulate_gacha_roadmap,
            game_id=req.game_id,
            initial_pulls=req.initial_pulls,
            targets=[t.model_dump() for t in req.targets],
            char_pity=req.char_pity,
            char_guaranteed=req.char_guaranteed,
            weapon_pity=req.weapon_pity,
            weapon_guaranteed=req.weapon_guaranteed,
            monthly_income_pulls=req.monthly_income_pulls,
            include_cashback=req.include_cashback,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/tracker/{game_id}/analytics", response_model=GachaAnalyticsResponse)
async def get_gacha_tracker_analytics_endpoint(
    game_id: str,
    uid: Optional[str] = None,
    gacha_type: str = "all",
    year: Optional[int] = None,
):
    """Retorna telemetria profunda (pity timeline, radar, sabotadores 50/50, heatmap, cashback, 4★, Hall da Fama)."""
    try:
        return await asyncio.to_thread(
            get_gacha_deep_analytics,
            game_id=game_id,
            uid=uid,
            gacha_type=gacha_type,
            year=year,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/gacha/tracker/{game_id}/cross-analysis", response_model=GachaCrossAnalysisResponse)
async def get_gacha_tracker_cross_analysis_endpoint(game_id: str, uid: Optional[str] = None):
    """Cruza histórico de pulls com notas RV do roster, clears de endgame e lacunas da conta."""
    try:
        from services.roster_service import get_roster

        roster = None
        try:
            roster = await get_roster(game_id)
        except Exception:
            roster = None
        return await asyncio.to_thread(
            get_gacha_cross_analysis, game_id=game_id, uid=uid, roster_override=roster
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/gacha/tracker/{game_id}")
async def clear_gacha_tracker_endpoint(game_id: str, uid: Optional[str] = None, banner_category: Optional[str] = None):
    """
    Exclui o histórico de puxadas para o jogo e UID selecionados.
    """
    try:
        deleted = await asyncio.to_thread(
            database.delete_gacha_pulls, game_id=game_id, uid=uid, banner_category=banner_category
        )
        invalidate_gacha_analytics_cache(game_id)
        return {
            "status": "success",
            "game_id": game_id,
            "deleted_pulls": deleted,
            "message": f"{deleted} puxadas foram removidas do histórico com sucesso.",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

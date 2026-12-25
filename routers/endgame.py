import asyncio
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
import database
from calculators.action_value import simulate_hsr_action_value
from schemas.endgame_analytics import (
    ActionValueSimRequest,
    ActionValueSimResponse,
    EndgameAnalyticsResponse,
)
from core.offload import run_off_loop
from services.endgame_service import get_endgame, get_endgame_analytics, get_unified_reset_radar
from services.roster_service import get_roster
from services.team_matcher_service import match_endgame_teams
from schemas.team_matcher import EndgameResetRadarResponse, EndgameResponse, EndgameTeamMatchResponse

router = APIRouter(tags=["Endgame"])


@router.get("/api/endgame/reset-radar", response_model=EndgameResetRadarResponse)
async def get_endgame_reset_radar_endpoint(lang: str = Query("pt", description="Language ('pt' or 'en')")):
    """Retorna o Radar Unificado de Resets (7 modos de endgame ordenados por urgência + Diário/Semanal)."""
    try:
        return await get_unified_reset_radar(lang=lang)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/endgame/hsr/simulate-av", response_model=ActionValueSimResponse)
async def simulate_hsr_av_endpoint(payload: ActionValueSimRequest):
    """Simula a linha do tempo de Action Value e breakpoints de VEL para Honkai: Star Rail."""
    try:
        raw_chars = [c.model_dump() for c in payload.characters]
        return await asyncio.to_thread(
            simulate_hsr_action_value,
            raw_chars,
            payload.cycles,
            payload.lang,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/endgame/{game_id}/analytics", response_model=EndgameAnalyticsResponse)
async def get_endgame_analytics_endpoint(
    game_id: str,
    mode_id: str = Query("all", description="Filtro por modo ('all' ou ID específico)"),
    limit: int = Query(30, ge=1, le=200, description="Itens de histórico por página"),
    offset: int = Query(0, ge=0, description="Offset para paginação do histórico"),
    lang: str = Query("pt", description="Language ('pt' or 'en')"),
):
    """Retorna histórico de ciclos, diff, Cost/RV por lado, MVPs, núcleos, banco de reservas e chefes."""
    try:
        return await run_off_loop(
            get_endgame_analytics,
            game_id=game_id,
            mode_id=mode_id,
            limit=limit,
            offset=offset,
            lang=lang,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/endgame/{game_id}", response_model=EndgameResponse)
async def get_endgame_endpoint(game_id: str, lang: str = Query("pt", description="Language ('pt' or 'en')")):
    """Retorna os dados estruturados de Endgame (MoC, Ficção Pura, Sombra, Abismo, Teatro, Shiyu) de um jogo."""
    try:
        return await get_endgame(game_id, lang=lang)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/endgame/team-match/{game_id}", response_model=EndgameTeamMatchResponse)
async def get_endgame_team_match_endpoint(
    game_id: str,
    uid: Optional[str] = Query(None, description="UID da conta do jogador"),
    mode: Optional[str] = Query(None, description="Filtro por modo de jogo (MoC, PF, AS, Abismo, Shiyu)"),
    min_match: Optional[float] = Query(0.0, description="Percentual mínimo de compatibilidade (0 a 100)"),
    lang: str = Query("pt", description="Language ('pt' or 'en')"),
):
    """
    Cruza composições líderes de endgame do metagame com os personagens reais do jogador.
    Calcula percentual de compatibilidade e recomenda substitutos funcionais disponíveis no próprio roster.
    """
    try:
        # A nota das peças só existe no roster enriquecido, que é o da conta ativa
        active = game_id in ("hsr", "genshin", "zzz") and (not uid or uid == database.get_active_uid(game_id))
        return await asyncio.to_thread(
            match_endgame_teams,
            roster=await get_roster(game_id) if active else None,
            game_id=game_id,
            uid=uid,
            mode=mode,
            min_match=min_match or 0.0,
            lang=lang,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

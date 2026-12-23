import asyncio
import traceback
from fastapi import APIRouter, Body, HTTPException

import database
from core.config import validate_game_id
from core.offload import run_off_loop
from schemas.history import CreateSnapshotRequest, CreateSnapshotResponse, SnapshotCharactersResponse
from services import history_service

router = APIRouter(tags=["Account History & Evolution"])


def _get_account_history_sync(game_id: str, limit: int, offset: int):
    history = database.get_account_history(game_id=game_id, limit=limit, offset=offset)
    total_count = database.get_account_history_count(game_id=game_id)
    return {
        "game_id": game_id,
        "history": history,
        "limit": limit,
        "offset": offset,
        "total_count": total_count,
    }


@router.get("/api/history/{game_id}")
async def get_account_history_endpoint(game_id: str, limit: int = 50, offset: int = 0):
    """Retorna a timeline de evolução da conta com métricas salvas em snapshots com paginação."""
    try:
        limit = max(1, min(limit, 100))
        offset = max(0, offset)
        return await asyncio.to_thread(_get_account_history_sync, game_id, limit, offset)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/history/{game_id}/snapshots/{snapshot_id}", response_model=SnapshotCharactersResponse)
async def get_snapshot_characters_endpoint(game_id: str, snapshot_id: int):
    """Lista os personagens de um snapshot, carregados só quando o card é aberto."""
    clean_game = validate_game_id(game_id)
    characters = await asyncio.to_thread(database.get_snapshot_characters, clean_game, snapshot_id)
    if characters is None:
        raise HTTPException(status_code=404, detail="Snapshot não encontrado.")
    return SnapshotCharactersResponse(game_id=clean_game, snapshot_id=snapshot_id, characters=characters)


@router.post("/api/history/{game_id}/snapshot", response_model=CreateSnapshotResponse)
async def create_snapshot_endpoint(
    game_id: str,
    payload: CreateSnapshotRequest = Body(default_factory=CreateSnapshotRequest),
):
    """Cria um novo snapshot manual de evolução da conta para o jogo informado."""
    try:
        res = await run_off_loop(
            history_service.create_manual_snapshot,
            game_id=game_id,
            refresh_from_hoyolab=payload.refresh_from_hoyolab,
        )
        return CreateSnapshotResponse(**res)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/history/{game_id}/compare/{snap_id_a}/{snap_id_b}")
async def compare_snapshots_endpoint(game_id: str, snap_id_a: int, snap_id_b: int):
    """Retorna a comparação rica entre quaisquer dois snapshots selecionados pelo usuário."""
    try:
        res = await asyncio.to_thread(
            database.compare_two_snapshots, game_id=game_id, snap_id_a=snap_id_a, snap_id_b=snap_id_b
        )
        if not res:
            raise HTTPException(status_code=404, detail="Um ou ambos os snapshots selecionados não foram encontrados.")
        return res
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

from fastapi import APIRouter

from schemas.updater import UpdaterCheckResponse, UpdaterStatusResponse
import updater as updater_core

router = APIRouter(prefix="/api/updater", tags=["Auto-Updater"])


@router.get("/check", response_model=UpdaterCheckResponse)
async def check_github_release_update():
    """Verifica de forma assíncrona se há nova versão disponível no GitHub Releases."""
    return await updater_core.check_for_updates()


@router.post("/start", response_model=UpdaterStatusResponse)
async def start_github_release_update():
    """Instala a última release oficial no Windows (.exe) ou orienta no modo dev. Ignora qualquer corpo enviado."""
    return await updater_core.start_update_process()


@router.get("/status", response_model=UpdaterStatusResponse)
async def get_github_release_update_status():
    """Retorna o estágio e o progresso (0.0 a 1.0) da atualização em andamento."""
    return updater_core.get_updater_status()

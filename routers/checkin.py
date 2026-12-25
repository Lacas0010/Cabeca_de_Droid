import asyncio
from fastapi import APIRouter, HTTPException

import database
from core.config import get_config
from core.offload import run_off_loop
from notifications import notifier
from services.checkin_service import get_realtime_notes, perform_auto_checkin

router = APIRouter(tags=["Checkin, Notes & Morning Briefing"])


@router.get("/api/notes")
async def get_notes():
    """Notas diárias (resina, energia, diárias) do HoYoLAB, com cache de poucos minutos e energia projetada."""
    return await asyncio.to_thread(get_realtime_notes, wait=False)


@router.post("/api/checkin/run")
async def run_manual_checkin():
    """Roda o check-in manual na HoYoLAB e retorna o resultado."""
    logs = await run_off_loop(perform_auto_checkin)
    return {"status": "completed", "logs": logs}


@router.get("/api/checkin/today")
async def get_checkin_today():
    """Retorna os logs de check-in efetuados hoje."""
    try:
        return await asyncio.to_thread(database.get_today_checkin_logs)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/briefing/today")
async def get_today_morning_briefing(lang: str = "pt"):
    """Retorna o resumo diário dos 3 jogos."""
    try:
        config = await asyncio.to_thread(get_config)
        return await asyncio.to_thread(notifier.generate_morning_briefing, config, lang=lang or "pt")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/briefing/send-now")
async def send_morning_briefing_now():
    """Envia manualmente o Morning Briefing para os webhooks ativos (Discord / Telegram)."""
    try:
        config = await asyncio.to_thread(get_config)
        return await asyncio.to_thread(notifier.send_morning_briefing, config)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

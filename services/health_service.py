"""Saúde do servidor para monitor externo: banco acessível e idade do último sync."""

import sqlite3
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

import database

SYNC_STALE_HOURS = 36


def _age_hours(iso: Optional[str], now: datetime) -> Optional[float]:
    if not iso:
        return None
    return round(max(0.0, (now - datetime.fromisoformat(iso)).total_seconds()) / 3600, 1)


def get_health(now: Optional[datetime] = None) -> Tuple[int, Dict[str, Any]]:
    """Retorna (status HTTP, corpo). Só o banco fora do ar vira 503; sync velho ou com falha vira `degraded`."""
    current = now or datetime.now()
    try:
        runs = database.get_sync_runs()
    except (sqlite3.Error, OSError):
        return 503, {"status": "error", "database": "error", "sync": {}}

    sync: Dict[str, Any] = {}
    for game_id in ("hsr", "genshin", "zzz"):
        run = runs.get(game_id)
        age = _age_hours(run["last_success_at"], current) if run else None
        sync[game_id] = {
            "result": run["result"] if run else None,
            "last_run_age_hours": _age_hours(run["finished_at"], current) if run else None,
            "last_success_age_hours": age,
            "stale": age is None or age > SYNC_STALE_HOURS,
        }
    healthy = all(s["result"] == "SUCCESS" and not s["stale"] for s in sync.values())
    return 200, {"status": "ok" if healthy else "degraded", "database": "ok", "sync": sync}

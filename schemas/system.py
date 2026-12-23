from typing import Dict, Optional

from pydantic import BaseModel, Field


class BrowserClientSignal(BaseModel):
    """Identificador efêmero da aba/janela do navegador conectada localmente."""

    client_id: str = Field(..., min_length=1, max_length=128)


class GameSyncHealth(BaseModel):
    """Situação do último sync de um jogo."""

    result: Optional[str] = None
    last_run_age_hours: Optional[float] = None
    last_success_age_hours: Optional[float] = None
    stale: bool


class HealthResponse(BaseModel):
    """Resposta de /healthz; não traz UID, conta nem credencial."""

    status: str
    database: str
    sync: Dict[str, GameSyncHealth] = Field(default_factory=dict)

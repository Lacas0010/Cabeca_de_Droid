"""Contratos Pydantic v2 para Analytics de Endgame, Histórico de Ciclos e Speed Tuning AV (HSR)."""

from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class EndgameCyclePoint(BaseModel):
    """Registro histórico de um ciclo/temporada de um modo endgame."""

    schedule_id: str = Field(..., description="Identificador único da temporada/ciclo")
    mode_id: str = Field(..., description="ID do modo (moc, pure_fiction, spiral_abyss, etc.)")
    season_name: str = Field("", description="Nome do estágio/temporada")
    start_time: Optional[str] = Field(None, description="Início da temporada em ISO-8601 UTC")
    end_time: Optional[str] = Field(None, description="Fim da temporada em ISO-8601 UTC")
    stars: Optional[int] = None
    max_stars: Optional[int] = None
    cycles: Optional[int] = None
    score: Optional[int] = None
    av: Optional[int] = None
    clear_time_sec: Optional[int] = None
    battles: Optional[int] = None
    wins: Optional[int] = None
    no_reset_rate: Optional[float] = Field(None, description="vitórias / batalhas * 100 quando disponível")
    team_cost_avg: Optional[float] = None
    synced_at: str = ""


class EndgameCycleDiff(BaseModel):
    """Comparação direta entre Ciclo Atual e Ciclo Anterior do mesmo modo."""

    mode_id: str
    current_schedule_id: str
    previous_schedule_id: Optional[str] = None
    has_previous: bool = False
    delta_stars: Optional[int] = None
    delta_cycles: Optional[int] = None
    delta_score: Optional[int] = None
    delta_av: Optional[int] = None
    delta_clear_time_sec: Optional[int] = None
    teams_changed: int = 0
    new_characters: List[str] = Field(default_factory=list)
    dropped_characters: List[str] = Field(default_factory=list)


class EndgameSideCharTelemetry(BaseModel):
    """Telemetria de build e custo de um personagem escalado no clear."""

    name: str
    id: str = ""
    icon_url: str = ""
    element: str = ""
    rarity: int = 5
    rank_str: str = ""
    level: int = 80
    rv_score: float = 0.0
    rv_grade: str = "N/A"
    weapon_name: str = ""
    weapon_icon_url: str = ""
    weapon_rarity: int = 4
    weapon_rank: int = 1
    cost_contribution: int = 0


class EndgameSideTelemetry(BaseModel):
    """Métricas de Cost e RV de um lado/câmara do ciclo atual."""

    mode_id: str
    side_name: str
    team_cost: int = 0
    avg_rv_score: float = 0.0
    avg_rv_grade: str = "N/A"
    cycles: Optional[int] = None
    score: Optional[int] = None
    av: Optional[int] = None
    clear_time_sec: Optional[int] = None
    boss_name: Optional[str] = None
    boss_icon_url: str = ""
    characters: List[EndgameSideCharTelemetry] = Field(default_factory=list)


class EndgameMvpItem(BaseModel):
    """Ranking de personagem mais escalado nos ciclos arquivados."""

    name: str
    id: str = ""
    icon_url: str = ""
    element: str = ""
    rarity: int = 5
    rank_str: str = ""
    appearances: int = 0
    usage_rate_pct: float = 0.0
    modes: List[str] = Field(default_factory=list)
    avg_cycles: Optional[float] = None
    avg_score: Optional[float] = None
    avg_av: Optional[float] = None
    rv_score: float = 0.0
    rv_grade: str = "N/A"


class EndgameSynergyCoreMember(BaseModel):
    name: str
    icon_url: str = ""
    element: str = ""


class EndgameSynergyCore(BaseModel):
    """Dupla ou trio frequente nos clears salvos."""

    size: int = 2
    members: List[EndgameSynergyCoreMember] = Field(default_factory=list)
    appearances: int = 0
    avg_cycles: Optional[float] = None
    avg_score: Optional[float] = None
    avg_av: Optional[float] = None


class EndgameBenchedItem(BaseModel):
    """Personagem 5★/Rank S forte ou caro no gacha fora dos clears recentes."""

    name: str
    id: str = ""
    icon_url: str = ""
    element: str = ""
    rank_str: str = ""
    level: int = 1
    rv_score: float = 0.0
    rv_grade: str = "N/A"
    true_cost_pulls: int = 0
    reason: str = ""


class EndgameBossHistoryItem(BaseModel):
    """Agregação de chefes enfrentados ao longo dos ciclos salvos."""

    name: str
    icon_url: str = ""
    appearances: int = 0
    modes: List[str] = Field(default_factory=list)
    avg_cycles: Optional[float] = None
    avg_score: Optional[float] = None
    avg_av: Optional[float] = None


class EndgameAnalyticsSummary(BaseModel):
    """KPIs consolidados da sub-aba Analytics & MVPs."""

    current_stars: int = 0
    current_max_stars: int = 0
    avg_team_cost: float = 0.0
    avg_rv_score: float = 0.0
    avg_rv_grade: str = "N/A"
    archived_cycles: int = 0
    no_reset_rate: Optional[float] = None
    total_sides_analyzed: int = 0


class EndgameAnalyticsResponse(BaseModel):
    """Resposta completa de GET /api/endgame/{game_id}/analytics."""

    status: str = "success"
    game_id: str
    uid: str = ""
    mode_filter: str = "all"
    total_history_records: int = 0
    limit: int = 30
    offset: int = 0
    summary: EndgameAnalyticsSummary = Field(default_factory=EndgameAnalyticsSummary)
    cycle_timeline: List[EndgameCyclePoint] = Field(default_factory=list)
    cycle_diff: Optional[EndgameCycleDiff] = None
    side_telemetry: List[EndgameSideTelemetry] = Field(default_factory=list)
    character_usage: List[EndgameMvpItem] = Field(default_factory=list)
    synergy_cores: List[EndgameSynergyCore] = Field(default_factory=list)
    benched_report: List[EndgameBenchedItem] = Field(default_factory=list)
    boss_history: List[EndgameBossHistoryItem] = Field(default_factory=list)
    has_gacha_data: bool = False


class ActionValueCharInput(BaseModel):
    """Entrada de um personagem para simulação de Action Value (HSR)."""

    name: str = Field(..., min_length=1, max_length=80)
    base_spd: float = Field(..., ge=1.0, le=500.0, description="VEL base do personagem, sem peças nem buffs")
    icon_url: str = ""
    vonwacq: bool = False
    eagle_4pc: bool = False
    ddd_level: int = Field(0, ge=0, le=5, description="0 = desativado, 1..5 = sobreposição S1..S5")
    spd_buff_pct: float = Field(0.0, ge=-50.0, le=300.0)
    spd_buff_flat: float = Field(0.0, ge=-50.0, le=300.0, description="VEL de botas, subs e buffs fixos")
    ult_every: int = Field(3, ge=1, le=6)
    ult_on_action_1: bool = False


class ActionValueSimRequest(BaseModel):
    """Payload de POST /api/endgame/hsr/simulate-av."""

    characters: List[ActionValueCharInput] = Field(..., min_length=1, max_length=4)
    cycles: int = Field(1, ge=0, le=2)
    lang: str = "pt"


class ActionValueEvent(BaseModel):
    actor: str
    actor_index: int
    icon_url: str = ""
    action_index: int
    av_timestamp: float
    cycle_number: int
    av_remaining_in_cycle: float
    triggered_ult: bool = False
    advance_tags: List[str] = Field(default_factory=list)


class ActionValueCharSummary(BaseModel):
    actor: str
    actor_index: int
    icon_url: str = ""
    base_spd: float
    effective_spd: float
    base_av: float
    actions_cycle_0: int = 0
    actions_cycle_1: int = 0
    actions_cycle_2: int = 0
    total_actions: int = 0
    needed_spd_delta: Optional[float] = None
    next_target_action: Optional[int] = None
    next_target_cycle: Optional[int] = None
    breakpoint_alert: str = ""


class ActionValueSimResponse(BaseModel):
    cycles: int
    max_av: float
    cycle_boundaries: List[dict] = Field(default_factory=list)
    timeline: List[ActionValueEvent] = Field(default_factory=list)
    characters: List[ActionValueCharSummary] = Field(default_factory=list)
    alerts: List[str] = Field(default_factory=list)

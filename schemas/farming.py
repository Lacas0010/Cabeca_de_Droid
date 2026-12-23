from typing import List, Optional

from pydantic import BaseModel, Field


class FarmOrderToggleRequest(BaseModel):
    game_id: str = Field(description="Identificador do jogo ('genshin', 'hsr' ou 'zzz') da tarefa")
    task_id: str = Field(description="Chave única que identifica o card de farm/domínio")
    completed: bool = Field(default=True, description="Estado de conclusão da tarefa para a data de hoje")


class FarmOrderSendNotificationRequest(BaseModel):
    game_id: str = Field(description="Identificador do jogo cujo resumo de farm do dia deve ser despachado")


class MaterialsCalculateRequest(BaseModel):
    game_id: str = Field(description="Identificador do jogo ('genshin', 'hsr' ou 'zzz')")
    char_name: str = Field(description="Nome do personagem selecionado para a projeção de materiais")
    current_level: int = Field(description="Nível atual do personagem")
    target_level: int = Field(description="Nível alvo desejado para a ascensão")


class FarmBeneficiary(BaseModel):
    name: str = Field(description="Personagem que usa o drop deste domínio")
    icon: str = Field(default="", description="URL do retrato")
    grade: str = Field(default="", description="Nota atual da build; vazia quando não há nota")
    runs_needed: int = Field(default=0, description="Corridas estimadas até fechar o que falta a este personagem")


class FarmDomain(BaseModel):
    task_id: str = Field(default="", description="Chave da linha em daily_farm_tasks_completed, igual em PT e EN")
    completed: bool = Field(default=False, description="Marcado como feito hoje; volta a falso no reset diário")
    kind: str = Field(description="'talent', 'boss' ou 'relic'")
    title: str = Field(description="Local onde a energia é gasta")
    material: str = Field(default="", description="Material ou conjunto que cai no domínio")
    open_today: bool = Field(default=True, description="Se o domínio está aberto hoje")
    cost_per_run: int = Field(description="Energia por corrida")
    runs: int = Field(default=0, description="Corridas que cabem na energia de agora")
    runs_needed: int = Field(default=0, description="Corridas estimadas, pelo drop médio, até fechar o que falta a todos")
    beneficiaries: List[FarmBeneficiary] = Field(default_factory=list)


class FarmEnergy(BaseModel):
    current: int
    max: int
    name: str


class FarmDomainPlan(BaseModel):
    energy: Optional[FarmEnergy] = Field(default=None, description="Ausente quando a HoYoLAB não sincronizou energia")
    leftover: int = Field(default=0, description="Energia que sobra depois das corridas sugeridas")
    domains: List[FarmDomain] = Field(default_factory=list)


class FarmFocus(BaseModel):
    source: str = Field(description="'endgame', 'custom' ou 'all'")
    names: List[str] = Field(default_factory=list)

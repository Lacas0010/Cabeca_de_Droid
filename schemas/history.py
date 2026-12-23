from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CreateSnapshotRequest(BaseModel):
    refresh_from_hoyolab: bool = Field(
        default=True,
        description="Se verdadeiro e houver cookies configurados, atualiza o roster na HoYoLAB antes de gravar o snapshot.",
    )


class CreateSnapshotResponse(BaseModel):
    success: bool
    game_id: str
    snapshot_id: Optional[int] = None
    refreshed_from_hoyolab: bool = False
    message: str


class SnapshotCharacter(BaseModel):
    id: str = ""
    name: str = ""
    icon: Optional[str] = None
    level: int = 1
    rarity: int = 4
    rank_str: str = ""
    score: float = 0.0
    grade: str = ""


class SnapshotCharactersResponse(BaseModel):
    game_id: str
    snapshot_id: int
    characters: List[SnapshotCharacter] = Field(default_factory=list)


class GlobalSyncResponse(BaseModel):
    success: bool
    results: Dict[str, Any] = Field(default_factory=dict)
    message: str

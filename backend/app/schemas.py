import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["num", "op", "grid", "daily"]
Period = Literal["day", "week", "all"]


class PlayerCreated(BaseModel):
    player_id: uuid.UUID
    token: str


class ModeProgress(BaseModel):
    level: int
    best: int


class PlayerOut(BaseModel):
    player_id: uuid.UUID
    nickname: str | None
    country: str | None
    streak: int
    progress: dict[str, ModeProgress]


class PlayerUpdate(BaseModel):
    nickname: str | None = Field(default=None, min_length=2, max_length=24, pattern=r"^[\w .-]+$")
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")


class RoundRequest(BaseModel):
    mode: Mode


class RoundOut(BaseModel):
    id: uuid.UUID
    mode: Mode
    level: int
    payload: str = Field(description="Digits to remember, or grid cells as '3,7,1'")
    show_ms: int
    hold_ms: int
    has_steps: bool


class StepsOut(BaseModel):
    steps: list[str]


class AnswerIn(BaseModel):
    answer: str = Field(max_length=64)


class AnswerOut(BaseModel):
    correct: bool
    expected: str
    next_level: int | None = None
    best: int | None = None
    streak: int
    daily_done: bool | None = None


class DailyOut(BaseModel):
    date: date
    results: list[bool]
    done: bool
    score: int


class LeaderRow(BaseModel):
    rank: int
    name: str
    country: str | None
    value: int
    me: bool


class LeaderboardOut(BaseModel):
    mode: Mode
    period: Period
    rows: list[LeaderRow]

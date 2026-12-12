import uuid
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Player(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    token_hash: str = Field(index=True, unique=True)
    nickname: str | None = Field(default=None, max_length=24)
    country: str | None = Field(default=None, max_length=2)
    created_at: datetime = Field(default_factory=utcnow)
    last_played: date | None = None
    streak: int = 0


class Progress(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("player_id", "mode"),)

    id: int | None = Field(default=None, primary_key=True)
    player_id: uuid.UUID = Field(foreign_key="player.id", index=True)
    mode: str
    level: int
    fails: int = 0
    best: int = 0


class Round(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    player_id: uuid.UUID = Field(foreign_key="player.id", index=True)
    mode: str = Field(index=True)  # num | op | grid | daily
    level: int
    payload: str  # what the player memorises: digits, or cell indexes "3,7,1"
    steps: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    answer: str
    show_ms: int
    hold_ms: int = 0
    issued_at: datetime = Field(default_factory=utcnow)
    answered_at: datetime | None = None
    given: str | None = None
    correct: bool | None = None
    daily_date: date | None = Field(default=None, index=True)

"""FastAPI dependencies: shared objects and per-request services."""

from fastapi import Depends, Header, HTTPException, status
from sqlmodel import Session

from .auth import TokenAuth
from .config import settings
from .db import get_session
from .game import GameCatalog
from .models import Player
from .services import Clock, LeaderboardService, PlayerService, RoundService, Streak

catalog = GameCatalog(hold_ms=settings.hold_ms, daily_max_rounds=settings.daily_max_rounds)
clock = Clock()
streak = Streak(clock)


def player_service(session: Session = Depends(get_session)) -> PlayerService:
    return PlayerService(session, catalog, streak)


def round_service(session: Session = Depends(get_session)) -> RoundService:
    return RoundService(session, catalog, settings, clock, streak)


def leaderboard_service(session: Session = Depends(get_session)) -> LeaderboardService:
    return LeaderboardService(session, clock)


def current_player(authorization: str = Header(default=""),
                   players: PlayerService = Depends(player_service)) -> Player:
    token = TokenAuth.parse_header(authorization)
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    player = players.by_token_hash(TokenAuth.hash(token))
    if player is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown token")
    return player

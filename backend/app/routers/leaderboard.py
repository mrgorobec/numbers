from fastapi import APIRouter, Depends, Query

from ..deps import current_player, leaderboard_service
from ..models import Player
from ..schemas import LeaderboardOut, LeaderRow, Mode, Period
from ..services import LeaderboardService

router = APIRouter(tags=["leaderboard"])


@router.get("/leaderboard", response_model=LeaderboardOut)
def leaderboard(
    mode: Mode = "op",
    period: Period = "day",
    limit: int = Query(default=20, ge=1, le=100),
    player: Player = Depends(current_player),
    board: LeaderboardService = Depends(leaderboard_service),
):
    """Practice modes: highest level answered correctly in the period.
    Daily: correct rounds in today's challenge (period is ignored)."""
    if mode == "daily":
        period = "day"
    rows = [LeaderRow(rank=e.rank, name=e.name, country=e.country, value=e.value, me=e.player_id == player.id)
            for e in board.top(mode, period, limit)]
    return LeaderboardOut(mode=mode, period=period, rows=rows)

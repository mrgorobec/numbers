from fastapi import APIRouter, Depends, status

from ..auth import TokenAuth
from ..deps import current_player, player_service
from ..models import Player
from ..schemas import ModeProgress, PlayerCreated, PlayerOut, PlayerUpdate
from ..services import PlayerService

router = APIRouter(prefix="/players", tags=["players"])


def _out(players: PlayerService, player: Player) -> PlayerOut:
    progress = {m: ModeProgress(level=lv, best=best) for m, (lv, best) in players.progress(player).items()}
    return PlayerOut(player_id=player.id, nickname=player.nickname, country=player.country,
                     streak=players.streak.live(player), progress=progress)


@router.post("", response_model=PlayerCreated, status_code=status.HTTP_201_CREATED)
def create_player(players: PlayerService = Depends(player_service)):
    """Anonymous player. The client keeps the token and sends it as `Authorization: Bearer <token>`."""
    token, token_hash = TokenAuth.issue()
    player = players.create(token_hash)
    return PlayerCreated(player_id=player.id, token=token)


@router.get("/me", response_model=PlayerOut)
def me(player: Player = Depends(current_player), players: PlayerService = Depends(player_service)):
    return _out(players, player)


@router.patch("/me", response_model=PlayerOut)
def update_me(body: PlayerUpdate, player: Player = Depends(current_player),
              players: PlayerService = Depends(player_service)):
    return _out(players, players.update(player, **body.model_dump(exclude_unset=True)))

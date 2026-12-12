import uuid
from dataclasses import asdict

from fastapi import APIRouter, Depends, status

from ..deps import current_player, round_service
from ..models import Player, Round
from ..schemas import AnswerIn, AnswerOut, DailyOut, RoundOut, RoundRequest, StepsOut
from ..services import RoundService

router = APIRouter(tags=["rounds"])


def _round_out(rnd: Round) -> RoundOut:
    return RoundOut(id=rnd.id, mode=rnd.mode, level=rnd.level, payload=rnd.payload,
                    show_ms=rnd.show_ms, hold_ms=rnd.hold_ms, has_steps=bool(rnd.steps))


@router.post("/rounds", response_model=RoundOut, status_code=status.HTTP_201_CREATED)
def new_round(body: RoundRequest, player: Player = Depends(current_player),
              rounds: RoundService = Depends(round_service)):
    return _round_out(rounds.issue(player, body.mode))


@router.get("/rounds/{round_id}/steps", response_model=StepsOut)
def round_steps(round_id: uuid.UUID, player: Player = Depends(current_player),
                rounds: RoundService = Depends(round_service)):
    return StepsOut(steps=rounds.steps(player, round_id))


@router.post("/rounds/{round_id}/answer", response_model=AnswerOut)
def answer_round(round_id: uuid.UUID, body: AnswerIn, player: Player = Depends(current_player),
                 rounds: RoundService = Depends(round_service)):
    return AnswerOut(**asdict(rounds.answer(player, round_id, body.answer)))


@router.get("/daily", response_model=DailyOut)
def daily_status(player: Player = Depends(current_player), rounds: RoundService = Depends(round_service)):
    s = rounds.daily_status(player)
    return DailyOut(date=s.day, results=s.results, done=s.done, score=s.score)

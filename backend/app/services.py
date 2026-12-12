"""Application services. Routers stay thin and call these; each service gets its session injected."""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func
from sqlmodel import Session, select

from .config import Settings
from .game import GameCatalog
from .models import Player, Progress, Round, utcnow

# ---------- domain errors (mapped to HTTP codes in main.py) ----------

class DomainError(Exception):
    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFound(DomainError):
    status_code = 404


class Conflict(DomainError):
    status_code = 409


class TooEarly(DomainError):
    status_code = 425


# ---------- helpers ----------

class Clock:
    """The game day is UTC, so the daily challenge flips at the same moment for everyone."""

    def now(self) -> datetime:
        return utcnow()

    def today(self) -> date:
        return datetime.now(timezone.utc).date()

    def start_of(self, day: date) -> datetime:
        return datetime.combine(day, time.min, tzinfo=timezone.utc)


class Streak:
    def __init__(self, clock: Clock):
        self.clock = clock

    def live(self, player: Player) -> int:
        if player.last_played and player.last_played >= self.clock.today() - timedelta(days=1):
            return player.streak
        return 0

    def mark_played(self, player: Player) -> None:
        today = self.clock.today()
        if player.last_played == today:
            return
        player.streak = player.streak + 1 if player.last_played == today - timedelta(days=1) else 1
        player.last_played = today


# ---------- players ----------

class PlayerService:
    def __init__(self, session: Session, catalog: GameCatalog, streak: Streak):
        self.session = session
        self.catalog = catalog
        self.streak = streak

    def create(self, token_hash: str) -> Player:
        player = Player(token_hash=token_hash)
        self.session.add(player)
        self.session.commit()
        return player

    def by_token_hash(self, token_hash: str) -> Player | None:
        return self.session.exec(select(Player).where(Player.token_hash == token_hash)).first()

    def progress(self, player: Player) -> dict[str, tuple[int, int]]:
        """Mode -> (level, best), with start levels for modes not played yet."""
        out = {name: (mode.start_level, 0) for name, mode in self.catalog.modes.items()}
        for p in self.session.exec(select(Progress).where(Progress.player_id == player.id)):
            out[p.mode] = (p.level, p.best)
        return out

    def update(self, player: Player, **fields) -> Player:
        for key, value in fields.items():
            setattr(player, key, value)
        self.session.add(player)
        self.session.commit()
        return player


# ---------- rounds ----------

@dataclass
class AnswerResult:
    correct: bool
    expected: str
    streak: int
    next_level: int | None = None
    best: int | None = None
    daily_done: bool | None = None


@dataclass
class DailyStatus:
    day: date
    results: list[bool]
    done: bool

    @property
    def score(self) -> int:
        return sum(self.results)


class RoundService:
    """Issues and checks rounds. Anti-cheat basics:

    - the client never receives the answer;
    - in Sums the steps are released only after the number and the pause are over;
    - an answer that arrives before the round could have been played is refused;
    - a round left open counts as a miss when the next one is requested.
    """

    def __init__(self, session: Session, catalog: GameCatalog, settings: Settings,
                 clock: Clock, streak: Streak, rng: random.Random | None = None):
        self.session = session
        self.catalog = catalog
        self.settings = settings
        self.clock = clock
        self.streak = streak
        self.rng = rng or random.SystemRandom()

    # --- issuing ---

    def issue(self, player: Player, mode: str) -> Round:
        self._abandon_open_rounds(player.id, mode)
        self.session.flush()
        rnd = self._issue_daily(player) if mode == "daily" else self._issue_practice(player, mode)
        self.session.add(rnd)
        self.session.commit()
        self.session.refresh(rnd)
        return rnd

    def _issue_practice(self, player: Player, mode: str) -> Round:
        level = self._progress(player.id, mode).level
        spec = self.catalog.mode(mode).generate(level, self.rng)
        return Round(player_id=player.id, mode=mode, level=level, **spec.as_fields())

    def _issue_daily(self, player: Player) -> Round:
        day = self.clock.today()
        status = self.daily_status(player)
        if status.done:
            self.session.commit()
            raise Conflict("Today's challenge is finished")
        index = len(status.results)
        spec = self.catalog.daily.generate(day, index)
        return Round(player_id=player.id, mode="daily", level=self.catalog.daily.level(index),
                     daily_date=day, **spec.as_fields())

    # --- playing ---

    def steps(self, player: Player, round_id: uuid.UUID) -> list[str]:
        rnd = self._own_open_round(player, round_id)
        if self._elapsed_ms(rnd) < self._ready_at(rnd):
            raise TooEarly("Steps are released after the pause")
        return list(rnd.steps)

    def answer(self, player: Player, round_id: uuid.UUID, given: str) -> AnswerResult:
        rnd = self._own_open_round(player, round_id)
        elapsed = self._elapsed_ms(rnd)
        if elapsed < self._ready_at(rnd):
            raise TooEarly("Answer came before the round could be played")

        expired = elapsed > self.settings.round_ttl_s * 1000
        checker = self.catalog.daily if rnd.mode == "daily" else self.catalog.mode(rnd.mode)
        correct = not expired and checker.is_correct(rnd.answer, given)
        rnd.given, rnd.correct, rnd.answered_at = given, correct, self.clock.now()
        progress = self._apply_result(rnd, correct)
        self.streak.mark_played(player)
        self.session.add_all([rnd, player])
        self.session.commit()

        result = AnswerResult(correct=correct, expected=rnd.answer, streak=self.streak.live(player))
        if progress is not None:
            result.next_level, result.best = progress.level, progress.best
        else:
            result.daily_done = self.daily_status(player).done
        return result

    def daily_status(self, player: Player) -> DailyStatus:
        day = self.clock.today()
        rounds = self.session.exec(
            select(Round)
            .where(Round.player_id == player.id, Round.mode == "daily", Round.daily_date == day)
            .order_by(Round.issued_at)
        ).all()
        results = [bool(r.correct) for r in rounds if r.correct is not None]
        return DailyStatus(day=day, results=results, done=self.catalog.daily.is_finished(results))

    # --- internals ---

    def _progress(self, player_id: uuid.UUID, mode: str) -> Progress:
        prog = self.session.exec(
            select(Progress).where(Progress.player_id == player_id, Progress.mode == mode)
        ).first()
        if prog is None:
            prog = Progress(player_id=player_id, mode=mode, level=self.catalog.mode(mode).start_level)
            self.session.add(prog)
        return prog

    def _apply_result(self, rnd: Round, correct: bool) -> Progress | None:
        if rnd.mode == "daily":
            return None
        prog = self._progress(rnd.player_id, rnd.mode)
        prog.level, prog.fails = self.catalog.mode(rnd.mode).next_level(prog.level, prog.fails, correct)
        if correct:
            prog.best = max(prog.best, rnd.level)
        return prog

    def _abandon_open_rounds(self, player_id: uuid.UUID, mode: str) -> None:
        open_rounds = self.session.exec(
            select(Round).where(Round.player_id == player_id, Round.mode == mode,
                                Round.correct == None)  # noqa: E711
        ).all()
        for rnd in open_rounds:
            rnd.correct, rnd.answered_at = False, self.clock.now()
            self._apply_result(rnd, False)

    def _own_open_round(self, player: Player, round_id: uuid.UUID) -> Round:
        rnd = self.session.get(Round, round_id)
        if rnd is None or rnd.player_id != player.id:
            raise NotFound("Round not found")
        if rnd.correct is not None:
            raise Conflict("Round already finished")
        return rnd

    def _ready_at(self, rnd: Round) -> int:
        return rnd.show_ms + rnd.hold_ms - self.settings.timing_slack_ms

    def _elapsed_ms(self, rnd: Round) -> float:
        return (self.clock.now() - rnd.issued_at).total_seconds() * 1000


# ---------- leaderboard ----------

@dataclass
class LeaderEntry:
    rank: int
    player_id: uuid.UUID
    name: str
    country: str | None
    value: int


class LeaderboardService:
    """Practice modes: highest level answered correctly in the period.
    Daily: correct rounds in today's challenge."""

    def __init__(self, session: Session, clock: Clock):
        self.session = session
        self.clock = clock

    def top(self, mode: str, period: str, limit: int) -> list[LeaderEntry]:
        rows = self.session.exec(self._query(mode, period).limit(limit)).all()
        players = {p.id: p for p in self.session.exec(
            select(Player).where(Player.id.in_([r[0] for r in rows])))}
        return list(self._ranked(rows, players))

    def _query(self, mode: str, period: str):
        if mode == "daily":
            value = func.count(Round.id)
            query = select(Round.player_id, value).where(
                Round.mode == "daily", Round.daily_date == self.clock.today(),
                Round.correct == True)  # noqa: E712
        else:
            value = func.max(Round.level)
            query = select(Round.player_id, value).where(Round.mode == mode,
                                                          Round.correct == True)  # noqa: E712
            if period != "all":
                query = query.where(Round.answered_at >= self.clock.start_of(self._period_start(period)))
        return query.group_by(Round.player_id).order_by(value.desc())

    def _period_start(self, period: str) -> date:
        today = self.clock.today()
        return today if period == "day" else today - timedelta(days=today.weekday())

    @staticmethod
    def _ranked(rows, players):
        rank, prev = 0, None
        for i, (pid, value) in enumerate(rows, start=1):
            if value != prev:
                rank, prev = i, value
            p = players[pid]
            yield LeaderEntry(rank=rank, player_id=pid, name=p.nickname or f"Player {str(pid)[:4].upper()}",
                              country=p.country, value=value)

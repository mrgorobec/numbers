"""Game rules as classes: one class per mode, plus the daily challenge. No database, no HTTP."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class RoundSpec:
    payload: str
    answer: str
    show_ms: int
    hold_ms: int = 0
    steps: list[str] = field(default_factory=list)

    def as_fields(self) -> dict:
        return {"payload": self.payload, "answer": self.answer, "show_ms": self.show_ms,
                "hold_ms": self.hold_ms, "steps": list(self.steps)}


class GameMode(ABC):
    """A practice mode: how to build a round for a level and how levels move."""

    name: str
    start_level: int
    misses_to_drop = 2

    @abstractmethod
    def generate(self, level: int, rng: random.Random) -> RoundSpec: ...

    def normalise(self, raw: str) -> str:
        raw = raw.strip()
        return (raw.lstrip("0") or "0") if raw.isdigit() else raw

    def is_correct(self, spec_answer: str, given: str) -> bool:
        return self.normalise(given) == spec_answer

    def next_level(self, level: int, fails: int, correct: bool) -> tuple[int, int]:
        """Up one level on a correct answer; down one after two misses in a row."""
        if correct:
            return level + 1, 0
        fails += 1
        if fails >= self.misses_to_drop:
            return max(self.start_level, level - 1), 0
        return level, fails

    @staticmethod
    def digits(length: int, rng: random.Random) -> str:
        return str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(length - 1))


class NumbersMode(GameMode):
    name = "num"
    start_level = 3

    def generate(self, level: int, rng: random.Random) -> RoundSpec:
        number = self.digits(level, rng)
        return RoundSpec(payload=number, answer=number, show_ms=900 + 450 * level)


class StepChain:
    """Mental-arithmetic steps whose result is always a whole number.

    A percentage step always follows an "add" that rounds the value up to a whole hundred,
    so 1% and 10% never produce fractions: 657 -> add 43 -> 700 -> subtract 1% -> 693.
    """

    PERCENT_CHANCE = 0.45

    def __init__(self, rng: random.Random):
        self.rng = rng

    def build(self, value: int, count: int, level: int) -> tuple[list[str], int]:
        steps: list[str] = []
        cur = value
        while len(steps) < count:
            if count - len(steps) >= 2 and level >= 3 and self.rng.random() < self.PERCENT_CHANCE:
                cur = self._round_then_percent(cur, steps)
            else:
                cur = self._simple_step(cur, level, steps)
        return steps, cur

    def _round_then_percent(self, cur: int, steps: list[str]) -> int:
        add = (100 - cur % 100) % 100
        if add:
            steps.append(f"add {add}")
            cur += add
        percent = 1 if self.rng.random() < 0.5 else 10
        steps.append(f"subtract {percent}%")
        return cur - cur * percent // 100

    def _simple_step(self, cur: int, level: int, steps: list[str]) -> int:
        top = 9 if level < 3 else 19 if level < 5 else 49
        amount = self.rng.randint(2, top)
        kind = self.rng.randint(0, 2 if cur < 1000 else 1)
        if kind == 1 and cur > amount:
            steps.append(f"subtract {amount}")
            return cur - amount
        if kind == 2:
            steps.append("double it")
            return cur * 2
        steps.append(f"add {amount}")
        return cur + amount

    @staticmethod
    def apply(value: int, steps: list[str]) -> int:
        """Replays steps from their text; used by tests and handy for clients."""
        cur = value
        for step in steps:
            if step == "double it":
                cur *= 2
            elif step.endswith("%"):
                cur -= cur * int(step.split()[1][:-1]) // 100
            elif step.startswith("add"):
                cur += int(step.split()[1])
            else:
                cur -= int(step.split()[1])
        return cur


class SumsMode(GameMode):
    """Remember a number, hold it through a pause with no keypad, then apply a chain of steps."""

    name = "op"
    start_level = 1

    def __init__(self, hold_ms: int = 4000):
        self.hold_ms = hold_ms

    @staticmethod
    def shape(level: int) -> tuple[int, int]:
        """Digits in the number and steps in the chain for a level."""
        return 3 + (level - 1) // 3, min(3, 1 + (level - 1) // 2)

    def generate(self, level: int, rng: random.Random) -> RoundSpec:
        length, count = self.shape(level)
        number = self.digits(length, rng)
        steps, result = StepChain(rng).build(int(number), count, level)
        return RoundSpec(payload=number, answer=str(result), show_ms=900 + 450 * length,
                         hold_ms=self.hold_ms, steps=steps)


class GridMode(GameMode):
    name = "grid"
    start_level = 3
    cells = 16

    def generate(self, level: int, rng: random.Random) -> RoundSpec:
        seq: list[int] = []
        for _ in range(level):
            cell = rng.randrange(self.cells)
            while seq and cell == seq[-1]:
                cell = rng.randrange(self.cells)
            seq.append(cell)
        text = ",".join(map(str, seq))
        return RoundSpec(payload=text, answer=text, show_ms=500 + 750 * level)

    def normalise(self, raw: str) -> str:
        return ",".join(p.strip() for p in raw.split(",") if p.strip())


class DailyChallenge:
    """Sums rules, one level harder each round, the same numbers for everyone on the same day."""

    name = "daily"

    def __init__(self, sums: SumsMode, max_rounds: int = 9):
        self.sums = sums
        self.max_rounds = max_rounds

    @staticmethod
    def rng(day: date, index: int) -> random.Random:
        return random.Random(day.toordinal() * 100 + index)

    @staticmethod
    def level(index: int) -> int:
        return index + 1

    def generate(self, day: date, index: int) -> RoundSpec:
        return self.sums.generate(self.level(index), self.rng(day, index))

    def is_correct(self, spec_answer: str, given: str) -> bool:
        return self.sums.is_correct(spec_answer, given)

    def is_finished(self, results: list[bool]) -> bool:
        return (not all(results)) or len(results) >= self.max_rounds


class GameCatalog:
    """All modes in one place, built from settings."""

    def __init__(self, hold_ms: int = 4000, daily_max_rounds: int = 9):
        sums = SumsMode(hold_ms)
        self.modes: dict[str, GameMode] = {m.name: m for m in (NumbersMode(), sums, GridMode())}
        self.daily = DailyChallenge(sums, daily_max_rounds)

    def mode(self, name: str) -> GameMode:
        try:
            return self.modes[name]
        except KeyError:
            raise ValueError(f"unknown mode {name!r}") from None

    @property
    def practice_modes(self) -> tuple[str, ...]:
        return tuple(self.modes)

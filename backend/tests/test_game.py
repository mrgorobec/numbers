import random
from datetime import date

import pytest

from app.game import DailyChallenge, GameCatalog, GridMode, NumbersMode, StepChain, SumsMode


@pytest.fixture
def catalog():
    return GameCatalog(hold_ms=4000, daily_max_rounds=9)


@pytest.mark.parametrize("level", range(1, 12))
def test_sums_rounds_always_have_whole_answers_matching_their_steps(level):
    mode, rng = SumsMode(), random.Random(level)
    for _ in range(300):
        spec = mode.generate(level, rng)
        assert len(spec.steps) >= SumsMode.shape(level)[1]
        assert StepChain.apply(int(spec.payload), spec.steps) == int(spec.answer) >= 0


def test_percent_steps_never_produce_fractions():
    rng = random.Random(3)
    chain = StepChain(rng)
    seen_percent = False
    for _ in range(500):
        cur = rng.randint(100, 9999)
        steps, result = chain.build(cur, 3, 6)
        for step in steps:
            if step.endswith("%"):
                seen_percent = True
                assert cur * int(step.split()[1][:-1]) % 100 == 0
            cur = StepChain.apply(cur, [step])
        assert cur == result
    assert seen_percent


def test_example_from_the_brief():
    assert StepChain.apply(657, ["add 43", "subtract 1%"]) == 693


def test_daily_is_the_same_for_everyone(catalog):
    day = date(2026, 12, 8)
    a, b = catalog.daily.generate(day, 2), catalog.daily.generate(day, 2)
    assert (a.payload, a.steps, a.answer) == (b.payload, b.steps, b.answer)
    assert catalog.daily.level(2) == 3


@pytest.mark.parametrize(
    "results,done", [([], False), ([True] * 3, False), ([True, False], True), ([True] * 9, True)]
)
def test_daily_finishes_on_first_miss_or_max_rounds(results, done):
    assert DailyChallenge(SumsMode(), max_rounds=9).is_finished(results) is done


def test_grid_never_repeats_a_cell_twice_in_a_row():
    mode, rng = GridMode(), random.Random(1)
    for _ in range(200):
        cells = mode.generate(8, rng).payload.split(",")
        assert all(x != y for x, y in zip(cells, cells[1:]))


@pytest.mark.parametrize(
    "level,fails,correct,expected",
    [(5, 0, True, (6, 0)), (5, 0, False, (5, 1)), (5, 1, False, (4, 0)), (3, 1, False, (3, 0))],
)
def test_level_moves(level, fails, correct, expected):
    assert NumbersMode().next_level(level, fails, correct) == expected


def test_answers_ignore_leading_zeros_and_spaces():
    assert SumsMode().is_correct("693", " 0693 ")
    assert GridMode().is_correct("3,7,1", "3, 7 ,1")


def test_catalog_rejects_unknown_mode(catalog):
    assert set(catalog.practice_modes) == {"num", "op", "grid"}
    with pytest.raises(ValueError):
        catalog.mode("chess")

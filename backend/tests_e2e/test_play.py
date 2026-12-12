"""Browser test: plays every mode through the real web page and API.

    uvicorn app.main:app --port 8000 &            # with RECALL_HOLD_MS=1500 to keep it quick
    RECALL_E2E_URL=http://localhost:8000 pytest tests_e2e -q
"""

import os
import re

import pytest
from playwright.sync_api import Page, expect, sync_playwright

URL = os.environ.get("RECALL_E2E_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set RECALL_E2E_URL to run browser tests")


def solve(number: int, steps: list[str]) -> int:
    cur = number
    for s in steps:
        if s == "double it":
            cur *= 2
        elif s.endswith("%"):
            cur -= cur * int(s.split()[1][:-1]) // 100
        elif s.startswith("add"):
            cur += int(s.split()[1])
        else:
            cur -= int(s.split()[1])
    return cur


@pytest.fixture
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_page(viewport={"width": 390, "height": 844})
        pg.goto(URL)
        yield pg
        browser.close()


def pick_mode(page: Page, name: str):
    page.locator(".modes button", has_text=name).click()


def test_numbers_round(page):
    pick_mode(page, "Numbers")
    page.get_by_role("button", name="Start").click()
    number = page.locator(".digits").inner_text()
    expect(page.get_by_text("Type the number")).to_be_visible(timeout=15000)
    page.keyboard.type(number)
    page.keyboard.press("Enter")
    expect(page.locator(".msg.ok")).to_have_text("Correct")


def test_sums_round_with_distraction(page):
    pick_mode(page, "Sums")
    page.get_by_role("button", name="Start").click()
    number = int(page.locator(".digits").inner_text())
    expect(page.locator("#chaos .cz").first).to_be_attached(timeout=10000)
    expect(page.locator("#pad")).to_be_hidden()
    steps_el = page.locator(".op")
    expect(steps_el).to_be_visible(timeout=15000)
    steps = [s.strip() for s in re.split(r",\s*then", steps_el.inner_text().replace("\n", " "))]
    page.keyboard.type(str(solve(number, steps)))
    page.keyboard.press("Enter")
    expect(page.locator(".msg.ok")).to_have_text("Correct")


def test_grid_round(page):
    pick_mode(page, "Grid")
    page.get_by_role("button", name="Start").click()
    seen: list[int] = []
    for _ in range(400):
        lit = page.evaluate("[...document.querySelectorAll('.cell')].findIndex(c => c.matches('.on'))")
        # the server never lights the same cell twice in a row, so a change of lit cell is a new step
        if lit >= 0 and (not seen or seen[-1] != lit):
            seen.append(lit)
        if page.get_by_text("Tap them in order").is_visible():
            break
        page.wait_for_timeout(40)
    for c in seen:
        page.locator(".cell").nth(c).click()
    expect(page.locator(".msg.ok")).to_have_text("Correct")


def test_name_shows_on_leaderboard(page):
    test_numbers_round(page)
    pick_mode(page, "Top")
    page.locator(".seg button", has_text="Numbers").click()
    page.locator("#nick").fill("E2E tester")
    page.locator("#cc").fill("ua")
    page.get_by_role("button", name="Save").click()
    expect(page.locator(".board tr.me")).to_contain_text("E2E tester · UA (you)")

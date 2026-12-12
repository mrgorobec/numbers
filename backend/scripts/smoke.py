"""Plays a few rounds through the API against whatever RECALL_DATABASE_URL points at.

Used in CI to check the real Postgres path (tests use in-memory SQLite).
    RECALL_DATABASE_URL=postgresql+psycopg://... python scripts/smoke.py
"""

import sys
import uuid
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Round  # noqa: E402


def backdate_and_answer(rid: str) -> str:
    with Session(engine) as s:
        rnd = s.get(Round, uuid.UUID(rid))
        rnd.issued_at -= timedelta(seconds=60)
        s.add(rnd)
        s.commit()
        return rnd.answer


with TestClient(app) as c:
    auth = {"Authorization": "Bearer " + c.post("/api/players").json()["token"]}
    for mode in ("num", "op", "grid", "daily"):
        rnd = c.post("/api/rounds", json={"mode": mode}, headers=auth).json()
        answer = backdate_and_answer(rnd["id"])
        if rnd["has_steps"]:
            assert c.get(f"/api/rounds/{rnd['id']}/steps", headers=auth).status_code == 200
        res = c.post(f"/api/rounds/{rnd['id']}/answer", json={"answer": answer}, headers=auth).json()
        assert res["correct"], (mode, res)
        print(f"{mode:5} ok")
    for period in ("day", "week", "all"):
        board = c.get(f"/api/leaderboard?mode=op&period={period}", headers=auth)
        assert board.status_code == 200 and board.json()["rows"], board.text
    assert c.get("/api/leaderboard?mode=daily", headers=auth).json()["rows"]
    print("leaderboard ok")

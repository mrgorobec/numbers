import os
from datetime import timedelta

os.environ["RECALL_DATABASE_URL"] = "sqlite://"  # in-memory, before the app is imported

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel

from app import models  # noqa: F401
from app.db import engine
from app.main import app
from app.models import Round


@pytest.fixture(autouse=True)
def fresh_db():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def new_player(client) -> dict:
    token = client.post("/api/players").json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(client):
    return new_player(client)


def age_round(round_id: str, seconds: float = 60) -> None:
    """Pretend the round was issued earlier, so timing checks pass without sleeping."""
    import uuid

    with Session(engine) as s:
        rnd = s.get(Round, uuid.UUID(round_id))
        rnd.issued_at -= timedelta(seconds=seconds)
        s.add(rnd)
        s.commit()


def expected_answer(round_id: str) -> str:
    import uuid

    with Session(engine) as s:
        return s.get(Round, uuid.UUID(round_id)).answer

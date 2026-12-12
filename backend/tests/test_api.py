from conftest import age_round, expected_answer, new_player


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_requires_token(client):
    assert client.get("/api/players/me").status_code == 401
    assert client.get("/api/players/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_new_player_starts_at_first_levels(client, auth):
    me = client.get("/api/players/me", headers=auth).json()
    assert me["streak"] == 0
    assert me["progress"]["op"] == {"level": 1, "best": 0}
    assert me["progress"]["num"]["level"] == 3


def test_round_never_leaks_the_answer(client, auth):
    body = client.post("/api/rounds", json={"mode": "op"}, headers=auth).json()
    assert "answer" not in body and "steps" not in body
    assert body["has_steps"] and body["hold_ms"] == 4000


def test_steps_and_answer_are_refused_too_early(client, auth):
    rid = client.post("/api/rounds", json={"mode": "op"}, headers=auth).json()["id"]
    assert client.get(f"/api/rounds/{rid}/steps", headers=auth).status_code == 425
    assert client.post(f"/api/rounds/{rid}/answer", json={"answer": "1"}, headers=auth).status_code == 425


def test_correct_answer_levels_up_and_starts_streak(client, auth):
    rid = client.post("/api/rounds", json={"mode": "op"}, headers=auth).json()["id"]
    age_round(rid)
    assert client.get(f"/api/rounds/{rid}/steps", headers=auth).json()["steps"]
    res = client.post(f"/api/rounds/{rid}/answer", json={"answer": expected_answer(rid)}, headers=auth).json()
    assert res["correct"] and res["next_level"] == 2 and res["best"] == 1 and res["streak"] == 1


def test_two_misses_drop_a_level(client, auth):
    def play(answer=None):
        rid = client.post("/api/rounds", json={"mode": "num"}, headers=auth).json()["id"]
        age_round(rid)
        ans = answer or expected_answer(rid)
        return client.post(f"/api/rounds/{rid}/answer", json={"answer": ans}, headers=auth).json()

    assert play()["next_level"] == 4
    assert play("0")["next_level"] == 4
    assert play("0")["next_level"] == 3


def test_round_cannot_be_answered_twice(client, auth):
    rid = client.post("/api/rounds", json={"mode": "num"}, headers=auth).json()["id"]
    age_round(rid)
    client.post(f"/api/rounds/{rid}/answer", json={"answer": "0"}, headers=auth)
    assert client.post(f"/api/rounds/{rid}/answer", json={"answer": "0"}, headers=auth).status_code == 409


def test_other_players_rounds_are_hidden(client, auth):
    rid = client.post("/api/rounds", json={"mode": "num"}, headers=auth).json()["id"]
    other = new_player(client)
    assert client.get(f"/api/rounds/{rid}/steps", headers=other).status_code == 404


def test_abandoned_round_counts_as_miss(client, auth):
    client.post("/api/rounds", json={"mode": "num"}, headers=auth)
    client.post("/api/rounds", json={"mode": "num"}, headers=auth)
    client.post("/api/rounds", json={"mode": "num"}, headers=auth)  # two abandoned -> level drop floor
    me = client.get("/api/players/me", headers=auth).json()
    assert me["progress"]["num"]["level"] == 3


def test_daily_same_numbers_for_everyone_and_ends_on_miss(client, auth):
    other = new_player(client)
    a = client.post("/api/rounds", json={"mode": "daily"}, headers=auth).json()
    b = client.post("/api/rounds", json={"mode": "daily"}, headers=other).json()
    assert a["payload"] == b["payload"]

    age_round(a["id"])
    answer = expected_answer(a["id"])
    res = client.post(f"/api/rounds/{a['id']}/answer", json={"answer": answer}, headers=auth).json()
    assert res["correct"] and res["daily_done"] is False

    nxt = client.post("/api/rounds", json={"mode": "daily"}, headers=auth).json()
    assert nxt["level"] == 2
    age_round(nxt["id"])
    res = client.post(f"/api/rounds/{nxt['id']}/answer", json={"answer": "0"}, headers=auth).json()
    assert res["daily_done"] is True

    assert client.post("/api/rounds", json={"mode": "daily"}, headers=auth).status_code == 409
    status = client.get("/api/daily", headers=auth).json()
    assert status["results"] == [True, False] and status["done"] and status["score"] == 1


def test_refreshing_the_daily_does_not_give_a_retry(client, auth):
    client.post("/api/rounds", json={"mode": "daily"}, headers=auth)
    assert client.post("/api/rounds", json={"mode": "daily"}, headers=auth).status_code == 409


def test_leaderboard_ranks_players(client, auth):
    other = new_player(client)
    client.patch("/api/players/me", json={"nickname": "Sasha", "country": "UA"}, headers=auth)

    def win(headers, times):
        for _ in range(times):
            rid = client.post("/api/rounds", json={"mode": "op"}, headers=headers).json()["id"]
            age_round(rid)
            client.post(f"/api/rounds/{rid}/answer", json={"answer": expected_answer(rid)}, headers=headers)

    win(auth, 3)
    win(other, 1)
    board = client.get("/api/leaderboard?mode=op&period=all", headers=auth).json()["rows"]
    assert [r["value"] for r in board] == [3, 1]
    assert board[0]["name"] == "Sasha" and board[0]["me"] and board[0]["country"] == "UA"
    assert board[1]["name"].startswith("Player ")


def test_nickname_validation(client, auth):
    assert client.patch("/api/players/me", json={"nickname": "<script>"}, headers=auth).status_code == 422
    assert client.patch("/api/players/me", json={"country": "ukr"}, headers=auth).status_code == 422

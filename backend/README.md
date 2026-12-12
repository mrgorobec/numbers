# Recall

Memory game: remember a number, hold it through a pause full of noise, then do a chain of steps in your head
(“add 43, then subtract 1%”). FastAPI backend + a web page served by the same app. The iOS app can use the same API later.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload          # http://localhost:8000, API docs at /docs
```

SQLite (`recall.db`) is used by default. For Postgres set `RECALL_DATABASE_URL` (see `.env.example`).

With Docker (API + Postgres):

```bash
docker compose up --build
```

## Tests

```bash
pytest -q                                   # unit + API tests, in-memory SQLite
RECALL_DATABASE_URL=postgresql+psycopg://... python scripts/smoke.py   # same flow on real Postgres

# browser tests (Playwright): start the server first
RECALL_HOLD_MS=1500 uvicorn app.main:app --port 8000 &
python -m playwright install chromium
RECALL_E2E_URL=http://localhost:8000 pytest tests_e2e -q
```

CI (`.github/workflows/ci.yml`) runs ruff, pytest and the Postgres smoke test.

## Deploy cheaply

**Free, for testing with friends:** Render free web service (Docker) + Neon free Postgres.
Set `RECALL_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require`.
The free service sleeps after inactivity, so the first visit can take up to a minute.

**Always on, a few dollars a month:** any small VPS with Docker: `docker compose up -d --build`,
plus a reverse proxy with HTTPS (for example Caddy: `your.domain { reverse_proxy localhost:8000 }`).

## API

All calls except `POST /api/players` need `Authorization: Bearer <token>`.

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/players` | Anonymous player, returns a token |
| GET / PATCH | `/api/players/me` | Levels, best results, streak; set nickname and country |
| POST | `/api/rounds` `{mode}` | New round: `num`, `op` (Sums), `grid`, `daily`. No answer in the response |
| GET | `/api/rounds/{id}/steps` | Steps for Sums/Daily, released only after the number and pause are over |
| POST | `/api/rounds/{id}/answer` `{answer}` | Checks on the server, moves the level, updates the streak |
| GET | `/api/daily` | Today’s daily results |
| GET | `/api/leaderboard?mode=op&period=day` | Top players: `day`, `week`, `all`; `mode=daily` for today’s challenge |

## Rules kept on the server

- Level up on a correct answer, down one after two misses in a row.
- Sums: level sets digits (3, then +1 every 3 levels) and steps (1–3). Percent steps always follow an
  “add” that rounds to a whole hundred, so answers are whole numbers.
- Daily: Sums rules, same numbers and steps for everyone on the same UTC day, one level harder each round,
  ends at the first miss or after 9 rounds.
- Anti-cheat basics: the answer never leaves the server; steps and answers that arrive before the round
  could have been played are refused (HTTP 425); a round left open counts as a miss, so refreshing never
  buys an easier round or a daily retry.

## Not done yet

- Database migrations (Alembic): tables are created on start-up. Add Alembic before changing models on a live database.
- Rate limiting, leagues, country rankings, subscriptions, push reminders.
- A determined cheater can still script the client (the number is on screen by design).

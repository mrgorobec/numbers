# Recall

A memory game: remember a number, hold it through a pause full of noise, then do a chain of steps in your head
(“add 43, then subtract 1%”) and type the result.

| Folder | What it is |
| --- | --- |
| `site/` | Single-page web version. No server: levels, streak and the daily challenge live in the browser (localStorage). This is what Cloudflare Pages serves. |
| `backend/` | FastAPI + Postgres version with server-side checking, accounts and leaderboards. Not deployed yet; see `backend/README.md`. |

## Modes

- **Numbers**: a number flashes, type it back. Right: one digit longer; two misses in a row: one shorter.
- **Sums**: remember the number, 4 seconds with no keypad (optional flying distraction), then apply 1–3 steps.
- **Grid**: repeat the order of lit cells.
- **Daily**: Sums rules, the same numbers for everyone on the same date, one level harder each round, until the
  first miss or 9 rounds. Result can be copied and shared.

## Deploy `site/` to Cloudflare Pages

1. Cloudflare dashboard → Workers & Pages → Create → Pages → Connect to Git → pick this repository.
2. Production branch: `master`. Framework preset: None. Build command: leave empty. Build output directory: `site`.
3. Save and Deploy. Every push to `master` redeploys; other branches get preview URLs.

## Run locally

```bash
cd site && python3 -m http.server 8000     # http://localhost:8000
```

## Known limits of the static version

- Progress is per browser and device; clearing site data resets it.
- Answers are checked in the browser, so the daily challenge can be replayed by clearing storage.
  The `backend/` version fixes both.

# Ranking server

A Cloudflare Worker on D1 that keeps each player's best passing run per lesson and vehicle
class. The game (`web/src/game/ranking.js`) reads and writes it at
`https://wakaba-drive-ranking.6j.workers.dev`.

- `GET /v1/top?board=<lesson>:<car|large>[&player=<id>]`: the top 20 and the player's place
- `POST /v1/scores` `{ player, name, board, score, time }`: keep a passing run if it is a new best

The browser reports the runs, so the Worker can only refuse malformed or implausible entries
and floods (60 submissions an hour per address, kept as a salted daily hash for one hour).

## Deploy

```bash
npx wrangler d1 execute wakaba-drive-ranking --remote --file schema.sql
npx wrangler secret put SALT
npx wrangler deploy
```

`wrangler.toml` binds the existing database as `DB`; for a new one, run
`npx wrangler d1 create wakaba-drive-ranking` first and put its ID there.
Allowed page origins are listed in `ORIGINS` at the top of `worker.js`.

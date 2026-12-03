# IPL 2027 Auction Analytics Engine & Live Feed-In Data Model

Real-time franchise war-room analytics engine, MILP squad/budget optimizer, and event-sourced live feed-in platform built for the **TATA IPL 2027 Mini-Auction** (December 16, 2026 — ITC Grand Goa).

## Key Capabilities

- **Event-Sourced Live Feed-In Data Model**: Append-only immutable `auction_events` log with deterministic replay, `EVENT_VOIDED` / `EVENT_CORRECTED` rollback, semantic deduplication, and source-priority conflict resolution (`Operator Console P100 > Replay Simulator P80 > External API/Webhook P50`).
- **IPL 2027 Rules Engine**: Externalized configuration (`data/ipl_2027_config.json`) enforcing ₹130 Cr cap, 18–25 squad size, max 8 overseas players, no RTM, bid increment slabs, and mandatory 18-slot minimum-purse reservation (`MaxLegalBid`).
- **War-Room Analytics & MILP Optimizer**:
  - 10-archetype Playing-XII + Impact Player **Squad Gap Matrix** weighted by each franchise's home venue profile.
  - Real-time **Supply-Scarcity & Market Inflation Radar** reacting immediately as roles deplete.
  - **SciPy HiGHS MILP Budget Optimizer** solving optimal remaining squad plans *with* vs. *without* the active player to compute an exact **Walk-Away Max-Bid Ceiling** in `< 50 ms`.
  - **Live Rival Bidding Threat Predictor** and **Fallback Target Finder**.
- **Hybrid Live Ingestion**:
  - Keyboard-first **Operator Console** (`1–0` franchise paddles, `N` next lot, `S` sold, `U` unsold, `Z` undo/void).
  - Stochastic **282-Player Replay Simulator** (`1x`–`20x` speed, step/pause/reset) for pre-auction dry runs.
  - Configurable **External Webhook / HTTP Polling Adapter** (`/api/feeds/webhook`, `/api/feeds/poll/start`).

## Deploy Free on Vercel (Full-Stack Next.js + Multiplayer)

The `frontend/` directory is a complete standalone Next.js App Router application containing the full TypeScript IPL 2027 rules engine, event-sourced reducer, scarcity radar, budget optimizer, replay simulator, official 282 auction players, and 184 retained/traded players.

1. Go to [vercel.com/new](https://vercel.com/new) and import `PrasathRamR/ipl-2027-auction-engine`.
2. Set **Root Directory** to `frontend`.
3. Click **Deploy** (works immediately on the \$0 Hobby plan).
4. For **persistent shared multiplayer state across all teammates**, open your Vercel project → **Storage** → **Browse Marketplace** → attach **Upstash for Redis (Free tier)**. Vercel automatically injects `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` (redeploy once and the top bar badge switches from `Local Store` to `Shared Cloud Redis`).

## Quick Start (Docker Compose — Python + Postgres + Redis)

```bash
cp .env.example .env
docker compose up --build
```

- **War-Room Dashboard**: `http://localhost:3000`
- **FastAPI Docs (Swagger)**: `http://localhost:8000/docs`
- **WebSocket Stream**: `ws://localhost:8000/ws/auction?franchise=RCB&since_seq=0`

## Local Backend Development (Zero External Services)

When `DATABASE_URL` and `REDIS_URL` are omitted, the backend automatically uses local SQLite + an in-memory async event bus:

```bash
cd backend
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
pytest -v
uvicorn app.main:app --reload --port 8000
```

## Updating Official IPL 2027 Data Before Dec 16

Replace any of these files in `data/` and trigger `POST /api/replay/reset?reseed=true`:

- `data/ipl_2027_config.json` — Purse cap, increment slabs, squad caps, archetype targets
- `data/franchises_2027.json` — 10 franchises' retained spend, remaining purse, retained counts, venue profiles
- `data/players_2027_shortlist.csv` — Official shortlisted players, sets, base prices, archetypes, and T20 phase metrics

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

## Pre-auction forecasts

Open **Auction Predictions** in the war room. Every official 2027 shortlisted lot has a typical and a wider sale-price interval. Both are conditional on a sale; there is no sale probability estimate because the training feed contains successful auctions, not a complete set of unsold outcomes. Price bands are pre-auction forecasts, not live bids. The app shows actual outcomes once known.

The price model fits gradient-boosted quantiles of log(sale price / reserve) using reserve, role, capped/overseas status, auction format, and earlier observed purchases of the same player. It excludes invalid historical records and never uses a same-season result as an input. It applies split-conformal padding for a nominal 95% wider range, which does not guarantee 95% coverage across auction seasons. For production, price fitting uses 2022–2025 records and calibration uses 2026. The displayed historical check fits on 2022–2023, calibrates on 2024 and evaluates 2026; 2025 is used only for pre-existing price history and historical team preferences during that evaluation. Official annual sold lists are linked in the forecast artifact.

Team rankings combine a learned historical buying prior with current role gaps and affordability. They exclude teams without an eligible slot or legal bid at reserve. The per-team band is the affordable portion of the typical market band, not a separately trained team price. Winning bidders are not the same as all interested teams. Historical winner hit rates apply to the historical prior alone, not the live ranking.

To regenerate (Python 3.12 recommended):

```bash
python -m pip install numpy==2.5.5 scipy==1.18.1 scikit-learn==1.8.0
python data/train_auction_forecast.py
cd frontend && node --disable-warning=ExperimentalWarning --experimental-strip-types --test tests/forecast.test.mjs
```

The generated JSON is served by `GET /api/forecasts`. Refresh it if the official shortlist changes; the UI will not apply a known player's forecast to a replacement lot or changed reserve.

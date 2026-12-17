# IPL 2027 Auction Analytics Engine & Live Feed-In Data Model

Real-time franchise war-room analytics engine, MILP squad/budget optimizer, and event-sourced live feed-in platform built for the **TATA IPL 2027 Mini-Auction** (December 16, 2026 — ITC Grand Goa).

## Key Capabilitie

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

Open **Auction Predictions** in the war room. Every official 2027 lot has a sale outlook, a price band if sold (maximum width: ₹2 crore), a player-specific explanation, and eligible team fits. Historical comparable counts use prior mini-auctions. An “unsold” prediction means no purchase, including shortlisted players not called. The app shows actual outcomes once available.

The model joins the 2023–2026 official pre-auction shortlists and official sold lists by player identity. Two purchases absent from their season’s published shortlist are excluded (Shivam Singh, 2023; Jofra Archer, 2025). The classifier uses reserve, role, capped/overseas status, auction format, set/lot position, age and known prior auction sales. Sale scores under 0.30 yield “Likely unsold”; scores at least 0.60 yield “Likely sold”; the rest are “Uncertain”. The price model uses gradient-boosted quantiles fitted on purchased players only and chooses a compact band above the reserve. It favors the narrowest interval spanning 70% predicted mass when it fits, otherwise the 200-lakh interval containing the most predicted quantile points. This is not a guaranteed coverage level.

For the reported backtest, 2023–2025 are used to fit and 2026 is held out. The production forecasts fit through 2026. The app reports price coverage on sold players and precision on likely-unsold calls separately. Team fits rank only eligible bidders with an actual shortfall in at least one of the player’s tactical roles. The score is the player's role-weighted share of missing coverage against current squad targets. Legal eligibility comes first; affordability breaks ties on squad need. Previous teams and historical franchise buying patterns do not affect the ranking. The app shows the top role gaps for each fit. These are not confirmed interest or winner probabilities.

To regenerate (Python 3.12 and Poppler’s `pdftotext`):

```bash
python -m pip install numpy==2.5.5 scipy==1.18.1 scikit-learn==1.8.0
python data/train_auction_forecast.py
cd frontend && node --experimental-strip-types --test tests/forecast.test.mjs
```

Source links and backtest statistics are available at `GET /api/forecasts`. Regenerate if the official shortlist changes; the app rejects a forecast if a lot’s name or reserve no longer matches.

## IPL 2027 final results and bids

The War Room home dashboard opens in **Official Results** mode, with sold and
unsold counts, total spend, top sale, and the ten franchises' closing purses,
squad counts, and auction purchases. The team figures are from the
[official IPL teams page](https://www.iplt20.com/auction/2027/teams) and purchase
counts and spends reconcile to the sold-player list. Filter the embedded
player table by final outcome, shortlist set, or participating franchise, and
expand any sold player's bids. The table also has a standalone
`/auction-results` URL. **Live & Replay** (`/war-room/live`) retains the
multiplayer session, forecasts, operator console and simulator. The same read-only snapshot is available at
`GET /api/auction-results`. It does not seed or modify the multiplayer,
operator, forecast, or simulation state.

- **Official outcomes:** 295 lots from the final IPL shortlist, 68 sold,
  227 unsold, ₹223.25 crore spent. Unsold includes any player who was not
  bought, whether or not they were called. The final shortlist resolves
  Tawhid Hridoy's missing lot number and nationality in the results feed.
- **Bid histories:** CricTracker's player-by-player records are ordered
  oldest to newest and matched to the official reserve, winning team, and
  winning amount. Two reserve-price sales with missing tracker rows use the
  official winning bid and contemporary reporting that all 40 reserve-price
  sales had one accepted bid. One duplicated Mahli Beardman row was removed.
  Alternate reported counts for Trent Boult, Nehal Wadhera, and Vikalp Tiwari
  are noted in the UI. The 1,058 displayed bids are not an official bid count.
- **Coverage limit:** These are per-player bid sequences, not a fully
  timestamped auction replay. Shortlist sets are not proof that a player
  came up in that order; repeated calls and accelerated-stage timing are
  not inferred.

To rebuild from saved source exports, run:

```sh
python data/import_auction_results_2027.py sold.json unsold.json histories.json
cd frontend && node --experimental-strip-types --test tests/*.test.mjs
```

The first two files are the JSON payloads from
`https://www.iplt20.com/api/bff/auction/2027/{sold,unsold}`. The third is
an array of `[name, providerId, winnerCode, reserveLakhs, winningLakhs, rows]`,
where each bid row is `[teamCode, priceLakhs, soldFlag, rtmFlag]`, in the
tracker's reported order from oldest to newest. Source links are preserved
in the checked-in snapshot.

## Forecast evaluation

Open **Forecast vs Results** from the War Room dashboard or go to
`/forecast-evaluation`. The scorecard compares the frozen forecasts from
`ca4610713b3cade15b6cc10de9f1b0c1dc73e133` with the official final results.
It matches lot ID, normalized name, and reserve; unmatched final lots and
forecasts are listed but not scored. Sale calls keep their original
thresholds. Price-band coverage and center error are conditional on a sale.
Team overlap uses the opening squad-fit model, not the live state during
bidding. No final results feed back into the forecast being evaluated.

To reproduce the baseline, make a clean worktree at the pinned commit, then
run `node frontend/scripts/freezeForecastAudit.mjs PATH_TO_PINNED_CHECKOUT
frontend/src/data/forecast_audit_baseline_2027.json` with Node 24.

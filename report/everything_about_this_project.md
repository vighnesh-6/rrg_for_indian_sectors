# Indian Sector Rotation (RRG) Dashboard — Living Project Documentation

> **Single Source of Truth:** This document is the sole Markdown documentation file in the repository and is updated across every functional build milestone.

---

## Complete End-to-End System Architecture

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ 1. DATA INGESTION & QUANT ENGINE (GitHub Actions Runner — Pure Python)       │
│  • Hybrid Data Fetcher (src/engine/fetcher.py + src/engine/sectors.py):      │
│      - Pulls all 34 official NSE sectoral indices (including Nifty Power,    │
│        Capital Goods, Defence, Hospitals, NBFC, Insurance, Telecom, etc.)    │
│        + broad benchmarks (Nifty 50, Nifty 500, Midcap 150, Sensex)          │
│      - Uses official NSE/NiftyIndices endpoints + yfinance fallback        │
│      - Pulls top constituent stock metrics per sector for drilldown panels   │
│  • Pure NumPy + Pandas RRG Engine (src/engine/rrg_math.py):                │
│      - Zero AI/ML models — 100% deterministic quantitative math              │
│      - Computes 100-day rolling lookback in memory for JdK smoothing         │
│      - Outputs RS-Ratio (Trend), RS-Momentum, Heading Angle (0-360°),        │
│        Rotation Velocity, and Quadrant classification                        │
│  • Rolling 2-Month Time Retention (src/engine/build_snapshot.py):          │
│      - Strictly keeps the last 45 trading days (~2 full months) of trails    │
│      - No artificial KB size cap; safely bounded (~650 KB) via single-row     │
│        JSONB upsert in Neon Serverless Postgres                            │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │ Upserts latest snapshot
                                       ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 2. CLOUD STORAGE & AUTOMATION LAYER (Neon Postgres + GitHub Actions)         │
│  • Neon Serverless Postgres (rrg_snapshots table, id = 'latest'):          │
│      - Stores multi-benchmark (Nifty 50 / Nifty 500 / Sensex), Daily +       │
│        Weekly trails, and sector constituent drilldown data as JSONB         │
│  • GitHub Actions Scheduler (.github/workflows/sync_rrg.yml +              │
│    automation/run_pipeline.sh):                                            │
│      - Intraday Live Sync (Mon–Fri): every 15–30m during NSE market hours  │
│        (9:15 AM – 3:30 PM IST)                                             │
│      - EOD Settlement Window (Mon–Fri): 8:00 PM, 8:30 PM & 9:00 PM IST     │
│        (30 14, 0 15, 30 15 * * 1-5 UTC) + Backup Safety Sync at 10:30 PM   │
│        IST (0 17 * * 1-5 UTC)                                              │
│      - Manual Override: workflow_dispatch from live dashboard (2m cooldown)│
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │ Fast global read (< 50 ms)
                                       ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 3. INTERACTIVE WEB DASHBOARD (Next.js + Apache ECharts hosted on Vercel)     │
│  • Control Bar (src/web/src/components/ControlBar.jsx):                    │
│      - Benchmark switcher, Daily/Weekly toggle, Tail length slider (1–45d),  │
│        Macro-Theme filter, and live "Refresh Now" button                     │
│  • RRG Canvas (src/web/src/components/RRGChart.jsx):                       │
│      - 4-Quadrant Cartesian grid centered at (100, 100): Improving, Leading, │
│        Weakening, Lagging with animated Play timeline replay                 │
│  • Quadrant Summary Cards (src/web/src/components/QuadrantCards.jsx):      │
│      - Live grouped sector lists with heading angle & velocity badges        │
│  • Sector Drilldown Drawer (src/web/src/components/SectorDrawer.jsx):      │
│      - Click any sector node to inspect its top constituent stocks           │
│  • On-Demand Refresh API (src/web/src/app/api/refresh/route.js):           │
│      - Dispatches GitHub Actions sync with a 2-minute rate-limit cooldown    │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## Functional Build Roadmap

### Sector Registry & Hybrid NSE/yfinance Data Fetcher (`sectors.py` & `fetcher.py`)

- **Scope & Files:**
  - `src/engine/sectors.py`
  - `src/engine/fetcher.py`
- **Deliverables:**
  - Define the canonical registry of all 34 official NSE sectoral/thematic indices (including Nifty Power, Capital Goods, Defence, Hospitals, NBFC, Insurance, Telecom, etc.) with macro-theme groupings, primary NSE/NiftyIndices identifiers, and `yfinance` fallback tickers.
  - Define broad benchmarks (`Nifty 50`, `Nifty 500`, `Midcap 150`, `Sensex`).
  - Implement resilient hybrid OHLCV fetching (official NSE/NiftyIndices endpoints first, automatic `yfinance` fallback) covering at least a 100+ trading-day lookback window in memory.
  - Fetch top constituent stock metrics per sector for the drilldown drawer.
  - Validate clean date alignment, missing-bar handling, and timezone normalization (IST).

---

### Quantitative JdK RRG Math & Rolling 45-Day Snapshot Builder (`rrg_math.py` & `build_snapshot.py`)

- **Scope & Files:**
  - `src/engine/rrg_math.py`
  - `src/engine/build_snapshot.py`
  - `notebooks/rrg_math_validation.ipynb`
  - `data/rrg_snapshot.json`
- **Deliverables:**
  - Implement 100% deterministic NumPy/Pandas JdK Relative Rotation Graph calculations (zero AI/ML models) using a 100-day rolling lookback in memory for smoothing:
    - Relative Strength (`RS`) normalized against each selected benchmark.
    - `RS-Ratio` (Trend) centered at `100`.
    - `RS-Momentum` centered at `100`.
    - `Heading Angle` (`0–360°`) and `Rotation Velocity` between consecutive trail points.
    - Quadrant classification (`Leading`, `Weakening`, `Lagging`, `Improving`).
  - Validate mathematical behavior and edge cases in `notebooks/rrg_math_validation.ipynb`.
  - Build `src/engine/build_snapshot.py` to generate multi-benchmark (`Nifty 50`, `Nifty 500`, `Midcap 150`, `Sensex`), Daily + Weekly trails, strictly truncated to the last **45 trading days (~2 full months)** of trail history, along with sector constituent drilldown data.
  - Integrate Neon Serverless Postgres single-row `JSONB` upsert (`rrg_snapshots` where `id = 'latest'`) with local fallback write to `data/rrg_snapshot.json`.

---

### Automated Unit & Data-Integrity Tests (`test_rrg_math.py` & `test_fetcher.py`)

- **Scope & Files:**
  - `tests/test_rrg_math.py`
  - `tests/test_fetcher.py`
- **Deliverables:**
  - Unit tests for `rrg_math.py`: verify `RS-Ratio` and `RS-Momentum` centering around `100`, quadrant boundary classification, heading angle (`0–360°`) wrap-around, velocity calculations, and NaN/short-series handling.
  - Unit and mocked integration tests for `fetcher.py` and `sectors.py`: verify all 34 sectors and 4 benchmarks are registered, NSE-to-`yfinance` fallback behavior, constituent payload schema, and 45-trading-day retention window enforcement in `build_snapshot.py`.

---

### Next.js + Apache ECharts Interactive Dashboard & Sector Drilldown UI (`src/web/`)

- **Scope & Files:**
  - `src/web/package.json`
  - `src/web/next.config.mjs`
  - `src/web/src/app/page.jsx`
  - `src/web/src/components/ControlBar.jsx`
  - `src/web/src/components/RRGChart.jsx`
  - `src/web/src/components/QuadrantCards.jsx`
  - `src/web/src/components/SectorDrawer.jsx`
- **Deliverables:**
  - Configure Next.js app and Apache ECharts dependencies in `src/web/package.json` and `src/web/next.config.mjs`.
  - Build `ControlBar.jsx`: benchmark switcher (`Nifty 50`, `Nifty 500`, `Midcap 150`, `Sensex`), Daily/Weekly toggle, Tail length slider (`1–45d`), Macro-Theme filter, and live "Refresh Now" button.
  - Build `RRGChart.jsx`: 4-quadrant Cartesian grid centered at `(100, 100)` (`Improving`, `Leading`, `Weakening`, `Lagging`) with sector trails, directional arrows, and animated Play timeline replay.
  - Build `QuadrantCards.jsx`: live grouped sector lists with heading angle & velocity badges.
  - Build `SectorDrawer.jsx`: interactive slide-over drawer triggered on sector node click to inspect top constituent stock metrics.

---

### GitHub Actions Cron Automation, Live Refresh API & Vercel Deployment (`sync_rrg.yml`, `run_pipeline.sh`, `route.js`, `deployment/`)

- **Scope & Files:**
  - `src/web/src/app/api/refresh/route.js`
  - `automation/run_pipeline.sh`
  - `.github/workflows/sync_rrg.yml`
  - `deployment/requirements.txt`
  - `deployment/vercel.json`
- **Deliverables:**
  - Implement `src/web/src/app/api/refresh/route.js` to dispatch the GitHub Actions `workflow_dispatch` event with a strict **2-minute rate-limit cooldown** (Manual Override from the live dashboard's `Refresh Now` button).
  - Implement `automation/run_pipeline.sh` and `.github/workflows/sync_rrg.yml` with the finalized Mon–Fri sync schedule and Neon Postgres `JSONB` upsert (`DATABASE_URL`):
    - **Intraday Live Sync (Mon–Fri):** Every 15–30 minutes during NSE market hours (`9:15 AM – 3:30 PM IST`).
    - **EOD Settlement Window (Mon–Fri):** Fixed 30-minute interval runs at `8:00 PM`, `8:30 PM`, and `9:00 PM IST` (`30 14 * * 1-5`, `0 15 * * 1-5`, `30 15 * * 1-5` UTC) to guarantee official NSE archives and `yfinance` daily bars are cleanly settled.
    - **Final Backup Safety Sync (Mon–Fri):** `10:30 PM IST` (`0 17 * * 1-5` UTC) to catch any late EOD feed adjustments.
  - Finalize `deployment/requirements.txt` for the Python runner and `deployment/vercel.json` for Vercel hosting of `src/web/`.


---

## Hybrid Data Ingestion & Sector Registry (`sectors.py` & `fetcher.py`)

- **Sector & Benchmark Registry (`src/engine/sectors.py`):**
  - **Benchmarks (`BENCHMARKS`, 4 indices):** `NIFTY 50` (`^NSEI`), `NIFTY 500` (`^CRSLDX`), `NIFTY MIDCAP 150` (`^NSMIDCP`), and `BSE SENSEX` (`^BSESN`, `yfinance`-only).
  - **Sectors (`SECTORS`, 38 NSE indices):** Organized across 7 `macro_theme` groups (`Financials`, `Tech & Telecom`, `Manufacturing & Capex`, `Consumption`, `Healthcare`, `Commodities & Energy`, `Broad & Services`). Each entry stores `id`, `name`, `nse_index_name`, `yfinance_ticker` (or `None` for NSE-only indices), `macro_theme`, and `color`.
  - **Lookup Helpers:** `get_all_sectors()`, `get_benchmarks()`, `get_sectors_by_theme(theme)`, and `get_sector_by_id(sector_id)`.
- **Hybrid Fetcher (`src/engine/fetcher.py`):**
  - **`NSESession`:** Maintains a `requests.Session` with full browser CORS/AJAX headers (`Sec-Fetch-Dest: empty`, `Sec-Fetch-Mode: cors`, `Sec-Fetch-Site: same-origin`, `X-Requested-With: XMLHttpRequest`), performs a two-step cookie warm-up (`https://www.nseindia.com` followed by `/market-data/live-equity-market`), applies polite rate-limiting (`0.35s` delay), and executes exponential backoff retries with automatic cookie re-warming on `401`/`403`.
  - **Primary + Fallback OHLCV (`fetch_index_history` / `fetch_universe_data`):** Pulls at least 120 trading days of daily `Date`, `Open`, `High`, `Low`, `Close` using a 3-tier priority order: (1) official NSE `indicesHistory` + live `allIndices` overlay (`"nse"`), (2) batched `yfinance` index ticker fallback (`"yfinance_index"`), and (3) **Tier 3 `constituent_proxy`**, which constructs an equal-weighted normalized Close index (base `100.0`) from the sector's `.NS` constituents in `SECTOR_CONSTITUENTS_FALLBACK` over a batched `7mo` `yfinance` download so all 38/38 sectors always have full Daily & Weekly RRG trails.
  - **Constituent Drilldown (`fetch_sector_constituents`):** Queries NSE `equity-stockIndices` (with `Referer: /market-data/live-equity-market`) and returns the top 10 constituents sorted by `ffmc` with schema `{"symbol", "lastPrice", "pChange", "ffmc"}`. If NSE blocks or returns empty, automatically falls back to `yfinance` `.NS` constituent tickers (`SECTOR_CONSTITUENTS_FALLBACK`) with `.dropna()` handling so unsettled Yahoo Finance EOD `NaN` rows gracefully use the latest valid close and auto-recover on the next scheduled sync.
  - **Batch Orchestrator (`fetch_universe_data`):** Coordinates benchmark, sector, and constituent fetches in a single warmed session and emits a per-index `status` summary (`source`, `rows`, `latest_date`, `fetched_at_ist`).


---

## Quantitative JdK RRG Math & Rolling 45-Day Snapshot Builder (`rrg_math.py` & `build_snapshot.py`)

- **Deterministic JdK RRG Engine (`src/engine/rrg_math.py`):**
  - Pure NumPy + Pandas implementation (zero AI/ML models) operating on a 100+ trading-day lookback in memory.
  - **`compute_jdk_rrg`:** Aligns `sector_close` and `bench_close` on common dates, computes raw Relative Strength (`(sector / bench) * 100`), applies EMA smoothing (`span=period`), normalizes `RS-Ratio` via rolling Z-score centered at `100.0`, computes the smoothed rate of change of `RS-Ratio` for `RS-Momentum` centered at `100.0`, and trims output to `.tail(output_points)` (`45` trading days for Daily, `12` weeks for Weekly via `resample_to_weekly("W-FRI")`).
  - **Helpers:** `classify_quadrant` (`Leading`, `Weakening`, `Lagging`, `Improving`) and `compute_heading_and_velocity` (`atan2(dy, dx)` in `0–360°` and `hypot(dx, dy)`).
- **Full 38-Sector Constituent Fallback (`src/engine/fetcher.py`):**
  - `SECTOR_CONSTITUENTS_FALLBACK` maps all 38 registered NSE indices to 8 heavyweight `.NS` tickers each, ensuring constituent drilldowns remain populated even if NSE WAF blocks cloud IPs.
- **Snapshot Builder & Neon Postgres Uploader (`src/engine/build_snapshot.py`):**
  - Loads `.env` via `python-dotenv`, pulls all 4 benchmarks, 38 sectors, and top 10 constituents via `fetch_universe_data()`, computes Daily (45 trading days) and Weekly (12 weeks) RRG trails for each benchmark, and writes compact JSON to `data/rrg_snapshot.json`.
  - `upload_snapshot_to_neon` connects via `psycopg2` using `DATABASE_URL`, ensures `rrg_snapshots (id TEXT PRIMARY KEY, updated_at TIMESTAMPTZ, payload JSONB)` exists, upserts the single row `id = 'latest'` (~650 KB flat storage), and skips gracefully when `DATABASE_URL` is unset locally.
  - Template environment file added at `deployment/.env.example` (with `.env*` ignored in `.gitignore`).


---

## Automated Unit & Data-Integrity Tests (`test_rrg_math.py` & `test_fetcher.py`)

- **Test Dependencies (`deployment/requirements.txt`):** Includes `pytest>=8.0.0` for local and CI execution.
- **Deterministic Math Suite (`tests/test_rrg_math.py`):**
  - Uses synthetic `pandas.Series` and `numpy` fixtures with zero live network calls.
  - Verifies JdK `RS-Ratio` and `RS-Momentum` centering around `100.0`, strict 45-trading-day daily and 12-week (`W-FRI`) weekly retention caps, all 4 quadrant and `100.0` boundary classifications, cardinal and `[0.0, 360.0)` heading angle wrap-around, Euclidean velocity, and guards for short series, internal `NaN`s, misaligned dates, and flat zero-std ratios.
- **Registry & Mocked 3-Tier Fallback Suite (`tests/test_fetcher.py`):**
  - Uses `unittest.mock` and `monkeypatch` with zero live HTTP requests.
  - Validates all 4 benchmarks, 38 unique sectors, and full 38-sector `SECTOR_CONSTITUENTS_FALLBACK` coverage (including renamed tickers `LTM.NS`, `TIPSMUSIC.NS`, `KPIL.NS`, `LODHA.NS`, `TMPV.NS`).
  - Verifies Tier 1 -> Tier 2 (`>= 60` rows) -> Tier 3 (`constituent_proxy`) fallback transitions, base `100.0` synthetic proxy math, `NSESession` `401`/`403` circuit-breaking, `NaN`-stripped `yfinance` constituent fallback, graceful `upload_snapshot_to_neon` skip & mocked `psycopg2` upsert SQL, and `data/rrg_snapshot.json` schema/retention integrity.
- **Execution:** Run `pytest -v tests/` from the repository root.


---

## Interactive Web Dashboard & Sector Drilldown UI (`src/web/`)

- **App Configuration & Snapshot API (`src/web/package.json`, `next.config.mjs`, `src/app/api/snapshot/route.js`):**
  - Built with Next.js App Router, React, Apache ECharts (`echarts`), and `lucide-react`.
  - `/api/snapshot` queries `SELECT payload FROM rrg_snapshots WHERE id = 'latest' LIMIT 1` via `@neondatabase/serverless` when `process.env.DATABASE_URL` is set, or falls back to local `data/rrg_snapshot.json` via `fs/promises` with `Cache-Control: no-store`.
- **Institutional Theme System & Typography (`src/app/layout.jsx`, `src/app/globals.css`):**
  - Uses `Inter` (`--font-sans`) and `JetBrains Mono` (`--font-mono`) with `tabular-nums` on all numeric columns, coordinates, prices, and angles.
  - Supports instant Light (`#F8FAFC` / `#FFFFFF`) and Dark (`#0B0E11` / `#13171D`) mode switching persisted in `localStorage` with zero initial-load flash, synchronizing both page chrome and the ECharts canvas.
- **Component Architecture (`src/web/src/components/` & `src/web/src/lib/rrgHelpers.js`):**
  - **`ControlBar.jsx`:** Benchmark selector (`NIFTY 50`, `NIFTY 500`, `NIFTY MIDCAP 150`, `BSE SENSEX`), Daily (`45D`) / Weekly (`12W`) toggle, tail length slider (`1–45D` / `1–12W`), macro-theme pills, and sector search filter.
  - **`RRGChart.jsx`:** Responsive 4-quadrant ECharts canvas centered at `(100, 100)` with symmetric frame-locked bounds, graduated sector trails, hover dimming, tabular tooltips, and an integrated timeline playback bar (`Play/Pause`, `1x/2x` speed, step controls, and date scrubber).
  - **`QuadrantCards.jsx`:** Live 4-quadrant breakdown (`Leading`, `Improving`, `Weakening`, `Lagging`) synchronized with the active timeline date and sortable by `RS-Ratio`, `Velocity`, or `Day %`.
  - **`SectorDrawer.jsx`:** Slide-over constituent drilldown drawer displaying sector KPIs, data source badge (`NSE`, `Yahoo Index`, `Constituent Proxy`), and sortable top constituent stocks.
- **Local Development:** Run `cd src/web && npm run dev`.


---

## GitHub Actions Cron Automation, Live Refresh API & Vercel Deployment

- **On-Demand Refresh API (`src/web/src/app/api/refresh/route.js`):**
  - Enforces a **120-second cooldown** between remote triggers (returning HTTP `429` with `retry_after_sec`).
  - Returns HTTP `200` (`local_mode`) when `GITHUB_TOKEN` or `GITHUB_REPO` is unset so local development reloads `data/rrg_snapshot.json` cleanly.
  - Dispatches `sync_rrg.yml` via GitHub's `workflow_dispatch` REST API (`202` on success, sanitized `502` on upstream failure).
- **Pipeline Runner & Workflow (`automation/run_pipeline.sh`, `.github/workflows/sync_rrg.yml`):**
  - `run_pipeline.sh` runs `python -m pytest -v tests/` followed by `python -m src.engine.build_snapshot`.
  - Concurrency group `rrg-snapshot-sync` (`cancel-in-progress: false`) queues overlapping runs cleanly.

| Sync Window (Mon–Fri) | IST Time | UTC Cron |
| --- | --- | --- |
| Intraday Market Open | `9:15 AM IST` | `45 3 * * 1-5` |
| Intraday Live (30m) | `9:45 AM – 3:15 PM IST` | `15,45 4-9 * * 1-5` |
| Intraday Market Close | `3:30 PM IST` | `0 10 * * 1-5` |
| EOD Settlement Window | `8:00 PM`, `8:30 PM`, `9:00 PM IST` | `30 14 * * 1-5`, `0 15 * * 1-5`, `30 15 * * 1-5` |
| Backup Safety Sync | `10:30 PM IST` | `0 17 * * 1-5` |

- **Secrets & Environment Variables (`deployment/.env.example`, `deployment/vercel.json`):**
  - **GitHub Repository Secrets:** `DATABASE_URL` (Neon Serverless Postgres connection string).
  - **Vercel Environment Variables:** `DATABASE_URL`, `GITHUB_TOKEN` (Actions read/write scope), `GITHUB_REPO` (`owner/repo`), `GITHUB_BRANCH` (`main`).
- **Neon Postgres & Vercel Deployment Setup:**
  1. Create a Neon Serverless Postgres database and copy its pooled `DATABASE_URL` connection string.
  2. Add `DATABASE_URL` to **GitHub → Settings → Secrets and variables → Actions**.
  3. Import the repository into **Vercel** with **Root Directory: `src/web`**, add `DATABASE_URL`, `GITHUB_TOKEN`, `GITHUB_REPO`, and `GITHUB_BRANCH`, and deploy (`deployment/vercel.json` configures `no-store` headers for `/api/snapshot` and `/api/refresh`).

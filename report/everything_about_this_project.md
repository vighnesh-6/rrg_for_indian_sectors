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
│      - No artificial KB size cap; safely bounded under Cloudflare R2's 10 GB  │
│        free tier via rolling 2-month time window                             │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │ Overwrites latest snapshot
                                       ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ 2. CLOUD STORAGE & AUTOMATION LAYER (Cloudflare R2 + GitHub Actions)         │
│  • Cloudflare R2 Bucket (rrg_snapshot.json):                               │
│      - Stores multi-benchmark (Nifty 50 / Nifty 500 / Sensex), Daily +       │
│        Weekly trails, and sector constituent drilldown data                  │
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
  - Integrate Cloudflare R2 upload (`rrg_snapshot.json`) via S3-compatible client with local fallback write to `data/rrg_snapshot.json`.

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
  - Implement `automation/run_pipeline.sh` and `.github/workflows/sync_rrg.yml` with the finalized Mon–Fri sync schedule and Cloudflare R2 upload (`rrg_snapshot.json`):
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
  - **Primary + Fallback OHLCV (`fetch_index_history`):** Pulls at least 120 trading days of daily `Date`, `Open`, `High`, `Low`, `Close` from NSE `indicesHistory` and overlays today's live price from `allIndices`. Automatically falls back to `yfinance.download(..., period="6mo", interval="1d")` whenever NSE returns empty/errors and `yfinance_ticker` is defined.
  - **Constituent Drilldown (`fetch_sector_constituents`):** Queries NSE `equity-stockIndices` (with `Referer: /market-data/live-equity-market`) and returns the top 10 constituents sorted by `ffmc` with schema `{"symbol", "lastPrice", "pChange", "ffmc"}`. If NSE blocks or returns empty, automatically falls back to `yfinance` `.NS` constituent tickers (`SECTOR_CONSTITUENTS_FALLBACK`) with `.dropna()` handling so unsettled Yahoo Finance EOD `NaN` rows gracefully use the latest valid close and auto-recover on the next scheduled sync.
  - **Batch Orchestrator (`fetch_universe_data`):** Coordinates benchmark, sector, and constituent fetches in a single warmed session and emits a per-index `status` summary (`source`, `rows`, `latest_date`, `fetched_at_ist`).

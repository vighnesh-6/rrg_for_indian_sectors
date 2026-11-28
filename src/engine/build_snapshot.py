"""Rolling 45-trading-day RRG snapshot generator and Neon Postgres uploader."""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
from collections import Counter
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
from dotenv import load_dotenv

from src.engine.fetcher import fetch_universe_data
from src.engine.rrg_math import (
    compute_heading_and_velocity,
    compute_jdk_rrg,
    resample_to_weekly,
)
from src.engine.sectors import IndexEntry, get_all_sectors, get_benchmarks

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SNAPSHOT_PATH = REPO_ROOT / "data" / "rrg_snapshot.json"
DAILY_WINDOW = 45
WEEKLY_WINDOW = 12


def _close_series(df: pd.DataFrame) -> pd.Series:
    """Extract a Date-indexed Close Series from a normalized OHLCV DataFrame."""
    if df is None or df.empty or "Close" not in df.columns:
        return pd.Series(dtype=float)
    series = df.set_index("Date")["Close"].dropna()
    series.index = pd.to_datetime(series.index)
    return series.sort_index()


def _build_sector_payload(
    sector: IndexEntry,
    sec_close: pd.Series,
    bench_close: pd.Series,
    timeframe: str,
) -> dict[str, Any] | None:
    """Compute RRG trail and summary metrics for one sector against one benchmark."""
    if sec_close.empty or bench_close.empty:
        return None

    if timeframe == "weekly":
        rrg_df = compute_jdk_rrg(
            resample_to_weekly(sec_close),
            resample_to_weekly(bench_close),
            period=10,
            output_points=WEEKLY_WINDOW,
        )
    else:
        rrg_df = compute_jdk_rrg(
            sec_close,
            bench_close,
            period=14,
            output_points=DAILY_WINDOW,
        )

    if rrg_df.empty:
        return None

    trail = [
        {
            "date": idx.strftime("%Y-%m-%d"),
            "rs_ratio": round(float(row["rs_ratio"]), 4),
            "rs_momentum": round(float(row["rs_momentum"]), 4),
        }
        for idx, row in rrg_df.iterrows()
    ]

    latest_point = trail[-1]
    heading_angle, velocity = compute_heading_and_velocity(trail)

    latest_close = round(float(sec_close.iloc[-1]), 2)
    prev_close = float(sec_close.iloc[-2]) if len(sec_close) >= 2 else latest_close
    day_chg_pct = round(((latest_close - prev_close) / prev_close) * 100.0, 2) if prev_close else 0.0

    return {
        "id": sector["id"],
        "name": sector["name"],
        "macro_theme": sector["macro_theme"],
        "color": sector["color"],
        "latest_close": latest_close,
        "day_chg_pct": day_chg_pct,
        "rs_ratio": latest_point["rs_ratio"],
        "rs_momentum": latest_point["rs_momentum"],
        "quadrant": str(rrg_df["quadrant"].iloc[-1]),
        "heading_angle": heading_angle,
        "velocity": velocity,
        "trail": trail,
    }


def upload_snapshot_to_neon(payload: dict[str, Any]) -> bool:
    """Upsert the generated snapshot JSONB into Neon Serverless Postgres."""
    database_url = (os.environ.get("DATABASE_URL") or "").strip()
    if not database_url:
        logger.info(
            "DATABASE_URL not set — skipping Neon upload, local snapshot saved to data/rrg_snapshot.json"
        )
        return False

    import psycopg2

    conn = psycopg2.connect(database_url)
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS rrg_snapshots (
                        id TEXT PRIMARY KEY,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        payload JSONB NOT NULL
                    );
                    """
                )
                cur.execute(
                    """
                    INSERT INTO rrg_snapshots (id, updated_at, payload)
                    VALUES ('latest', NOW(), %s::jsonb)
                    ON CONFLICT (id) DO UPDATE
                    SET updated_at = EXCLUDED.updated_at,
                        payload = EXCLUDED.payload;
                    """,
                    (json.dumps(payload, separators=(",", ":")),),
                )
    finally:
        conn.close()

    logger.info("Upserted latest RRG snapshot into Neon Postgres (rrg_snapshots.id='latest')")
    return True


def build_snapshot(
    output_path: Path = DEFAULT_SNAPSHOT_PATH,
    upload: bool = True,
    lookback_days: int = 150,
) -> dict[str, Any]:
    """Fetch universe data, compute multi-benchmark RRG trails, save JSON, and upload."""
    universe = fetch_universe_data(
        lookback_days=lookback_days,
        include_constituents=True,
        top_n_constituents=10,
    )

    benchmarks = get_benchmarks()
    sectors = get_all_sectors()

    bench_closes = {
        b["id"]: _close_series(universe["benchmarks"].get(b["id"]))
        for b in benchmarks
    }
    sector_closes = {
        s["id"]: _close_series(universe["sectors"].get(s["id"]))
        for s in sectors
    }

    data_by_benchmark: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for bench in benchmarks:
        b_close = bench_closes.get(bench["id"], pd.Series(dtype=float))
        daily_entries: list[dict[str, Any]] = []
        weekly_entries: list[dict[str, Any]] = []

        for sector in sectors:
            s_close = sector_closes.get(sector["id"], pd.Series(dtype=float))
            daily_item = _build_sector_payload(sector, s_close, b_close, "daily")
            if daily_item is not None:
                daily_entries.append(daily_item)

            weekly_item = _build_sector_payload(sector, s_close, b_close, "weekly")
            if weekly_item is not None:
                weekly_entries.append(weekly_item)

        data_by_benchmark[bench["name"]] = {
            "daily": daily_entries,
            "weekly": weekly_entries,
        }

    # Build sorted list of the last 45 trading dates from primary benchmark
    primary_bench_close = bench_closes.get("nifty_50", pd.Series(dtype=float))
    if not primary_bench_close.empty:
        dates = [
            ts.strftime("%Y-%m-%d")
            for ts in primary_bench_close.tail(DAILY_WINDOW).index
        ]
    else:
        dates = []

    now_ist = dt.datetime.now(IST)
    source_counts = dict(Counter(item["source"] for item in universe["status"].values()))
    sector_sources = {
        s["id"]: universe["status"].get(s["id"], {}).get("source", "unavailable")
        for s in sectors
    }

    payload: dict[str, Any] = {
        "meta": {
            "updated_at_ist": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
            "updated_iso": now_ist.isoformat(timespec="seconds"),
            "window_trading_days": DAILY_WINDOW,
            "benchmarks": [b["name"] for b in benchmarks],
            "sector_count": len(sectors),
            "sources": source_counts,
            "sector_sources": sector_sources,
        },
        "dates": dates,
        "data": data_by_benchmark,
        "constituents": universe["constituents"],
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))

    size_kb = round(output_path.stat().st_size / 1024.0, 2)
    logger.info("Saved local RRG snapshot to %s (%.2f KB)", output_path, size_kb)

    if upload:
        upload_snapshot_to_neon(payload)

    return payload


if __name__ == "__main__":
    build_snapshot()

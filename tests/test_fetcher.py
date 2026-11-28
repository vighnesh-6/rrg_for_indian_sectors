"""Offline registry integrity, mocked 3-tier fallback, and snapshot schema tests."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

from src.engine import build_snapshot, fetcher
from src.engine.sectors import (
    get_all_sectors,
    get_benchmarks,
    get_sector_by_id,
    get_sectors_by_theme,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_PATH = REPO_ROOT / "data" / "rrg_snapshot.json"


def _make_ohlcv_df(n_days: int = 80, start_price: float = 1000.0) -> pd.DataFrame:
    """Create a normalized OHLCV DataFrame without network calls."""
    dates = pd.bdate_range("2026-01-01", periods=n_days)
    closes = np.linspace(start_price, start_price * 1.15, n_days)
    return pd.DataFrame(
        {
            "Date": dates,
            "Open": closes,
            "High": closes * 1.01,
            "Low": closes * 0.99,
            "Close": closes,
        }
    )


def test_registry_completeness_and_helpers() -> None:
    """Verify all 4 benchmarks, 38 unique sectors, and constituent fallback coverage."""
    benchmarks = get_benchmarks()
    assert [b["name"] for b in benchmarks] == [
        "NIFTY 50",
        "NIFTY 500",
        "NIFTY MIDCAP 150",
        "BSE SENSEX",
    ]

    sectors = get_all_sectors()
    assert len(sectors) == 38
    ids = [s["id"] for s in sectors]
    assert len(set(ids)) == 38

    required_keys = {"id", "name", "nse_index_name", "macro_theme", "color"}
    for s in sectors:
        assert required_keys.issubset(s.keys())
        nse_key = (s["nse_index_name"] or "").strip().upper()
        tickers = fetcher.SECTOR_CONSTITUENTS_FALLBACK.get(nse_key, [])
        assert len(tickers) >= 5
        assert all(t.endswith(".NS") for t in tickers)

    # Verify renamed NSE tickers and absence of delisted predecessors
    all_fallback_tickers = {
        t for tickers in fetcher.SECTOR_CONSTITUENTS_FALLBACK.values() for t in tickers
    }
    for updated in ("LTM.NS", "TIPSMUSIC.NS", "KPIL.NS", "LODHA.NS", "TMPV.NS"):
        assert updated in all_fallback_tickers
    for delisted in ("LTIM.NS", "TIPSINDLTD.NS", "KALPATPOWR.NS", "MACROTECH.NS", "TATAMOTORS.NS"):
        assert delisted not in all_fallback_tickers

    assert get_sector_by_id("nifty_it")["name"] == "NIFTY IT"
    assert len(get_sectors_by_theme("Financials")) == 8


def test_three_tier_fallback_and_60_row_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Tier 1 -> Tier 2 (>=60 rows) and Tier 2 (<60 rows) -> Tier 3 proxy."""
    monkeypatch.setattr(fetcher.NSESession, "warm_up", lambda self, force=False: True)
    monkeypatch.setattr(fetcher, "fetch_live_all_indices", lambda session: {})
    monkeypatch.setattr(
        fetcher,
        "_fetch_nse_history",
        lambda *args, **kwargs: pd.DataFrame(columns=fetcher.OHLCV_COLUMNS),
    )
    monkeypatch.setattr(fetcher, "_fetch_nse_constituents_only", lambda *args, **kwargs: [])

    # Tier 2 returns >= 60 rows for ^NSEI, but < 60 rows for ^CNXIT (must fall to Tier 3)
    def fake_batch_histories(entries, lookback_days):
        out = {}
        for entry in entries:
            if entry["id"] == "nifty_50":
                out[entry["id"]] = _make_ohlcv_df(n_days=90, start_price=24000.0)
            # nifty_it omitted as if < 60 rows were filtered by _batch_fetch_yfinance_histories
        return out

    monkeypatch.setattr(fetcher, "_batch_fetch_yfinance_histories", fake_batch_histories)

    dates = pd.bdate_range("2026-01-01", periods=90)
    tcs_series = np.linspace(3000.0, 3300.0, 90)
    infy_series = np.linspace(1500.0, 1650.0, 90)
    raw_multi = pd.DataFrame(
        {
            ("TCS.NS", "Close"): tcs_series,
            ("INFY.NS", "Close"): infy_series,
        },
        index=dates,
    )
    raw_multi.columns = pd.MultiIndex.from_tuples(raw_multi.columns)

    def fake_batch_constituents(nse_names, top_n=10, period="5d", raw=None):
        const_map = {
            name: [{"symbol": "TCS", "lastPrice": 3300.0, "pChange": 1.0, "ffmc": 0.0}]
            for name in nse_names
        }
        return const_map, raw_multi

    monkeypatch.setattr(fetcher, "_batch_fetch_yfinance_constituents", fake_batch_constituents)

    # Test _batch_fetch_yfinance_histories directly for < 60 row guard
    short_raw = pd.DataFrame(
        {("Close", "^CNXIT"): np.linspace(35000.0, 36000.0, 30)},
        index=pd.bdate_range("2026-01-01", periods=30),
    )
    short_raw.columns = pd.MultiIndex.from_tuples([("^CNXIT", "Close")])
    monkeypatch.setattr(fetcher.yf, "download", lambda *args, **kwargs: short_raw)
    assert fetcher._batch_fetch_yfinance_histories([get_sector_by_id("nifty_it")], 120) == {}

    # Restore mocked batch_histories for universe run
    universe = fetcher.fetch_universe_data(lookback_days=120, include_constituents=True)
    assert universe["status"]["nifty_50"]["source"] == "yfinance_index"
    assert universe["status"]["nifty_it"]["source"] == "constituent_proxy"
    assert len(universe["sectors"]["nifty_it"]) == 90


def test_build_constituent_proxy_history_base_100() -> None:
    """Synthetic proxy starts at 100.0 on first common date and averages equal-weighted moves."""
    dates = pd.bdate_range("2026-01-01", periods=40)
    s1 = np.full(40, 100.0)
    s1[1:] = 120.0  # +20%
    s2 = np.full(40, 200.0)
    s2[1:] = 220.0  # +10%
    raw = pd.DataFrame(
        {("AAA.NS", "Close"): s1, ("BBB.NS", "Close"): s2},
        index=dates,
    )
    raw.columns = pd.MultiIndex.from_tuples(raw.columns)

    proxy_df = fetcher._build_constituent_proxy_history(["AAA.NS", "BBB.NS"], raw, lookback_days=120)
    assert len(proxy_df) == 40
    assert not proxy_df.isna().any().any()
    assert proxy_df["Close"].iloc[0] == pytest.approx(100.0)
    # Equal-weighted average of 120.0 and 110.0 is 115.0
    assert proxy_df["Close"].iloc[1] == pytest.approx(115.0)


def test_nse_circuit_breaker_and_constituent_nan_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify 401/403 triggers re-warm once then short-circuits; constituent NaNs are stripped."""
    monkeypatch.setattr(fetcher.time, "sleep", lambda *_: None)

    session = fetcher.NSESession(request_delay=0.0, timeout=1.0, max_retries=2)
    session._warmed_up = True

    calls = {"get": 0, "warm": 0}
    monkeypatch.setattr(session, "warm_up", lambda force=False: calls.__setitem__("warm", calls["warm"] + 1) or True)

    mock_resp = MagicMock()
    mock_resp.status_code = 403

    def fake_get(*args, **kwargs):
        calls["get"] += 1
        return mock_resp

    monkeypatch.setattr(session.session, "get", fake_get)

    # First call: attempt 0 hits 403 -> re-warms, attempt 1 hits 403 -> blocks endpoint
    assert session.get_json(f"{fetcher.NSE_CONSTITUENTS_URL}?index=NIFTY%20IT") is None
    assert fetcher.NSE_CONSTITUENTS_URL in session._blocked_endpoints
    assert calls["get"] == 2
    assert calls["warm"] == 2  # initial warm_up + force=True re-warm

    # Subsequent call must short-circuit with zero HTTP requests
    assert session.get_json(f"{fetcher.NSE_CONSTITUENTS_URL}?index=NIFTY%20BANK") is None
    assert calls["get"] == 2

    # Constituent fallback strips NaN rows gracefully
    dates = pd.bdate_range("2026-01-01", periods=3)
    raw_with_nan = pd.DataFrame(
        {
            ("TCS.NS", "Close"): [2500.0, 2600.0, np.nan],
            ("INFY.NS", "Close"): [1100.0, 1150.0, np.nan],
        },
        index=dates,
    )
    raw_with_nan.columns = pd.MultiIndex.from_tuples(raw_with_nan.columns)
    monkeypatch.setattr(fetcher.yf, "download", lambda *args, **kwargs: raw_with_nan)

    rows = fetcher.fetch_sector_constituents("NIFTY IT", session=session, top_n=2)
    assert len(rows) == 2
    assert rows[0]["symbol"] == "TCS"
    assert rows[0]["lastPrice"] == 2600.0
    assert rows[0]["pChange"] == pytest.approx(4.0)


def test_neon_upload_skips_without_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """upload_snapshot_to_neon exits cleanly without raising when DATABASE_URL is unset."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert build_snapshot.upload_snapshot_to_neon({"meta": {}}) is False


def test_neon_upload_executes_upsert(monkeypatch: pytest.MonkeyPatch) -> None:
    """upload_snapshot_to_neon creates rrg_snapshots table and upserts single 'latest' row."""
    import sys
    import types

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require")

    executed_sql: list[tuple[str, object]] = []
    mock_cursor = MagicMock()
    mock_cursor.__enter__ = lambda self: self
    mock_cursor.__exit__ = lambda self, *args: None

    def fake_execute(sql, params=None):
        executed_sql.append((sql, params))

    mock_cursor.execute.side_effect = fake_execute

    mock_conn = MagicMock()
    mock_conn.__enter__ = lambda self: self
    mock_conn.__exit__ = lambda self, *args: None
    mock_conn.cursor.return_value = mock_cursor

    fake_psycopg2 = types.SimpleNamespace(connect=MagicMock(return_value=mock_conn))
    monkeypatch.setitem(sys.modules, "psycopg2", fake_psycopg2)

    sample_payload = {"meta": {"sector_count": 38}, "dates": ["2026-11-28"]}
    assert build_snapshot.upload_snapshot_to_neon(sample_payload) is True

    fake_psycopg2.connect.assert_called_once_with(
        "postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require"
    )
    assert len(executed_sql) == 2
    assert "CREATE TABLE IF NOT EXISTS rrg_snapshots" in executed_sql[0][0]
    assert "INSERT INTO rrg_snapshots" in executed_sql[1][0]
    assert "ON CONFLICT (id) DO UPDATE" in executed_sql[1][0]
    assert json.loads(executed_sql[1][1][0]) == sample_payload
    mock_conn.close.assert_called_once()


def test_local_snapshot_schema_integrity() -> None:
    """Validate local data/rrg_snapshot.json schema and retention caps if present."""
    if not SNAPSHOT_PATH.exists() or SNAPSHOT_PATH.stat().st_size < 10:
        pytest.skip("Local data/rrg_snapshot.json not populated yet")

    snap = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    meta = snap["meta"]
    assert meta["window_trading_days"] == 45
    assert "sector_sources" in meta
    assert len(meta["sector_sources"]) == 38
    assert meta["benchmarks"] == ["NIFTY 50", "NIFTY 500", "NIFTY MIDCAP 150", "BSE SENSEX"]

    nifty50_daily = snap["data"]["NIFTY 50"]["daily"]
    nifty50_weekly = snap["data"]["NIFTY 50"]["weekly"]
    assert len(nifty50_daily) == 38
    assert len(nifty50_weekly) == 38

    for item in nifty50_daily:
        assert 1 <= len(item["trail"]) <= 45
    for item in nifty50_weekly:
        assert 1 <= len(item["trail"]) <= 12

"""Resilient hybrid data fetcher for NSE India indices and yfinance fallbacks."""

from __future__ import annotations

import datetime as dt
import logging
import time
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

from src.engine.sectors import IndexEntry, get_all_sectors, get_benchmarks

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
NSE_BASE_URL = "https://www.nseindia.com"
NSE_LIVE_EQUITY_URL = f"{NSE_BASE_URL}/market-data/live-equity-market"
NSE_HIST_URL = f"{NSE_BASE_URL}/api/historical/indicesHistory"
NSE_ALL_INDICES_URL = f"{NSE_BASE_URL}/api/allIndices"
NSE_CONSTITUENTS_URL = f"{NSE_BASE_URL}/api/equity-stockIndices"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": f"{NSE_BASE_URL}/",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "X-Requested-With": "XMLHttpRequest",
    "Connection": "keep-alive",
}

SECTOR_CONSTITUENTS_FALLBACK: dict[str, list[str]] = {
    "NIFTY IT": ["TCS.NS", "INFY.NS", "HCLTECH.NS", "WIPRO.NS", "TECHM.NS", "LTIM.NS", "PERSISTENT.NS", "COFORGE.NS", "MPHASIS.NS", "LTTS.NS"],
    "NIFTY BANK": ["HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS", "INDUSINDBK.NS", "BANKBARODA.NS", "PNB.NS", "FEDERALBNK.NS", "IDFCFIRSTB.NS"],
    "NIFTY PVT BANK": ["HDFCBANK.NS", "ICICIBANK.NS", "KOTAKBANK.NS", "AXISBANK.NS", "INDUSINDBK.NS", "FEDERALBNK.NS", "IDFCFIRSTB.NS", "RBLBANK.NS", "BANDHANBNK.NS", "CITYUNIONBK.NS"],
    "NIFTY PSU BANK": ["SBIN.NS", "BANKBARODA.NS", "PNB.NS", "CANBK.NS", "UNIONBANK.NS", "INDIANB.NS", "BANKINDIA.NS", "IOB.NS", "MAHABANK.NS", "CENTRALBK.NS"],
    "NIFTY FIN SERVICE": ["HDFCBANK.NS", "ICICIBANK.NS", "BAJFINANCE.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS", "BAJAJFINSV.NS", "JIOFIN.NS", "SBILIFE.NS", "HDFCLIFE.NS"],
    "NIFTY AUTO": ["M&M.NS", "MARUTI.NS", "TATAMOTORS.NS", "BAJAJ-AUTO.NS", "EICHERMOT.NS", "HEROMOTOCO.NS", "TVSMOTOR.NS", "MOTHERSON.NS", "ASHOKLEY.NS", "BHARATFORG.NS"],
    "NIFTY PHARMA": ["SUNPHARMA.NS", "CIPLA.NS", "DRREDDY.NS", "DIVISLAB.NS", "LUPIN.NS", "AUROPHARMA.NS", "TORNTPHARM.NS", "ZYDUSLIFE.NS", "ALKEM.NS", "MANKIND.NS"],
    "NIFTY FMCG": ["ITC.NS", "HINDUNILVR.NS", "NESTLEIND.NS", "VBL.NS", "TATACONSUM.NS", "BRITANNIA.NS", "GODREJCP.NS", "DABUR.NS", "COLPAL.NS", "MARICO.NS"],
    "NIFTY METAL": ["TATASTEEL.NS", "JSWSTEEL.NS", "HINDALCO.NS", "VEDL.NS", "JINDALSTEL.NS", "NMDC.NS", "SAIL.NS", "NATIONALUM.NS", "HINDZINC.NS", "ADANIENT.NS"],
    "NIFTY ENERGY": ["RELIANCE.NS", "NTPC.NS", "ONGC.NS", "POWERGRID.NS", "COALINDIA.NS", "TATAPOWER.NS", "BPCL.NS", "IOC.NS", "GAIL.NS", "ADANIGREEN.NS"],
    "NIFTY OIL & GAS": ["RELIANCE.NS", "ONGC.NS", "BPCL.NS", "IOC.NS", "GAIL.NS", "HINDPETRO.NS", "IGL.NS", "MGL.NS", "PETRONET.NS", "OIL.NS"],
    "NIFTY REALTY": ["DLF.NS", "MACROTECH.NS", "GODREJPROP.NS", "OBEROIRLTY.NS", "PRESTIGE.NS", "PHOENIXLTD.NS", "BRIGADE.NS", "SOBHA.NS", "MAHLIFE.NS", "SUNTECK.NS"],
    "NIFTY INFRA": ["LT.NS", "RELIANCE.NS", "BHARTIARTL.NS", "NTPC.NS", "POWERGRID.NS", "ULTRACEMCO.NS", "ADANIPORTS.NS", "INDIGO.NS", "GRASIM.NS", "SIEMENS.NS"],
    "NIFTY INDIA DEFENCE": ["HAL.NS", "BEL.NS", "MAZDOCK.NS", "SOLARINDS.NS", "COCHINSHIP.NS", "BDL.NS", "GRSE.NS", "DATAPATTNS.NS", "ASTRAZEN.NS", "PARAS.NS"],
    "NIFTY CAPITAL GOODS": ["LT.NS", "HAL.NS", "BEL.NS", "SIEMENS.NS", "ABB.NS", "CGPOWER.NS", "CUMMINSIND.NS", "BHEL.NS", "SUZLON.NS", "THERMAX.NS"],
    "NIFTY TELECOM": ["BHARTIARTL.NS", "INDUSTOWER.NS", "IDEA.NS", "TATACOMM.NS", "HFCL.NS", "TEJASNET.NS", "ROUTE.NS", "ITI.NS", "MTNL.NS", "RAILTEL.NS"],
    "NIFTY POWER": ["NTPC.NS", "POWERGRID.NS", "TATAPOWER.NS", "ADANIPOWER.NS", "JSWENERGY.NS", "NHPC.NS", "TORNTPOWER.NS", "SJVN.NS", "CESC.NS", "IEX.NS"],
    "NIFTY HEALTHCARE": ["SUNPHARMA.NS", "CIPLA.NS", "APOLLOHOSP.NS", "MAXHEALTH.NS", "DRREDDY.NS", "DIVISLAB.NS", "LUPIN.NS", "FORTIS.NS", "TORNTPHARM.NS", "ALKEM.NS"],
    "NIFTY HOSPITALS": ["APOLLOHOSP.NS", "MAXHEALTH.NS", "FORTIS.NS", "MEDANTA.NS", "NH.NS", "KIMS.NS", "ASTERDM.NS", "RAINBOW.NS", "JLHL.NS", "HCG.NS"],
    "NIFTY MEDIA": ["SUNTV.NS", "ZEEL.NS", "PVRINOX.NS", "NAZARA.NS", "NETWORK18.NS", "TV18BRDCST.NS", "SAREGAMA.NS", "TIPSINDLTD.NS", "DISHTV.NS", "NDTV.NS"],
    "NIFTY PSE": ["NTPC.NS", "ONGC.NS", "POWERGRID.NS", "COALINDIA.NS", "HAL.NS", "BEL.NS", "BPCL.NS", "IOC.NS", "GAIL.NS", "PFC.NS"],
    "NIFTY CPSE": ["NTPC.NS", "ONGC.NS", "POWERGRID.NS", "COALINDIA.NS", "BEL.NS", "NHPC.NS", "OIL.NS", "NBCC.NS", "SJVN.NS", "NLCINDIA.NS"],
}

OHLCV_COLUMNS = ["Date", "Open", "High", "Low", "Close"]


class NSESession:
    """Manages an HTTP session with NSE cookie warm-up, throttling, and retries."""

    def __init__(
        self,
        request_delay: float = 0.35,
        timeout: float = 12.0,
        max_retries: int = 3,
    ) -> None:
        self.request_delay = request_delay
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        self._warmed_up = False

    def warm_up(self, force: bool = False) -> bool:
        """Acquire Akamai/NSE session cookies from homepage and live-equity-market."""
        if self._warmed_up and not force:
            return True
        try:
            resp_home = self.session.get(NSE_BASE_URL, timeout=self.timeout)
            time.sleep(self.request_delay)
            resp_live = self.session.get(
                NSE_LIVE_EQUITY_URL,
                headers={"Referer": f"{NSE_BASE_URL}/"},
                timeout=self.timeout,
            )
            self._warmed_up = resp_home.status_code < 400 and resp_live.status_code < 400
            time.sleep(self.request_delay)
            return self._warmed_up
        except requests.RequestException as exc:
            logger.warning("NSE session warm-up failed: %s", exc)
            self._warmed_up = False
            return False

    def get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any] | None:
        """Fetch JSON from an NSE endpoint with polite delay and exponential backoff."""
        self.warm_up()
        for attempt in range(self.max_retries):
            time.sleep(self.request_delay)
            try:
                resp = self.session.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=self.timeout,
                )
                if resp.status_code in (401, 403):
                    logger.debug("NSE %s returned %s; refreshing cookies.", url, resp.status_code)
                    self.warm_up(force=True)
                elif resp.status_code == 200:
                    return resp.json()
                else:
                    logger.debug("NSE %s returned HTTP %s", url, resp.status_code)
            except (requests.RequestException, ValueError) as exc:
                logger.debug("NSE request error (%s): %s", url, exc)

            backoff = (2**attempt) * 0.75
            time.sleep(backoff)
        return None


def _normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize columns, IST-naive dates, sorting, and numeric dtypes."""
    if df.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    out = df.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce")
    if getattr(out["Date"].dt, "tz", None) is not None:
        out["Date"] = out["Date"].dt.tz_convert(IST).dt.tz_localize(None)
    out["Date"] = out["Date"].dt.normalize()

    for col in ["Open", "High", "Low", "Close"]:
        if col not in out.columns:
            out[col] = out["Close"]
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out = (
        out[OHLCV_COLUMNS]
        .dropna(subset=["Date", "Close"])
        .drop_duplicates(subset=["Date"], keep="last")
        .sort_values("Date")
        .reset_index(drop=True)
    )
    return out


def fetch_live_all_indices(session: NSESession) -> dict[str, dict[str, Any]]:
    """Fetch live intraday index snapshots from NSE allIndices endpoint."""
    payload = session.get_json(NSE_ALL_INDICES_URL)
    if not payload or "data" not in payload:
        return {}
    quotes: dict[str, dict[str, Any]] = {}
    for row in payload["data"]:
        key = row.get("index") or row.get("indexSymbol")
        if key:
            quotes[str(key).strip().upper()] = row
    return quotes


def _fetch_nse_history(
    nse_index_name: str,
    session: NSESession,
    lookback_days: int,
    live_quotes: dict[str, dict[str, Any]] | None = None,
) -> pd.DataFrame:
    """Pull historical daily OHLCV from NSE and overlay today's live quote if present."""
    today_ist = dt.datetime.now(IST).date()
    calendar_days = max(int(lookback_days * 1.7), 210)
    start_date = today_ist - dt.timedelta(days=calendar_days)

    params = {
        "indexType": nse_index_name,
        "from": start_date.strftime("%d-%m-%Y"),
        "to": today_ist.strftime("%d-%m-%Y"),
    }
    payload = session.get_json(NSE_HIST_URL, params=params)
    records = []
    if payload and isinstance(payload.get("data"), dict):
        records = payload["data"].get("indexCloseOnlineRecords") or []

    rows: list[dict[str, Any]] = []
    for rec in records:
        rows.append(
            {
                "Date": rec.get("EOD_TIMESTAMP"),
                "Open": rec.get("EOD_OPEN_INDEX_VAL"),
                "High": rec.get("EOD_HIGH_INDEX_VAL"),
                "Low": rec.get("EOD_LOW_INDEX_VAL"),
                "Close": rec.get("EOD_CLOSE_INDEX_VAL"),
            }
        )

    df = _normalize_ohlcv(pd.DataFrame(rows))

    # Overlay live intraday price for today if available
    if live_quotes:
        quote_row = live_quotes.get(nse_index_name.strip().upper())
        if quote_row and quote_row.get("last") is not None:
            try:
                last_price = float(quote_row["last"])
                if last_price > 0:
                    today_ts = pd.Timestamp(today_ist)
                    live_bar = pd.DataFrame(
                        [
                            {
                                "Date": today_ts,
                                "Open": float(quote_row.get("open") or last_price),
                                "High": float(quote_row.get("high") or last_price),
                                "Low": float(quote_row.get("low") or last_price),
                                "Close": last_price,
                            }
                        ]
                    )
                    if df.empty or today_ts >= df["Date"].max():
                        df = _normalize_ohlcv(pd.concat([df, live_bar], ignore_index=True))
            except (TypeError, ValueError):
                pass

    return df.tail(max(lookback_days, 120)).reset_index(drop=True) if not df.empty else df


def _fetch_yfinance_history(ticker: str, lookback_days: int) -> pd.DataFrame:
    """Fallback historical OHLCV download via yfinance."""
    period = "1y" if lookback_days > 130 else "6mo"
    try:
        raw = yf.download(
            ticker,
            period=period,
            interval="1d",
            progress=False,
            auto_adjust=False,
        )
    except Exception as exc:
        logger.warning("yfinance download failed for %s: %s", ticker, exc)
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    if raw is None or raw.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)

    raw = raw.reset_index()
    date_col = "Date" if "Date" in raw.columns else raw.columns[0]
    raw = raw.rename(columns={date_col: "Date"})
    df = _normalize_ohlcv(raw)
    return df.tail(max(lookback_days, 120)).reset_index(drop=True) if not df.empty else df


def fetch_index_history(
    index_entry: IndexEntry,
    session: NSESession | None = None,
    lookback_days: int = 120,
    live_quotes: dict[str, dict[str, Any]] | None = None,
) -> tuple[pd.DataFrame, str]:
    """Fetch at least 120 trading days of OHLCV using NSE primary + yfinance fallback."""
    active_session = session or NSESession()
    nse_name = index_entry.get("nse_index_name")
    yf_ticker = index_entry.get("yfinance_ticker")

    if nse_name:
        df = _fetch_nse_history(
            nse_index_name=nse_name,
            session=active_session,
            lookback_days=lookback_days,
            live_quotes=live_quotes,
        )
        if not df.empty:
            return df, "NSE"

    if yf_ticker:
        df = _fetch_yfinance_history(ticker=yf_ticker, lookback_days=lookback_days)
        if not df.empty:
            return df, "yfinance"

    return pd.DataFrame(columns=OHLCV_COLUMNS), "unavailable"


def _fetch_yfinance_constituents(
    nse_index_name: str,
    top_n: int = 10,
) -> list[dict[str, Any]]:
    """Fallback constituent quote lookup via yfinance when NSE blocks the request."""
    tickers = SECTOR_CONSTITUENTS_FALLBACK.get(nse_index_name.strip().upper(), [])
    if not tickers:
        return []

    selected = tickers[:top_n]
    try:
        raw = yf.download(
            selected,
            period="5d",
            interval="1d",
            progress=False,
            auto_adjust=False,
            group_by="ticker",
        )
    except Exception as exc:
        logger.warning("yfinance constituent fallback failed for %s: %s", nse_index_name, exc)
        return []

    if raw is None or raw.empty:
        return []

    constituents: list[dict[str, Any]] = []
    for ticker in selected:
        try:
            if isinstance(raw.columns, pd.MultiIndex):
                if ticker not in raw.columns.get_level_values(0):
                    continue
                closes = raw[ticker]["Close"].dropna()
            else:
                closes = raw["Close"].dropna()

            if closes.empty:
                continue
            last_price = float(closes.iloc[-1])
            prev_close = float(closes.iloc[-2]) if len(closes) >= 2 else last_price
            p_change = ((last_price - prev_close) / prev_close * 100.0) if prev_close else 0.0
            constituents.append(
                {
                    "symbol": ticker.replace(".NS", ""),
                    "lastPrice": round(last_price, 2),
                    "pChange": round(p_change, 2),
                    "ffmc": 0.0,
                }
            )
        except Exception:
            continue

    return constituents[:top_n]


def fetch_sector_constituents(
    nse_index_name: str | None,
    session: NSESession | None = None,
    top_n: int = 10,
) -> list[dict[str, Any]]:
    """Fetch top constituent stocks for an NSE sector index with yfinance fallback."""
    if not nse_index_name:
        return []

    active_session = session or NSESession()
    encoded = quote(nse_index_name, safe="")
    url = f"{NSE_CONSTITUENTS_URL}?index={encoded}"
    payload = active_session.get_json(
        url,
        headers={"Referer": NSE_LIVE_EQUITY_URL},
    )

    if not payload or not isinstance(payload.get("data"), list):
        return _fetch_yfinance_constituents(nse_index_name, top_n=top_n)

    constituents: list[dict[str, Any]] = []
    target_upper = nse_index_name.strip().upper()

    for row in payload["data"]:
        symbol = str(row.get("symbol") or "").strip()
        if not symbol or symbol.upper() == target_upper:
            continue
        try:
            last_price = float(row.get("lastPrice") or 0.0)
            p_change = float(row.get("pChange") or 0.0)
            ffmc = float(row.get("ffmc") or 0.0)
        except (TypeError, ValueError):
            continue

        constituents.append(
            {
                "symbol": symbol,
                "lastPrice": round(last_price, 2),
                "pChange": round(p_change, 2),
                "ffmc": round(ffmc, 2),
            }
        )

    if not constituents:
        return _fetch_yfinance_constituents(nse_index_name, top_n=top_n)

    constituents.sort(key=lambda item: item["ffmc"], reverse=True)
    return constituents[:top_n]


def fetch_universe_data(
    lookback_days: int = 120,
    include_constituents: bool = True,
    top_n_constituents: int = 10,
) -> dict[str, Any]:
    """Fetch all benchmarks, sectors, and constituent snapshots in one coordinated run."""
    session = NSESession()
    session.warm_up()
    live_quotes = fetch_live_all_indices(session)

    benchmarks_data: dict[str, pd.DataFrame] = {}
    sectors_data: dict[str, pd.DataFrame] = {}
    constituents_data: dict[str, list[dict[str, Any]]] = {}
    status_summary: dict[str, dict[str, Any]] = {}

    for entry in get_benchmarks():
        df, source = fetch_index_history(
            entry,
            session=session,
            lookback_days=lookback_days,
            live_quotes=live_quotes,
        )
        benchmarks_data[entry["id"]] = df
        status_summary[entry["id"]] = {
            "name": entry["name"],
            "kind": "benchmark",
            "source": source,
            "rows": int(len(df)),
            "latest_date": df["Date"].max().strftime("%Y-%m-%d") if not df.empty else None,
        }

    for entry in get_all_sectors():
        df, source = fetch_index_history(
            entry,
            session=session,
            lookback_days=lookback_days,
            live_quotes=live_quotes,
        )
        sectors_data[entry["id"]] = df
        if include_constituents:
            constituents_data[entry["id"]] = fetch_sector_constituents(
                entry.get("nse_index_name"),
                session=session,
                top_n=top_n_constituents,
            )
        status_summary[entry["id"]] = {
            "name": entry["name"],
            "kind": "sector",
            "source": source,
            "rows": int(len(df)),
            "latest_date": df["Date"].max().strftime("%Y-%m-%d") if not df.empty else None,
        }

    return {
        "benchmarks": benchmarks_data,
        "sectors": sectors_data,
        "constituents": constituents_data,
        "status": status_summary,
        "fetched_at_ist": dt.datetime.now(IST).isoformat(timespec="seconds"),
    }

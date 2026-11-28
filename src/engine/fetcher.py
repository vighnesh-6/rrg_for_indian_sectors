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
    "NIFTY IT": ["TCS.NS", "INFY.NS", "HCLTECH.NS", "WIPRO.NS", "TECHM.NS", "LTM.NS", "PERSISTENT.NS", "COFORGE.NS"],
    "NIFTY BANK": ["HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS", "INDUSINDBK.NS", "BANKBARODA.NS", "PNB.NS"],
    "NIFTY PVT BANK": ["HDFCBANK.NS", "ICICIBANK.NS", "KOTAKBANK.NS", "AXISBANK.NS", "INDUSINDBK.NS", "FEDERALBNK.NS", "IDFCFIRSTB.NS", "RBLBANK.NS"],
    "NIFTY PSU BANK": ["SBIN.NS", "BANKBARODA.NS", "PNB.NS", "CANBK.NS", "UNIONBANK.NS", "INDIANB.NS", "BANKINDIA.NS", "IOB.NS"],
    "NIFTY FIN SERVICE": ["HDFCBANK.NS", "ICICIBANK.NS", "BAJFINANCE.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS", "BAJAJFINSV.NS", "JIOFIN.NS"],
    "NIFTY FINSRV25 50": ["HDFCBANK.NS", "ICICIBANK.NS", "BAJFINANCE.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS", "SBILIFE.NS", "HDFCLIFE.NS"],
    "NIFTY FINSEREXBNK": ["BAJFINANCE.NS", "BAJAJFINSV.NS", "JIOFIN.NS", "CHOLAFIN.NS", "SHRIRAMFIN.NS", "MUTHOOTFIN.NS", "PFC.NS", "RECLTD.NS"],
    "NIFTY INSURANCE": ["SBILIFE.NS", "HDFCLIFE.NS", "ICICIPRULI.NS", "ICICIGI.NS", "LICI.NS", "NIACL.NS", "GICRE.NS", "STARHEALTH.NS"],
    "NIFTY CAPITAL MKT": ["BSE.NS", "CDSL.NS", "MCX.NS", "ANGELONE.NS", "MOTILALOFS.NS", "HDFCAMC.NS", "NAM-INDIA.NS", "KFINTECH.NS"],
    "NIFTY AUTO": ["M&M.NS", "MARUTI.NS", "TMPV.NS", "BAJAJ-AUTO.NS", "EICHERMOT.NS", "HEROMOTOCO.NS", "TVSMOTOR.NS", "MOTHERSON.NS"],
    "NIFTY EV & NEW AGE AUTO": ["TMPV.NS", "M&M.NS", "BAJAJ-AUTO.NS", "TVSMOTOR.NS", "MOTHERSON.NS", "OLECTRA.NS", "EXIDEIND.NS", "ARE&M.NS"],
    "NIFTY PHARMA": ["SUNPHARMA.NS", "CIPLA.NS", "DRREDDY.NS", "DIVISLAB.NS", "LUPIN.NS", "AUROPHARMA.NS", "TORNTPHARM.NS", "ZYDUSLIFE.NS"],
    "NIFTY FMCG": ["ITC.NS", "HINDUNILVR.NS", "NESTLEIND.NS", "VBL.NS", "TATACONSUM.NS", "BRITANNIA.NS", "GODREJCP.NS", "DABUR.NS"],
    "NIFTY CONSUMER DURBL": ["TITAN.NS", "HAVELLS.NS", "VOLTAS.NS", "DIXON.NS", "BLUESTARCO.NS", "CROMPTON.NS", "BATAINDIA.NS", "KAJARIACER.NS"],
    "NIFTY CONSUMPTION": ["ITC.NS", "HINDUNILVR.NS", "TITAN.NS", "TRENT.NS", "ASIANPAINT.NS", "NESTLEIND.NS", "M&M.NS", "MARUTI.NS"],
    "NIFTY INDIA RETAIL": ["TRENT.NS", "DMART.NS", "TITAN.NS", "NYKAA.NS", "ABFRL.NS", "KALYANKJIL.NS", "BATAINDIA.NS", "METROBRAND.NS"],
    "NIFTY INDIA TOURISM": ["INDIGO.NS", "INDHOTEL.NS", "IRCTC.NS", "EIHOTEL.NS", "CHALET.NS", "LEMONTREE.NS", "JUBLFOOD.NS", "DEVYANI.NS"],
    "NIFTY METAL": ["TATASTEEL.NS", "JSWSTEEL.NS", "HINDALCO.NS", "VEDL.NS", "JINDALSTEL.NS", "NMDC.NS", "SAIL.NS", "NATIONALUM.NS"],
    "NIFTY ENERGY": ["RELIANCE.NS", "NTPC.NS", "ONGC.NS", "POWERGRID.NS", "COALINDIA.NS", "TATAPOWER.NS", "BPCL.NS", "IOC.NS"],
    "NIFTY OIL & GAS": ["RELIANCE.NS", "ONGC.NS", "BPCL.NS", "IOC.NS", "GAIL.NS", "HINDPETRO.NS", "IGL.NS", "PETRONET.NS"],
    "NIFTY REALTY": ["DLF.NS", "LODHA.NS", "GODREJPROP.NS", "OBEROIRLTY.NS", "PRESTIGE.NS", "PHOENIXLTD.NS", "BRIGADE.NS", "SOBHA.NS"],
    "NIFTY INFRA": ["LT.NS", "RELIANCE.NS", "BHARTIARTL.NS", "NTPC.NS", "POWERGRID.NS", "ULTRACEMCO.NS", "ADANIPORTS.NS", "INDIGO.NS"],
    "NIFTY CONSTRUC": ["LT.NS", "ULTRACEMCO.NS", "GRASIM.NS", "AMBUJACEM.NS", "SHREECEM.NS", "KEC.NS", "KPIL.NS", "NCC.NS"],
    "NIFTY IND MANUFACTURING": ["RELIANCE.NS", "SUNPHARMA.NS", "M&M.NS", "MARUTI.NS", "TATASTEEL.NS", "HAL.NS", "BEL.NS", "SIEMENS.NS"],
    "NIFTY INDIA DEFENCE": ["HAL.NS", "BEL.NS", "MAZDOCK.NS", "SOLARINDS.NS", "COCHINSHIP.NS", "BDL.NS", "GRSE.NS", "DATAPATTNS.NS"],
    "NIFTY CAPITAL GOODS": ["LT.NS", "HAL.NS", "BEL.NS", "SIEMENS.NS", "ABB.NS", "CGPOWER.NS", "CUMMINSIND.NS", "BHEL.NS"],
    "NIFTY TELECOM": ["BHARTIARTL.NS", "INDUSTOWER.NS", "IDEA.NS", "TATACOMM.NS", "HFCL.NS", "TEJASNET.NS", "ROUTE.NS", "RAILTEL.NS"],
    "NIFTY POWER": ["NTPC.NS", "POWERGRID.NS", "TATAPOWER.NS", "ADANIPOWER.NS", "JSWENERGY.NS", "NHPC.NS", "TORNTPOWER.NS", "SJVN.NS"],
    "NIFTY CHEMICALS": ["PIDILITIND.NS", "SRF.NS", "UPL.NS", "PIIND.NS", "NAVINFLUOR.NS", "ATUL.NS", "DEEPAKNTR.NS", "CLEAN.NS"],
    "NIFTY COMMODITIES": ["RELIANCE.NS", "TATASTEEL.NS", "JSWSTEEL.NS", "HINDALCO.NS", "ULTRACEMCO.NS", "COALINDIA.NS", "GRASIM.NS", "NTPC.NS"],
    "NIFTY HEALTHCARE": ["SUNPHARMA.NS", "CIPLA.NS", "APOLLOHOSP.NS", "MAXHEALTH.NS", "DRREDDY.NS", "DIVISLAB.NS", "LUPIN.NS", "FORTIS.NS"],
    "NIFTY HOSPITALS": ["APOLLOHOSP.NS", "MAXHEALTH.NS", "FORTIS.NS", "MEDANTA.NS", "NH.NS", "KIMS.NS", "ASTERDM.NS", "RAINBOW.NS"],
    "NIFTY MIDSMALL HEALTHCARE": ["MAXHEALTH.NS", "FORTIS.NS", "AUROPHARMA.NS", "GLENMARK.NS", "BIOCON.NS", "LAURUSLABS.NS", "IPCALAB.NS", "SYNGENE.NS"],
    "NIFTY MEDIA": ["SUNTV.NS", "ZEEL.NS", "PVRINOX.NS", "NAZARA.NS", "NETWORK18.NS", "SAREGAMA.NS", "TIPSMUSIC.NS", "DISHTV.NS"],
    "NIFTY SERVICES SECTOR": ["HDFCBANK.NS", "ICICIBANK.NS", "TCS.NS", "INFY.NS", "BHARTIARTL.NS", "SBIN.NS", "AXISBANK.NS", "HCLTECH.NS"],
    "NIFTY PSE": ["NTPC.NS", "ONGC.NS", "POWERGRID.NS", "COALINDIA.NS", "HAL.NS", "BEL.NS", "BPCL.NS", "IOC.NS"],
    "NIFTY MNC": ["HINDUNILVR.NS", "NESTLEIND.NS", "MARUTI.NS", "SIEMENS.NS", "ABB.NS", "BRITANNIA.NS", "CUMMINSIND.NS", "BOSCHLTD.NS"],
    "NIFTY CPSE": ["NTPC.NS", "ONGC.NS", "POWERGRID.NS", "COALINDIA.NS", "BEL.NS", "NHPC.NS", "OIL.NS", "NBCC.NS"],
}

OHLCV_COLUMNS = ["Date", "Open", "High", "Low", "Close"]


class NSESession:
    """Manages an HTTP session with NSE cookie warm-up, throttling, and fail-fast retries."""

    def __init__(
        self,
        request_delay: float = 0.08,
        timeout: float = 5.0,
        max_retries: int = 2,
    ) -> None:
        self.request_delay = request_delay
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        self._warmed_up = False
        self._blocked_endpoints: set[str] = set()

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
        """Fetch JSON from an NSE endpoint with fail-fast WAF circuit breaking."""
        endpoint_key = url.split("?")[0]
        if endpoint_key in self._blocked_endpoints:
            return None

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
                    logger.debug("NSE %s returned %s.", endpoint_key, resp.status_code)
                    if attempt == 0:
                        self.warm_up(force=True)
                        continue
                    self._blocked_endpoints.add(endpoint_key)
                    return None
                if resp.status_code == 200:
                    return resp.json()
                logger.debug("NSE %s returned HTTP %s", endpoint_key, resp.status_code)
            except (requests.RequestException, ValueError) as exc:
                logger.debug("NSE request error (%s): %s", endpoint_key, exc)

            time.sleep(0.25 * (attempt + 1))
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
    if df.empty:
        return df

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
                    if (
                        not df.empty
                        and not live_bar.empty
                        and not live_bar.isna().all().all()
                        and today_ts >= df["Date"].max()
                    ):
                        df = _normalize_ohlcv(pd.concat([df, live_bar], ignore_index=True))
            except (TypeError, ValueError):
                pass

    return df.tail(max(lookback_days, 120)).reset_index(drop=True)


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


def _batch_fetch_yfinance_histories(
    entries: list[IndexEntry],
    lookback_days: int,
) -> dict[str, pd.DataFrame]:
    """Batch-download historical OHLCV via yfinance for multiple index entries."""
    ticker_map: dict[str, list[str]] = {}
    for entry in entries:
        ticker = entry.get("yfinance_ticker")
        if ticker:
            ticker_map.setdefault(ticker, []).append(entry["id"])

    if not ticker_map:
        return {}

    tickers = list(ticker_map.keys())
    period = "1y" if lookback_days > 130 else "6mo"
    try:
        raw = yf.download(
            tickers,
            period=period,
            interval="1d",
            progress=False,
            auto_adjust=False,
            group_by="ticker",
            threads=True,
        )
    except Exception as exc:
        logger.warning("Batch yfinance history download failed: %s", exc)
        return {}

    if raw is None or raw.empty:
        return {}

    results: dict[str, pd.DataFrame] = {}
    for ticker, entry_ids in ticker_map.items():
        try:
            if isinstance(raw.columns, pd.MultiIndex):
                if ticker not in raw.columns.get_level_values(0):
                    continue
                sub = raw[ticker].reset_index()
            else:
                sub = raw.reset_index()
            date_col = "Date" if "Date" in sub.columns else sub.columns[0]
            sub = sub.rename(columns={date_col: "Date"})
            df = _normalize_ohlcv(sub)
            if len(df) >= 60:
                df = df.tail(max(lookback_days, 120)).reset_index(drop=True)
                for eid in entry_ids:
                    results[eid] = df
        except Exception:
            continue

    return results


def _build_constituent_proxy_history(
    tickers: list[str],
    raw: pd.DataFrame,
    lookback_days: int,
) -> pd.DataFrame:
    """Build an equal-weighted normalized Close index (base 100.0) from constituent closes."""
    if raw is None or raw.empty or not tickers:
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    series_map: dict[str, pd.Series] = {}
    for ticker in tickers:
        try:
            if isinstance(raw.columns, pd.MultiIndex):
                if ticker not in raw.columns.get_level_values(0):
                    continue
                s = raw[ticker]["Close"].dropna()
            else:
                s = raw["Close"].dropna()
            if s.empty:
                continue
            s.index = pd.to_datetime(s.index, errors="coerce")
            if getattr(s.index, "tz", None) is not None:
                s.index = s.index.tz_convert(IST).dt.tz_localize(None)
            s.index = s.index.normalize()
            s = s[~s.index.duplicated(keep="last")].sort_index()
            if len(s) >= 30:
                series_map[ticker] = pd.to_numeric(s, errors="coerce")
        except Exception:
            continue

    if not series_map:
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    closes_df = pd.concat(series_map.values(), axis=1).dropna(how="any")
    if closes_df.empty:
        closes_df = pd.concat(series_map.values(), axis=1).ffill().dropna(how="any")
    if closes_df.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    first_row = closes_df.iloc[0].replace(0, pd.NA)
    norm_df = (closes_df / first_row) * 100.0
    proxy_close = norm_df.mean(axis=1).dropna()

    proxy_df = pd.DataFrame(
        {
            "Date": proxy_close.index,
            "Open": proxy_close.values,
            "High": proxy_close.values,
            "Low": proxy_close.values,
            "Close": proxy_close.values,
        }
    )
    normalized = _normalize_ohlcv(proxy_df)
    return normalized.tail(max(lookback_days, 120)).reset_index(drop=True)


def _batch_fetch_yfinance_constituents(
    nse_index_names: list[str],
    top_n: int = 10,
    period: str = "5d",
    raw: pd.DataFrame | None = None,
) -> tuple[dict[str, list[dict[str, Any]]], pd.DataFrame]:
    """Batch-download fallback constituent quotes across multiple NSE sectors in one call."""
    unique_tickers: list[str] = []
    seen: set[str] = set()
    for name in nse_index_names:
        for ticker in SECTOR_CONSTITUENTS_FALLBACK.get(name.strip().upper(), [])[:top_n]:
            if ticker not in seen:
                seen.add(ticker)
                unique_tickers.append(ticker)

    if not unique_tickers:
        return {}, pd.DataFrame()

    if raw is None:
        try:
            raw = yf.download(
                unique_tickers,
                period=period,
                interval="1d",
                progress=False,
                auto_adjust=False,
                group_by="ticker",
                threads=True,
            )
        except Exception as exc:
            logger.warning("Batch yfinance constituent download failed: %s", exc)
            return {}, pd.DataFrame()

    if raw is None or raw.empty:
        return {}, pd.DataFrame()

    quote_cache: dict[str, dict[str, Any]] = {}
    for ticker in unique_tickers:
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
            quote_cache[ticker] = {
                "symbol": ticker.replace(".NS", ""),
                "lastPrice": round(last_price, 2),
                "pChange": round(p_change, 2),
                "ffmc": 0.0,
            }
        except Exception:
            continue

    results: dict[str, list[dict[str, Any]]] = {}
    for name in nse_index_names:
        tickers = SECTOR_CONSTITUENTS_FALLBACK.get(name.strip().upper(), [])[:top_n]
        results[name] = [quote_cache[t] for t in tickers if t in quote_cache]
    return results, raw


def _fetch_nse_constituents_only(
    nse_index_name: str | None,
    session: NSESession,
    top_n: int = 10,
) -> list[dict[str, Any]]:
    """Query NSE equity-stockIndices without triggering yfinance fallback."""
    if not nse_index_name:
        return []

    encoded = quote(nse_index_name, safe="")
    url = f"{NSE_CONSTITUENTS_URL}?index={encoded}"
    payload = session.get_json(url, headers={"Referer": NSE_LIVE_EQUITY_URL})
    if not payload or not isinstance(payload.get("data"), list):
        return []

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

    benchmarks = get_benchmarks()
    sectors = get_all_sectors()

    benchmarks_data: dict[str, pd.DataFrame] = {}
    sectors_data: dict[str, pd.DataFrame] = {}
    constituents_data: dict[str, list[dict[str, Any]]] = {}
    status_summary: dict[str, dict[str, Any]] = {}

    yf_fallback_entries: list[IndexEntry] = []
    entry_kind: dict[str, str] = {}
    entry_source: dict[str, str] = {}

    for kind, group in [("benchmark", benchmarks), ("sector", sectors)]:
        for entry in group:
            eid = entry["id"]
            entry_kind[eid] = kind
            nse_name = entry.get("nse_index_name")
            df = (
                _fetch_nse_history(
                    nse_index_name=nse_name,
                    session=session,
                    lookback_days=lookback_days,
                    live_quotes=live_quotes,
                )
                if nse_name
                else pd.DataFrame(columns=OHLCV_COLUMNS)
            )
            if len(df) >= 60:
                entry_source[eid] = "nse"
                if kind == "benchmark":
                    benchmarks_data[eid] = df
                else:
                    sectors_data[eid] = df
            else:
                df = pd.DataFrame(columns=OHLCV_COLUMNS)
                entry_source[eid] = "unavailable"
                if entry.get("yfinance_ticker"):
                    yf_fallback_entries.append(entry)
                if kind == "benchmark":
                    benchmarks_data[eid] = df
                else:
                    sectors_data[eid] = df

    if yf_fallback_entries:
        yf_histories = _batch_fetch_yfinance_histories(yf_fallback_entries, lookback_days)
        for eid, df in yf_histories.items():
            entry_source[eid] = "yfinance_index"
            if entry_kind[eid] == "benchmark":
                benchmarks_data[eid] = df
            else:
                sectors_data[eid] = df

    # Tier 3: Synthetic equal-weighted constituent_proxy for sectors still missing history
    proxy_sectors = [s for s in sectors if sectors_data[s["id"]].empty]
    missing_const_sectors: list[IndexEntry] = []
    if include_constituents:
        for entry in sectors:
            eid = entry["id"]
            nse_name = entry.get("nse_index_name")
            rows = _fetch_nse_constituents_only(nse_name, session=session, top_n=top_n_constituents)
            if rows:
                constituents_data[eid] = rows
            else:
                constituents_data[eid] = []
                if nse_name:
                    missing_const_sectors.append(entry)

    # Single batched 7-month download for all constituent tickers needed by Tier 3 proxies & drilldowns
    batch_nse_names: list[str] = []
    seen_names: set[str] = set()
    for entry in proxy_sectors + missing_const_sectors:
        nse_name = entry.get("nse_index_name")
        if nse_name and nse_name not in seen_names:
            seen_names.add(nse_name)
            batch_nse_names.append(nse_name)

    if batch_nse_names:
        batch_period = "7mo" if proxy_sectors else "5d"
        batch_const, raw_const_df = _batch_fetch_yfinance_constituents(
            batch_nse_names,
            top_n=top_n_constituents,
            period=batch_period,
        )
        for entry in missing_const_sectors:
            nse_name = entry.get("nse_index_name") or ""
            if nse_name in batch_const:
                constituents_data[entry["id"]] = batch_const[nse_name]

        for entry in proxy_sectors:
            eid = entry["id"]
            nse_name = (entry.get("nse_index_name") or "").strip().upper()
            tickers = SECTOR_CONSTITUENTS_FALLBACK.get(nse_name, [])
            proxy_df = _build_constituent_proxy_history(tickers, raw_const_df, lookback_days)
            if not proxy_df.empty:
                sectors_data[eid] = proxy_df
                entry_source[eid] = "constituent_proxy"

    for kind, group in [("benchmark", benchmarks), ("sector", sectors)]:
        store = benchmarks_data if kind == "benchmark" else sectors_data
        for entry in group:
            eid = entry["id"]
            df = store[eid]
            status_summary[eid] = {
                "name": entry["name"],
                "kind": kind,
                "source": entry_source[eid],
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

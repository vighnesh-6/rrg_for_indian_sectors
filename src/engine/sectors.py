"""Canonical registry of Indian market benchmarks and NSE sectoral/thematic indices."""

from __future__ import annotations

from typing import TypedDict


class IndexEntry(TypedDict):
    """Metadata schema for a benchmark or sectoral index."""

    id: str
    name: str
    nse_index_name: str | None
    yfinance_ticker: str | None
    macro_theme: str
    color: str


BENCHMARKS: list[IndexEntry] = [
    {
        "id": "nifty_50",
        "name": "NIFTY 50",
        "nse_index_name": "NIFTY 50",
        "yfinance_ticker": "^NSEI",
        "macro_theme": "Benchmark",
        "color": "#111827",
    },
    {
        "id": "nifty_500",
        "name": "NIFTY 500",
        "nse_index_name": "NIFTY 500",
        "yfinance_ticker": "^CRSLDX",
        "macro_theme": "Benchmark",
        "color": "#374151",
    },
    {
        "id": "nifty_midcap_150",
        "name": "NIFTY MIDCAP 150",
        "nse_index_name": "NIFTY MIDCAP 150",
        "yfinance_ticker": "^NSMIDCP",
        "macro_theme": "Benchmark",
        "color": "#4B5563",
    },
    {
        "id": "bse_sensex",
        "name": "BSE SENSEX",
        "nse_index_name": None,
        "yfinance_ticker": "^BSESN",
        "macro_theme": "Benchmark",
        "color": "#6B7280",
    },
]


SECTORS: list[IndexEntry] = [
    # Financials
    {
        "id": "nifty_bank",
        "name": "NIFTY BANK",
        "nse_index_name": "NIFTY BANK",
        "yfinance_ticker": "^NSEBANK",
        "macro_theme": "Financials",
        "color": "#2563EB",
    },
    {
        "id": "nifty_pvt_bank",
        "name": "NIFTY PVT BANK",
        "nse_index_name": "NIFTY PVT BANK",
        "yfinance_ticker": None,
        "macro_theme": "Financials",
        "color": "#1D4ED8",
    },
    {
        "id": "nifty_psu_bank",
        "name": "NIFTY PSU BANK",
        "nse_index_name": "NIFTY PSU BANK",
        "yfinance_ticker": "^CNXPSUBANK",
        "macro_theme": "Financials",
        "color": "#3B82F6",
    },
    {
        "id": "nifty_fin_service",
        "name": "NIFTY FIN SERVICE",
        "nse_index_name": "NIFTY FIN SERVICE",
        "yfinance_ticker": "^CNXFIN",
        "macro_theme": "Financials",
        "color": "#60A5FA",
    },
    {
        "id": "nifty_finsrv25_50",
        "name": "NIFTY FINSRV25 50",
        "nse_index_name": "NIFTY FINSRV25 50",
        "yfinance_ticker": None,
        "macro_theme": "Financials",
        "color": "#1E40AF",
    },
    {
        "id": "nifty_nbfc",
        "name": "NIFTY NBFC",
        "nse_index_name": "NIFTY FINSEREXBNK",
        "yfinance_ticker": None,
        "macro_theme": "Financials",
        "color": "#0284C7",
    },
    {
        "id": "nifty_insurance",
        "name": "NIFTY INSURANCE",
        "nse_index_name": "NIFTY INSURANCE",
        "yfinance_ticker": None,
        "macro_theme": "Financials",
        "color": "#0369A1",
    },
    {
        "id": "nifty_capital_mkt",
        "name": "NIFTY CAPITAL MKT",
        "nse_index_name": "NIFTY CAPITAL MKT",
        "yfinance_ticker": None,
        "macro_theme": "Financials",
        "color": "#0EA5E9",
    },
    # Tech & Telecom
    {
        "id": "nifty_it",
        "name": "NIFTY IT",
        "nse_index_name": "NIFTY IT",
        "yfinance_ticker": "^CNXIT",
        "macro_theme": "Tech & Telecom",
        "color": "#7C3AED",
    },
    {
        "id": "nifty_media",
        "name": "NIFTY MEDIA",
        "nse_index_name": "NIFTY MEDIA",
        "yfinance_ticker": "^CNXMEDIA",
        "macro_theme": "Tech & Telecom",
        "color": "#8B5CF6",
    },
    {
        "id": "nifty_telecom",
        "name": "NIFTY TELECOM",
        "nse_index_name": "NIFTY TELECOM",
        "yfinance_ticker": None,
        "macro_theme": "Tech & Telecom",
        "color": "#A855F7",
    },
    # Manufacturing & Capex
    {
        "id": "nifty_auto",
        "name": "NIFTY AUTO",
        "nse_index_name": "NIFTY AUTO",
        "yfinance_ticker": "^CNXAUTO",
        "macro_theme": "Manufacturing & Capex",
        "color": "#EA580C",
    },
    {
        "id": "nifty_ev_new_age_auto",
        "name": "NIFTY EV & NEW AGE AUTO",
        "nse_index_name": "NIFTY EV & NEW AGE AUTO",
        "yfinance_ticker": None,
        "macro_theme": "Manufacturing & Capex",
        "color": "#F97316",
    },
    {
        "id": "nifty_capital_goods",
        "name": "NIFTY CAPITAL GOODS",
        "nse_index_name": "NIFTY CAPITAL GOODS",
        "yfinance_ticker": None,
        "macro_theme": "Manufacturing & Capex",
        "color": "#C2410C",
    },
    {
        "id": "nifty_india_defence",
        "name": "NIFTY INDIA DEFENCE",
        "nse_index_name": "NIFTY INDIA DEFENCE",
        "yfinance_ticker": None,
        "macro_theme": "Manufacturing & Capex",
        "color": "#9A3412",
    },
    {
        "id": "nifty_infra",
        "name": "NIFTY INFRA",
        "nse_index_name": "NIFTY INFRA",
        "yfinance_ticker": "^CNXINFRA",
        "macro_theme": "Manufacturing & Capex",
        "color": "#D97706",
    },
    {
        "id": "nifty_realty",
        "name": "NIFTY REALTY",
        "nse_index_name": "NIFTY REALTY",
        "yfinance_ticker": "^CNXREALTY",
        "macro_theme": "Manufacturing & Capex",
        "color": "#F59E0B",
    },
    {
        "id": "nifty_construc",
        "name": "NIFTY CONSTRUC",
        "nse_index_name": "NIFTY CONSTRUC",
        "yfinance_ticker": None,
        "macro_theme": "Manufacturing & Capex",
        "color": "#B45309",
    },
    {
        "id": "nifty_ind_manufacturing",
        "name": "NIFTY IND MANUFACTURING",
        "nse_index_name": "NIFTY IND MANUFACTURING",
        "yfinance_ticker": None,
        "macro_theme": "Manufacturing & Capex",
        "color": "#FB923C",
    },
    # Consumption
    {
        "id": "nifty_fmcg",
        "name": "NIFTY FMCG",
        "nse_index_name": "NIFTY FMCG",
        "yfinance_ticker": "^CNXFMCG",
        "macro_theme": "Consumption",
        "color": "#16A34A",
    },
    {
        "id": "nifty_consumer_durbl",
        "name": "NIFTY CONSUMER DURBL",
        "nse_index_name": "NIFTY CONSUMER DURBL",
        "yfinance_ticker": None,
        "macro_theme": "Consumption",
        "color": "#22C55E",
    },
    {
        "id": "nifty_consumption",
        "name": "NIFTY CONSUMPTION",
        "nse_index_name": "NIFTY CONSUMPTION",
        "yfinance_ticker": "^CNXCONSUM",
        "macro_theme": "Consumption",
        "color": "#15803D",
    },
    {
        "id": "nifty_india_retail",
        "name": "NIFTY INDIA RETAIL",
        "nse_index_name": "NIFTY INDIA RETAIL",
        "yfinance_ticker": None,
        "macro_theme": "Consumption",
        "color": "#4ADE80",
    },
    {
        "id": "nifty_india_tourism",
        "name": "NIFTY INDIA TOURISM",
        "nse_index_name": "NIFTY INDIA TOURISM",
        "yfinance_ticker": None,
        "macro_theme": "Consumption",
        "color": "#10B981",
    },
    # Healthcare
    {
        "id": "nifty_pharma",
        "name": "NIFTY PHARMA",
        "nse_index_name": "NIFTY PHARMA",
        "yfinance_ticker": "^CNXPHARMA",
        "macro_theme": "Healthcare",
        "color": "#DB2777",
    },
    {
        "id": "nifty_healthcare",
        "name": "NIFTY HEALTHCARE",
        "nse_index_name": "NIFTY HEALTHCARE",
        "yfinance_ticker": None,
        "macro_theme": "Healthcare",
        "color": "#EC4899",
    },
    {
        "id": "nifty_hospitals",
        "name": "NIFTY HOSPITALS",
        "nse_index_name": "NIFTY HOSPITALS",
        "yfinance_ticker": None,
        "macro_theme": "Healthcare",
        "color": "#BE185D",
    },
    {
        "id": "nifty_midsmall_healthcare",
        "name": "NIFTY MIDSMALL HEALTHCARE",
        "nse_index_name": "NIFTY MIDSMALL HEALTHCARE",
        "yfinance_ticker": None,
        "macro_theme": "Healthcare",
        "color": "#F472B6",
    },
    # Commodities & Energy
    {
        "id": "nifty_metal",
        "name": "NIFTY METAL",
        "nse_index_name": "NIFTY METAL",
        "yfinance_ticker": "^CNXMETAL",
        "macro_theme": "Commodities & Energy",
        "color": "#DC2626",
    },
    {
        "id": "nifty_oil_gas",
        "name": "NIFTY OIL & GAS",
        "nse_index_name": "NIFTY OIL & GAS",
        "yfinance_ticker": None,
        "macro_theme": "Commodities & Energy",
        "color": "#EF4444",
    },
    {
        "id": "nifty_energy",
        "name": "NIFTY ENERGY",
        "nse_index_name": "NIFTY ENERGY",
        "yfinance_ticker": "^CNXENERGY",
        "macro_theme": "Commodities & Energy",
        "color": "#B91C1C",
    },
    {
        "id": "nifty_power",
        "name": "NIFTY POWER",
        "nse_index_name": "NIFTY POWER",
        "yfinance_ticker": None,
        "macro_theme": "Commodities & Energy",
        "color": "#E11D48",
    },
    {
        "id": "nifty_chemicals",
        "name": "NIFTY CHEMICALS",
        "nse_index_name": "NIFTY CHEMICALS",
        "yfinance_ticker": None,
        "macro_theme": "Commodities & Energy",
        "color": "#F43F5E",
    },
    {
        "id": "nifty_commodities",
        "name": "NIFTY COMMODITIES",
        "nse_index_name": "NIFTY COMMODITIES",
        "yfinance_ticker": "^CNXCMDT",
        "macro_theme": "Commodities & Energy",
        "color": "#991B1B",
    },
    # Broad & Services
    {
        "id": "nifty_services_sector",
        "name": "NIFTY SERVICES SECTOR",
        "nse_index_name": "NIFTY SERVICES SECTOR",
        "yfinance_ticker": "^CNXSERVICE",
        "macro_theme": "Broad & Services",
        "color": "#0D9488",
    },
    {
        "id": "nifty_pse",
        "name": "NIFTY PSE",
        "nse_index_name": "NIFTY PSE",
        "yfinance_ticker": "^CNXPSE",
        "macro_theme": "Broad & Services",
        "color": "#14B8A6",
    },
    {
        "id": "nifty_mnc",
        "name": "NIFTY MNC",
        "nse_index_name": "NIFTY MNC",
        "yfinance_ticker": "^CNXMNC",
        "macro_theme": "Broad & Services",
        "color": "#0F766E",
    },
    {
        "id": "nifty_cpse",
        "name": "NIFTY CPSE",
        "nse_index_name": "NIFTY CPSE",
        "yfinance_ticker": None,
        "macro_theme": "Broad & Services",
        "color": "#2DD4BF",
    },
]

_SECTOR_INDEX: dict[str, IndexEntry] = {entry["id"]: entry for entry in SECTORS}
_BENCHMARK_INDEX: dict[str, IndexEntry] = {entry["id"]: entry for entry in BENCHMARKS}


def get_all_sectors() -> list[IndexEntry]:
    """Return a copy of all registered NSE sectoral and thematic indices."""
    return list(SECTORS)


def get_benchmarks() -> list[IndexEntry]:
    """Return a copy of all registered broad market benchmarks."""
    return list(BENCHMARKS)


def get_sectors_by_theme(theme: str) -> list[IndexEntry]:
    """Return all sectors belonging to the given macro theme (case-insensitive)."""
    normalized = theme.strip().lower()
    return [s for s in SECTORS if s["macro_theme"].lower() == normalized]


def get_sector_by_id(sector_id: str) -> IndexEntry | None:
    """Look up a sector (or benchmark fallback) by its canonical id."""
    return _SECTOR_INDEX.get(sector_id) or _BENCHMARK_INDEX.get(sector_id)

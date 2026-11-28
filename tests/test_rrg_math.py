"""Deterministic offline unit tests for src.engine.rrg_math."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.engine.rrg_math import (
    classify_quadrant,
    compute_heading_and_velocity,
    compute_jdk_rrg,
    resample_to_weekly,
)


def _make_synthetic_pair(n_days: int = 140, seed: int = 42) -> tuple[pd.Series, pd.Series]:
    """Generate deterministic benchmark and sector daily Close series."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2026-01-01", periods=n_days)
    bench_returns = rng.normal(loc=0.0004, scale=0.01, size=n_days)
    sector_returns = bench_returns + rng.normal(loc=0.0002, scale=0.008, size=n_days)

    bench = pd.Series(22000.0 * np.cumprod(1.0 + bench_returns), index=dates)
    sector = pd.Series(15000.0 * np.cumprod(1.0 + sector_returns), index=dates)
    return sector, bench


def test_jdk_centering_around_100() -> None:
    """Verify RS-Ratio and RS-Momentum are finite and centered near 100.0."""
    sector, bench = _make_synthetic_pair(n_days=140)
    df = compute_jdk_rrg(sector, bench, period=14, output_points=45)

    assert not df.empty
    assert np.isfinite(df["rs_ratio"]).all()
    assert np.isfinite(df["rs_momentum"]).all()
    assert not df.isna().any().any()
    assert 98.0 <= df["rs_ratio"].mean() <= 102.0
    assert 98.0 <= df["rs_momentum"].mean() <= 102.0


def test_retention_45_days_and_12_weeks() -> None:
    """Enforce strict 45-trading-day daily and 12-week weekly retention caps."""
    sector, bench = _make_synthetic_pair(n_days=180)

    daily_df = compute_jdk_rrg(sector, bench, period=14, output_points=45)
    assert len(daily_df) == 45

    weekly_sector = resample_to_weekly(sector)
    weekly_bench = resample_to_weekly(bench)
    assert weekly_sector.index.freqstr in (None, "W-FRI")
    assert all(ts.weekday() == 4 for ts in weekly_sector.index)

    weekly_df = compute_jdk_rrg(weekly_sector, weekly_bench, period=10, output_points=12)
    assert 0 < len(weekly_df) <= 12


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (101.0, 101.0, "Leading"),
        (101.0, 99.0, "Weakening"),
        (99.0, 99.0, "Lagging"),
        (99.0, 101.0, "Improving"),
        (100.0, 100.0, "Leading"),
        (100.0, 99.9, "Weakening"),
        (99.9, 100.0, "Improving"),
    ],
)
def test_classify_quadrant_boundaries(x: float, y: float, expected: str) -> None:
    """Verify all four quadrants and exact 100.0 boundary classifications."""
    assert classify_quadrant(x, y) == expected


@pytest.mark.parametrize(
    ("p1", "p2", "expected_angle", "expected_velocity"),
    [
        ({"rs_ratio": 100.0, "rs_momentum": 100.0}, {"rs_ratio": 101.0, "rs_momentum": 100.0}, 0.0, 1.0),
        ({"rs_ratio": 100.0, "rs_momentum": 100.0}, {"rs_ratio": 100.0, "rs_momentum": 102.0}, 90.0, 2.0),
        ({"rs_ratio": 100.0, "rs_momentum": 100.0}, {"rs_ratio": 98.0, "rs_momentum": 100.0}, 180.0, 2.0),
        ({"rs_ratio": 100.0, "rs_momentum": 100.0}, {"rs_ratio": 100.0, "rs_momentum": 97.0}, 270.0, 3.0),
        ({"rs_ratio": 100.0, "rs_momentum": 100.0}, {"rs_ratio": 103.0, "rs_momentum": 104.0}, 53.13, 5.0),
    ],
)
def test_heading_angle_and_velocity(
    p1: dict[str, float],
    p2: dict[str, float],
    expected_angle: float,
    expected_velocity: float,
) -> None:
    """Verify cardinal angles, [0, 360) wrap-around, and Euclidean velocity."""
    angle, velocity = compute_heading_and_velocity([p1, p2])
    assert 0.0 <= angle < 360.0
    assert angle == pytest.approx(expected_angle, abs=0.05)
    assert velocity == pytest.approx(expected_velocity, abs=1e-4)


def test_heading_and_velocity_short_trails() -> None:
    """Empty or single-point trails return (0.0, 0.0) without raising."""
    assert compute_heading_and_velocity([]) == (0.0, 0.0)
    assert compute_heading_and_velocity([{"rs_ratio": 101.0, "rs_momentum": 102.0}]) == (0.0, 0.0)


def test_short_nan_misaligned_and_flat_guards() -> None:
    """Guard against short series, internal NaNs, misaligned dates, and zero-std ratios."""
    # Short series (< period * 2)
    short_dates = pd.bdate_range("2026-01-01", periods=20)
    short_s = pd.Series(np.linspace(100, 110, 20), index=short_dates)
    assert compute_jdk_rrg(short_s, short_s, period=14, output_points=45).empty

    # Internal NaNs and partially non-overlapping dates
    sector, bench = _make_synthetic_pair(n_days=140)
    sector_with_nan = sector.iloc[5:].copy()
    sector_with_nan.iloc[10:13] = np.nan
    bench_shifted = bench.iloc[:-3].copy()
    aligned_df = compute_jdk_rrg(sector_with_nan, bench_shifted, period=14, output_points=45)
    assert not aligned_df.empty
    assert np.isfinite(aligned_df["rs_ratio"]).all()
    assert np.isfinite(aligned_df["rs_momentum"]).all()

    # Constant flat price ratio (zero rolling std) must not produce inf
    dates = pd.bdate_range("2026-01-01", periods=100)
    flat_bench = pd.Series(np.full(100, 1000.0), index=dates)
    flat_sector = pd.Series(np.full(100, 500.0), index=dates)
    flat_df = compute_jdk_rrg(flat_sector, flat_bench, period=14, output_points=45)
    assert not flat_df.empty
    assert np.isfinite(flat_df["rs_ratio"]).all()
    assert np.isfinite(flat_df["rs_momentum"]).all()
    assert (flat_df["rs_ratio"] == 100.0).all()
    assert (flat_df["rs_momentum"] == 100.0).all()

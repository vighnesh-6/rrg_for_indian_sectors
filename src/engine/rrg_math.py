"""Deterministic JdK Relative Rotation Graph (RRG) quantitative math engine."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def classify_quadrant(x: float, y: float) -> str:
    """Classify (RS-Ratio, RS-Momentum) into one of the four RRG quadrants."""
    if x >= 100.0 and y >= 100.0:
        return "Leading"
    if x >= 100.0 and y < 100.0:
        return "Weakening"
    if x < 100.0 and y < 100.0:
        return "Lagging"
    return "Improving"


def compute_heading_and_velocity(trail: list[dict[str, Any]]) -> tuple[float, float]:
    """Compute heading angle (0-360 deg) and Euclidean step velocity from last two points."""
    if len(trail) < 2:
        return 0.0, 0.0

    p_prev = trail[-2]
    p_curr = trail[-1]

    x1 = float(p_prev.get("rs_ratio", p_prev.get("x", 0.0)))
    y1 = float(p_prev.get("rs_momentum", p_prev.get("y", 0.0)))
    x2 = float(p_curr.get("rs_ratio", p_curr.get("x", 0.0)))
    y2 = float(p_curr.get("rs_momentum", p_curr.get("y", 0.0)))

    dx = x2 - x1
    dy = y2 - y1
    angle = math.degrees(math.atan2(dy, dx)) % 360.0
    velocity = math.hypot(dx, dy)
    return round(angle, 2), round(velocity, 4)


def resample_to_weekly(series: pd.Series) -> pd.Series:
    """Resample a daily close series to weekly (W-FRI) taking the last valid close."""
    if series is None or series.empty:
        return pd.Series(dtype=float)

    clean = series.dropna().copy()
    if clean.empty:
        return pd.Series(dtype=float)

    if not isinstance(clean.index, pd.DatetimeIndex):
        clean.index = pd.to_datetime(clean.index, errors="coerce")
    clean = clean[~clean.index.isna()].sort_index()
    return clean.resample("W-FRI").last().dropna()


def compute_jdk_rrg(
    sector_close: pd.Series,
    bench_close: pd.Series,
    period: int = 14,
    output_points: int = 45,
) -> pd.DataFrame:
    """Compute JdK RS-Ratio, RS-Momentum, and Quadrant using rolling Z-score smoothing."""
    empty = pd.DataFrame(columns=["rs_ratio", "rs_momentum", "quadrant"])
    if sector_close is None or bench_close is None:
        return empty

    aligned = pd.concat(
        [sector_close.rename("sector"), bench_close.rename("bench")],
        axis=1,
    ).dropna()
    aligned = aligned[aligned["bench"] > 0]

    if len(aligned) < period * 2:
        return empty

    # 1. Raw Relative Strength
    rs = (aligned["sector"] / aligned["bench"]) * 100.0

    # 2. JdK RS-Ratio (X-axis, centered at 100)
    rs_smooth = rs.ewm(span=period, adjust=False).mean()
    rs_mean = rs_smooth.rolling(window=period, min_periods=period).mean()
    rs_std = rs_smooth.rolling(window=period, min_periods=period).std(ddof=0)
    rs_ratio = np.where(rs_std > 0, 100.0 + ((rs_smooth - rs_mean) / rs_std), 100.0)
    rs_ratio_series = pd.Series(rs_ratio, index=aligned.index).where(rs_mean.notna())

    # 3. JdK RS-Momentum (Y-axis, centered at 100)
    roc = (rs_ratio_series / rs_ratio_series.shift(1) - 1.0) * 100.0
    roc_smooth = roc.ewm(span=period, adjust=False).mean()
    mom_mean = roc_smooth.rolling(window=period, min_periods=period).mean()
    mom_std = roc_smooth.rolling(window=period, min_periods=period).std(ddof=0)
    rs_momentum = np.where(mom_std > 0, 100.0 + ((roc_smooth - mom_mean) / mom_std), 100.0)
    rs_momentum_series = pd.Series(rs_momentum, index=aligned.index).where(mom_mean.notna())

    result = pd.DataFrame(
        {
            "rs_ratio": rs_ratio_series,
            "rs_momentum": rs_momentum_series,
        },
        index=aligned.index,
    ).dropna()

    if result.empty:
        return empty

    result["rs_ratio"] = result["rs_ratio"].round(4)
    result["rs_momentum"] = result["rs_momentum"].round(4)
    result["quadrant"] = [
        classify_quadrant(float(x), float(y))
        for x, y in zip(result["rs_ratio"], result["rs_momentum"])
    ]
    return result.tail(output_points)

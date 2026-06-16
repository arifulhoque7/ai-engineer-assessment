"""
Phase 2 - Robust cleaning of noisy IoT time-series.

Real IoT streams suffer from four distinct problems; each is handled by a
documented step below:

  1. Irregular / missing timestamps  -> reindex to a fixed cadence.
  2. Short gaps                       -> time-interpolation.
  3. Longer dropouts                  -> forward/back fill within a gap limit.
  4. Out-of-bounds spikes             -> physical-range clip + rolling z-score
                                         (Hampel) outlier removal.
  5. Hardware jitter / noise          -> rolling-median smoothing.

The public entry point is :func:`clean_data`, which runs the steps in order.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import TEMP_RANGE, HUM_RANGE

RANGES = {"temperature": TEMP_RANGE, "humidity": HUM_RANGE}


def reindex_fixed_cadence(df: pd.DataFrame, freq: str = "1min") -> pd.DataFrame:
    """Step 1 - put the series on a regular grid.

    Missing timestamps become explicit NaN rows so downstream interpolation /
    fill logic can act on them. This is essential because tree and sequence
    models assume evenly spaced samples.
    """
    full_idx = pd.date_range(df.index.min(), df.index.max(), freq=freq)
    out = df.reindex(full_idx)
    out.index.name = df.index.name or "timestamp"
    return out


def interpolate_short_gaps(df: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    """Step 2 - linearly (time-)interpolate gaps up to ``limit`` samples.

    Short gaps (a few minutes) are well approximated by interpolation because
    the physical signal is smooth at that scale. Longer gaps are intentionally
    left for the gap-limited fill so we never invent a long synthetic trend.
    """
    return df.interpolate(method="time", limit=limit, limit_area="inside")


def fill_within_gap_limit(df: pd.DataFrame, limit: int = 15) -> pd.DataFrame:
    """Step 3 - forward then backward fill, but only across <= ``limit`` rows.

    This covers medium dropouts (sensor briefly offline) by holding the last
    known value, while still leaving very long outages as NaN to be dropped.
    """
    out = df.ffill(limit=limit).bfill(limit=limit)
    return out


def remove_out_of_bounds(df: pd.DataFrame) -> pd.DataFrame:
    """Step 4a - clip readings to physically plausible ranges.

    Anything outside the sensor's physical envelope (e.g. 110 C indoors) is a
    glitch by definition. We set such values to NaN so they are re-filled
    rather than clipped to the boundary (clipping would bias the boundary).
    """
    out = df.copy()
    for col, (lo, hi) in RANGES.items():
        if col in out.columns:
            mask = (out[col] < lo) | (out[col] > hi)
            out.loc[mask, col] = np.nan
    return out


def hampel_filter(
    df: pd.DataFrame, window: int = 11, n_sigmas: float = 3.0
) -> pd.DataFrame:
    """Step 4b - rolling-median (Hampel) z-score outlier removal.

    For each point we compute the rolling median and the rolling MAD-based
    standard deviation. Points more than ``n_sigmas`` robust-sigmas from the
    local median are flagged as outliers and replaced by the local median.

    The Hampel filter is robust because it uses the median/MAD rather than the
    mean/std, so a few wild spikes don't corrupt the threshold itself.
    """
    out = df.copy()
    k = 1.4826  # scale factor: MAD -> std for gaussian data
    for col in out.columns:
        s = out[col]
        med = s.rolling(window, center=True, min_periods=1).median()
        mad = (s - med).abs().rolling(window, center=True, min_periods=1).median()
        sigma = k * mad
        diff = (s - med).abs()
        outliers = diff > (n_sigmas * sigma)
        out.loc[outliers, col] = med[outliers]
    return out


def smooth_rolling_median(df: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """Step 5 - smooth residual hardware jitter with a centered rolling median.

    A median (not mean) is used so that any single remaining glitch does not
    smear into neighbouring samples.
    """
    return df.rolling(window, center=True, min_periods=1).median()


def clean_data(
    df: pd.DataFrame,
    freq: str = "1min",
    interp_limit: int = 5,
    fill_limit: int = 15,
    hampel_window: int = 11,
    smooth_window: int = 5,
) -> pd.DataFrame:
    """Run the full cleaning pipeline and return a gap-free, smoothed frame."""
    n0 = len(df)
    df = reindex_fixed_cadence(df, freq=freq)
    df = remove_out_of_bounds(df)            # kill physical-range glitches first
    df = hampel_filter(df, window=hampel_window)   # then statistical spikes
    df = interpolate_short_gaps(df, limit=interp_limit)
    df = fill_within_gap_limit(df, limit=fill_limit)
    df = smooth_rolling_median(df, window=smooth_window)
    df = df.dropna()                          # drop any still-uncovered outages

    print(
        f"[clean] {n0} raw rows -> {len(df)} clean rows on a {freq} grid "
        f"(reindex, clip, Hampel, interpolate, gap-fill, median-smooth)."
    )
    return df


if __name__ == "__main__":
    from .data import load_data

    raw = load_data()
    print(clean_data(raw).describe())

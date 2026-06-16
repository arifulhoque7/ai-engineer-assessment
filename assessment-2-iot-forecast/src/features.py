"""
Phase 3 - Feature engineering for supervised forecasting.

We turn the cleaned series into a supervised learning problem: predict the
temperature ``horizon`` steps in the future from a window of the recent past.

Feature groups (all justified in the README):
  * Lag features         - raw recent values; the strongest predictors for a
                           smooth physical signal (autocorrelation).
  * Rolling mean / std   - local trend level and local volatility, which give
                           the model context beyond a single sample.
  * Cyclical time encodings - sin/cos of time-of-day and day-of-week so the
                           model can learn diurnal/weekly seasonality without a
                           discontinuity at the 23:59 -> 00:00 wrap-around.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TARGET = "temperature"


def add_lag_features(df: pd.DataFrame, col: str, lags=(1, 2, 3, 5, 10, 15, 30)) -> pd.DataFrame:
    """Add lagged copies of ``col`` (in samples)."""
    out = df.copy()
    for lag in lags:
        out[f"{col}_lag{lag}"] = out[col].shift(lag)
    return out


def add_rolling_features(df: pd.DataFrame, col: str, windows=(5, 15, 30)) -> pd.DataFrame:
    """Add rolling mean & std over several windows (computed on past data)."""
    out = df.copy()
    for w in windows:
        # shift(1) so the current target is never included in its own feature.
        roll = out[col].shift(1).rolling(w, min_periods=1)
        out[f"{col}_rollmean{w}"] = roll.mean()
        out[f"{col}_rollstd{w}"] = roll.std()
    return out


def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add cyclical (sin/cos) encodings of time-of-day and day-of-week."""
    out = df.copy()
    idx = out.index
    minutes = idx.hour * 60 + idx.minute
    out["tod_sin"] = np.sin(2 * np.pi * minutes / 1440.0)
    out["tod_cos"] = np.cos(2 * np.pi * minutes / 1440.0)
    out["dow_sin"] = np.sin(2 * np.pi * idx.dayofweek / 7.0)
    out["dow_cos"] = np.cos(2 * np.pi * idx.dayofweek / 7.0)
    return out


def build_features(
    df: pd.DataFrame,
    target: str = TARGET,
    horizon: int = 15,
):
    """Build the supervised (X, y) matrices.

    Parameters
    ----------
    horizon : int
        How many samples ahead to forecast (e.g. 15 -> 15 min ahead @ 1min).

    Returns
    -------
    X : DataFrame  features (chronological order preserved)
    y : Series     target = ``target`` shifted ``-horizon``
    feature_cols : list[str]
    """
    feat = df.copy()
    feat = add_lag_features(feat, target)
    feat = add_rolling_features(feat, target)
    if "humidity" in feat.columns:
        feat = add_lag_features(feat, "humidity", lags=(1, 5, 15))
    feat = add_time_features(feat)

    # Future target.
    feat["y"] = feat[target].shift(-horizon)

    feature_cols = [c for c in feat.columns if c not in ("y",)]
    feat = feat.dropna()

    X = feat[feature_cols]
    y = feat["y"]
    print(
        f"[features] Built {X.shape[1]} features, {X.shape[0]} samples "
        f"(forecast horizon = {horizon} steps)."
    )
    return X, y, feature_cols


if __name__ == "__main__":
    from .data import load_data
    from .clean import clean_data

    X, y, cols = build_features(clean_data(load_data()))
    print(X.head())
    print(cols)

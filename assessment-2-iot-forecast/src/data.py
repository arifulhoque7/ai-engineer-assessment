"""
Phase 1 - Data sourcing & loading.

Industrial context: facility / environmental monitoring. We forecast a future
TEMPERATURE reading from a multi-sensor IoT stream (temperature + humidity).

Primary source : Intel Berkeley Research Lab sensor data (54 motes, classic
                 noisy IoT dataset with real dropouts and out-of-bounds spikes).
Fallback       : a realistic synthetic generator (diurnal seasonality + sensor
                 noise + injected dropouts + out-of-bounds spikes).

`load_data()` always returns a DataFrame indexed by a (sorted) DatetimeIndex
with at least the columns ``temperature`` and ``humidity``.

Synthetic mode is the reliable DEFAULT so the pipeline always runs offline.
"""
from __future__ import annotations

import io
import gzip
import urllib.request

import numpy as np
import pandas as pd

# Public mirror of the Intel Berkeley Lab sensor data.
INTEL_URL = "http://db.csail.mit.edu/labdata/data.txt.gz"

# Physical plausibility ranges used both here (synthetic spikes) and in cleaning.
TEMP_RANGE = (5.0, 45.0)      # deg C, indoor facility
HUM_RANGE = (10.0, 95.0)      # % relative humidity


def _generate_synthetic(
    n_days: int = 7,
    freq: str = "1min",
    seed: int = 42,
    dropout_frac: float = 0.04,
    spike_frac: float = 0.01,
) -> pd.DataFrame:
    """Generate a realistic multi-day IoT temperature/humidity series.

    Features baked in:
      * diurnal (24h) seasonality on both temperature and humidity
      * a slow multi-day drift
      * gaussian hardware/sensor noise
      * INJECTED anomalies:
          - dropouts  : random timestamps removed (missing rows / NaN gaps)
          - spikes    : out-of-bounds readings (sensor glitches)
    """
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=n_days * 24 * 60, freq=freq)
    n = len(idx)

    # Time in hours-of-day and absolute days for seasonality / drift.
    hours = idx.hour + idx.minute / 60.0
    days = (idx - idx[0]).total_seconds() / 86400.0

    # Diurnal temperature: warm afternoon (~peak 15:00), cool pre-dawn.
    temp = (
        21.0                                          # baseline
        + 5.0 * np.sin(2 * np.pi * (hours - 9) / 24)  # daily cycle
        + 0.4 * days                                  # slow warming drift
    )
    # Humidity is broadly anti-correlated with temperature.
    hum = (
        55.0
        - 12.0 * np.sin(2 * np.pi * (hours - 9) / 24)
        - 0.3 * days
    )

    # Gaussian sensor noise.
    temp = temp + rng.normal(0, 0.3, n)
    hum = hum + rng.normal(0, 0.8, n)

    df = pd.DataFrame({"temperature": temp, "humidity": hum}, index=idx)
    df.index.name = "timestamp"

    # --- Inject out-of-bounds spikes (hardware glitches) ---
    n_spikes = int(spike_frac * n)
    spike_pos = rng.choice(n, size=n_spikes, replace=False)
    # Spikes shoot well outside the physical range (e.g. 80-120 C).
    df.iloc[spike_pos, df.columns.get_loc("temperature")] = rng.uniform(
        80, 120, n_spikes
    )
    hum_spike_pos = rng.choice(n, size=max(1, n_spikes // 2), replace=False)
    df.iloc[hum_spike_pos, df.columns.get_loc("humidity")] = rng.uniform(
        -20, 0, len(hum_spike_pos)
    )

    # --- Inject dropouts (missing timestamps) ---
    n_drop = int(dropout_frac * n)
    drop_pos = rng.choice(n, size=n_drop, replace=False)
    df = df.drop(df.index[drop_pos])

    # Also create a couple of longer contiguous outage gaps.
    for _ in range(3):
        start = rng.integers(0, len(df) - 60)
        df = df.drop(df.index[start : start + rng.integers(10, 40)])

    return df.sort_index()


def _try_load_intel(timeout: int = 10) -> pd.DataFrame | None:
    """Attempt to download and parse the Intel Berkeley Lab dataset.

    Returns a DataFrame indexed by timestamp with temperature/humidity, or
    ``None`` on any failure (offline, blocked, parse error).
    """
    try:
        with urllib.request.urlopen(INTEL_URL, timeout=timeout) as resp:
            raw = resp.read()
        text = gzip.decompress(raw).decode("utf-8", errors="ignore")
        # Columns: date time epoch moteid temperature humidity light voltage
        cols = [
            "date", "time", "epoch", "moteid",
            "temperature", "humidity", "light", "voltage",
        ]
        df = pd.read_csv(
            io.StringIO(text), sep=r"\s+", header=None, names=cols,
            na_values=["", "NaN"],
        )
        df["timestamp"] = pd.to_datetime(
            df["date"] + " " + df["time"], errors="coerce"
        )
        # Use a single representative mote for a clean univariate-ish series.
        mote = df["moteid"].mode().iloc[0]
        df = df[df["moteid"] == mote]
        df = (
            df.dropna(subset=["timestamp"])
            .set_index("timestamp")[["temperature", "humidity"]]
            .sort_index()
        )
        if len(df) < 100:
            return None
        return df
    except Exception:
        return None


def load_data(
    source: str = "synthetic",
    n_days: int = 7,
    freq: str = "1min",
) -> pd.DataFrame:
    """Load IoT sensor data.

    Parameters
    ----------
    source : {"synthetic", "intel"}
        ``"synthetic"`` (default) always works offline. ``"intel"`` tries the
        real Intel Berkeley Lab download and silently falls back to synthetic
        if it is unavailable.
    n_days, freq :
        Synthetic generator configuration.

    Returns
    -------
    pandas.DataFrame
        DatetimeIndex, columns ``temperature`` and ``humidity``.
    """
    if source == "intel":
        df = _try_load_intel()
        if df is not None:
            print(f"[data] Loaded Intel Berkeley Lab data: {len(df)} rows.")
            return df
        print("[data] Intel download unavailable -> falling back to synthetic.")

    df = _generate_synthetic(n_days=n_days, freq=freq)
    print(
        f"[data] Generated synthetic IoT data: {len(df)} rows "
        f"({n_days} days @ {freq}), with injected dropouts + spikes."
    )
    return df


if __name__ == "__main__":
    d = load_data()
    print(d.head())
    print(d.describe())

"""
Phase 5 - Evaluation metrics.

RMSE, MAE and MAPE on the held-out TEST window, printed as a comparison table.
"""
from __future__ import annotations

import numpy as np


def rmse(y_true, y_pred) -> float:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def mae(y_true, y_pred) -> float:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    return float(np.mean(np.abs(y_true - y_pred)))


def mape(y_true, y_pred) -> float:
    """Mean absolute percentage error (%), guarded against divide-by-zero."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    denom = np.where(np.abs(y_true) < 1e-6, 1e-6, y_true)
    return float(np.mean(np.abs((y_true - y_pred) / denom)) * 100.0)


def metrics(y_true, y_pred) -> dict:
    return {
        "RMSE": rmse(y_true, y_pred),
        "MAE": mae(y_true, y_pred),
        "MAPE": mape(y_true, y_pred),
    }


def print_comparison(results: dict) -> None:
    """Print a metrics comparison table.

    ``results`` maps model name -> {"RMSE":..,"MAE":..,"MAPE":..}.
    """
    print("\n" + "=" * 52)
    print("           TEST-SET METRICS COMPARISON")
    print("=" * 52)
    print(f"{'Model':<20}{'RMSE':>10}{'MAE':>10}{'MAPE%':>12}")
    print("-" * 52)
    for name, m in results.items():
        print(f"{name:<20}{m['RMSE']:>10.4f}{m['MAE']:>10.4f}{m['MAPE']:>12.4f}")
    print("=" * 52 + "\n")

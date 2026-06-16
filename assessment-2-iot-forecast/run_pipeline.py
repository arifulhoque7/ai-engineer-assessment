"""
End-to-end IoT time-series forecasting pipeline.

    data -> clean -> features -> model -> evaluate -> plot

Run:
    python run_pipeline.py

Prints RMSE/MAE/MAPE for each model and writes plots to ``outputs/``.
The LSTM is optional: if TensorFlow is not installed the XGBoost path still
runs fully and the LSTM is skipped with a clear message.
"""
from __future__ import annotations

import argparse

from src.data import load_data
from src.clean import clean_data
from src.features import build_features
from src import model as M
from src.evaluate import metrics, print_comparison
from src.plot import plot_predictions, plot_residuals


def main(source: str = "synthetic", horizon: int = 15, outdir: str = "outputs"):
    print("\n=== IoT Sensor Trend Forecasting Pipeline ===\n")

    # 1. DATA -------------------------------------------------------------- #
    raw = load_data(source=source)

    # 2. CLEAN ------------------------------------------------------------- #
    clean = clean_data(raw)

    # 3. FEATURES ---------------------------------------------------------- #
    X, y, _ = build_features(clean, horizon=horizon)

    # 4. SPLIT (chronological) -------------------------------------------- #
    X_tr, y_tr, X_va, y_va, X_te, y_te = M.time_split(X, y)
    print(f"[split] train={len(X_tr)}  val={len(X_va)}  test={len(X_te)} "
          f"(chronological, no shuffle).")

    results = {}

    # 5a. XGBOOST ---------------------------------------------------------- #
    xgb = M.train_xgb(X_tr, y_tr, X_va, y_va)
    xgb_pred = M.predict_xgb(xgb, X_te)
    results["XGBoost"] = metrics(y_te.values, xgb_pred)
    plot_predictions(X_te.index, y_te.values, xgb_pred, "XGBoost", outdir)
    plot_residuals(X_te.index, y_te.values, xgb_pred, "XGBoost", outdir)

    # 5b. LSTM (optional) -------------------------------------------------- #
    bundle = M.train_lstm(X_tr, y_tr, X_va, y_va)
    if bundle is not None:
        lstm_pred, lstm_true = M.predict_lstm(bundle, X_te, y_te)
        # align test index to the predictable tail (lookback offset)
        idx = X_te.index[-len(lstm_pred):]
        results["LSTM"] = metrics(lstm_true, lstm_pred)
        plot_predictions(idx, lstm_true, lstm_pred, "LSTM", outdir)
        plot_residuals(idx, lstm_true, lstm_pred, "LSTM", outdir)
    else:
        print("[pipeline] LSTM skipped (TensorFlow not installed).")

    # 6. EVALUATE ---------------------------------------------------------- #
    print_comparison(results)
    print(f"Plots written to ./{outdir}/")
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="IoT forecasting pipeline")
    p.add_argument("--source", default="synthetic",
                   choices=["synthetic", "intel"],
                   help="data source (default synthetic, always offline-safe)")
    p.add_argument("--horizon", type=int, default=15,
                   help="forecast horizon in samples (default 15)")
    p.add_argument("--outdir", default="outputs")
    args = p.parse_args()
    main(source=args.source, horizon=args.horizon, outdir=args.outdir)

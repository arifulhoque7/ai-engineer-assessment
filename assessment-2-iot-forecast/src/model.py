"""
Phase 4 - Models.

Two forecasters with overfitting guards:

  (a) XGBoost gradient-boosted trees - strong tabular baseline on the
      lag/rolling/time features. Falls back to sklearn GradientBoosting if
      xgboost is unavailable.
  (b) LSTM (Keras) - sequence model over a sliding window of recent samples,
      with Dropout + EarlyStopping. TensorFlow is imported LAZILY so the
      pipeline still runs fully when TF is not installed.

Splitting is strictly CHRONOLOGICAL (no shuffle): train -> val -> test, which
prevents leakage of future information into training (a core time-series guard).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------- #
# Time-aware splitting
# --------------------------------------------------------------------------- #
def time_split(X, y, train=0.7, val=0.15):
    """Chronological train/val/test split (no shuffling)."""
    n = len(X)
    i_tr = int(n * train)
    i_va = int(n * (train + val))
    sl = lambda a, lo, hi: (a.iloc[lo:hi] if hasattr(a, "iloc") else a[lo:hi])
    return (
        sl(X, 0, i_tr), sl(y, 0, i_tr),
        sl(X, i_tr, i_va), sl(y, i_tr, i_va),
        sl(X, i_va, n), sl(y, i_va, n),
    )


# --------------------------------------------------------------------------- #
# (a) Gradient-boosted trees
# --------------------------------------------------------------------------- #
def train_xgb(X_tr, y_tr, X_va, y_va):
    """Train an XGBoost regressor (sklearn GradientBoosting fallback).

    Early stopping on the validation set guards against overfitting.
    """
    try:
        from xgboost import XGBRegressor

        model = XGBRegressor(
            n_estimators=400,
            learning_rate=0.05,
            max_depth=6,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            random_state=42,
            n_jobs=-1,
            early_stopping_rounds=30,
        )
        model.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
        print(f"[model] Trained XGBoost ({model.n_estimators} trees max, "
              f"best_iter={getattr(model, 'best_iteration', 'n/a')}).")
        return model
    except Exception as e:  # pragma: no cover - fallback path
        from sklearn.ensemble import GradientBoostingRegressor

        print(f"[model] xgboost unavailable ({e}); using sklearn "
              f"GradientBoostingRegressor.")
        model = GradientBoostingRegressor(
            n_estimators=300, learning_rate=0.05, max_depth=3, subsample=0.8,
            random_state=42,
        )
        model.fit(X_tr, y_tr)
        return model


def predict_xgb(model, X):
    return np.asarray(model.predict(X))


# --------------------------------------------------------------------------- #
# (b) LSTM (lazy TensorFlow import)
# --------------------------------------------------------------------------- #
def tensorflow_available() -> bool:
    import importlib.util

    return importlib.util.find_spec("tensorflow") is not None


def _make_sequences(X: np.ndarray, y: np.ndarray, lookback: int):
    """Turn a feature matrix into [samples, lookback, features] sequences."""
    xs, ys = [], []
    for i in range(lookback, len(X)):
        xs.append(X[i - lookback : i])
        ys.append(y[i])
    return np.asarray(xs), np.asarray(ys)


def train_lstm(
    X_tr, y_tr, X_va, y_va, lookback: int = 30, epochs: int = 30, seed: int = 42
):
    """Train an LSTM with Dropout + EarlyStopping.

    Returns ``(model, scaler_X, scaler_y, lookback)`` or ``None`` if TensorFlow
    is not installed (the caller then skips the LSTM cleanly).
    """
    if not tensorflow_available():
        print("[model] TensorFlow not installed -> skipping LSTM. "
              "Install with: pip install tensorflow")
        return None

    import tensorflow as tf
    from tensorflow.keras import layers, models, callbacks
    from sklearn.preprocessing import StandardScaler

    tf.random.set_seed(seed)
    np.random.seed(seed)

    # Scale features and target (LSTMs are sensitive to input scale).
    sx, sy = StandardScaler(), StandardScaler()
    Xtr = sx.fit_transform(X_tr.values)
    Xva = sx.transform(X_va.values)
    ytr = sy.fit_transform(y_tr.values.reshape(-1, 1)).ravel()
    yva = sy.transform(y_va.values.reshape(-1, 1)).ravel()

    Xtr_s, ytr_s = _make_sequences(Xtr, ytr, lookback)
    Xva_s, yva_s = _make_sequences(Xva, yva, lookback)

    model = models.Sequential([
        layers.Input(shape=(lookback, Xtr.shape[1])),
        layers.LSTM(64, return_sequences=True),
        layers.Dropout(0.2),
        layers.LSTM(32),
        layers.Dropout(0.2),
        layers.Dense(16, activation="relu"),
        layers.Dense(1),
    ])
    model.compile(optimizer="adam", loss="mse")

    es = callbacks.EarlyStopping(
        monitor="val_loss", patience=5, restore_best_weights=True
    )
    model.fit(
        Xtr_s, ytr_s,
        validation_data=(Xva_s, yva_s),
        epochs=epochs, batch_size=64, callbacks=[es], verbose=0,
    )
    print(f"[model] Trained LSTM (lookback={lookback}, "
          f"epochs_run={len(model.history.history['loss'])}).")
    return model, sx, sy, lookback


def predict_lstm(bundle, X, y):
    """Predict with the LSTM bundle. Returns ``(y_pred, y_true_aligned)``.

    The first ``lookback`` rows have no full window, so the returned arrays are
    aligned to the predictable tail of ``X``.
    """
    model, sx, sy, lookback = bundle
    Xs = sx.transform(X.values)
    ys = sy.transform(y.values.reshape(-1, 1)).ravel()
    Xseq, yseq = _make_sequences(Xs, ys, lookback)
    pred_s = model.predict(Xseq, verbose=0).ravel()
    pred = sy.inverse_transform(pred_s.reshape(-1, 1)).ravel()
    true = sy.inverse_transform(yseq.reshape(-1, 1)).ravel()
    return pred, true

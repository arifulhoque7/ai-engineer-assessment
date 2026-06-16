# Assessment 2 — IoT Sensor Data Trend Prediction

## Goal
End-to-end ML pipeline on noisy real-world IoT time-series: source → clean → feature-engineer → model → evaluate (RMSE/MAE) → visualize ground-truth vs prediction.

## Dataset
**Primary:** Intel Berkeley Lab sensor data (temperature/humidity/light/voltage from 54 motes) — classic noisy IoT set with dropouts and spikes. Mirror/loader script downloads it.
**Fallback:** if download blocked, a generator synthesizes realistic IoT data (diurnal seasonality + sensor noise + injected dropouts/out-of-bounds spikes) so the pipeline always runs.
**Target variable:** future temperature reading (multi-step forecast). Context = industrial/facility environmental monitoring.

## Pipeline phases (distinct, documented)
1. **`src/data.py`** — sourcing + loading (real or synthetic), timestamp parsing/resampling to fixed cadence.
2. **`src/clean.py`** — handle IoT anomalies: missing timestamps (reindex + interpolate), dropouts (forward/back fill within gap limit), hardware noise (rolling median / Hampel filter), out-of-bounds spikes (physical-range clip + z-score removal).
3. **`src/features.py`** — lag features, rolling mean/std windows, time-of-day / day cyclical encodings.
4. **`src/model.py`** — two models: (a) gradient-boosted trees (XGBoost/sklearn) baseline, (b) LSTM (Keras) sequential model. Time-aware train/val/test split (no shuffle); early stopping + dropout to guard overfit.
5. **`src/evaluate.py`** — RMSE, MAE, MAPE; metrics table.
6. **`src/plot.py`** — historical ground truth vs predicted trend, residuals.
7. **`notebook.ipynb`** — runs all phases narratively for the demo.

## Must-Explain (README)
- Industrial context + exact target variables.
- Justification for each cleaning method + feature choices (rolling windows, lags).
- Model selection rationale + overfitting guards (temporal split, early stopping, dropout, walk-forward validation).

## Deliverables
- [ ] modular `src/` scripts + `notebook.ipynb`
- [ ] `requirements.txt`
- [ ] saved plots in `outputs/`
- [ ] README with the 3 explanations + run steps

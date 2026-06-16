# Assessment 2 - IoT Sensor Data Trend Prediction

An end-to-end machine-learning pipeline that forecasts a **future temperature
reading** from a noisy, real-world-style IoT time-series:

```
data -> clean -> feature-engineer -> model -> evaluate (RMSE/MAE/MAPE) -> visualize
```

The pipeline is fully modular (`src/`), runs **offline by default** on a
realistic synthetic IoT dataset, and ships both a script (`run_pipeline.py`)
and a narrative notebook (`notebook.ipynb`).

---

## Run steps

```bash
# 1. Create and activate a virtual environment (Python 3.11)
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the full pipeline (synthetic data, always offline-safe)
python run_pipeline.py
```

This prints the metrics table and writes plots to `outputs/`:
`forecast_xgboost.png`, `residuals_xgboost.png` (and the `_lstm` variants when
TensorFlow is installed).

Optional flags:

```bash
python run_pipeline.py --source intel     # try the real Intel dataset (auto-falls back)
python run_pipeline.py --horizon 30        # forecast 30 steps (=30 min) ahead
```

### Notes on heavy / platform dependencies

- **TensorFlow (LSTM)** is *optional and heavy*. It is imported **lazily**: if
  it is not installed, the pipeline still runs the **XGBoost path fully** and
  skips the LSTM with a clear message. To enable the LSTM:
  ```bash
  pip install tensorflow
  ```
- **XGBoost on macOS** needs the OpenMP runtime. If you see a
  `libxgboost.dylib could not be loaded` error, install it:
  ```bash
  brew install libomp
  ```
  (If XGBoost still cannot load, the code automatically falls back to
  scikit-learn's `GradientBoostingRegressor`, so the pipeline never breaks.)

---

## Repository layout

```
assessment-2-iot-forecast/
├── requirements.txt
├── run_pipeline.py          # orchestrates all phases
├── notebook.ipynb           # narrative walkthrough for the demo
├── outputs/                 # saved plots (created on run)
└── src/
    ├── data.py              # phase 1: sourcing/loading (Intel or synthetic)
    ├── clean.py             # phase 2: robust cleaning of IoT anomalies
    ├── features.py          # phase 3: lag / rolling / cyclical features
    ├── model.py             # phase 4: XGBoost + LSTM, chronological split
    ├── evaluate.py          # phase 5: RMSE / MAE / MAPE table
    └── plot.py              # phase 6: ground-truth vs prediction + residuals
```

---

## Must-Explain (1): Industrial context + exact target variables

**Context.** This is an **industrial / facility environmental-monitoring**
scenario. Sensor motes (as in the Intel Berkeley Research Lab deployment of 54
motes) continuously report environmental readings across a building or factory
floor. Such streams are notoriously noisy: motes drop offline (missing
timestamps), batteries fail producing out-of-bounds spikes, and cheap hardware
adds jitter.

**Inputs.** Temperature (degC) and relative humidity (%) at a ~1-minute cadence,
plus engineered time features.

**Exact target variable.** The **temperature reading `horizon` steps into the
future** (default `horizon = 15`, i.e. **15 minutes ahead** at 1-min cadence).
This is a multi-step-ahead forecast: predicting where the temperature trend is
going lets a building-management system pre-emptively adjust HVAC, flag
abnormal trends, or schedule maintenance.

**Data source.** Primary = Intel Berkeley Lab sensor data (auto-downloaded if
reachable). Fallback (and the reliable default) = a synthetic generator that
reproduces the same pathologies: diurnal seasonality, gaussian sensor noise,
random dropouts (missing rows / NaN gaps and longer outages), and out-of-bounds
spikes. This guarantees the pipeline always runs offline.

---

## Must-Explain (2): Cleaning + feature-engineering justification

### Cleaning (`src/clean.py`) — each method and why

1. **Reindex to a fixed 1-min cadence.** IoT timestamps are irregular and rows
   go missing. Reindexing onto a regular grid makes gaps *explicit* (NaN rows)
   and is a hard prerequisite for lag features and LSTM sequences, which assume
   evenly spaced samples.
2. **Physical-range clip (out-of-bounds removal).** Readings outside a sensor's
   physical envelope (e.g. 110 degC indoors, negative humidity) are glitches by
   definition. We set them to NaN (rather than clamp to the boundary, which
   would bias values toward the limit) so they are re-filled cleanly.
3. **Hampel filter (rolling median / MAD z-score).** Catches statistical spikes
   that are *within* the physical range but inconsistent with their local
   neighbourhood. It uses the **median and MAD** instead of mean/std, so a few
   wild outliers cannot inflate the threshold and mask themselves — the key
   robustness property for spiky sensor data.
4. **Time-interpolation of short gaps + gap-limited ffill/bfill.** The physical
   signal is smooth over a few minutes, so linear time-interpolation is
   accurate for short gaps. Medium dropouts are bridged by holding the last
   known value, but **only up to a gap limit** — very long outages are left as
   NaN and dropped, so we never fabricate a long synthetic trend.
5. **Rolling-median smoothing.** Removes residual high-frequency hardware
   jitter. A median (not a mean) is used so any single surviving glitch does
   not smear into its neighbours.

### Feature engineering (`src/features.py`) — and why

- **Lag features (1…30 samples).** A smooth physical signal is highly
  autocorrelated, so recent values are the single strongest predictors of the
  near future. Multiple lags let the model infer the local slope/curvature.
- **Rolling mean & std (windows 5/15/30).** The rolling **mean** captures the
  local trend *level* (denoised), and the rolling **std** captures local
  *volatility* — useful because forecast difficulty rises when the signal is
  changing fast. Windows are `shift(1)`-ed so the current target never leaks
  into its own features.
- **Cyclical time encodings (sin/cos of time-of-day and day-of-week).**
  Temperature has a strong diurnal cycle. Encoding the clock as `sin`/`cos`
  pairs makes 23:59 and 00:00 adjacent in feature space (no artificial
  discontinuity), letting tree and sequence models learn seasonality directly.

---

## Must-Explain (3): Model selection + overfitting guards

### Why these two models

- **(a) XGBoost gradient-boosted trees — baseline.** Excellent on tabular
  lag/rolling/time features, fast to train, handles non-linear interactions and
  mixed feature scales without scaling, and gives a strong, interpretable
  benchmark. (Falls back to sklearn `GradientBoostingRegressor` if XGBoost's
  native lib is unavailable.)
- **(b) LSTM (Keras) — sequence model.** An LSTM consumes a sliding window of
  recent multivariate samples and can model longer temporal dependencies and
  smooth dynamics that a tabular model only sees through hand-made lags. It is
  the natural deep-learning comparison for sequential sensor data.

### Overfitting guards

- **Chronological train/val/test split (no shuffle).** Data is split by time
  (70 % / 15 % / 15 %). We never train on samples that occur *after* the test
  window, eliminating look-ahead leakage — the cardinal sin in time-series ML.
- **Early stopping.** Both models stop when validation loss stops improving
  (XGBoost: `early_stopping_rounds`; LSTM: Keras `EarlyStopping` with
  `restore_best_weights`), so neither memorizes the training set.
- **Dropout.** The LSTM uses `Dropout(0.2)` between recurrent/dense layers to
  regularize and reduce co-adaptation.
- **Subsampling / regularization (XGBoost).** `subsample`, `colsample_bytree`
  and `reg_lambda` add stochasticity and L2 shrinkage.
- **Walk-forward validation (idea).** For production, rather than a single
  fixed split, one would use *expanding-window walk-forward validation*: train
  on `[0, t)`, test on `[t, t+Δ)`, then roll `t` forward and repeat. This
  evaluates the model the way it will actually be used (always predicting the
  unseen next window) and yields a more honest, variance-aware estimate of
  generalization. The chronological split here is the single-fold instance of
  that scheme.
```

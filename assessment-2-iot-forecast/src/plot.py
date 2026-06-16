"""
Phase 6 - Visualization. Saves PNGs to ``outputs/``.

For each model we plot:
  * ground-truth vs predicted temperature over the test window
  * the residuals (error over time)
"""
from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")  # headless backend so it runs without a display
import matplotlib.pyplot as plt
import numpy as np


def _ensure(outdir: str) -> None:
    os.makedirs(outdir, exist_ok=True)


def plot_predictions(index, y_true, y_pred, model_name, outdir="outputs"):
    """Plot ground-truth vs predicted trend on the test window."""
    _ensure(outdir)
    fig, ax = plt.subplots(figsize=(13, 5))
    ax.plot(index, y_true, label="Ground truth", color="#1f77b4", lw=1.2)
    ax.plot(index, y_pred, label=f"{model_name} prediction",
            color="#d62728", lw=1.0, alpha=0.8)
    ax.set_title(f"Temperature forecast - {model_name} (test window)")
    ax.set_xlabel("Time")
    ax.set_ylabel("Temperature (degC)")
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    path = os.path.join(outdir, f"forecast_{model_name.lower()}.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)
    print(f"[plot] Saved {path}")
    return path


def plot_residuals(index, y_true, y_pred, model_name, outdir="outputs"):
    """Plot residuals (truth - prediction) over the test window."""
    _ensure(outdir)
    resid = np.asarray(y_true) - np.asarray(y_pred)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4),
                                 gridspec_kw={"width_ratios": [3, 1]})
    a1.plot(index, resid, color="#2ca02c", lw=0.8)
    a1.axhline(0, color="k", lw=0.8, ls="--")
    a1.set_title(f"Residuals over time - {model_name}")
    a1.set_xlabel("Time")
    a1.set_ylabel("Error (degC)")
    a2.hist(resid, bins=40, color="#2ca02c", alpha=0.8, orientation="horizontal")
    a2.set_title("Residual dist.")
    a2.axhline(0, color="k", lw=0.8, ls="--")
    fig.autofmt_xdate()
    fig.tight_layout()
    path = os.path.join(outdir, f"residuals_{model_name.lower()}.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)
    print(f"[plot] Saved {path}")
    return path

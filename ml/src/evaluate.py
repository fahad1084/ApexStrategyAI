"""Held-out evaluation of the GRU against baselines; writes metrics + plots."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.ml.feature_builder import FeatureScaler
from src.features import SampleSet
from src.train import load_split_samples

log = logging.getLogger(__name__)

MODELS = {
    "gru": "GRU neural network",
    "previous_lap": "Baseline: previous valid lap",
    "rolling_mean_3": "Baseline: mean of last 3 valid laps",
    "gradient_boosting": "Context model: HistGradientBoosting (non-neural)",
}
SMALL_SAMPLE_WARNING = 2000


def regression_metrics(actual: np.ndarray, pred: np.ndarray, reference: np.ndarray) -> dict:
    err = pred - actual
    # R² is computed on the delta (lap time minus reference). R² on absolute
    # lap times would be ~0.99 for any model simply because circuits differ.
    d_true, d_pred = actual - reference, pred - reference
    ss_res = float(np.sum((d_true - d_pred) ** 2))
    ss_tot = float(np.sum((d_true - d_true.mean()) ** 2))
    return {
        "mae_s": float(np.mean(np.abs(err))),
        "rmse_s": float(np.sqrt(np.mean(err**2))),
        "median_abs_error_s": float(np.median(np.abs(err))),
        "r2_delta": float(1 - ss_res / ss_tot) if ss_tot > 0 else None,
        "n": int(len(actual)),
    }


def predict_all(samples: SampleSet, artifacts: Path) -> pd.DataFrame:
    import keras

    pre = json.loads((artifacts / "preprocessing.json").read_text(encoding="utf-8"))
    scaler = FeatureScaler.from_dict(pre["scaler"])
    model = keras.models.load_model(artifacts / "model.keras")
    xs, xc = scaler.transform(samples.seqs, samples.ctxs)
    delta = scaler.unscale_target(model.predict({"sequence": xs, "context": xc}, verbose=0).ravel())

    gbr = joblib.load(artifacts / "baseline_gbr.joblib")
    gbr_delta = gbr.predict(np.hstack([xs.reshape(len(xs), -1), xc]))

    df = samples.meta.copy()
    df["gru"] = df["reference"] + delta
    df["gradient_boosting"] = df["reference"] + gbr_delta
    return df


def summarise(df: pd.DataFrame) -> dict:
    a, r = df["actual"].to_numpy(), df["reference"].to_numpy()
    return {m: regression_metrics(a, df[m].to_numpy(), r) for m in MODELS}


def grouped_mae(df: pd.DataFrame, key: str, min_n: int = 30) -> list[dict]:
    rows = []
    for k, g in df.groupby(key):
        if len(g) < min_n:
            continue
        rows.append({key: k, "n": int(len(g)),
                     **{f"{m}_mae_s": float(np.mean(np.abs(g[m] - g["actual"]))) for m in MODELS}})
    return sorted(rows, key=lambda x: x[key])


def evaluate(artifacts: Path, data_path: Path, results_dir: Path, *, split_path: Path | None = None,
             output_dir: Path | None = None) -> dict:
    """Evaluate ``artifacts`` on the val/test events of ``split_path`` (default: the
    artifacts' own split.json). Outputs go to ``output_dir`` (default: ``artifacts``).

    Passing another model's split lets two models be compared on identical held-out
    races (e.g. the original 17-race model on the expanded 2026 test set).
    """
    split = json.loads((split_path or artifacts / "split.json").read_text(encoding="utf-8"))
    output_dir = output_dir or artifacts
    output_dir.mkdir(parents=True, exist_ok=True)
    meta = json.loads((artifacts / "metadata.json").read_text(encoding="utf-8"))
    sets = load_split_samples(data_path, {"val": split["val"], "test": split["test"]})
    preds = {name: predict_all(s, artifacts) for name, s in sets.items()}
    test = preds["test"]

    overall = {name: summarise(df) for name, df in preds.items()}
    best_baseline = min(("previous_lap", "rolling_mean_3"), key=lambda m: overall["test"][m]["mae_s"])
    gru_mae = overall["test"]["gru"]["mae_s"]
    base_mae = overall["test"][best_baseline]["mae_s"]
    warnings = []
    if len(test) < SMALL_SAMPLE_WARNING:
        warnings.append(f"Test split has only {len(test)} sequences; estimates are noisy.")
    warnings.append(f"Test split covers {len(split['test'])} events; results may not generalise "
                    "to other circuits, wet races or other seasons.")

    metrics = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model_version": meta["model_version"],
        "units": "seconds",
        "model_labels": MODELS,
        "split": {k: v for k, v in split.items()},
        "evaluated_on": {"data": data_path.name, "split_source": str((split_path or artifacts / "split.json").name),
                         "external_split": split_path is not None},
        "n_samples": {"train": meta["n_samples"]["train"], "val": len(preds["val"]), "test": len(test)},
        "validation": overall["val"],
        "test": overall["test"],
        "comparison": {
            "best_simple_baseline": best_baseline,
            "gru_mae_minus_baseline_mae_s": float(gru_mae - base_mae),
            "gru_beats_best_simple_baseline_on_test": bool(gru_mae < base_mae),
        },
        "test_by_event": grouped_mae(test, "event_id"),
        "test_by_compound": grouped_mae(test.assign(compound=test["compound"].fillna("UNKNOWN")), "compound"),
        "test_by_driver": grouped_mae(test, "driver_code", min_n=50),
        "notes": [
            "Metrics are computed on absolute lap time in seconds; R² is on the lap-time delta "
            "relative to the mean of the previous 5 valid laps.",
            "Only representative green-flag laps are evaluated (see data/processed/dataset_report.json).",
            *warnings,
        ],
    }
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    cols = ["event_id", "driver_code", "lap_number", "compound", "actual", "reference",
            "previous_lap", "rolling_mean_3", "gradient_boosting", "gru"]
    test[cols].round(4).to_csv(output_dir / "test_predictions.csv", index=False)
    make_plots(artifacts, results_dir, test, metrics)
    return metrics


def make_plots(artifacts: Path, results_dir: Path, test: pd.DataFrame, metrics: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    results_dir.mkdir(parents=True, exist_ok=True)
    history = json.loads((artifacts / "history.json").read_text(encoding="utf-8"))

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(history["loss"], label="training loss")
    ax.plot(history["val_loss"], label="validation loss")
    ax.set_xlabel("epoch")
    ax.set_ylabel("Huber loss (scaled target)")
    ax.set_title("GRU training / validation loss")
    ax.legend()
    fig.tight_layout()
    fig.savefig(results_dir / "loss_curves.png", dpi=120)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    ax.scatter(test["actual"], test["gru"], s=4, alpha=0.4)
    lo, hi = test["actual"].min(), test["actual"].max()
    ax.plot([lo, hi], [lo, hi], color="black", lw=1, label="perfect prediction")
    ax.set_xlabel("actual lap time (s)")
    ax.set_ylabel("predicted lap time (s)")
    ax.set_title("GRU: actual vs predicted (test split)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(results_dir / "actual_vs_predicted.png", dpi=120)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    names = list(MODELS)
    maes = [metrics["test"][m]["mae_s"] for m in names]
    rmses = [metrics["test"][m]["rmse_s"] for m in names]
    x = np.arange(len(names))
    ax.bar(x - 0.2, maes, 0.4, label="MAE")
    ax.bar(x + 0.2, rmses, 0.4, label="RMSE")
    ax.set_xticks(x, names, rotation=15)
    ax.set_ylabel("error (s)")
    ax.set_title("Test-split error by model")
    ax.legend()
    fig.tight_layout()
    fig.savefig(results_dir / "model_comparison.png", dpi=120)
    plt.close(fig)

    ev = pd.DataFrame(metrics["test_by_event"])
    if not ev.empty:
        fig, ax = plt.subplots(figsize=(8, 4))
        x = np.arange(len(ev))
        ax.bar(x - 0.2, ev["gru_mae_s"], 0.4, label="GRU")
        ax.bar(x + 0.2, ev["previous_lap_mae_s"], 0.4, label="previous lap")
        ax.set_xticks(x, ev["event_id"], rotation=20, ha="right")
        ax.set_ylabel("MAE (s)")
        ax.set_title("Test MAE by event")
        ax.legend()
        fig.tight_layout()
        fig.savefig(results_dir / "error_by_event.png", dpi=120)
        plt.close(fig)

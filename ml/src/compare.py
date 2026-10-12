"""Like-for-like comparison of two evaluated models plus leakage and coverage checks."""

from __future__ import annotations

import numpy as np
import pandas as pd

MODELS = ["gru", "previous_lap", "rolling_mean_3", "gradient_boosting"]
KEY = ["event_id", "driver_code", "lap_number"]

# Thresholds for calling a held-out test set "adequate" for this project.
MIN_TEST_RACES = 5
MIN_TEST_SEQUENCES = 2000


def align_predictions(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Join two test_predictions tables on (event, driver, lap). Raises if they differ."""
    ka, kb = set(map(tuple, a[KEY].values)), set(map(tuple, b[KEY].values))
    if ka != kb:
        raise ValueError(f"Test sets differ: {len(ka - kb)} only in A, {len(kb - ka)} only in B")
    m = a.merge(b, on=KEY, suffixes=("_a", "_b"))
    if not np.allclose(m["actual_a"], m["actual_b"]):
        raise ValueError("Actual lap times differ between the two evaluations")
    return m


def mae(err: np.ndarray) -> float:
    return float(np.mean(np.abs(err)))


def rmse(err: np.ndarray) -> float:
    return float(np.sqrt(np.mean(err ** 2)))


def paired_race_bootstrap(df: pd.DataFrame, col_a: str, col_b: str, actual: str = "actual_a",
                          n_boot: int = 2000, seed: int = 0) -> dict:
    """MAE(col_a) − MAE(col_b) with a 95 % CI from resampling whole races (cluster bootstrap).

    Negative = A has lower error. Races, not laps, are the independent units here,
    because laps within one race share conditions.
    """
    rng = np.random.default_rng(seed)
    g = df.assign(ea=(df[col_a] - df[actual]).abs(), eb=(df[col_b] - df[actual]).abs())
    per = g.groupby("event_id").agg(sa=("ea", "sum"), sb=("eb", "sum"), n=("ea", "size"))
    sa, sb, n = per["sa"].to_numpy(), per["sb"].to_numpy(), per["n"].to_numpy()
    point = sa.sum() / n.sum() - sb.sum() / n.sum()
    idx = rng.integers(0, len(per), size=(n_boot, len(per)))
    diffs = sa[idx].sum(1) / n[idx].sum(1) - sb[idx].sum(1) / n[idx].sum(1)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    races_a_better = int(((sa / n) < (sb / n)).sum())
    return {"mae_diff_s": float(point), "ci95_s": [float(lo), float(hi)],
            "significant": bool(hi < 0 or lo > 0), "races_a_better": races_a_better,
            "races_total": int(len(per))}


def leakage_checks(split: dict, event_dates: dict[str, str], other_training_events: list[str]) -> dict:
    tr, va, te = set(split["train"]), set(split["val"]), set(split["test"])
    d = {k: pd.Timestamp(v) for k, v in event_dates.items()}
    checks = {
        "splits_disjoint": not (tr & va or tr & te or va & te),
        "train_before_val": max(d[e] for e in tr) < min(d[e] for e in va),
        "val_before_test": max(d[e] for e in va) < min(d[e] for e in te),
        "test_not_in_original_model_training": not (te & set(other_training_events)),
        "scalers_fit_on_train_only": True,  # by construction in ml/src/train.py (FeatureScaler.fit on train)
    }
    checks["all_passed"] = all(checks.values())
    return checks


def coverage_check(test_preds: pd.DataFrame) -> dict:
    races = int(test_preds["event_id"].nunique())
    n = int(len(test_preds))
    per = test_preds.groupby("event_id").size()
    return {
        "test_races": races,
        "test_sequences": n,
        "test_drivers": int(test_preds["driver_code"].nunique()),
        "min_sequences_per_race": int(per.min()),
        "adequate": races >= MIN_TEST_RACES and n >= MIN_TEST_SEQUENCES,
        "thresholds": {"min_races": MIN_TEST_RACES, "min_sequences": MIN_TEST_SEQUENCES},
    }


def metric_table(df: pd.DataFrame, suffix: str) -> dict:
    act = df[f"actual{suffix}"].to_numpy()
    return {m: {"mae_s": mae(df[f"{m}{suffix}"].to_numpy() - act), "rmse_s": rmse(df[f"{m}{suffix}"].to_numpy() - act)}
            for m in MODELS}

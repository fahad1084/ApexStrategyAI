"""Transparent linear fuel + tyre-degradation model used by the strategy simulator.

    lap_time - driver_session_median = b_fuel * race_progress
                                       + offset[compound] + deg[compound] * tyre_life

Fitted by ordinary least squares on *training-split* valid laps only. It is a
deliberately simple, explainable alternative to the neural rollout.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_LAPS_PER_COMPOUND = 150


def fit_degradation(laps: pd.DataFrame) -> dict:
    df = laps[laps["is_valid"].fillna(False)].copy()
    df = df[df["compound"].notna() & df["tyre_life"].notna()]
    keys = ["season", "event_name", "session_name", "driver_code"]
    df["y"] = df["lap_time_seconds"] - df.groupby(keys)["lap_time_seconds"].transform("median")
    df["progress"] = df["lap_number"] / df.groupby(keys[:3])["lap_number"].transform("max")

    counts = df["compound"].value_counts()
    compounds = sorted(c for c, n in counts.items() if n >= MIN_LAPS_PER_COMPOUND)
    df = df[df["compound"].isin(compounds)]
    if not compounds:
        raise ValueError("Not enough laps with compound/tyre data to fit degradation model")

    cols = [df["progress"].to_numpy(float)]
    for c in compounds:
        is_c = (df["compound"] == c).to_numpy(float)
        cols += [is_c, is_c * df["tyre_life"].to_numpy(float)]
    X = np.column_stack(cols)
    y = df["y"].to_numpy(float)
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef

    out = {
        "formula": "lap_time - driver_median = fuel_progress_coef*progress + offset[c] + deg_per_lap[c]*tyre_life",
        "fuel_progress_coef_s": float(coef[0]),
        "residual_std_s": float(resid.std()),
        "n_laps": int(len(df)),
        "compounds": {},
    }
    for i, c in enumerate(compounds):
        sub = df[df["compound"] == c]
        out["compounds"][c] = {
            "offset_s": float(coef[1 + 2 * i]),
            "deg_per_lap_s": float(coef[2 + 2 * i]),
            "n_laps": int(len(sub)),
            "max_tyre_life_observed": float(sub["tyre_life"].max()),
        }
    return out

"""Tests for the training-side pipeline (ml/src) that do not require TensorFlow."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.dataset import add_event_id, chronological_event_split
from src.degradation import fit_degradation
from src.features import build_samples


def _fake_events(n: int) -> pd.DataFrame:
    rows = []
    for i in range(n):
        season = 2023 if i < n - 2 else 2024
        rows.append({"season": season, "event_name": f"GP{i}", "session_name": "Race",
                     "event_date": f"{season}-{(i % 12) + 1:02d}-01", "round": i + 1})
    return pd.DataFrame(rows)


def test_split_is_event_grouped_and_chronological():
    df = _fake_events(8)
    s = chronological_event_split(df, test_seasons=[2024], n_val_events=2)
    assert set(s.train).isdisjoint(s.val) and set(s.train).isdisjoint(s.test) and set(s.val).isdisjoint(s.test)
    assert len(s.test) == 2 and all(e.startswith("2024") for e in s.test)
    assert s.val == ["2023 GP4 (Race)", "2023 GP5 (Race)"]  # latest non-test events
    assert len(s.train) == 4


def test_split_requires_enough_events():
    with pytest.raises(ValueError):
        chronological_event_split(_fake_events(3), [2024], n_val_events=2)


def test_build_samples_from_real_sample(sample_df: pd.DataFrame):
    s = build_samples(sample_df)
    assert len(s) > 100
    assert s.seqs.shape[1:] == (5, 12) and s.ctxs.shape[1] == 10
    # target is actual minus reference; reference is computed from earlier laps only
    np.testing.assert_allclose(s.targets, s.meta["actual"] - s.meta["reference"], atol=1e-3)
    # each sample's event/driver/lap is unique
    assert not s.meta.duplicated(["event_id", "driver_code", "lap_number"]).any()


def test_degradation_fit_on_sample(sample_df: pd.DataFrame):
    import src.degradation as deg

    old = deg.MIN_LAPS_PER_COMPOUND
    deg.MIN_LAPS_PER_COMPOUND = 20  # sample is small
    try:
        coef = fit_degradation(add_event_id(sample_df))
    finally:
        deg.MIN_LAPS_PER_COMPOUND = old
    assert coef["n_laps"] > 100
    assert set(coef["compounds"]) <= {"SOFT", "MEDIUM", "HARD"}
    for c in coef["compounds"].values():
        assert np.isfinite(c["offset_s"]) and np.isfinite(c["deg_per_lap_s"])

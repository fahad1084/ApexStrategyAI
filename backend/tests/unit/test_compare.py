"""Model-comparison utilities: identical test sets, paired race bootstrap, leakage and coverage checks."""

from __future__ import annotations

import pandas as pd
import pytest

from src.compare import align_predictions, coverage_check, leakage_checks, metric_table, paired_race_bootstrap


def _preds(offset: float, events=("2026 A (Race)", "2026 B (Race)"), n=4) -> pd.DataFrame:
    rows = []
    for e in events:
        for lap in range(2, 2 + n):
            actual = 90.0 + lap * 0.01
            rows.append({"event_id": e, "driver_code": "AAA", "lap_number": lap, "actual": actual,
                         "gru": actual + offset, "previous_lap": actual + 0.5, "rolling_mean_3": actual - 0.4,
                         "gradient_boosting": actual + offset * 2})
    return pd.DataFrame(rows)


def test_align_requires_identical_sequences():
    a, b = _preds(0.1), _preds(0.3)
    assert len(align_predictions(a, b)) == 8
    with pytest.raises(ValueError, match="differ"):
        align_predictions(a, b.iloc[1:])


def test_metric_table_and_paired_bootstrap_sign():
    df = align_predictions(_preds(0.1), _preds(0.3))
    t = metric_table(df, "_a")
    assert t["gru"]["mae_s"] == pytest.approx(0.1) and t["previous_lap"]["rmse_s"] == pytest.approx(0.5)
    r = paired_race_bootstrap(df, "gru_a", "gru_b")
    assert r["mae_diff_s"] == pytest.approx(-0.2)  # A better → negative
    assert r["ci95_s"][1] < 0 and r["significant"] and r["races_a_better"] == 2


def test_leakage_checks_detect_overlap_and_order():
    dates = {"t1": "2024-03-01", "v1": "2025-03-01", "x1": "2026-03-01"}
    ok = leakage_checks({"train": ["t1"], "val": ["v1"], "test": ["x1"]}, dates, ["t0"])
    assert ok["all_passed"]
    bad = leakage_checks({"train": ["t1", "x1"], "val": ["v1"], "test": ["x1"]}, dates, ["x1"])
    assert not bad["splits_disjoint"] and not bad["test_not_in_original_model_training"]
    assert not bad["all_passed"]


def test_coverage_check_flags_small_test_sets():
    small = coverage_check(_preds(0.1))
    assert small["test_races"] == 2 and not small["adequate"]

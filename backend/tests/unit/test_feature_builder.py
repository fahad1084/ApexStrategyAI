from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.ml.feature_builder import (
    CONTEXT_FEATURES,
    SEQ_LEN,
    STEP_FEATURES,
    ContextLap,
    FeatureError,
    FeatureScaler,
    TargetLap,
    build_feature_batch,
    build_features,
    compound_index,
    context_for_target,
    eligible_target_laps,
    iter_training_samples,
)


def ctx_laps(start: int = 10, times=(90.0, 90.2, 90.1, 90.4, 90.3), compound="MEDIUM") -> list[ContextLap]:
    return [ContextLap(start + i, t, compound, 5.0 + i, 2, 30.0) for i, t in enumerate(times)]


def test_shapes_and_feature_order():
    f = build_features(ctx_laps(), TargetLap(15, "MEDIUM", 10.0, 2), total_laps=50)
    assert f.sequence.shape == (SEQ_LEN, len(STEP_FEATURES))
    assert f.context.shape == (len(CONTEXT_FEATURES),)
    # oldest lap first; laps_before_target decreases 5..1
    assert list(f.sequence[:, 3]) == [5, 4, 3, 2, 1]
    assert f.reference == pytest.approx(np.mean([90.0, 90.2, 90.1, 90.4, 90.3]))
    assert f.sequence[:, 0].sum() == pytest.approx(0.0, abs=1e-4)  # deltas around reference


def test_baselines_use_only_past_laps():
    f = build_features(ctx_laps(), TargetLap(15), total_laps=50)
    assert f.baselines["previous_lap"] == 90.3
    assert f.baselines["rolling_mean_3"] == pytest.approx((90.1 + 90.4 + 90.3) / 3)


def test_rejects_future_or_target_lap_in_context():
    laps = ctx_laps(start=11)  # laps 11..15
    with pytest.raises(FeatureError, match="precede"):
        build_features(laps, TargetLap(15), total_laps=50)


def test_rejects_wrong_length_and_unsorted():
    with pytest.raises(FeatureError, match="exactly"):
        build_features(ctx_laps()[:4], TargetLap(20), 50)
    with pytest.raises(FeatureError, match="increasing"):
        build_features(list(reversed(ctx_laps())), TargetLap(20), 50)


def test_rejects_window_too_wide():
    with pytest.raises(FeatureError, match="spans"):
        build_features(ctx_laps(start=10), TargetLap(30), 50)


def test_missing_values_are_flagged_not_zeroed():
    laps = [ContextLap(10 + i, 90.0 + i * 0.1, None, None, None, None) for i in range(5)]
    f = build_features(laps, TargetLap(15, None, None, None), 50)
    tl, tt = STEP_FEATURES.index("tyre_life"), STEP_FEATURES.index("track_temp_c")
    assert np.isnan(f.sequence[:, tl]).all() and np.isnan(f.sequence[:, tt]).all()
    assert (f.sequence[:, STEP_FEATURES.index("tyre_life_missing")] == 1).all()
    assert (f.sequence[:, STEP_FEATURES.index("track_temp_missing")] == 1).all()
    # unknown compound is all-zero one-hot, not SOFT
    assert f.sequence[:, 7:].sum() == 0
    assert f.context[CONTEXT_FEATURES.index("tyre_life_missing")] == 1


def test_new_stint_flag():
    f = build_features(ctx_laps(), TargetLap(16, "HARD", 1.0, 3), 50)
    assert f.context[CONTEXT_FEATURES.index("new_stint")] == 1.0
    f2 = build_features(ctx_laps(), TargetLap(15, "MEDIUM", 10.0, 2), 50)
    assert f2.context[CONTEXT_FEATURES.index("new_stint")] == 0.0


def test_no_target_leakage_in_training_samples(sample_df: pd.DataFrame):
    """Changing a target lap's time must not change its own features."""
    driver = sample_df[sample_df["driver_code"] == "VER"]
    total = int(sample_df["lap_number"].max())
    samples = list(iter_training_samples(driver, total))
    assert len(samples) > 20
    row, feats = samples[10]
    modified = driver.copy()
    modified.loc[modified["lap_number"] == row["lap_number"], "lap_time_seconds"] += 30.0
    again = dict((int(r["lap_number"]), f) for r, f in iter_training_samples(modified, total))
    np.testing.assert_array_equal(again[int(row["lap_number"])].sequence, feats.sequence)
    np.testing.assert_array_equal(again[int(row["lap_number"])].context, feats.context)


def test_context_for_target_only_valid_prior_laps(sample_df: pd.DataFrame):
    driver = sample_df[sample_df["driver_code"] == "VER"]
    ctx = context_for_target(driver, 30)
    assert len(ctx) == SEQ_LEN
    assert all(c.lap_number < 30 for c in ctx)
    valid = set(driver.loc[driver["is_valid"], "lap_number"].astype(int))
    assert {c.lap_number for c in ctx} <= valid
    assert 30 in eligible_target_laps(driver)
    assert 2 not in eligible_target_laps(driver)


def test_batch_builder_matches_scalar_builder():
    laps = ctx_laps()
    target = TargetLap(15, "HARD", 1.0, 3)
    single = build_features(laps, target, 50)
    n = 3
    seq, ctx, ref = build_feature_batch(
        np.tile([c.lap_time_seconds for c in laps], (n, 1)),
        np.array([c.lap_number for c in laps], float),
        np.tile([compound_index(c.compound) for c in laps], (n, 1)),
        np.tile([c.tyre_life for c in laps], (n, 1)).astype(float),
        np.tile([c.stint_number for c in laps], (n, 1)),
        30.0, 15, np.full(n, compound_index("HARD")), np.full(n, 1.0), np.full(n, 3), 50,
    )
    for i in range(n):
        np.testing.assert_allclose(seq[i], single.sequence, rtol=1e-6)
        np.testing.assert_allclose(ctx[i], single.context, rtol=1e-6)
        assert ref[i] == pytest.approx(single.reference)


def test_scaler_fit_transform_roundtrip():
    rng = np.random.default_rng(0)
    seqs = rng.normal(size=(50, SEQ_LEN, len(STEP_FEATURES))).astype(np.float32)
    seqs[0, 0, 1] = np.nan
    ctxs = rng.normal(size=(50, len(CONTEXT_FEATURES))).astype(np.float32)
    y = rng.normal(2, 3, size=50)
    sc = FeatureScaler.fit(seqs, ctxs, y)
    s, c = sc.transform(seqs, ctxs)
    assert not np.isnan(s).any() and not np.isnan(c).any()
    # binary flag columns are not rescaled
    np.testing.assert_array_equal(s[:, :, 7:], seqs[:, :, 7:])
    np.testing.assert_allclose(sc.unscale_target(sc.scale_target(y)), y, rtol=1e-5)
    again = FeatureScaler.from_dict(sc.to_dict())
    assert again.step_mean == sc.step_mean


def test_scaler_rejects_mismatched_contract():
    sc = FeatureScaler([0.0], [1.0], [0.0], [1.0], 0.0, 1.0)
    with pytest.raises(FeatureError):
        FeatureScaler.from_dict(sc.to_dict())

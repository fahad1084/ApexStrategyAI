"""Smoke test of the *real* trained artifacts (loads TensorFlow, ~20 s).

Skipped automatically when ml/artifacts/model.keras is absent. Deselect with
``pytest -m "not model"``.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.core.config import REPO_ROOT
from app.ml.feature_builder import build_features, context_for_target, target_spec_from_row
from app.ml.model_loader import ModelRegistry
from app.ml.predictor import KerasLapTimePredictor, predict_one

ARTIFACTS = REPO_ROOT / "ml" / "artifacts"
pytestmark = [
    pytest.mark.model,
    pytest.mark.skipif(not (ARTIFACTS / "model.keras").exists(), reason="no trained model artifacts"),
]


def test_real_model_predicts_plausible_lap(sample_df):
    registry = ModelRegistry(ARTIFACTS)
    predictor = KerasLapTimePredictor(registry)
    assert registry.status["loaded"] is False
    driver = sample_df[sample_df["driver_code"] == "VER"]
    row = driver[driver["lap_number"] == 30].iloc[0]
    feats = build_features(context_for_target(driver, 30), target_spec_from_row(row),
                           int(sample_df["lap_number"].max()))
    pred = predict_one(predictor, feats)
    assert registry.status["loaded"] is True
    assert np.isfinite(pred)
    # Sanity bound only: a lap prediction should be within a few seconds of recent pace.
    assert abs(pred - feats.reference) < 5.0
    assert predictor.version.startswith("gru-")


def _sample_batch(sample_df):
    driver = sample_df[sample_df["driver_code"] == "VER"]
    total = int(sample_df["lap_number"].max())
    feats = []
    for lap in range(8, 50, 3):
        row = driver[driver["lap_number"] == lap]
        if not row.empty:
            feats.append(build_features(context_for_target(driver, lap), target_spec_from_row(row.iloc[0]), total))
    assert len(feats) >= 10
    return (np.stack([f.sequence for f in feats]), np.stack([f.context for f in feats]),
            np.array([f.reference for f in feats]))


def test_onnx_model_matches_keras_model(sample_df):
    """The API serves model.onnx; it must reproduce the trained Keras model's lap times."""
    pytest.importorskip("onnxruntime")
    pytest.importorskip("keras")
    if not (ARTIFACTS / "model.onnx").exists():
        pytest.skip("no model.onnx; run ml/scripts/export_onnx.py")
    seqs, ctxs, refs = _sample_batch(sample_df)
    onnx_registry = ModelRegistry(ARTIFACTS, runtime="onnx")
    onnx_pred = KerasLapTimePredictor(onnx_registry).predict_arrays(seqs, ctxs, refs)
    keras_pred = KerasLapTimePredictor(ModelRegistry(ARTIFACTS, runtime="keras")).predict_arrays(seqs, ctxs, refs)
    assert onnx_registry.status["runtime"] == "onnx"
    assert np.max(np.abs(onnx_pred - keras_pred)) < 1e-3  # seconds

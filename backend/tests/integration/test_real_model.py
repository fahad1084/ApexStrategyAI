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

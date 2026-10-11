from __future__ import annotations

import numpy as np
import pytest

from app.domain.entities import StrategyPlan
from app.domain.estimation import SimulationContext
from app.domain.exceptions import ModelUnavailableError, ValidationError
from app.ml.estimators import (
    FIRST_SIMULATED_LAP,
    MAX_STEP_CHANGE_S,
    DegradationModelEstimator,
    NeuralRolloutEstimator,
)
from tests.conftest import DEGRADATION_FIXTURE, FakePredictor

CTX = SimulationContext(total_laps=30, base_pace_seconds=90.0, base_pace_laps=(2, 3, 4, 5),
                        base_compound="MEDIUM", base_tyre_life=3.5, track_temp=30.0)


def test_neural_rollout_shapes_and_seed():
    plans = [StrategyPlan("a", ("MEDIUM", "HARD"), (12,)), StrategyPlan("a", ("MEDIUM", "HARD"), (18,))]
    res = NeuralRolloutEstimator(FakePredictor()).estimate(plans, CTX)
    assert res.first_lap == FIRST_SIMULATED_LAP
    assert res.lap_times.shape == (2, 30 - FIRST_SIMULATED_LAP + 1)
    assert np.all(res.lap_times[:, :5] == 90.0)  # seeded with base pace
    assert np.all(np.isfinite(res.lap_times))
    # fake predictor adds tyre-age cost, so laps after a stop are cheaper than before it
    lap = 13 - FIRST_SIMULATED_LAP
    assert res.lap_times[0, lap] < res.lap_times[0, lap - 1]


def test_neural_rollout_clamps_drift():
    class Exploding(FakePredictor):
        def predict_arrays(self, seqs, ctxs, references):
            return np.asarray(references) + 50.0

    res = NeuralRolloutEstimator(Exploding()).estimate([StrategyPlan("a", ("SOFT", "HARD"), (15,))], CTX)
    steps = np.diff(res.lap_times[0])
    assert np.all(steps <= MAX_STEP_CHANGE_S + 1e-9)
    assert res.warnings and "limited" in res.warnings[0]


def test_neural_rollout_rejects_early_pit():
    with pytest.raises(ValidationError):
        NeuralRolloutEstimator(FakePredictor()).estimate([StrategyPlan("a", ("SOFT", "HARD"), (5,))], CTX)


def test_degradation_estimator_arithmetic():
    est = DegradationModelEstimator(DEGRADATION_FIXTURE)
    res = est.estimate([StrategyPlan("a", ("MEDIUM", "HARD"), (15,))], CTX)
    lap = 10  # MEDIUM, tyre age 10
    m = DEGRADATION_FIXTURE["compounds"]["MEDIUM"]
    expected = (90.0 + -3.0 * (lap / 30 - np.mean(CTX.base_pace_laps) / 30)
                + (m["offset_s"] + m["deg_per_lap_s"] * 10) - (m["offset_s"] + m["deg_per_lap_s"] * 3.5))
    assert res.lap_times[0, lap - FIRST_SIMULATED_LAP] == pytest.approx(expected)


def test_degradation_estimator_requires_coefficients():
    with pytest.raises(ModelUnavailableError):
        DegradationModelEstimator(None)
    with pytest.raises(ValidationError, match="no coefficients"):
        DegradationModelEstimator(DEGRADATION_FIXTURE).estimate(
            [StrategyPlan("w", ("INTERMEDIATE", "WET"), (15,))], CTX)

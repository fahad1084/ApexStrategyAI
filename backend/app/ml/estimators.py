"""Interchangeable lap-time estimators for the strategy simulator.

* ``NeuralRolloutEstimator`` — autoregressive rollout of the trained GRU.
* ``DegradationModelEstimator`` — transparent linear fuel + tyre-wear model.

Both anchor to the driver's observed opening-phase pace and simulate laps
2..N. Lap 1 (standing start) is identical for every plan and is excluded.
"""

from __future__ import annotations

import numpy as np

from app.domain.entities import StrategyPlan
from app.domain.estimation import EstimationResult, SimulationContext
from app.domain.exceptions import ModelUnavailableError, ValidationError
from app.domain.strategy_rules import per_lap_assignment
from app.ml.feature_builder import SEQ_LEN, build_feature_batch, compound_index
from app.ml.predictor import LapTimePredictor

FIRST_SIMULATED_LAP = 2
# Max change between consecutive simulated laps. Guards against autoregressive
# drift; every clamp is reported back as a warning.
MAX_STEP_CHANGE_S = 2.0


def _plan_arrays(plans: list[StrategyPlan], total_laps: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """[N, total_laps + 1] arrays indexed by lap number (index 0 unused)."""
    n = len(plans)
    comp = np.full((n, total_laps + 1), -1, dtype=np.int64)
    tyre = np.full((n, total_laps + 1), np.nan, dtype=np.float64)
    stint = np.full((n, total_laps + 1), -1, dtype=np.int64)
    for i, plan in enumerate(plans):
        c, t, s = per_lap_assignment(plan, total_laps)
        comp[i, 1:] = [compound_index(x) for x in c]
        tyre[i, 1:] = t
        stint[i, 1:] = s
    return comp, tyre, stint


class NeuralRolloutEstimator:
    name = "neural"
    description = (
        "Autoregressive GRU rollout: laps 2-6 are seeded with the driver's observed opening-phase "
        "pace, then each later lap is predicted from the previous 5 simulated laps plus the planned "
        "compound and tyre age."
    )

    def __init__(self, predictor: LapTimePredictor) -> None:
        self._predictor = predictor

    def estimate(self, plans: list[StrategyPlan], ctx: SimulationContext) -> EstimationResult:
        total = ctx.total_laps
        first_pred = FIRST_SIMULATED_LAP + SEQ_LEN
        if plans and min(p.pit_laps[0] for p in plans) < first_pred:
            raise ValidationError(f"Neural rollout needs the first pit stop on lap {first_pred} or later")
        comp, tyre, stint = _plan_arrays(plans, total)
        n = len(plans)
        times = np.full((n, total + 1), np.nan)
        times[:, FIRST_SIMULATED_LAP:first_pred] = ctx.base_pace_seconds
        clamps = 0
        for t in range(first_pred, total + 1):
            window = np.arange(t - SEQ_LEN, t)
            seq, cx, ref = build_feature_batch(
                times[:, window], window.astype(float), comp[:, window], tyre[:, window],
                stint[:, window], ctx.track_temp, t, comp[:, t], tyre[:, t], stint[:, t], total,
            )
            pred = self._predictor.predict_arrays(seq, cx, ref)
            if not np.all(np.isfinite(pred)):
                raise ModelUnavailableError("Model produced non-finite lap times")
            step = np.clip(pred - times[:, t - 1], -MAX_STEP_CHANGE_S, MAX_STEP_CHANGE_S)
            clamps += int(np.sum(np.abs(pred - times[:, t - 1]) > MAX_STEP_CHANGE_S))
            times[:, t] = times[:, t - 1] + step
        warnings = []
        if clamps:
            warnings.append(
                f"{clamps} simulated lap(s) were limited to a ±{MAX_STEP_CHANGE_S:.1f} s change from the "
                "previous lap to contain autoregressive drift."
            )
        return EstimationResult(times[:, FIRST_SIMULATED_LAP:], FIRST_SIMULATED_LAP, warnings)


class DegradationModelEstimator:
    name = "degradation"
    description = (
        "Linear model fitted on training races: lap = base pace + fuel-burn trend x race progress "
        "+ compound offset + compound wear rate x tyre age, re-anchored to the driver's opening pace."
    )

    def __init__(self, coefficients: dict | None) -> None:
        if not coefficients:
            raise ModelUnavailableError(
                "Degradation model coefficients (degradation.json) are missing",
                hint="Run `python ml/scripts/train_model.py` to fit them.",
            )
        self._coef = coefficients

    def _term(self, compound: str, tyre_life: np.ndarray) -> np.ndarray:
        c = self._coef["compounds"][compound]
        return c["offset_s"] + c["deg_per_lap_s"] * tyre_life

    def estimate(self, plans: list[StrategyPlan], ctx: SimulationContext) -> EstimationResult:
        supported = set(self._coef["compounds"])
        warnings: list[str] = []
        for p in plans:
            bad = sorted(set(p.compounds) - supported)
            if bad:
                raise ValidationError(f"Degradation model has no coefficients for {bad}; "
                                      f"supported: {sorted(supported)}")
        total = ctx.total_laps
        laps = np.arange(FIRST_SIMULATED_LAP, total + 1)
        fuel = self._coef["fuel_progress_coef_s"]
        base_progress = float(np.mean(ctx.base_pace_laps)) / total

        if ctx.base_compound in supported and ctx.base_tyre_life is not None:
            anchor = self._term(ctx.base_compound, np.array(ctx.base_tyre_life))
        else:
            anchor = None
            warnings.append("Opening-phase compound/tyre age unknown; pace anchored to each plan's "
                            "first compound instead.")

        out = np.zeros((len(plans), len(laps)))
        for i, plan in enumerate(plans):
            comps, tyre_life, _ = per_lap_assignment(plan, total)
            comps = np.array(comps)[laps - 1]
            tl = np.array(tyre_life, dtype=float)[laps - 1]
            # Wear beyond the longest observed stint is an extrapolation; cap it.
            term = np.zeros(len(laps))
            for c in set(comps):
                m = comps == c
                cap = self._coef["compounds"][c]["max_tyre_life_observed"]
                term[m] = self._term(c, np.minimum(tl[m], cap))
            a = anchor if anchor is not None else self._term(plan.compounds[0], np.array(3.0))
            out[i] = ctx.base_pace_seconds + fuel * (laps / total - base_progress) + term - a
        return EstimationResult(out, FIRST_SIMULATED_LAP, warnings)

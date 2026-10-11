"""PredictLapTime use case."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from app.data.schema import KNOWN_COMPOUNDS
from app.data.source import RaceDataSource
from app.domain.entities import PredictionResult
from app.domain.exceptions import InsufficientDataError, NotFoundError, ValidationError
from app.ml.feature_builder import (
    MAX_WINDOW_SPAN,
    SEQ_LEN,
    FeatureError,
    TargetLap,
    build_features,
    context_for_target,
)
from app.ml.predictor import LapTimePredictor, predict_one


class PredictionService:
    def __init__(self, source: RaceDataSource, predictor_factory: Callable[[], LapTimePredictor]) -> None:
        self._source = source
        # Factory so a missing model only fails prediction requests, not app start-up.
        self._predictor_factory = predictor_factory

    def predict(self, season: int, event_name: str, session_name: str, driver_code: str,
                target_lap: int, compound: str | None = None,
                tyre_life: float | None = None) -> tuple[PredictionResult, dict]:
        session = self._source.get_laps(season, event_name, session_name)
        total_laps = int(session["lap_number"].max())
        laps = self._source.get_laps(season, event_name, session_name, driver_code)
        if target_lap < 2 or target_lap > total_laps:
            raise ValidationError(f"target_lap must be between 2 and {total_laps}")
        if compound is not None and compound.upper() not in KNOWN_COMPOUNDS:
            raise ValidationError(f"compound must be one of {KNOWN_COMPOUNDS}")
        if tyre_life is not None and not (0 < tyre_life <= 80):
            raise ValidationError("tyre_life must be between 0 and 80 laps")

        row = laps[laps["lap_number"] == target_lap]
        row = row.iloc[0] if not row.empty else None
        if row is None and target_lap > int(laps["lap_number"].max()):
            raise NotFoundError(f"{driver_code.upper()} did not reach lap {target_lap} in this session")

        def from_row(col: str):
            return None if row is None or pd.isna(row[col]) else row[col]

        target = TargetLap(
            lap_number=target_lap,
            compound=compound.upper() if compound else from_row("compound"),
            tyre_life=float(tyre_life) if tyre_life is not None else from_row("tyre_life"),
            stint_number=None if from_row("stint_number") is None else int(from_row("stint_number")),
        )
        context = context_for_target(laps, target_lap)
        try:
            features = build_features(context, target, total_laps)
        except FeatureError as exc:
            raise InsufficientDataError(
                f"Cannot predict lap {target_lap}: {exc}",
                hint=f"Choose a lap preceded by {SEQ_LEN} valid green-flag laps within "
                f"{MAX_WINDOW_SPAN} laps (see 'prediction_eligible' in /laps).",
            ) from exc

        predictor = self._predictor_factory()
        predicted = predict_one(predictor, features)
        actual = None if row is None or pd.isna(row["lap_time_seconds"]) else float(row["lap_time_seconds"])
        result = PredictionResult(
            predicted_lap_time_seconds=predicted,
            model_version=predictor.version,
            reference_seconds=features.reference,
            baselines=features.baselines,
            actual_lap_time_seconds=actual,
            context_laps=[c.lap_number for c in context],
        )
        extra = {
            "total_laps": total_laps,
            "target": {"lap_number": target_lap, "compound": target.compound,
                       "tyre_life": target.tyre_life, "stint_number": target.stint_number,
                       "compound_overridden": compound is not None,
                       "tyre_life_overridden": tyre_life is not None},
            "actual_is_representative": None if row is None else bool(row["is_valid"]),
            "context": [{"lap_number": c.lap_number, "lap_time_seconds": c.lap_time_seconds,
                         "compound": c.compound, "tyre_life": c.tyre_life} for c in context],
        }
        return result, extra

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import prediction_service
from app.schemas.common import ErrorResponse
from app.schemas.prediction import LapTimePredictionRequest, LapTimePredictionResponse
from app.services.prediction_service import PredictionService

router = APIRouter(tags=["predictions"])

LIMITATIONS = [
    "Estimate from the previous 5 valid laps plus target-lap tyre context; not a live prediction.",
    "Safety cars, traffic, damage and weather changes are not modelled.",
    "Test-split error is reported on the Model Evaluation page; individual laps can be off by more.",
]


@router.post("/predictions/lap-time", response_model=LapTimePredictionResponse,
             responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse},
                        503: {"model": ErrorResponse}})
def predict_lap_time(req: LapTimePredictionRequest,
                     svc: PredictionService = Depends(prediction_service)) -> LapTimePredictionResponse:
    result, extra = svc.predict(req.season, req.event_name, req.session_name, req.driver_code,
                                req.target_lap, req.compound, req.tyre_life)
    actual = result.actual_lap_time_seconds
    return LapTimePredictionResponse(
        predicted_lap_time_seconds=round(result.predicted_lap_time_seconds, 3),
        model_version=result.model_version,
        reference_seconds=round(result.reference_seconds, 3),
        baselines={k: round(v, 3) for k, v in result.baselines.items()},
        actual_lap_time_seconds=actual,
        actual_is_representative=extra["actual_is_representative"],
        error_seconds=None if actual is None else round(result.predicted_lap_time_seconds - actual, 3),
        target=extra["target"],
        context=extra["context"],
        total_laps=extra["total_laps"],
        limitations=LIMITATIONS,
    )

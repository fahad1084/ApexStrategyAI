from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import metrics_service
from app.schemas.common import ErrorResponse
from app.schemas.metrics import ModelMetricsResponse, TestPredictionsResponse, TrainingHistoryResponse
from app.services.metrics_service import MetricsService

router = APIRouter(tags=["model"], responses={503: {"model": ErrorResponse}})


@router.get("/model/metrics", response_model=ModelMetricsResponse,
            summary="Held-out evaluation metrics and model metadata")
def model_metrics(svc: MetricsService = Depends(metrics_service)) -> ModelMetricsResponse:
    return ModelMetricsResponse(**svc.metrics())


@router.get("/model/training-history", response_model=TrainingHistoryResponse)
def training_history(svc: MetricsService = Depends(metrics_service)) -> TrainingHistoryResponse:
    return TrainingHistoryResponse(**svc.training_history())


@router.get("/model/test-predictions", response_model=TestPredictionsResponse,
            summary="Test-split predictions (deterministic subsample) for actual-vs-predicted plots")
def test_predictions(limit: Annotated[int, Query(ge=10, le=2000)] = 600,
                     svc: MetricsService = Depends(metrics_service)) -> TestPredictionsResponse:
    return TestPredictionsResponse(**svc.test_predictions(limit))

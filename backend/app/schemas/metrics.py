from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ModelMetricsResponse(BaseModel):
    # Content comes verbatim from ml/artifacts/*.json produced by evaluate_model.py.
    metrics: dict[str, Any]
    metadata: dict[str, Any]
    degradation_model: dict[str, Any] | None


class HistoryEpoch(BaseModel):
    epoch: int
    loss: float
    val_loss: float
    mae: float | None
    val_mae: float | None


class TrainingHistoryResponse(BaseModel):
    epochs: list[HistoryEpoch]
    loss_name: str


class TestPredictionsResponse(BaseModel):
    total: int
    returned: int
    rows: list[dict[str, Any]]


class HealthResponse(BaseModel):
    status: str
    app: str
    api_version: str
    data: dict[str, Any]
    model: dict[str, Any]
    disclaimer: str

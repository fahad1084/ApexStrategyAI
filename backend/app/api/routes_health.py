from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_container
from app.core.container import Container
from app.schemas.common import DISCLAIMER
from app.schemas.metrics import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service, data and model status")
def health(c: Container = Depends(get_container)) -> HealthResponse:
    info = c.data_source.info()
    data_ok = c.data_source.is_available()
    model = c.registry.status
    metrics_available = (c.settings.artifacts_dir / "metrics.json").exists()
    return HealthResponse(
        status="ok" if data_ok and model["loaded"] else "degraded",
        app=c.settings.app_name,
        api_version="v1",
        data={"available": data_ok, "source": info.name, "description": info.description,
              "is_sample": info.is_sample, "lap_count": info.lap_count},
        model={**model, "metrics_available": metrics_available},
        disclaimer=DISCLAIMER,
    )

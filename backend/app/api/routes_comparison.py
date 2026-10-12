from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import comparison_service
from app.schemas.common import ErrorResponse
from app.schemas.comparison import DriverComparisonResponse
from app.services.comparison_service import ComparisonService

router = APIRouter(tags=["races"])


@router.get(
    "/drivers/compare",
    response_model=DriverComparisonResponse,
    summary="Compare 2-4 drivers in one session (aligned laps, statistics, stints, pace delta)",
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
def compare_drivers(
    season: Annotated[int, Query(ge=1950, le=2100)],
    event: Annotated[str, Query(min_length=2, max_length=100)],
    drivers: Annotated[str, Query(max_length=40, description="Comma-separated codes, e.g. VER,NOR (2-4)")],
    session: Annotated[str, Query(min_length=1, max_length=40)] = "Race",
    reference: Annotated[str | None, Query(pattern=r"^[A-Za-z]{3}$",
                                           description="Reference driver for pace delta (default: first)")] = None,
    svc: ComparisonService = Depends(comparison_service),
) -> DriverComparisonResponse:
    return DriverComparisonResponse(**svc.compare(season, event, session, drivers, reference))

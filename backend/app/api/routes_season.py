from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import circuit_service, review_service, trends_service
from app.schemas.common import ErrorResponse
from app.schemas.season import CircuitGuideResponse, SeasonReviewResponse, SeasonTrendsResponse
from app.services.circuit_service import CircuitService
from app.services.review_service import ReviewService
from app.services.trends_service import TrendsService

router = APIRouter(tags=["season"])

SeasonQ = Annotated[int, Query(ge=1950, le=2100)]


@router.get("/trends", response_model=SeasonTrendsResponse, responses={404: {"model": ErrorResponse}},
            summary="How a season's races were run: stops, compound orders, neutralisations, teammate pace")
def trends(season: SeasonQ, svc: TrendsService = Depends(trends_service)) -> SeasonTrendsResponse:
    return SeasonTrendsResponse(**svc.season(season))


@router.get("/season/review", response_model=SeasonReviewResponse,
            responses={404: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
            summary="Champions, standings, race winners and the points race for a season (results data)")
def review(season: SeasonQ, svc: ReviewService = Depends(review_service)) -> SeasonReviewResponse:
    return SeasonReviewResponse(**svc.review(season))


@router.get("/circuits", response_model=CircuitGuideResponse, responses={503: {"model": ErrorResponse}},
            summary="Profile of every circuit in the dataset, plus the next season's calendar if published")
def circuits(svc: CircuitService = Depends(circuit_service)) -> CircuitGuideResponse:
    return CircuitGuideResponse(**svc.guide())

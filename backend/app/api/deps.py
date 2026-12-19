from __future__ import annotations

from fastapi import Request

from app.core.container import Container
from app.services.circuit_service import CircuitService
from app.services.comparison_service import ComparisonService
from app.services.metrics_service import MetricsService
from app.services.prediction_service import PredictionService
from app.services.race_service import RaceService
from app.services.replay_service import ReplayService
from app.services.review_service import ReviewService
from app.services.strategy_service import StrategyService
from app.services.trends_service import TrendsService


def get_container(request: Request) -> Container:
    return request.app.state.container


def race_service(request: Request) -> RaceService:
    return get_container(request).race_service


def prediction_service(request: Request) -> PredictionService:
    return get_container(request).prediction_service


def strategy_service(request: Request) -> StrategyService:
    return get_container(request).strategy_service


def metrics_service(request: Request) -> MetricsService:
    return get_container(request).metrics_service


def comparison_service(request: Request) -> ComparisonService:
    return get_container(request).comparison_service


def replay_service(request: Request) -> ReplayService:
    return get_container(request).replay_service


def trends_service(request: Request) -> TrendsService:
    return get_container(request).trends_service


def review_service(request: Request) -> ReviewService:
    return get_container(request).review_service


def circuit_service(request: Request) -> CircuitService:
    return get_container(request).circuit_service

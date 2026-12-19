"""Composition root: wires adapters, repositories and services (Dependency Injection)."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from app.core.config import Settings
from app.data.local_dataset_adapter import LocalDatasetAdapter
from app.data.open_data import OpenDataStore
from app.data.source import RaceDataSource
from app.domain.estimation import LapTimeEstimator
from app.domain.exceptions import ModelUnavailableError, ValidationError
from app.ml.estimators import DegradationModelEstimator, NeuralRolloutEstimator
from app.ml.model_loader import SETUP_HINT, ModelRegistry
from app.ml.predictor import KerasLapTimePredictor, LapTimePredictor
from app.repositories.sqlite_strategy_repository import SqliteStrategyRunRepository
from app.repositories.strategy_repository import StrategyRunRepository
from app.services.circuit_service import CircuitService
from app.services.comparison_service import ComparisonService
from app.services.metrics_service import MetricsService
from app.services.prediction_service import PredictionService
from app.services.race_service import RaceService
from app.services.replay_service import ReplayService
from app.services.review_service import ReviewService
from app.services.strategy_service import StrategyService
from app.services.trends_service import TrendsService

logger = logging.getLogger(__name__)

PROCESSED_DESCRIPTION = (
    "Historical race laps retrieved with FastF1 and prepared by ml/scripts/prepare_dataset.py"
)
SAMPLE_DESCRIPTION = (
    "SAMPLE DATA: 2023 Bahrain Grand Prix, 6 drivers — a real subset extracted from FastF1 for "
    "offline demos only"
)


def select_data_source(settings: Settings) -> RaceDataSource:
    processed = None
    if settings.data_source in ("auto", "processed"):
        processed = LocalDatasetAdapter(settings.processed_data_path, name="processed-fastf1",
                                        description=PROCESSED_DESCRIPTION, is_sample=False)
        if processed.is_available() or settings.data_source == "processed":
            return processed
        logger.warning("Processed dataset unavailable; falling back to sample data")
    sample = LocalDatasetAdapter(settings.sample_data_path, name="sample",
                                 description=SAMPLE_DESCRIPTION, is_sample=True)
    if sample.is_available() or processed is None:
        return sample
    return processed  # neither available: keep processed so errors explain the setup steps


@dataclass
class Container:
    settings: Settings
    data_source: RaceDataSource
    registry: ModelRegistry
    repository: StrategyRunRepository
    race_service: RaceService
    prediction_service: PredictionService
    strategy_service: StrategyService
    metrics_service: MetricsService
    comparison_service: ComparisonService
    replay_service: ReplayService
    trends_service: TrendsService
    review_service: ReviewService
    circuit_service: CircuitService


def build_container(settings: Settings, *, data_source: RaceDataSource | None = None,
                    predictor: LapTimePredictor | None = None,
                    repository: StrategyRunRepository | None = None) -> Container:
    """Build the object graph. Tests may inject a data source, predictor or repository."""
    source = data_source or select_data_source(settings)
    registry = ModelRegistry(settings.artifacts_dir)
    repo = repository or SqliteStrategyRunRepository(settings.database_url)
    store = OpenDataStore(settings.results_path, settings.circuits_path)
    trends = TrendsService(source)

    def predictor_factory() -> LapTimePredictor:
        return predictor or KerasLapTimePredictor(registry)

    def estimator_factory(name: str) -> LapTimeEstimator:
        if name == "neural":
            return NeuralRolloutEstimator(predictor_factory())
        if name == "degradation":
            path = settings.artifacts_dir / "degradation.json"
            if not path.exists():
                raise ModelUnavailableError("degradation.json not found", hint=SETUP_HINT)
            return DegradationModelEstimator(json.loads(path.read_text(encoding="utf-8")))
        raise ValidationError(f"Unknown estimator '{name}'")

    return Container(
        settings=settings,
        data_source=source,
        registry=registry,
        repository=repo,
        race_service=RaceService(source),
        prediction_service=PredictionService(source, predictor_factory),
        strategy_service=StrategyService(source, estimator_factory, repo),
        metrics_service=MetricsService(
            settings.artifacts_dir, settings.processed_data_path.parent / "dataset_report.json"),
        comparison_service=ComparisonService(source),
        replay_service=ReplayService(source, store),
        trends_service=trends,
        review_service=ReviewService(store),
        circuit_service=CircuitService(source, store, trends),
    )

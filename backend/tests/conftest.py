"""Shared fixtures. Tests never touch the network: they use the committed sample CSV
(a real FastF1 subset) and an explicitly labelled fake predictor."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT, Settings
from app.core.container import build_container
from app.data.local_dataset_adapter import LocalDatasetAdapter
from app.factory import create_app

SAMPLE_CSV = REPO_ROOT / "data" / "sample" / "sample_laps.csv"
SAMPLE_EVENT = {"season": 2023, "event_name": "Bahrain Grand Prix", "session_name": "Race"}

# The ML pipeline lives in ml/src; make it importable for pipeline tests.
if str(REPO_ROOT / "ml") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "ml"))


class FakePredictor:
    """TEST DOUBLE — not a trained model. Predicts reference + 0.05 s per lap of
    target tyre age so strategy ordering is deterministic and checkable."""

    version = "test-fake-predictor"

    def __init__(self) -> None:
        self.calls = 0

    def predict_arrays(self, seqs: np.ndarray, ctxs: np.ndarray, references: np.ndarray) -> np.ndarray:
        self.calls += 1
        tyre_life = np.nan_to_num(ctxs[:, 0], nan=0.0)
        return np.asarray(references, float) + 0.05 * tyre_life


DEGRADATION_FIXTURE = {
    "fuel_progress_coef_s": -3.0,
    "residual_std_s": 0.6,
    "n_laps": 1000,
    "compounds": {
        "SOFT": {"offset_s": 0.0, "deg_per_lap_s": 0.10, "n_laps": 300, "max_tyre_life_observed": 30},
        "MEDIUM": {"offset_s": 0.4, "deg_per_lap_s": 0.06, "n_laps": 300, "max_tyre_life_observed": 40},
        "HARD": {"offset_s": 0.8, "deg_per_lap_s": 0.03, "n_laps": 300, "max_tyre_life_observed": 55},
    },
}


@pytest.fixture(scope="session")
def sample_df() -> pd.DataFrame:
    adapter = LocalDatasetAdapter(SAMPLE_CSV, name="sample", description="sample", is_sample=True)
    assert adapter.is_available(), "committed sample CSV missing"
    return adapter.get_laps(**SAMPLE_EVENT)


@pytest.fixture
def empty_artifacts(tmp_path: Path) -> Path:
    d = tmp_path / "artifacts"
    d.mkdir()
    return d


@pytest.fixture
def artifacts_with_metrics(tmp_path: Path) -> Path:
    """Minimal artifact files for testing the metrics endpoints' plumbing (values are fixtures)."""
    d = tmp_path / "artifacts_m"
    d.mkdir()
    (d / "metrics.json").write_text(json.dumps({"test": {"gru": {"mae_s": 1.0, "rmse_s": 2.0}}}))
    (d / "metadata.json").write_text(json.dumps({"model_version": "fixture"}))
    (d / "history.json").write_text(json.dumps({"loss": [1.0, 0.5], "val_loss": [1.1, 0.7],
                                                 "mae": [0.9, 0.6], "val_mae": [1.0, 0.8]}))
    (d / "degradation.json").write_text(json.dumps(DEGRADATION_FIXTURE))
    pd.DataFrame({"actual": [90.0, 91.0], "gru": [90.2, 90.8]}).to_csv(d / "test_predictions.csv", index=False)
    return d


def make_settings(tmp_path: Path, artifacts: Path, **kw) -> Settings:
    return Settings(data_source=kw.pop("data_source", "sample"), sample_data_path=SAMPLE_CSV,
                    processed_data_path=kw.pop("processed", tmp_path / "missing.csv"),
                    artifacts_dir=artifacts, database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
                    load_model_on_startup=False, **kw)


@pytest.fixture
def fake_predictor() -> FakePredictor:
    return FakePredictor()


@pytest.fixture
def client(tmp_path: Path, artifacts_with_metrics: Path, fake_predictor: FakePredictor):
    settings = make_settings(tmp_path, artifacts_with_metrics)
    app = create_app(settings, build_container(settings, predictor=fake_predictor))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client_no_model(tmp_path: Path, empty_artifacts: Path):
    """Real Keras predictor wiring, but no artifacts on disk."""
    settings = make_settings(tmp_path, empty_artifacts)
    app = create_app(settings, build_container(settings))
    with TestClient(app) as c:
        yield c

"""Loads trained artifacts once and validates them against the feature contract."""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.domain.exceptions import ModelUnavailableError
from app.ml.feature_builder import (
    CONTEXT_FEATURES,
    FEATURE_CONTRACT_VERSION,
    SEQ_LEN,
    STEP_FEATURES,
    FeatureScaler,
)

logger = logging.getLogger(__name__)

REQUIRED_FILES = ("model.keras", "preprocessing.json", "metadata.json")
SETUP_HINT = (
    "Train the model: `python ml/scripts/download_data.py`, "
    "`python ml/scripts/prepare_dataset.py`, `python ml/scripts/train_model.py`, "
    "`python ml/scripts/evaluate_model.py`, then restart the API."
)


@dataclass
class ModelArtifacts:
    model: Any  # keras.Model
    scaler: FeatureScaler
    preprocessing: dict
    metadata: dict
    degradation: dict | None

    @property
    def version(self) -> str:
        return str(self.metadata.get("model_version", "unknown"))


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_preprocessing(pre: dict) -> FeatureScaler:
    """Reject artifacts whose feature order/shape differs from this code's contract."""
    if pre.get("feature_contract_version") != FEATURE_CONTRACT_VERSION:
        raise ModelUnavailableError(
            f"Model feature contract {pre.get('feature_contract_version')} does not match "
            f"code contract {FEATURE_CONTRACT_VERSION}", hint=SETUP_HINT)
    if pre.get("seq_len") != SEQ_LEN:
        raise ModelUnavailableError("Model sequence length does not match code", hint=SETUP_HINT)
    if pre.get("step_features") != STEP_FEATURES or pre.get("context_features") != CONTEXT_FEATURES:
        raise ModelUnavailableError("Model feature order does not match code", hint=SETUP_HINT)
    return FeatureScaler.from_dict(pre["scaler"])


def load_artifacts(artifacts_dir: Path) -> ModelArtifacts:
    missing = [f for f in REQUIRED_FILES if not (artifacts_dir / f).exists()]
    if missing:
        raise ModelUnavailableError(f"Model artifacts missing: {', '.join(missing)}", hint=SETUP_HINT)
    pre = _read_json(artifacts_dir / "preprocessing.json")
    scaler = validate_preprocessing(pre)
    try:
        import keras  # noqa: PLC0415 (heavy import, done once)

        model = keras.models.load_model(artifacts_dir / "model.keras", compile=False)
    except Exception as exc:
        logger.exception("Failed to load Keras model")
        raise ModelUnavailableError(
            f"Model file could not be loaded ({exc.__class__.__name__})", hint=SETUP_HINT
        ) from exc
    deg_path = artifacts_dir / "degradation.json"
    return ModelArtifacts(
        model=model,
        scaler=scaler,
        preprocessing=pre,
        metadata=_read_json(artifacts_dir / "metadata.json"),
        degradation=_read_json(deg_path) if deg_path.exists() else None,
    )


class ModelRegistry:
    """Thread-safe, load-once cache. Remembers the failure reason for /health."""

    def __init__(self, artifacts_dir: Path) -> None:
        self.artifacts_dir = artifacts_dir
        self._artifacts: ModelArtifacts | None = None
        self._error: ModelUnavailableError | None = None
        self._lock = threading.Lock()
        self._attempted = False

    def load(self) -> None:
        with self._lock:
            self._attempted = True
            try:
                self._artifacts = load_artifacts(self.artifacts_dir)
                self._error = None
                logger.info("Loaded model %s", self._artifacts.version)
            except ModelUnavailableError as exc:
                self._artifacts = None
                self._error = exc
                logger.warning("Model unavailable: %s", exc.message)

    def get(self) -> ModelArtifacts:
        if not self._attempted:
            self.load()
        if self._artifacts is None:
            raise self._error or ModelUnavailableError("Model not loaded", hint=SETUP_HINT)
        return self._artifacts

    @property
    def status(self) -> dict:
        if not self._attempted:
            return {"loaded": False, "version": None, "detail": "not loaded yet"}
        if self._artifacts is not None:
            return {"loaded": True, "version": self._artifacts.version, "detail": "ok"}
        return {"loaded": False, "version": None,
                "detail": self._error.message if self._error else "unknown error"}

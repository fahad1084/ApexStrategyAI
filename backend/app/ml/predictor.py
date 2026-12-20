"""Lap-time predictor port and its GRU implementation (ONNX Runtime or Keras)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np

from app.ml.feature_builder import RawFeatures
from app.ml.model_loader import ModelRegistry


@runtime_checkable
class LapTimePredictor(Protocol):
    """Predicts absolute lap times (seconds) from unscaled feature arrays."""

    @property
    def version(self) -> str: ...

    def predict_arrays(self, seqs: np.ndarray, ctxs: np.ndarray, references: np.ndarray) -> np.ndarray:
        """seqs [N, SEQ_LEN, n_step], ctxs [N, n_ctx], references [N] -> lap times [N]."""
        ...


class KerasLapTimePredictor:
    """Wraps the trained GRU, served with ONNX Runtime or Keras (see model_loader).

    Raises ModelUnavailableError if artifacts are missing."""

    def __init__(self, registry: ModelRegistry) -> None:
        self._registry = registry

    @property
    def version(self) -> str:
        return self._registry.get().version

    def predict_arrays(self, seqs: np.ndarray, ctxs: np.ndarray, references: np.ndarray) -> np.ndarray:
        art = self._registry.get()
        xs, xc = art.scaler.transform(np.asarray(seqs, np.float32), np.asarray(ctxs, np.float32))
        # predict_on_batch runs a compiled graph: ~19x faster than an eager
        # model(x) call in strategy rollouts (measured: 0.28 s vs 5.3 s for 56 steps).
        out = art.model.predict_on_batch({"sequence": xs, "context": xc})
        delta = art.scaler.unscale_target(np.asarray(out).reshape(-1))
        return np.asarray(references, dtype=float) + delta


def predict_one(predictor: LapTimePredictor, features: RawFeatures) -> float:
    return float(
        predictor.predict_arrays(features.sequence[None], features.context[None],
                                 np.array([features.reference]))[0]
    )

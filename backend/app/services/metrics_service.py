"""GetModelMetrics use case: serves the real evaluation artifacts, never invented numbers."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from app.domain.exceptions import ModelUnavailableError
from app.ml.model_loader import SETUP_HINT


class MetricsService:
    def __init__(self, artifacts_dir: Path, dataset_report_path: Path | None = None) -> None:
        self._dir = artifacts_dir
        self._report = dataset_report_path

    def _json(self, name: str) -> dict:
        path = self._dir / name
        if not path.exists():
            raise ModelUnavailableError(f"{name} not found; the model has not been evaluated yet",
                                        hint=SETUP_HINT)
        return json.loads(path.read_text(encoding="utf-8"))

    def metrics(self) -> dict:
        metrics = self._json("metrics.json")
        metadata = self._json("metadata.json")
        deg_path = self._dir / "degradation.json"
        return {
            "metrics": metrics,
            "metadata": metadata,
            "degradation_model": json.loads(deg_path.read_text(encoding="utf-8")) if deg_path.exists() else None,
        }

    def training_history(self) -> dict:
        h = self._json("history.json")
        return {
            "epochs": [{"epoch": i + 1, "loss": h["loss"][i], "val_loss": h["val_loss"][i],
                        "mae": h.get("mae", [None] * len(h["loss"]))[i],
                        "val_mae": h.get("val_mae", [None] * len(h["loss"]))[i]}
                       for i in range(len(h["loss"]))],
            "loss_name": "Huber loss on standardised target",
        }

    def test_predictions(self, limit: int = 600) -> dict:
        path = self._dir / "test_predictions.csv"
        if not path.exists():
            raise ModelUnavailableError("test_predictions.csv not found", hint=SETUP_HINT)
        df = pd.read_csv(path)
        total = len(df)
        if total > limit:  # deterministic subsample for plotting
            df = df.sample(n=limit, random_state=0).sort_index()
        df = df.astype(object).where(df.notna(), None)
        return {"total": total, "returned": len(df), "rows": df.to_dict(orient="records")}

    def dataset_report(self) -> dict | None:
        if self._report is None or not self._report.exists():
            return None
        return json.loads(self._report.read_text(encoding="utf-8"))

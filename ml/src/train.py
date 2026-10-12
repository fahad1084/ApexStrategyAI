"""Training workflow: split -> samples -> scaler -> GRU + context baselines -> artifacts."""

from __future__ import annotations

import json
import logging
import platform
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.data.schema import coerce_canonical
from app.ml.feature_builder import (
    CONTEXT_FEATURES,
    FEATURE_CONTRACT_VERSION,
    MAX_WINDOW_SPAN,
    SEQ_LEN,
    STEP_FEATURES,
    FeatureScaler,
)
from src.dataset import add_event_id, chronological_event_split
from src.degradation import fit_degradation
from src.features import SampleSet, build_samples

log = logging.getLogger(__name__)

MIN_TRAIN_SAMPLES = 1000
MIN_EVAL_SAMPLES = 200


@dataclass
class TrainConfig:
    data_path: Path
    out_dir: Path
    epochs: int = 200
    batch_size: int = 64
    seed: int = 42
    patience: int = 20
    learning_rate: float = 1e-3
    gru_units: int = 32
    dense_units: int = 32
    dropout: float = 0.2
    test_seasons: tuple[int, ...] = (2024,)
    n_val_events: int = 3
    val_seasons: tuple[int, ...] | None = None
    train_seasons: tuple[int, ...] | None = None


def set_seeds(seed: int) -> None:
    import keras
    import tensorflow as tf

    keras.utils.set_random_seed(seed)  # python, numpy and backend RNGs
    tf.config.experimental.enable_op_determinism()


def load_laps(data_path: Path) -> pd.DataFrame:
    return coerce_canonical(pd.read_csv(data_path, dtype={"track_status": "string"}))


def load_split_samples(data_path: Path, split: dict[str, list[str]]) -> dict[str, SampleSet]:
    laps = add_event_id(load_laps(data_path))
    return {name: build_samples(laps[laps["event_id"].isin(ids)]) for name, ids in split.items()}


def train(cfg: TrainConfig) -> dict:
    import keras
    import tensorflow as tf

    from src.model import build_gru_model

    set_seeds(cfg.seed)
    cfg.out_dir.mkdir(parents=True, exist_ok=True)

    laps = load_laps(cfg.data_path)
    split = chronological_event_split(
        laps, list(cfg.test_seasons), cfg.n_val_events,
        val_seasons=list(cfg.val_seasons) if cfg.val_seasons else None,
        train_seasons=list(cfg.train_seasons) if cfg.train_seasons else None,
    )
    log.info("split: train=%d val=%d test=%d events", len(split.train), len(split.val), len(split.test))
    (cfg.out_dir / "split.json").write_text(json.dumps(split.as_dict(), indent=2), encoding="utf-8")

    # Only train/val samples are built here; the test split is touched only by evaluate.
    sets = load_split_samples(cfg.data_path, {"train": split.train, "val": split.val})
    tr, va = sets["train"], sets["val"]
    log.info("samples: train=%d val=%d", len(tr), len(va))
    if len(tr) < MIN_TRAIN_SAMPLES or len(va) < MIN_EVAL_SAMPLES:
        raise RuntimeError(
            f"Too few sequences (train={len(tr)}, val={len(va)}); "
            f"need >= {MIN_TRAIN_SAMPLES}/{MIN_EVAL_SAMPLES}. Add more races to the dataset."
        )

    scaler = FeatureScaler.fit(tr.seqs, tr.ctxs, tr.targets)
    xs_tr, xc_tr = scaler.transform(tr.seqs, tr.ctxs)
    xs_va, xc_va = scaler.transform(va.seqs, va.ctxs)
    y_tr, y_va = scaler.scale_target(tr.targets), scaler.scale_target(va.targets)

    model = build_gru_model(SEQ_LEN, len(STEP_FEATURES), len(CONTEXT_FEATURES),
                            gru_units=cfg.gru_units, dense_units=cfg.dense_units,
                            dropout=cfg.dropout, learning_rate=cfg.learning_rate)
    ckpt_path = cfg.out_dir / "model.keras"
    callbacks = [
        keras.callbacks.EarlyStopping(monitor="val_loss", patience=cfg.patience,
                                      restore_best_weights=True),
        keras.callbacks.ModelCheckpoint(str(ckpt_path), monitor="val_loss", save_best_only=True),
    ]
    hist = model.fit({"sequence": xs_tr, "context": xc_tr}, y_tr,
                     validation_data=({"sequence": xs_va, "context": xc_va}, y_va),
                     epochs=cfg.epochs, batch_size=cfg.batch_size, shuffle=True,
                     callbacks=callbacks, verbose=2)
    model.save(ckpt_path)  # best weights restored by EarlyStopping
    history = {k: [float(v) for v in vals] for k, vals in hist.history.items()}
    best_epoch = int(np.argmin(history["val_loss"])) + 1

    # Context baseline: gradient boosting on the same (scaled, flattened) features.
    from sklearn.ensemble import HistGradientBoostingRegressor

    gbr = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=cfg.seed,
                                        early_stopping=True, validation_fraction=0.15)
    gbr.fit(np.hstack([xs_tr.reshape(len(xs_tr), -1), xc_tr]), tr.targets)
    joblib.dump(gbr, cfg.out_dir / "baseline_gbr.joblib")

    train_laps = add_event_id(laps)
    degradation = fit_degradation(train_laps[train_laps["event_id"].isin(split.train)])
    degradation["fitted_on"] = split.train
    (cfg.out_dir / "degradation.json").write_text(json.dumps(degradation, indent=2), encoding="utf-8")

    now = datetime.now(UTC)
    version = f"gru-1.0.0+{now:%Y%m%d%H%M}"
    preprocessing = {
        "feature_contract_version": FEATURE_CONTRACT_VERSION,
        "seq_len": SEQ_LEN,
        "max_window_span": MAX_WINDOW_SPAN,
        "step_features": STEP_FEATURES,
        "context_features": CONTEXT_FEATURES,
        "scaler": scaler.to_dict(),
        "target": "lap_time_seconds - mean(previous SEQ_LEN valid lap times)",
        "units": {"lap_time": "seconds", "track_temp": "degC", "tyre_life": "laps"},
    }
    (cfg.out_dir / "preprocessing.json").write_text(json.dumps(preprocessing, indent=2), encoding="utf-8")
    metadata = {
        "model_version": version,
        "model_type": "GRU sequence encoder + dense context branch (Keras)",
        "created_at": now.isoformat(timespec="seconds"),
        "framework": {"tensorflow": tf.__version__, "keras": keras.__version__,
                      "python": platform.python_version()},
        "seed": cfg.seed,
        "hyperparameters": {"gru_units": cfg.gru_units, "dense_units": cfg.dense_units,
                            "dropout": cfg.dropout, "learning_rate": cfg.learning_rate,
                            "batch_size": cfg.batch_size, "max_epochs": cfg.epochs,
                            "patience": cfg.patience, "loss": "Huber(delta=1.0) on scaled target"},
        "epochs_trained": len(history["loss"]),
        "best_epoch": best_epoch,
        "trainable_params": int(model.count_params()),
        "training_events": split.train,
        "validation_events": split.val,
        "test_events": split.test,
        "n_samples": {"train": len(tr), "val": len(va)},
        "split_rule": {"test_seasons": list(cfg.test_seasons),
                       "val_seasons": list(cfg.val_seasons) if cfg.val_seasons else None,
                       "val_last_n_events": None if cfg.val_seasons else cfg.n_val_events,
                       "train_seasons": list(cfg.train_seasons) if cfg.train_seasons else None},
        "data_path": cfg.data_path.name,
    }
    (cfg.out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (cfg.out_dir / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    log.info("saved %s (best epoch %d / %d)", version, best_epoch, len(history["loss"]))
    return metadata

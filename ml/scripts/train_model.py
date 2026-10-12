"""Train the GRU lap-time model plus context baselines and save artifacts.

Artifacts written to --out-dir (default ml/artifacts):
    model.keras, preprocessing.json, metadata.json, history.json,
    split.json, degradation.json, baseline_gbr.joblib

Example:
    python ml/scripts/train_model.py --epochs 200 --seed 42
    python ml/scripts/train_model.py --data data/expanded/processed/laps.csv
        --out-dir ml/artifacts_expanded --train-seasons 2020 2021 2022 2023 2024
        --val-seasons 2025 --test-seasons 2026
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import _bootstrap  # noqa: F401
from _bootstrap import REPO_ROOT

from src.train import TrainConfig, train


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", default=str(REPO_ROOT / "data" / "processed" / "laps.csv"),
                   help="processed lap CSV from prepare_dataset.py")
    p.add_argument("--out-dir", default=str(REPO_ROOT / "ml" / "artifacts"))
    p.add_argument("--epochs", type=int, default=200, help="max epochs (early stopping applies)")
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--patience", type=int, default=20, help="early-stopping patience (epochs)")
    p.add_argument("--learning-rate", type=float, default=1e-3)
    p.add_argument("--gru-units", type=int, default=32)
    p.add_argument("--test-seasons", type=int, nargs="+", default=[2024],
                   help="seasons held out entirely as the test split")
    p.add_argument("--val-events", type=int, default=3,
                   help="number of chronologically last non-test events used for validation")
    p.add_argument("--val-seasons", type=int, nargs="+", default=None,
                   help="seasons held out entirely for validation (overrides --val-events)")
    p.add_argument("--train-seasons", type=int, nargs="+", default=None,
                   help="restrict training to these seasons (default: all remaining)")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    data = Path(args.data)
    if not data.exists():
        logging.error("%s not found. Run download_data.py and prepare_dataset.py first.", data)
        return 1
    cfg = TrainConfig(data_path=data, out_dir=Path(args.out_dir), epochs=args.epochs,
                      batch_size=args.batch_size, seed=args.seed, patience=args.patience,
                      learning_rate=args.learning_rate, gru_units=args.gru_units,
                      test_seasons=tuple(args.test_seasons), n_val_events=args.val_events,
                      val_seasons=tuple(args.val_seasons) if args.val_seasons else None,
                      train_seasons=tuple(args.train_seasons) if args.train_seasons else None)
    try:
        train(cfg)
    except (RuntimeError, ValueError) as exc:
        logging.error("training aborted: %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

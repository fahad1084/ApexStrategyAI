"""Evaluate trained artifacts on the held-out validation and test events.

Writes ml/artifacts/metrics.json, ml/artifacts/test_predictions.csv and plots
in docs/results/.

Examples:
    python ml/scripts/evaluate_model.py
    python ml/scripts/evaluate_model.py --artifacts ml/artifacts_expanded --data data/expanded/processed/laps.csv
        --results-dir docs/results/expanded
    # original model on the expanded model's held-out races (same test set):
    python ml/scripts/evaluate_model.py --artifacts ml/artifacts --data data/expanded/processed/laps.csv
        --split ml/artifacts_expanded/split.json --output-dir ml/eval_original_on_2026
        --results-dir docs/results/original_on_2026
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import _bootstrap  # noqa: F401
from _bootstrap import REPO_ROOT

from src.evaluate import evaluate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", default=str(REPO_ROOT / "data" / "processed" / "laps.csv"))
    p.add_argument("--artifacts", default=str(REPO_ROOT / "ml" / "artifacts"))
    p.add_argument("--results-dir", default=str(REPO_ROOT / "docs" / "results"))
    p.add_argument("--split", default=None,
                   help="evaluate on another split.json (e.g. the expanded model's) instead of the artifacts' own")
    p.add_argument("--output-dir", default=None,
                   help="where to write metrics.json/test_predictions.csv (default: --artifacts)")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    artifacts = Path(args.artifacts)
    needed = ["model.keras", "preprocessing.json", "metadata.json", "split.json", "history.json",
              "baseline_gbr.joblib"]
    missing = [n for n in needed if not (artifacts / n).exists()]
    if missing:
        logging.error("Missing artifacts %s. Run ml/scripts/train_model.py first.", missing)
        return 1
    m = evaluate(artifacts, Path(args.data), Path(args.results_dir),
                 split_path=Path(args.split) if args.split else None,
                 output_dir=Path(args.output_dir) if args.output_dir else None)
    print(json.dumps({"test": m["test"], "comparison": m["comparison"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

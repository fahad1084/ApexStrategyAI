"""Evaluate trained artifacts on the held-out validation and test events.

Writes ml/artifacts/metrics.json, ml/artifacts/test_predictions.csv and plots
in docs/results/.

Example:
    python ml/scripts/evaluate_model.py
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
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    artifacts = Path(args.artifacts)
    needed = ["model.keras", "preprocessing.json", "metadata.json", "split.json", "history.json"]
    missing = [n for n in needed if not (artifacts / n).exists()]
    if missing:
        logging.error("Missing artifacts %s. Run ml/scripts/train_model.py first.", missing)
        return 1
    m = evaluate(artifacts, Path(args.data), Path(args.results_dir))
    print(json.dumps({"test": m["test"], "comparison": m["comparison"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

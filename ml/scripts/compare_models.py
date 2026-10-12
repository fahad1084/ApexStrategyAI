"""Compare the original (17-race) and expanded (2020-2024) models on identical test races.

Requires both evaluations to exist (see evaluate_model.py --split/--output-dir). Writes a
JSON report with metrics, paired race-level bootstrap CIs, leakage checks and test-set
coverage.

Example:
    python ml/scripts/compare_models.py --expanded ml/artifacts_expanded
        --original-eval ml/eval_original_on_2026 --original ml/artifacts
        --data data/expanded/processed/laps.csv --out docs/results/expanded/model_comparison.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import _bootstrap  # noqa: F401
import pandas as pd
from _bootstrap import REPO_ROOT

from src.compare import align_predictions, coverage_check, leakage_checks, metric_table, paired_race_bootstrap
from src.dataset import add_event_id


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--expanded", default=str(REPO_ROOT / "ml" / "artifacts_expanded"))
    p.add_argument("--original", default=str(REPO_ROOT / "ml" / "artifacts"))
    p.add_argument("--original-eval", default=str(REPO_ROOT / "ml" / "eval_original_on_2026"))
    p.add_argument("--data", default=str(REPO_ROOT / "data" / "expanded" / "processed" / "laps.csv"))
    p.add_argument("--out", default=str(REPO_ROOT / "docs" / "results" / "expanded" / "model_comparison.json"))
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    exp, orig, orig_eval = Path(args.expanded), Path(args.original), Path(args.original_eval)
    a = pd.read_csv(exp / "test_predictions.csv")
    b = pd.read_csv(orig_eval / "test_predictions.csv")
    df = align_predictions(a, b)  # a = expanded, b = original

    split = json.loads((exp / "split.json").read_text(encoding="utf-8"))
    laps = add_event_id(pd.read_csv(args.data, usecols=["season", "event_name", "session_name", "event_date"]))
    dates = laps.drop_duplicates("event_id").set_index("event_id")["event_date"].to_dict()
    orig_meta = json.loads((orig / "metadata.json").read_text(encoding="utf-8"))
    exp_meta = json.loads((exp / "metadata.json").read_text(encoding="utf-8"))

    report = {
        "test_set": coverage_check(a),
        "leakage_checks": leakage_checks(split, dates, orig_meta["training_events"] + orig_meta["validation_events"]),
        "expanded_model": {"version": exp_meta["model_version"], "train_events": len(split["train"]),
                           "val_events": len(split["val"]), "n_samples": exp_meta["n_samples"],
                           "test": metric_table(df, "_a")},
        "original_model": {"version": orig_meta["model_version"], "train_events": len(orig_meta["training_events"]),
                           "test": metric_table(df, "_b")},
        "paired_comparisons": {
            "expanded_gru_vs_original_gru": paired_race_bootstrap(df, "gru_a", "gru_b"),
            "expanded_gru_vs_expanded_gbr": paired_race_bootstrap(df, "gru_a", "gradient_boosting_a"),
            "expanded_gru_vs_previous_lap": paired_race_bootstrap(df, "gru_a", "previous_lap_a"),
            "expanded_gbr_vs_original_gbr": paired_race_bootstrap(df, "gradient_boosting_a", "gradient_boosting_b"),
        },
        "notes": [
            "Both models are scored on exactly the same (race, driver, lap) test sequences.",
            "mae_diff_s = MAE(first) − MAE(second); negative means the first model is better.",
            "CI = 95 % paired cluster bootstrap over test races (2000 resamples, seed 0).",
        ],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["leakage_checks"]["all_passed"] else 3


if __name__ == "__main__":
    sys.exit(main())

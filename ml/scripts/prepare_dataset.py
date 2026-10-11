"""Combine per-session canonical CSVs into the processed dataset served by the app.

Outputs:
    data/processed/laps.csv             canonical laps with validity annotations
    data/processed/dataset_report.json  per-event lap counts and exclusion reasons
    data/sample/sample_laps.csv         (with --write-sample) small offline demo subset

Examples:
    python ml/scripts/prepare_dataset.py
    python ml/scripts/prepare_dataset.py --write-sample
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import _bootstrap  # noqa: F401
import pandas as pd
from _bootstrap import REPO_ROOT

from app.data.cleaning import EXCLUSION_RULES, annotate_validity, exclusion_summary
from app.data.schema import coerce_canonical

SAMPLE_EVENT = (2023, "Bahrain Grand Prix", "Race")
SAMPLE_DRIVERS = ["VER", "PER", "ALO", "SAI", "HAM", "STR"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--in-dir", default=str(REPO_ROOT / "data" / "interim"))
    p.add_argument("--out", default=str(REPO_ROOT / "data" / "processed" / "laps.csv"))
    p.add_argument("--write-sample", action="store_true",
                   help=f"also write a small sample CSV ({SAMPLE_EVENT[0]} {SAMPLE_EVENT[1]}, 6 drivers)")
    p.add_argument("--sample-out", default=str(REPO_ROOT / "data" / "sample" / "sample_laps.csv"))
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    files = sorted(Path(args.in_dir).glob("*.csv"))
    if not files:
        logging.error("No session CSVs in %s. Run ml/scripts/download_data.py first.", args.in_dir)
        return 1

    frames = [pd.read_csv(f, dtype={"track_status": "string"}) for f in files]
    df = coerce_canonical(pd.concat(frames, ignore_index=True))
    before = len(df)
    df = df.drop_duplicates(["season", "event_name", "session_name", "driver_code", "lap_number"])
    duplicates = before - len(df)
    # Re-annotate so validity rules are always the current version.
    df = annotate_validity(df).sort_values(
        ["event_date", "event_name", "session_name", "driver_code", "lap_number"]
    ).reset_index(drop=True)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)

    events = []
    for (season, event, session), g in df.groupby(["season", "event_name", "session_name"], sort=False):
        events.append({
            "season": int(season), "event_name": event, "session_name": session,
            "event_date": str(g["event_date"].iloc[0]), "laps": int(len(g)),
            "valid_laps": int(g["is_valid"].sum()), "drivers": int(g["driver_code"].nunique()),
            "total_race_laps": int(g["lap_number"].max()),
            "weather_available": bool(g["track_temp"].notna().any()),
            "rain_laps": int((g["rainfall"] == True).sum()),  # noqa: E712
            "exclusions": exclusion_summary(g),
        })
    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "FastF1 (Formula 1 live-timing archive) via fastf1 python package",
        "total_laps": int(len(df)),
        "valid_laps": int(df["is_valid"].sum()),
        "duplicates_removed": duplicates,
        "exclusion_rules": dict(EXCLUSION_RULES),
        "exclusions": exclusion_summary(df),
        "events": events,
    }
    report_path = out.parent / "dataset_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logging.info("wrote %s (%d laps, %d valid, %d events)", out, len(df), report["valid_laps"], len(events))

    if args.write_sample:
        season, event, session = SAMPLE_EVENT
        sample = df[(df["season"] == season) & (df["event_name"] == event)
                    & (df["session_name"] == session) & (df["driver_code"].isin(SAMPLE_DRIVERS))]
        if sample.empty:
            logging.error("Sample event not present in processed data; sample not written")
            return 1
        Path(args.sample_out).parent.mkdir(parents=True, exist_ok=True)
        sample.to_csv(args.sample_out, index=False)
        logging.info("wrote sample %s (%d laps)", args.sample_out, len(sample))
    return 0


if __name__ == "__main__":
    sys.exit(main())

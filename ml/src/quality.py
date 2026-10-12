"""Dataset quality checks and per-season coverage reporting for the processed lap table."""

from __future__ import annotations

import pandas as pd

from app.data.cleaning import exclusion_summary
from app.data.schema import CANONICAL_COLUMNS, KNOWN_COMPOUNDS

DEDUP_KEY = ["season", "event_name", "session_name", "driver_code", "lap_number"]

# Technical-regulation eras relevant to lap-time behaviour (documented in docs/DATASET.md).
ERAS = [
    (2017, 2021, "2017–2021 wide-car aero rules (2021: reduced floor downforce)"),
    (2022, 2025, "2022–2025 ground-effect cars, 18-inch tyres"),
    (2026, 2030, "2026 rules: ~50 % electric power units, active aero, smaller/lighter cars"),
]

# Features whose availability is reported per season (fraction of laps with a value).
FEATURE_COLUMNS = ["lap_time_seconds", "compound", "tyre_life", "stint_number", "track_temp", "air_temp",
                   "rainfall", "track_status", "is_accurate", "deleted", "pit_in", "pit_out"]


def regulation_era(season: int) -> str:
    for a, b, label in ERAS:
        if a <= season <= b:
            return label
    return "unknown"


def check_schema(frames: dict[str, pd.DataFrame]) -> list[dict]:
    """Per-file differences from the canonical column set (before coercion)."""
    canon = set(CANONICAL_COLUMNS)
    issues = []
    for name, df in frames.items():
        cols = set(df.columns)
        missing, extra = sorted(canon - cols), sorted(cols - canon)
        if missing or extra:
            issues.append({"file": name, "missing_columns": missing, "unexpected_columns": extra})
    return issues


def drop_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[int, int]]:
    """Drop duplicate laps (same season/event/session/driver/lap). Returns per-season counts removed."""
    dup = df.duplicated(DEDUP_KEY, keep="first")
    removed = {int(s): int(n) for s, n in df.loc[dup, "season"].value_counts().items()}
    return df.loc[~dup].reset_index(drop=True), removed


def ambiguous_event_names(df: pd.DataFrame) -> list[dict]:
    """Event names that map to more than one round in a season (would break the dedup key)."""
    g = df.groupby(["season", "event_name"])["round"].nunique()
    return [{"season": int(s), "event_name": e} for (s, e), n in g.items() if n > 1]


def season_report(df: pd.DataFrame, manifest: dict[str, dict] | None = None,
                  duplicates_removed: dict[int, int] | None = None) -> list[dict]:
    """Coverage and quality per season. ``df`` must already carry validity annotations."""
    out = []
    manifest = manifest or {}
    for season, g in df.groupby("season", sort=True):
        season = int(season)
        failed = [{"key": k, "error": v.get("error")} for k, v in manifest.items()
                  if v.get("season") == season and v.get("status") != "ok"]
        compounds = g["compound"].dropna().value_counts().to_dict()
        out.append({
            "season": season,
            "regulation_era": regulation_era(season),
            "races": int(g["event_name"].nunique()),
            "sessions": int(g.groupby(["event_name", "session_name"]).ngroups),
            "sessions_failed_or_missing": failed,
            "drivers": int(g["driver_code"].nunique()),
            "raw_laps": int(len(g)),
            "usable_laps": int(g["is_valid"].sum()),
            "excluded_laps": int((~g["is_valid"]).sum()),
            "usable_fraction": round(float(g["is_valid"].mean()), 4),
            "exclusions": exclusion_summary(g),
            "duplicates_removed": int((duplicates_removed or {}).get(season, 0)),
            "rain_laps": int((g["rainfall"] == True).sum()),  # noqa: E712
            "compounds_seen": {str(k): int(v) for k, v in compounds.items()},
            "unknown_compounds": sorted(set(map(str, compounds)) - set(KNOWN_COMPOUNDS)),
            "feature_availability": {c: round(float(g[c].notna().mean()), 4) for c in FEATURE_COLUMNS},
            "median_usable_lap_seconds": None if not g["is_valid"].any()
            else round(float(g.loc[g["is_valid"], "lap_time_seconds"].median()), 3),
        })
    return out

"""Lap validity rules (documented in docs/DATASET.md).

A lap is *representative* — usable as a model input or target — only if it
passes every rule below. The first failing rule is stored in
``exclusion_reason`` so exclusions can be counted and audited.
"""

from __future__ import annotations

import pandas as pd

# FastF1 TrackStatus codes: 1 green, 2 yellow, 4 safety car, 5 red flag,
# 6 VSC deployed, 7 VSC ending. Any neutralisation during the lap disqualifies it.
NEUTRALISED_STATUS_CODES = ("4", "5", "6", "7")

# Laps slower than this fraction of the driver's session median are treated as
# non-representative (damage, traffic incidents, spins) — mirrors the 107 % idea.
SLOW_LAP_FACTOR = 1.07

EXCLUSION_RULES: list[tuple[str, str]] = [
    ("missing_lap_time", "Lap time not recorded"),
    ("first_lap", "Lap 1 (standing start)"),
    ("pit_in_lap", "In-lap (driver entered pits)"),
    ("pit_out_lap", "Out-lap (driver left pits)"),
    ("neutralised", "Safety car / VSC / red flag during lap"),
    ("deleted", "Lap deleted by stewards"),
    ("inaccurate", "FastF1 marked timing as inaccurate"),
    ("slow_outlier", f"Slower than {SLOW_LAP_FACTOR:.0%} of driver's session median"),
]


def annotate_validity(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``is_valid`` and ``exclusion_reason`` columns. Input must be canonical."""
    out = df.copy()
    reason = pd.Series(pd.NA, index=out.index, dtype="string")

    def mark(mask: pd.Series, code: str) -> None:
        mask = mask.fillna(False).astype(bool) & reason.isna()
        reason[mask] = code

    mark(out["lap_time_seconds"].isna(), "missing_lap_time")
    mark(out["lap_number"] <= 1, "first_lap")
    mark(out["pit_in"] == True, "pit_in_lap")  # noqa: E712 (nullable boolean)
    mark(out["pit_out"] == True, "pit_out_lap")  # noqa: E712
    status = out["track_status"].fillna("")
    mark(status.str.contains("|".join(NEUTRALISED_STATUS_CODES), regex=True), "neutralised")
    mark(out["deleted"] == True, "deleted")  # noqa: E712
    # Unknown accuracy (NA) is not treated as inaccurate; explicit False is.
    mark(out["is_accurate"] == False, "inaccurate")  # noqa: E712

    # Slow-outlier rule uses the median of laps that survived the rules above.
    group_keys = ["season", "event_name", "session_name", "driver_code"]
    provisional = out["lap_time_seconds"].where(reason.isna())
    median = provisional.groupby([out[k] for k in group_keys]).transform("median")
    mark(out["lap_time_seconds"] > median * SLOW_LAP_FACTOR, "slow_outlier")

    out["exclusion_reason"] = reason
    out["is_valid"] = reason.isna().astype("boolean")
    return out


def exclusion_summary(df: pd.DataFrame) -> dict[str, int]:
    counts = df["exclusion_reason"].fillna("valid").value_counts().to_dict()
    return {str(k): int(v) for k, v in counts.items()}

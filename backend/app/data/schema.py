"""Canonical lap schema shared by every data adapter, the ML pipeline and the API.

Missing values are kept as missing (NaN / <NA>) — never silently replaced with
0 or False — so "unknown" is distinguishable from "false/zero".
"""

from __future__ import annotations

import pandas as pd

# column -> pandas dtype. Nullable dtypes ("Int64", "boolean", "string") keep NA.
CANONICAL_DTYPES: dict[str, str] = {
    "season": "Int64",
    "round": "Int64",
    "event_name": "string",
    "event_date": "string",  # ISO date of the event, used for chronological splits
    "session_name": "string",
    "driver_code": "string",
    "team": "string",
    "lap_number": "Int64",
    "lap_time_seconds": "float64",
    "stint_number": "Int64",
    "compound": "string",
    "tyre_life": "float64",
    "fresh_tyre": "boolean",
    "pit_in": "boolean",
    "pit_out": "boolean",
    "track_status": "string",  # raw FastF1 status code string, e.g. "1", "124"
    "is_accurate": "boolean",
    "deleted": "boolean",
    "air_temp": "float64",
    "track_temp": "float64",
    "rainfall": "boolean",
    # Derived by app.data.cleaning.annotate_validity
    "is_valid": "boolean",
    "exclusion_reason": "string",
}

CANONICAL_COLUMNS: list[str] = list(CANONICAL_DTYPES)

REQUIRED_COLUMNS: list[str] = [
    "season",
    "event_name",
    "session_name",
    "driver_code",
    "lap_number",
    "lap_time_seconds",
]

KNOWN_COMPOUNDS: list[str] = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"]
DRY_COMPOUNDS: list[str] = ["SOFT", "MEDIUM", "HARD"]


class SchemaError(ValueError):
    """Raised when a frame cannot be coerced into the canonical schema."""


def coerce_canonical(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with canonical columns/dtypes. Optional columns are added as NA."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"Dataset is missing required columns: {missing}")

    out = df.copy()
    for col, dtype in CANONICAL_DTYPES.items():
        if col not in out.columns:
            out[col] = pd.Series(pd.NA, index=out.index, dtype="object")
        if dtype == "boolean":
            out[col] = _to_nullable_bool(out[col])
        elif dtype in ("float64", "Int64"):
            # to_numeric maps None/pd.NA/blank strings to NaN before the cast.
            out[col] = pd.to_numeric(out[col], errors="coerce").astype(dtype)
        else:
            out[col] = out[col].astype(dtype)
    # Compounds outside the known set (e.g. "UNKNOWN", "TEST_UNKNOWN") are missing data.
    out.loc[~out["compound"].isin(KNOWN_COMPOUNDS), "compound"] = pd.NA
    return out[CANONICAL_COLUMNS]


def _to_nullable_bool(series: pd.Series) -> pd.Series:
    if series.dtype == "boolean":
        return series
    mapping = {"true": True, "false": False, "1": True, "0": False, "1.0": True, "0.0": False}

    def conv(v: object) -> object:
        if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NA:
            return pd.NA
        if isinstance(v, bool):
            return v
        return mapping.get(str(v).strip().lower(), pd.NA)

    return series.map(conv).astype("boolean")

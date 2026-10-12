"""CompareDrivers use case: aligned lap series, per-driver statistics, stints and pace deltas.

Definitions (also returned to the client in ``definitions``):

* Statistics (mean, median, best, std) use **representative laps only** — the same
  rule set as the model (no lap 1, in/out-laps, SC/VSC/red-flag laps, deleted,
  inaccurate or >107 % outliers). Excluded laps are counted, never averaged.
* "Best representative lap" is a one-lap peak, not race pace; median is the
  recommended race-pace indicator because it is robust to remaining outliers.
* Pace delta = driver lap time − reference lap time on the same lap, computed only
  when **both** laps are representative. Positive = slower than the reference.
* Pit stops = in-laps followed by an out-lap on the next lap (a completed stop).
  Marked unreliable when that count disagrees with the recorded stint changes.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence

import pandas as pd

from app.data.cleaning import NEUTRALISED_STATUS_CODES
from app.data.source import RaceDataSource
from app.domain.exceptions import NotFoundError, ValidationError
from app.services.race_service import stints_from_laps

MIN_DRIVERS = 2
MAX_DRIVERS = 4
_CODE = re.compile(r"^[A-Z]{3}$")

DEFINITIONS = {
    "statistics": "Mean, median, best and standard deviation use representative laps only; excluded laps are "
                  "counted separately and never averaged.",
    "best_lap": "Best representative lap is a single-lap peak, not race pace. Use the median for race pace.",
    "pace_delta": "Driver lap time minus reference lap time on the same lap, only where both laps are "
                  "representative. Positive = slower than the reference.",
    "pit_stops": "Completed stops: an in-lap immediately followed by an out-lap. Flagged unreliable when this "
                 "disagrees with the number of recorded stint changes.",
    "missing_lap": "No lap time recorded (e.g. after retirement or a timing gap) — shown as a gap, not as a slow lap.",
}


def parse_driver_codes(raw: str | Sequence[str]) -> list[str]:
    """Normalise and validate a driver list (comma string or sequence)."""
    items = raw.split(",") if isinstance(raw, str) else list(raw)
    codes = [c.strip().upper() for c in items if c and c.strip()]
    bad = [c for c in codes if not _CODE.match(c)]
    if bad:
        raise ValidationError(f"Invalid driver code(s): {bad}; use 3-letter codes such as VER")
    if len(set(codes)) != len(codes):
        raise ValidationError("Each driver may only be selected once")
    if not MIN_DRIVERS <= len(codes) <= MAX_DRIVERS:
        raise ValidationError(f"Select between {MIN_DRIVERS} and {MAX_DRIVERS} drivers (got {len(codes)})")
    return codes


def _num(v: object) -> float | None:
    if v is None or v is pd.NA:
        return None
    f = float(v)
    return None if math.isnan(f) else f


def driver_statistics(laps: pd.DataFrame, total_laps: int) -> dict:
    """Summary statistics for one driver's laps (canonical schema)."""
    valid = laps.loc[laps["is_valid"].fillna(False), "lap_time_seconds"].astype(float)
    recorded = laps["lap_time_seconds"].notna()
    pit_laps = completed_pit_laps(laps)
    last_lap = int(laps["lap_number"].max()) if len(laps) else 0
    stint_changes = None
    if laps["stint_number"].notna().any():
        stint_changes = int(laps["stint_number"].dropna().nunique()) - 1
    exclusions = {str(k): int(v) for k, v in laps["exclusion_reason"].dropna().value_counts().items()}
    return {
        "laps_completed": last_lap,
        "laps_with_time": int(recorded.sum()),
        # Laps the driver started but which have no recorded time (timing gaps).
        "missing_lap_times": int((~recorded).sum()),
        # Laps never driven (retirement / lapped finish) — distinct from timing gaps.
        "laps_not_completed": max(0, total_laps - last_lap),
        "valid_laps": int(len(valid)),
        "excluded_laps": int(sum(exclusions.values())),
        "exclusions": exclusions,
        "mean_lap_seconds": float(valid.mean()) if len(valid) else None,
        "median_lap_seconds": float(valid.median()) if len(valid) else None,
        "best_lap_seconds": float(valid.min()) if len(valid) else None,
        "std_lap_seconds": float(valid.std(ddof=1)) if len(valid) >= 2 else None,
        "pit_stop_count": len(pit_laps),
        "pit_laps": pit_laps,
        "pit_count_reliable": stint_changes is not None and stint_changes == len(pit_laps),
        "finished_all_laps": last_lap >= total_laps,
        "compound_data_complete": bool(laps["compound"].notna().all()) if len(laps) else False,
        "tyre_life_data_complete": bool(laps["tyre_life"].notna().all()) if len(laps) else False,
    }


def _is_true(v: object) -> bool:
    """True only for an explicit True; missing (NA/None) counts as unknown, not True."""
    return v is not None and v is not pd.NA and bool(v)


def completed_pit_laps(laps: pd.DataFrame) -> list[int]:
    """In-laps that are followed by an out-lap on the next lap number."""
    pit_out = {int(n) for n, v in zip(laps["lap_number"], laps["pit_out"], strict=True) if _is_true(v)}
    return sorted(int(n) for n, v in zip(laps["lap_number"], laps["pit_in"], strict=True)
                  if _is_true(v) and int(n) + 1 in pit_out)


def pace_deltas(series: dict[str, dict[int, dict]], reference: str) -> tuple[list[dict], dict[str, dict]]:
    """Per-lap deltas vs ``reference`` where both laps are representative."""
    ref = series[reference]
    others = [d for d in series if d != reference]
    rows, collected = [], {d: [] for d in others}
    for lap in sorted(ref):
        r = ref[lap]
        entry = {"lap_number": lap, "deltas": {}}
        for d in others:
            o = series[d].get(lap)
            if r["is_valid"] and o is not None and o["is_valid"]:
                delta = o["lap_time_seconds"] - r["lap_time_seconds"]
                entry["deltas"][d] = round(delta, 3)
                collected[d].append(delta)
            else:
                entry["deltas"][d] = None
        rows.append(entry)
    summary = {}
    for d, vals in collected.items():
        s = pd.Series(vals, dtype=float)
        summary[d] = {
            "comparable_laps": int(len(s)),
            "mean_delta_seconds": None if s.empty else round(float(s.mean()), 3),
            "median_delta_seconds": None if s.empty else round(float(s.median()), 3),
        }
    return rows, summary


class ComparisonService:
    def __init__(self, source: RaceDataSource) -> None:
        self._source = source

    def compare(self, season: int, event_name: str, session_name: str,
                drivers: str | Sequence[str], reference: str | None = None) -> dict:
        codes = parse_driver_codes(drivers)
        ref = (reference or codes[0]).strip().upper()
        if ref not in codes:
            raise ValidationError(f"Reference driver {ref} must be one of the selected drivers {codes}")

        session = self._source.get_laps(season, event_name, session_name)
        available = sorted(session["driver_code"].dropna().unique().tolist())
        unknown = [c for c in codes if c not in available]
        if unknown:
            raise NotFoundError(
                f"Driver(s) {unknown} not found in {season} {event_name} {session_name}",
                hint=f"Available drivers: {', '.join(available)}",
            )
        total_laps = int(session["lap_number"].max())

        series: dict[str, dict[int, dict]] = {}
        drivers_out = []
        for code in codes:
            dl = session[session["driver_code"] == code].sort_values("lap_number")
            team = dl["team"].dropna()
            stints = stints_from_laps(dl)
            drivers_out.append({
                "driver_code": code,
                "team": None if team.empty else str(team.iloc[0]),
                **driver_statistics(dl, total_laps),
                "stints": stints,
            })
            series[code] = {
                int(r["lap_number"]): {
                    "lap_time_seconds": _num(r["lap_time_seconds"]),
                    "is_valid": bool(r["is_valid"]),
                    "exclusion_reason": None if pd.isna(r["exclusion_reason"]) else str(r["exclusion_reason"]),
                    "compound": None if pd.isna(r["compound"]) else str(r["compound"]),
                    "tyre_life": _num(r["tyre_life"]),
                    "pit_in": None if pd.isna(r["pit_in"]) else bool(r["pit_in"]),
                    "pit_out": None if pd.isna(r["pit_out"]) else bool(r["pit_out"]),
                }
                for _, r in dl.iterrows()
            }

        # Aligned lap table 1..total_laps; a driver absent on a lap gets null (missing).
        laps = [{"lap_number": n, "drivers": {c: series[c].get(n) for c in codes}}
                for n in range(1, total_laps + 1)]
        delta_rows, delta_summary = pace_deltas(series, ref)

        status = session[["lap_number", "track_status"]].dropna()
        neutral = sorted({int(n) for n, s in zip(status["lap_number"], status["track_status"], strict=True)
                          if any(code in str(s) for code in NEUTRALISED_STATUS_CODES)})

        warnings = []
        counts = {d["driver_code"]: d["valid_laps"] for d in drivers_out}
        if max(counts.values()) - min(counts.values()) >= 5:
            warnings.append("Drivers have notably different numbers of representative laps "
                            f"({', '.join(f'{k}: {v}' for k, v in counts.items())}); statistics cover different laps.")
        for d in drivers_out:
            if not d["finished_all_laps"]:
                warnings.append(f"{d['driver_code']} completed {d['laps_completed']} of {total_laps} laps.")
            if not d["compound_data_complete"]:
                warnings.append(f"{d['driver_code']}: tyre compound missing on some laps.")
            if not d["pit_count_reliable"] and d["pit_stop_count"]:
                warnings.append(f"{d['driver_code']}: pit-stop count disagrees with recorded stints; "
                                "treat as approximate.")

        return {
            "season": season,
            "event_name": event_name,
            "session_name": session_name,
            "total_laps": total_laps,
            "reference_driver": ref,
            "drivers": drivers_out,
            "laps": laps,
            "pace_delta": delta_rows,
            "pace_delta_summary": delta_summary,
            "neutralised_laps": neutral,
            "definitions": DEFINITIONS,
            "warnings": warnings,
        }

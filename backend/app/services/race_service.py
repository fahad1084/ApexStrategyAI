"""Use cases for browsing the race calendar and lap data (GetRaceCalendar, GetLaps)."""

from __future__ import annotations

import math

import pandas as pd

from app.data.source import RaceDataSource
from app.domain.exceptions import ValidationError
from app.ml.feature_builder import eligible_target_laps


def _clean(v: object) -> object:
    """Convert pandas NA/NaN to None for JSON output."""
    if v is None or v is pd.NA:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def stints_from_laps(driver_laps: pd.DataFrame) -> list[dict]:
    """Summarise a driver's actual stints as recorded in the data."""
    out = []
    laps = driver_laps.sort_values("lap_number")
    if laps["stint_number"].isna().all():
        return out
    for stint_no, g in laps.dropna(subset=["stint_number"]).groupby("stint_number", sort=True):
        comp = g["compound"].dropna()
        valid = g[g["is_valid"].fillna(False)]["lap_time_seconds"]
        out.append({
            "stint_number": int(stint_no),
            "compound": None if comp.empty else str(comp.mode().iloc[0]),
            "start_lap": int(g["lap_number"].min()),
            "end_lap": int(g["lap_number"].max()),
            "laps": int(len(g)),
            "valid_laps": int(len(valid)),
            "start_tyre_life": _clean(float(g["tyre_life"].iloc[0])) if g["tyre_life"].notna().any() else None,
            "median_valid_lap_seconds": None if valid.empty else float(valid.median()),
        })
    return out


class RaceService:
    def __init__(self, source: RaceDataSource) -> None:
        self._source = source

    @property
    def source(self) -> RaceDataSource:
        return self._source

    def seasons(self) -> list[int]:
        return self._source.list_seasons()

    def events(self, season: int) -> list[dict]:
        return [e.__dict__ for e in self._source.list_events(season)]

    def sessions(self, season: int, event_name: str) -> list[dict]:
        out = []
        for name in self._source.list_sessions(season, event_name):
            laps = self._source.get_laps(season, event_name, name)
            out.append({
                "session_name": name,
                "total_laps": int(laps["lap_number"].max()),
                "drivers": int(laps["driver_code"].nunique()),
                "weather_available": bool(laps["track_temp"].notna().any()),
                "compound_data_available": bool(laps["compound"].notna().any()),
            })
        return out

    def drivers(self, season: int, event_name: str, session_name: str) -> list[dict]:
        return self._source.list_drivers(season, event_name, session_name)

    def laps(self, season: int, event_name: str, session_name: str, driver_code: str,
             limit: int = 200, offset: int = 0) -> dict:
        if limit < 1 or limit > 500 or offset < 0:
            raise ValidationError("limit must be 1-500 and offset >= 0")
        session_laps = self._source.get_laps(season, event_name, session_name)
        laps = self._source.get_laps(season, event_name, session_name, driver_code)
        eligible = eligible_target_laps(laps)
        page = laps.iloc[offset: offset + limit]
        records = []
        for _, r in page.iterrows():
            records.append({
                "lap_number": int(r["lap_number"]),
                "lap_time_seconds": _clean(r["lap_time_seconds"]),
                "stint_number": _clean(None if pd.isna(r["stint_number"]) else int(r["stint_number"])),
                "compound": _clean(r["compound"]),
                "tyre_life": _clean(r["tyre_life"]),
                "pit_in": _clean(r["pit_in"]),
                "pit_out": _clean(r["pit_out"]),
                "track_status": _clean(r["track_status"]),
                "air_temp": _clean(r["air_temp"]),
                "track_temp": _clean(r["track_temp"]),
                "rainfall": _clean(r["rainfall"]),
                "is_valid": bool(r["is_valid"]),
                "exclusion_reason": _clean(r["exclusion_reason"]),
                "prediction_eligible": int(r["lap_number"]) in eligible,
            })
        valid_times = laps.loc[laps["is_valid"].fillna(False), "lap_time_seconds"]
        return {
            "season": season,
            "event_name": event_name,
            "session_name": session_name,
            "driver_code": driver_code.upper(),
            "total_session_laps": int(session_laps["lap_number"].max()),
            "total": int(len(laps)),
            "limit": limit,
            "offset": offset,
            "laps": records,
            "stints": stints_from_laps(laps),
            "summary": {
                "valid_laps": int(len(valid_times)),
                "median_valid_lap_seconds": None if valid_times.empty else float(valid_times.median()),
                "best_valid_lap_seconds": None if valid_times.empty else float(valid_times.min()),
                "exclusions": {str(k): int(v) for k, v in
                               laps["exclusion_reason"].dropna().value_counts().items()},
            },
        }

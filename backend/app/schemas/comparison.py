from __future__ import annotations

from pydantic import BaseModel

from app.schemas.race import StintOut


class ComparisonLapPoint(BaseModel):
    lap_time_seconds: float | None
    is_valid: bool
    exclusion_reason: str | None
    compound: str | None
    tyre_life: float | None
    pit_in: bool | None
    pit_out: bool | None


class ComparisonLapRow(BaseModel):
    lap_number: int
    # driver_code -> lap data, or null when the driver has no record for this lap
    drivers: dict[str, ComparisonLapPoint | None]


class DriverSummary(BaseModel):
    driver_code: str
    team: str | None
    laps_completed: int
    laps_with_time: int
    missing_lap_times: int
    laps_not_completed: int
    valid_laps: int
    excluded_laps: int
    exclusions: dict[str, int]
    mean_lap_seconds: float | None
    median_lap_seconds: float | None
    best_lap_seconds: float | None
    std_lap_seconds: float | None
    pit_stop_count: int
    pit_laps: list[int]
    pit_count_reliable: bool
    finished_all_laps: bool
    compound_data_complete: bool
    tyre_life_data_complete: bool
    stints: list[StintOut]


class PaceDeltaRow(BaseModel):
    lap_number: int
    deltas: dict[str, float | None]


class PaceDeltaSummary(BaseModel):
    comparable_laps: int
    mean_delta_seconds: float | None
    median_delta_seconds: float | None


class DriverComparisonResponse(BaseModel):
    season: int
    event_name: str
    session_name: str
    total_laps: int
    reference_driver: str
    drivers: list[DriverSummary]
    laps: list[ComparisonLapRow]
    pace_delta: list[PaceDeltaRow]
    pace_delta_summary: dict[str, PaceDeltaSummary]
    neutralised_laps: list[int]
    definitions: dict[str, str]
    warnings: list[str]

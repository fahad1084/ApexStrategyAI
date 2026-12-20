from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class DataSourceOut(BaseModel):
    name: str
    description: str
    is_sample: bool
    lap_count: int
    available: bool


class SeasonsResponse(BaseModel):
    seasons: list[int]
    source: DataSourceOut


class EventOut(BaseModel):
    season: int
    round: int | None
    event_name: str
    event_date: str | None


class EventsResponse(BaseModel):
    season: int
    events: list[EventOut]


class SessionOut(BaseModel):
    session_name: str
    total_laps: int
    drivers: int
    weather_available: bool
    compound_data_available: bool


class SessionsResponse(BaseModel):
    season: int
    event_name: str
    sessions: list[SessionOut]


class DriverOut(BaseModel):
    driver_code: str
    team: str | None
    lap_count: int
    valid_lap_count: int


class DriversResponse(BaseModel):
    season: int
    event_name: str
    session_name: str
    drivers: list[DriverOut]


class LapOut(BaseModel):
    lap_number: int
    lap_time_seconds: float | None
    stint_number: int | None
    compound: str | None
    tyre_life: float | None
    pit_in: bool | None
    pit_out: bool | None
    track_status: str | None
    air_temp: float | None
    track_temp: float | None
    rainfall: bool | None
    is_valid: bool
    exclusion_reason: str | None
    prediction_eligible: bool


class StintOut(BaseModel):
    stint_number: int
    compound: str | None
    start_lap: int
    end_lap: int
    laps: int
    valid_laps: int
    start_tyre_life: float | None
    median_valid_lap_seconds: float | None


class LapSummaryOut(BaseModel):
    valid_laps: int
    median_valid_lap_seconds: float | None
    best_valid_lap_seconds: float | None
    exclusions: dict[str, int]


class LapsResponse(BaseModel):
    season: int
    event_name: str
    session_name: str
    driver_code: str
    total_session_laps: int
    total: int
    limit: int
    offset: int
    laps: list[LapOut]
    stints: list[StintOut]
    summary: LapSummaryOut


class ReplayCarOut(BaseModel):
    driver_code: str
    position: int
    cumulative_seconds: float
    gap_to_leader_seconds: float
    interval_seconds: float | None
    lap_time_seconds: float | None
    lap_time_estimated: bool
    compound: str | None
    tyre_life: float | None
    pit_in: bool
    pit_out: bool


class ReplayLapOut(BaseModel):
    lap: int
    track_state: Literal["green", "yellow", "vsc", "sc", "red"]
    leader_lap_time_seconds: float
    order: list[ReplayCarOut]


class ReplayDriverOut(BaseModel):
    driver_code: str
    team: str | None
    laps_completed: int
    status: Literal["finished", "retired"]
    estimated_laps: list[int]


class ReplayCircuitOut(BaseModel):
    circuit_id: str
    name: str
    length_m: float | None
    outline: list[list[float]]  # [x, y] in a unit box, y down
    # True when the outline starts at the start/finish line and runs in racing direction
    # (fitted by ml/scripts/orient_circuits.py); otherwise both are approximate.
    oriented: bool = False


class ReplayResponse(BaseModel):
    season: int
    event_name: str
    session_name: str
    total_laps: int
    circuit: ReplayCircuitOut | None = None
    drivers: list[ReplayDriverOut]
    laps: list[ReplayLapOut]
    estimated_lap_times: int
    notes: list[str]

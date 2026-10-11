from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.validators import DriverCode, EventName, Season, SessionName


class LapTimePredictionRequest(BaseModel):
    season: Season
    event_name: EventName
    session_name: SessionName = "Race"
    driver_code: DriverCode
    target_lap: int = Field(ge=2, le=100, description="Lap to predict (uses only earlier laps)")
    compound: str | None = Field(default=None, description="Override the target lap's compound")
    tyre_life: float | None = Field(default=None, gt=0, le=80, description="Override tyre age (laps)")


class ContextLapOut(BaseModel):
    lap_number: int
    lap_time_seconds: float
    compound: str | None
    tyre_life: float | None


class TargetOut(BaseModel):
    lap_number: int
    compound: str | None
    tyre_life: float | None
    stint_number: int | None
    compound_overridden: bool
    tyre_life_overridden: bool


class LapTimePredictionResponse(BaseModel):
    predicted_lap_time_seconds: float
    model_version: str
    reference_seconds: float = Field(description="Mean of the 5 context laps")
    baselines: dict[str, float] = Field(description="Explicitly labelled baseline predictions (s)")
    actual_lap_time_seconds: float | None = Field(
        description="Historical lap time, shown for retrospective comparison only")
    actual_is_representative: bool | None
    error_seconds: float | None
    target: TargetOut
    context: list[ContextLapOut]
    total_laps: int
    limitations: list[str]

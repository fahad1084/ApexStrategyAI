from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.validators import DriverCode, EventName, Season, SessionName


class PlanSpecIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    compounds: list[str] = Field(min_length=2, max_length=3,
                                 description="One compound per stint (2 = one-stop, 3 = two-stop)")
    pit_laps: list[int] | None = Field(default=None, description="Omit to search all candidate laps")


class StrategyCompareRequest(BaseModel):
    season: Season
    event_name: EventName
    session_name: SessionName = "Race"
    driver_code: DriverCode
    plans: list[PlanSpecIn] = Field(min_length=1, max_length=4)
    pit_loss_seconds: float = Field(default=22.0, ge=0, le=60,
                                    description="ASSUMPTION: time lost per pit stop (s)")
    min_stint_laps: int = Field(default=8, ge=7, le=30)
    candidate_step: int = Field(default=1, ge=1, le=10)
    estimator: Literal["neural", "degradation"] = "neural"
    save: bool = False
    run_name: str | None = Field(default=None, max_length=120)


class StrategyOptimiseRequest(BaseModel):
    season: Season
    event_name: EventName
    session_name: SessionName = "Race"
    driver_code: DriverCode
    stops: list[Literal[1, 2]] = Field(default=[1, 2], min_length=1, max_length=2,
                                       description="Stop counts to search")
    pit_loss_seconds: float = Field(default=22.0, ge=0, le=60,
                                    description="ASSUMPTION: time lost per pit stop (s)")
    min_stint_laps: int = Field(default=8, ge=7, le=30)
    candidate_step: int = Field(default=2, ge=1, le=10,
                                description="Pit laps tried every N laps (1 = every lap, slower)")
    estimator: Literal["neural", "degradation"] = "neural"
    top_n: int = Field(default=5, ge=1, le=10, description="How many compound orders to return")


class StintPlanOut(BaseModel):
    stint_number: int
    compound: str
    start_lap: int
    end_lap: int
    laps: int


class AlternativeOut(BaseModel):
    pit_laps: list[int]
    estimated_total_time_seconds: float
    delta_to_plan_best_seconds: float


class PlanResultOut(BaseModel):
    name: str
    stops: int
    compounds: list[str]
    pit_laps: list[int]
    pit_laps_mode: Literal["fixed", "searched"]
    candidates_evaluated: int
    stints: list[StintPlanOut]
    predicted_driving_time_seconds: float
    total_pit_loss_seconds: float
    estimated_total_time_seconds: float
    first_simulated_lap: int
    lap_times_seconds: list[float]
    dry_plan: bool
    alternatives: list[AlternativeOut]
    candidate_spread_seconds: float
    rank: int
    delta_to_best_seconds: float


class EstimatorOut(BaseModel):
    name: str
    description: str


class BasePaceOut(BaseModel):
    seconds: float
    laps_used: list[int]
    compound: str | None
    mean_tyre_life: float | None
    track_temp_c: float | None
    note: str


class HistoricalReferenceOut(BaseModel):
    label: str
    stints: list[dict]
    pit_laps: list[int]


class StrategyComparisonResponse(BaseModel):
    season: int
    event_name: str
    session_name: str
    driver_code: str
    total_laps: int
    estimator: EstimatorOut
    pit_loss_seconds: float
    min_stint_laps: int
    base_pace: BasePaceOut
    plans: list[PlanResultOut]
    best_plan: str
    best_plan_label: str
    historical_reference: HistoricalReferenceOut
    assumptions: list[str]
    warnings: list[str]
    run_id: str | None = None


class SearchSummaryOut(BaseModel):
    stops: list[int]
    compound_orders_evaluated: int
    candidates_evaluated: int
    candidate_step: int


class StrategyOptimiseResponse(StrategyComparisonResponse):
    """Same shape as a comparison (plans = fastest compound orders, best first) plus the search size."""

    search: SearchSummaryOut


class StrategyRunSummary(BaseModel):
    id: str
    created_at: datetime
    name: str | None
    season: int
    event_name: str
    session_name: str
    driver_code: str
    best_plan: str | None
    estimator: str | None


class StrategyRunList(BaseModel):
    total: int
    limit: int
    offset: int
    runs: list[StrategyRunSummary]


class StrategyRunDetail(StrategyRunSummary):
    request: dict
    result: StrategyComparisonResponse

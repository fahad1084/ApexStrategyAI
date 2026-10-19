"""Core domain entities (framework-free dataclasses)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Race:
    season: int
    round: int | None
    event_name: str
    event_date: str | None


@dataclass(frozen=True)
class Session:
    race: Race
    session_name: str
    total_laps: int


@dataclass(frozen=True)
class LapRecord:
    driver_code: str
    lap_number: int
    lap_time_seconds: float | None
    stint_number: int | None
    compound: str | None
    tyre_life: float | None
    pit_in: bool | None
    pit_out: bool | None
    is_valid: bool
    exclusion_reason: str | None


@dataclass(frozen=True)
class PredictionResult:
    predicted_lap_time_seconds: float
    model_version: str
    reference_seconds: float
    baselines: dict[str, float]
    actual_lap_time_seconds: float | None
    context_laps: list[int]


@dataclass(frozen=True)
class Stint:
    stint_number: int
    compound: str
    start_lap: int
    end_lap: int

    @property
    def length(self) -> int:
        return self.end_lap - self.start_lap + 1


@dataclass(frozen=True)
class StrategyPlan:
    """A concrete plan: compounds per stint and the laps on which the driver pits.

    Pitting on lap ``p`` means lap ``p`` is the in-lap and the new stint starts on ``p + 1``.
    """

    name: str
    compounds: tuple[str, ...]
    pit_laps: tuple[int, ...]

    @property
    def stops(self) -> int:
        return len(self.pit_laps)


@dataclass(frozen=True)
class SafetyCar:
    """A hypothetical safety-car period for the strategy simulator (user scenario, not data).

    Laps ``start_lap`` .. ``end_lap`` run ``lap_time_factor`` x slower, and a pit stop whose in-lap
    falls in that window costs ``pit_loss_factor`` x the normal pit loss (the field is slow, so less
    time is lost relative to it).
    """

    start_lap: int
    laps: int
    lap_time_factor: float = 1.4
    pit_loss_factor: float = 0.5

    @property
    def end_lap(self) -> int:
        return self.start_lap + self.laps - 1

    def covers(self, lap: int) -> bool:
        return self.start_lap <= lap <= self.end_lap


@dataclass
class StrategyEvaluation:
    plan: StrategyPlan
    stints: list[Stint]
    lap_times: list[float]  # simulated laps (see first_simulated_lap)
    first_simulated_lap: int
    driving_time_seconds: float
    pit_loss_seconds: float
    total_time_seconds: float
    delta_to_best_seconds: float = 0.0
    rank: int = 0
    stops_under_safety_car: int = 0


@dataclass
class StrategyRun:
    id: str
    created_at: datetime
    name: str | None
    season: int
    event_name: str
    session_name: str
    driver_code: str
    request: dict
    result: dict
    tags: list[str] = field(default_factory=list)

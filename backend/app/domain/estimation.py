"""Port for lap-time estimation used by the strategy simulator (Strategy pattern)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

from app.domain.entities import StrategyPlan


@dataclass(frozen=True)
class SimulationContext:
    """Everything an estimator may know. Built only from the opening phase of the race
    (retrospective) plus user assumptions — never from later actual lap times."""

    total_laps: int
    base_pace_seconds: float  # median valid lap in the opening phase
    base_pace_laps: tuple[int, ...]  # lap numbers used to measure base pace
    base_compound: str | None  # compound actually used during those laps
    base_tyre_life: float | None  # mean tyre age during those laps
    track_temp: float | None  # median track temperature in the opening phase


@dataclass
class EstimationResult:
    lap_times: np.ndarray  # [n_plans, total_laps - first_lap + 1]
    first_lap: int  # first simulated lap number
    warnings: list[str] = field(default_factory=list)


class LapTimeEstimator(Protocol):
    name: str
    description: str

    def estimate(self, plans: list[StrategyPlan], ctx: SimulationContext) -> EstimationResult: ...

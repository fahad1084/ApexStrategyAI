from __future__ import annotations

from pydantic import BaseModel


class OrderCountOut(BaseModel):
    order: str
    drivers: int


class TrendRaceOut(BaseModel):
    round: int | None
    event_name: str
    event_date: str | None
    total_laps: int
    classified_drivers: int
    stops: dict[str, int]
    most_common_order: str | None
    orders: list[OrderCountOut]
    median_first_stop_share: float | None
    sc_laps: int
    vsc_laps: int
    red_flag: bool


class TrendSummaryOut(BaseModel):
    races: int
    classified_starts: int
    stop_share: dict[str, float]
    average_stops: float | None
    races_with_safety_car: int
    races_with_vsc: int


class TyreUsageOut(BaseModel):
    compound: str
    laps: int
    share: float


class TeammateOut(BaseModel):
    team: str
    driver_a: str
    driver_b: str
    races: int
    a_faster: int
    b_faster: int
    median_gap_seconds: float


class SeasonTrendsResponse(BaseModel):
    season: int
    races: list[TrendRaceOut]
    summary: TrendSummaryOut
    tyre_usage: list[TyreUsageOut]
    teammates: list[TeammateOut]
    notes: list[str]


class StandingDriverOut(BaseModel):
    code: str
    driver: str
    team: str | None
    position: int
    points: float
    wins: int
    podiums: int
    poles: int
    dnfs: int
    starts: int
    sprint_wins: int
    best_finish: int | None


class StandingOut(BaseModel):
    position: int
    code: str
    driver: str
    team: str | None
    points: float
    wins: int


class ConstructorOut(BaseModel):
    position: int
    team: str
    points: float
    wins: int


class WinnerOut(BaseModel):
    round: int
    race_name: str
    date: str
    winner: str
    winner_name: str
    team: str
    podium: list[str]
    pole: str | None
    from_pole: bool
    had_sprint: bool


class ProgressionOut(BaseModel):
    drivers: list[str]
    names: dict[str, str]
    rounds: list[dict[str, float]]


class SeasonReviewResponse(BaseModel):
    season: int
    scheduled_races: int
    completed_races: int
    complete: bool
    champion: StandingOut | None
    constructors_champion: ConstructorOut | None
    leader: StandingOut | None
    drivers: list[StandingDriverOut]
    constructors: list[ConstructorOut]
    winners: list[WinnerOut]
    different_winners: int
    progression: ProgressionOut
    source: str
    fetched_at: str | None


class CircuitProfileOut(BaseModel):
    circuit_id: str
    name: str
    locality: str | None
    country: str | None
    length_m: float | None
    outline: list[list[float]] | None
    seasons: list[int]
    last_season: int
    races: int
    typical_laps: int
    average_stops: float | None
    one_stop_share: float | None
    common_orders: list[OrderCountOut]
    median_first_stop_share: float | None
    safety_car_rate: float
    vsc_rate: float
    red_flags: int


class CalendarRaceOut(BaseModel):
    round: int
    race_name: str
    date: str
    circuit_id: str
    circuit_name: str | None
    has_history: bool


class NextSeasonOut(BaseModel):
    season: int | None
    published: bool
    calendar: list[CalendarRaceOut]


class CircuitGuideResponse(BaseModel):
    circuits: list[CircuitProfileOut]
    next_season: NextSeasonOut
    notes: list[str]

"""Data-source port (interface) used by application services.

Services depend on this Protocol, not on FastF1 or CSV files (Dependency
Inversion). ``LocalDatasetAdapter`` and ``FastF1DataAdapter`` implement it
(Adapter pattern).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import pandas as pd


@dataclass(frozen=True)
class EventInfo:
    season: int
    round: int | None
    event_name: str
    event_date: str | None


@dataclass(frozen=True)
class DataSourceInfo:
    name: str  # "processed-fastf1", "sample", "fastf1-live-cache", "none"
    description: str
    path: str | None
    is_sample: bool
    lap_count: int


@runtime_checkable
class RaceDataSource(Protocol):
    def info(self) -> DataSourceInfo: ...

    def is_available(self) -> bool: ...

    def list_seasons(self) -> list[int]: ...

    def list_events(self, season: int) -> list[EventInfo]: ...

    def list_sessions(self, season: int, event_name: str) -> list[str]: ...

    def list_drivers(self, season: int, event_name: str, session_name: str) -> list[dict]: ...

    def get_laps(
        self, season: int, event_name: str, session_name: str, driver_code: str | None = None
    ) -> pd.DataFrame:
        """Canonical laps (see app.data.schema), sorted by driver then lap number."""
        ...

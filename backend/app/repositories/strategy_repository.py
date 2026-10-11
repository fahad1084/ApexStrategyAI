"""Repository port for strategy runs (Repository pattern + Dependency Inversion)."""

from __future__ import annotations

from typing import Protocol

from app.domain.entities import StrategyRun


class StrategyRunRepository(Protocol):
    def save(self, run: StrategyRun) -> StrategyRun: ...

    def get(self, run_id: str) -> StrategyRun | None: ...

    def list(self, *, limit: int, offset: int, season: int | None = None,
             event_name: str | None = None, driver_code: str | None = None) -> tuple[list[StrategyRun], int]:
        """Newest first. Returns (page, total matching)."""
        ...

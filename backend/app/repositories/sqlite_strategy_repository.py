"""SQLite implementation of StrategyRunRepository using SQLAlchemy 2.x."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import JSON, DateTime, Integer, String, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from app.domain.entities import StrategyRun


class Base(DeclarativeBase):
    pass


class StrategyRunRow(Base):
    __tablename__ = "strategy_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    name: Mapped[str | None] = mapped_column(String(120))
    season: Mapped[int] = mapped_column(Integer, index=True)
    event_name: Mapped[str] = mapped_column(String(120), index=True)
    session_name: Mapped[str] = mapped_column(String(60))
    driver_code: Mapped[str] = mapped_column(String(8), index=True)
    request: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)


def _to_entity(row: StrategyRunRow) -> StrategyRun:
    created = row.created_at
    if created.tzinfo is None:  # SQLite drops tz info
        created = created.replace(tzinfo=UTC)
    return StrategyRun(id=row.id, created_at=created, name=row.name, season=row.season,
                       event_name=row.event_name, session_name=row.session_name,
                       driver_code=row.driver_code, request=row.request, result=row.result)


class SqliteStrategyRunRepository:
    def __init__(self, database_url: str) -> None:
        if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
            Path(database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        kwargs = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in database_url:
            from sqlalchemy.pool import StaticPool

            kwargs["poolclass"] = StaticPool  # share one in-memory DB across threads
        self._engine = create_engine(database_url, **kwargs)
        Base.metadata.create_all(self._engine)
        self._sessions = sessionmaker(self._engine, expire_on_commit=False)

    def save(self, run: StrategyRun) -> StrategyRun:
        with self._sessions() as s, s.begin():
            s.add(StrategyRunRow(id=run.id, created_at=run.created_at, name=run.name,
                                 season=run.season, event_name=run.event_name,
                                 session_name=run.session_name, driver_code=run.driver_code,
                                 request=run.request, result=run.result))
        return run

    def get(self, run_id: str) -> StrategyRun | None:
        with self._sessions() as s:
            row = s.get(StrategyRunRow, run_id)
            return None if row is None else _to_entity(row)

    def list(self, *, limit: int, offset: int, season: int | None = None,
             event_name: str | None = None, driver_code: str | None = None) -> tuple[list[StrategyRun], int]:
        stmt = select(StrategyRunRow)
        if season is not None:
            stmt = stmt.where(StrategyRunRow.season == season)
        if event_name:
            stmt = stmt.where(StrategyRunRow.event_name == event_name)
        if driver_code:
            stmt = stmt.where(StrategyRunRow.driver_code == driver_code)
        with self._sessions() as s:
            total = s.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            rows = s.scalars(stmt.order_by(StrategyRunRow.created_at.desc())
                             .limit(limit).offset(offset)).all()
            return [_to_entity(r) for r in rows], int(total)

    def dispose(self) -> None:
        self._engine.dispose()

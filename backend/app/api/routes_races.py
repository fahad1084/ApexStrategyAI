from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_container, race_service, replay_service
from app.core.container import Container
from app.schemas.race import (
    DataSourceOut,
    DriversResponse,
    EventsResponse,
    LapsResponse,
    ReplayResponse,
    SeasonsResponse,
    SessionsResponse,
)
from app.services.race_service import RaceService
from app.services.replay_service import ReplayService

router = APIRouter(tags=["races"])

SeasonQ = Annotated[int, Query(ge=1950, le=2100)]
EventQ = Annotated[str, Query(min_length=2, max_length=100, description="Exact event name")]
SessionQ = Annotated[str, Query(min_length=1, max_length=40)]
DriverQ = Annotated[str, Query(pattern=r"^[A-Za-z]{3}$", description="3-letter driver code")]


@router.get("/seasons", response_model=SeasonsResponse)
def seasons(c: Container = Depends(get_container)) -> SeasonsResponse:
    info = c.data_source.info()
    return SeasonsResponse(
        seasons=c.race_service.seasons(),
        source=DataSourceOut(name=info.name, description=info.description, is_sample=info.is_sample,
                             lap_count=info.lap_count, available=c.data_source.is_available()),
    )


@router.get("/events", response_model=EventsResponse)
def events(season: SeasonQ, svc: RaceService = Depends(race_service)) -> EventsResponse:
    return EventsResponse(season=season, events=svc.events(season))


@router.get("/sessions", response_model=SessionsResponse)
def sessions(season: SeasonQ, event: EventQ, svc: RaceService = Depends(race_service)) -> SessionsResponse:
    return SessionsResponse(season=season, event_name=event, sessions=svc.sessions(season, event))


@router.get("/drivers", response_model=DriversResponse)
def drivers(season: SeasonQ, event: EventQ, session: SessionQ = "Race",
            svc: RaceService = Depends(race_service)) -> DriversResponse:
    return DriversResponse(season=season, event_name=event, session_name=session,
                           drivers=svc.drivers(season, event, session))


@router.get("/laps", response_model=LapsResponse)
def laps(season: SeasonQ, event: EventQ, driver: DriverQ, session: SessionQ = "Race",
         limit: Annotated[int, Query(ge=1, le=500)] = 200,
         offset: Annotated[int, Query(ge=0)] = 0,
         svc: RaceService = Depends(race_service)) -> LapsResponse:
    return LapsResponse(**svc.laps(season, event, session, driver, limit=limit, offset=offset))


@router.get("/replay", response_model=ReplayResponse,
            summary="Running order after every lap, rebuilt from cumulative lap times")
def replay(season: SeasonQ, event: EventQ, session: SessionQ = "Race",
           svc: ReplayService = Depends(replay_service)) -> ReplayResponse:
    return ReplayResponse(**svc.replay(season, event, session))


@router.get("/dataset/report", summary="Processed-dataset exclusion report (if generated)")
def dataset_report(c: Container = Depends(get_container)) -> dict:
    report = c.metrics_service.dataset_report()
    return {"available": report is not None, "report": report}

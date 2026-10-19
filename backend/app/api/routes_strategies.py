from __future__ import annotations

import csv
import io
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response

from app.api.deps import strategy_service
from app.domain.entities import SafetyCar, StrategyRun
from app.schemas.common import ErrorResponse
from app.schemas.strategy import (
    SafetyCarIn,
    StrategyCompareRequest,
    StrategyComparisonResponse,
    StrategyOptimiseRequest,
    StrategyOptimiseResponse,
    StrategyRunDetail,
    StrategyRunList,
    StrategyRunSummary,
)
from app.services.strategy_service import CompareCommand, OptimiseCommand, PlanSpec, StrategyService

router = APIRouter(tags=["strategies"])
RunId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]


def _safety_car(sc: SafetyCarIn | None) -> SafetyCar | None:
    return None if sc is None else SafetyCar(sc.start_lap, sc.laps, sc.lap_time_factor, sc.pit_loss_factor)


def _summary(run: StrategyRun) -> dict:
    return {"id": run.id, "created_at": run.created_at, "name": run.name, "season": run.season,
            "event_name": run.event_name, "session_name": run.session_name,
            "driver_code": run.driver_code, "best_plan": run.result.get("best_plan"),
            "estimator": (run.result.get("estimator") or {}).get("name")}


@router.post("/strategies/compare", response_model=StrategyComparisonResponse,
             responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse},
                        422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def compare(req: StrategyCompareRequest,
            svc: StrategyService = Depends(strategy_service)) -> StrategyComparisonResponse:
    cmd = CompareCommand(
        season=req.season, event_name=req.event_name, session_name=req.session_name,
        driver_code=req.driver_code,
        plans=[PlanSpec(p.name, p.compounds, p.pit_laps) for p in req.plans],
        pit_loss_seconds=req.pit_loss_seconds, min_stint_laps=req.min_stint_laps,
        candidate_step=req.candidate_step, estimator=req.estimator, safety_car=_safety_car(req.safety_car),
    )
    result = svc.compare(cmd)
    if req.save:
        request_dump = req.model_dump(exclude={"save", "run_name"})
        run = svc.save_run(cmd, request_dump, result, req.run_name)
        result = {**result, "run_id": run.id}
    return StrategyComparisonResponse(**result)


@router.post("/strategies/optimise", response_model=StrategyOptimiseResponse,
             responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse},
                        422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def optimise(req: StrategyOptimiseRequest,
             svc: StrategyService = Depends(strategy_service)) -> StrategyOptimiseResponse:
    cmd = OptimiseCommand(
        season=req.season, event_name=req.event_name, session_name=req.session_name,
        driver_code=req.driver_code, stops=list(req.stops), pit_loss_seconds=req.pit_loss_seconds,
        min_stint_laps=req.min_stint_laps, candidate_step=req.candidate_step,
        estimator=req.estimator, top_n=req.top_n, safety_car=_safety_car(req.safety_car),
    )
    return StrategyOptimiseResponse(**svc.optimise(cmd))


@router.get("/strategies", response_model=StrategyRunList)
def list_runs(limit: Annotated[int, Query(ge=1, le=100)] = 20,
              offset: Annotated[int, Query(ge=0)] = 0,
              season: Annotated[int | None, Query(ge=1950, le=2100)] = None,
              event: Annotated[str | None, Query(max_length=100)] = None,
              driver: Annotated[str | None, Query(pattern=r"^[A-Za-z]{3}$")] = None,
              svc: StrategyService = Depends(strategy_service)) -> StrategyRunList:
    runs, total = svc.list_runs(limit, offset, season, event, driver)
    return StrategyRunList(total=total, limit=limit, offset=offset,
                           runs=[StrategyRunSummary(**_summary(r)) for r in runs])


@router.get("/strategies/{strategy_id}", response_model=StrategyRunDetail,
            responses={404: {"model": ErrorResponse}})
def get_run(strategy_id: RunId, svc: StrategyService = Depends(strategy_service)) -> StrategyRunDetail:
    run = svc.get_run(strategy_id)
    return StrategyRunDetail(**_summary(run), request=run.request,
                             result=StrategyComparisonResponse(**{**run.result, "run_id": run.id}))


@router.get("/strategies/{strategy_id}/export.csv", response_class=Response,
            responses={200: {"content": {"text/csv": {}}}, 404: {"model": ErrorResponse}})
def export_run(strategy_id: RunId, svc: StrategyService = Depends(strategy_service)) -> Response:
    run = svc.get_run(strategy_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["rank", "plan", "compounds", "pit_laps", "predicted_driving_time_s",
                "total_pit_loss_s", "estimated_total_time_s", "delta_to_best_s"])
    for p in run.result["plans"]:
        w.writerow([p["rank"], p["name"], "-".join(p["compounds"]),
                    " ".join(map(str, p["pit_laps"])), p["predicted_driving_time_seconds"],
                    p["total_pit_loss_seconds"], p["estimated_total_time_seconds"],
                    p["delta_to_best_seconds"]])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="strategy_{run.id[:8]}.csv"'})

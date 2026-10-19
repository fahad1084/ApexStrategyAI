"""CompareStrategies and OptimiseStrategy use cases + strategy-run persistence
(SaveStrategyRun / GetStrategyRun)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pandas as pd

from app.data.schema import DRY_COMPOUNDS
from app.data.source import RaceDataSource
from app.domain.entities import SafetyCar, StrategyEvaluation, StrategyPlan, StrategyRun
from app.domain.estimation import LapTimeEstimator, SimulationContext
from app.domain.exceptions import InsufficientDataError, NotFoundError, ValidationError
from app.domain.strategy_rules import (
    compound_sequences,
    generate_candidates,
    plan_time,
    rank_evaluations,
    split_stints,
    validate_compounds,
    validate_pit_laps,
    validate_safety_car,
)
from app.repositories.strategy_repository import StrategyRunRepository
from app.services.race_service import stints_from_laps

# Base pace is measured on the driver's valid laps within this opening window
# (before any realistic pit window) — the only historical lap times the simulator uses.
OPENING_WINDOW_LAST_LAP = 11
MIN_OPENING_LAPS = 3
DEFAULT_PIT_LOSS_S = 22.0
# Upper bound on candidate plans per optimiser run (all compound orders x pit laps), to keep it
# to a few seconds on a laptop CPU.
MAX_OPTIMISER_PLANS = 30000


@dataclass
class PlanSpec:
    name: str
    compounds: list[str]
    pit_laps: list[int] | None = None  # None -> search all candidates


@dataclass
class CompareCommand:
    season: int
    event_name: str
    session_name: str
    driver_code: str
    plans: list[PlanSpec]
    pit_loss_seconds: float = DEFAULT_PIT_LOSS_S
    min_stint_laps: int = 8
    candidate_step: int = 1
    estimator: str = "neural"
    top_n: int = 5
    safety_car: SafetyCar | None = None
    extra_warnings: list[str] = field(default_factory=list)


@dataclass
class OptimiseCommand:
    """Find the fastest plan: every legal dry compound order x every pit-lap candidate."""

    season: int
    event_name: str
    session_name: str
    driver_code: str
    stops: list[int] = field(default_factory=lambda: [1, 2])
    pit_loss_seconds: float = DEFAULT_PIT_LOSS_S
    min_stint_laps: int = 8
    candidate_step: int = 1
    estimator: str = "neural"
    top_n: int = 5
    safety_car: SafetyCar | None = None
    extra_warnings: list[str] = field(default_factory=list)


def _f(x: float) -> float:
    return round(float(x), 3)


class StrategyService:
    def __init__(self, source: RaceDataSource,
                 estimator_factory: Callable[[str], LapTimeEstimator],
                 repository: StrategyRunRepository) -> None:
        self._source = source
        self._estimators = estimator_factory
        self._repo = repository

    # -- simulation context --------------------------------------------------------
    def build_context(self, laps: pd.DataFrame, total_laps: int) -> SimulationContext:
        first_stint = laps["stint_number"].dropna().min() if laps["stint_number"].notna().any() else None
        opening = laps[(laps["lap_number"] <= OPENING_WINDOW_LAST_LAP) & laps["is_valid"].fillna(False)]
        if first_stint is not None:
            opening = opening[opening["stint_number"] == first_stint]
        if len(opening) < MIN_OPENING_LAPS:
            raise InsufficientDataError(
                f"Only {len(opening)} valid opening-phase laps (laps 2-{OPENING_WINDOW_LAST_LAP}); "
                f"need {MIN_OPENING_LAPS} to estimate base pace",
                hint="Choose a driver without an early safety car, pit stop or retirement.",
            )
        comp = opening["compound"].dropna()
        tl = opening["tyre_life"].dropna()
        tt = opening["track_temp"].dropna()
        return SimulationContext(
            total_laps=total_laps,
            base_pace_seconds=float(opening["lap_time_seconds"].median()),
            base_pace_laps=tuple(int(n) for n in opening["lap_number"]),
            base_compound=None if comp.empty else str(comp.mode().iloc[0]),
            base_tyre_life=None if tl.empty else float(tl.mean()),
            track_temp=None if tt.empty else float(tt.median()),
        )

    # -- shared setup --------------------------------------------------------------
    def _prepare(self, cmd: CompareCommand | OptimiseCommand
                 ) -> tuple[pd.DataFrame, int, SimulationContext, LapTimeEstimator, list[str]]:
        if not 0 <= cmd.pit_loss_seconds <= 60:
            raise ValidationError("pit_loss_seconds must be between 0 and 60")
        session = self._source.get_laps(cmd.season, cmd.event_name, cmd.session_name)
        total_laps = int(session["lap_number"].max())
        laps = self._source.get_laps(cmd.season, cmd.event_name, cmd.session_name, cmd.driver_code)
        ctx = self.build_context(laps, total_laps)
        if cmd.safety_car is not None:
            validate_safety_car(cmd.safety_car, total_laps)
        estimator = self._estimators(cmd.estimator)

        warnings = list(cmd.extra_warnings)
        if laps["compound"].isna().all():
            warnings.append("No tyre-compound data for this driver; compound effects are model "
                            "assumptions only.")
        if (session["rainfall"] == True).any():  # noqa: E712
            warnings.append("Rain was recorded during this session; dry-compound simulations do not "
                            "model changing conditions.")
        return laps, total_laps, ctx, estimator, warnings

    @staticmethod
    def _rank_plans(plan_results: list[dict]) -> list[dict]:
        """Rank plan results by their best candidate and drop the internal ``_best`` field."""
        best_per_plan = rank_evaluations([r["_best"] for r in plan_results])
        rank_of = {e.plan.name: e for e in best_per_plan}
        for r in plan_results:
            best = rank_of[r["name"]]
            r["rank"] = best.rank
            r["delta_to_best_seconds"] = _f(best.delta_to_best_seconds)
            del r["_best"]
        return sorted(plan_results, key=lambda r: r["rank"])

    # -- compare -------------------------------------------------------------------
    def compare(self, cmd: CompareCommand) -> dict:
        if not cmd.plans:
            raise ValidationError("At least one plan is required")
        if len({p.name for p in cmd.plans}) != len(cmd.plans):
            raise ValidationError("Plan names must be unique")

        laps, total_laps, ctx, estimator, warnings = self._prepare(cmd)
        if ctx.base_compound and ctx.base_compound != cmd.plans[0].compounds[0].upper():
            warnings.append(f"Base pace was measured on {ctx.base_compound} tyres; plans starting on a "
                            "different compound rely on the estimator's compound effect.")

        plan_results = []
        for spec in cmd.plans:
            plan_results.append(self._evaluate_spec(spec, ctx, estimator, cmd, warnings))
        return self._result(cmd, laps, total_laps, ctx, estimator, self._rank_plans(plan_results), warnings)

    # -- optimise ------------------------------------------------------------------
    def optimise(self, cmd: OptimiseCommand) -> dict:
        """Search every legal dry compound order and every pit-lap candidate for the given stop
        counts, and return the fastest few plans (best pit laps per compound order)."""
        if not cmd.stops or any(s not in (1, 2) for s in cmd.stops):
            raise ValidationError("Stops to search must be 1, 2 or both")
        laps, total_laps, ctx, estimator, warnings = self._prepare(cmd)

        plans: list[StrategyPlan] = []
        for stops in sorted(set(cmd.stops)):
            candidates = generate_candidates(stops, total_laps, cmd.min_stint_laps, cmd.candidate_step)
            for seq in compound_sequences(stops):
                name = " → ".join(c.title() for c in seq)
                plans.extend(StrategyPlan(name, seq, c) for c in candidates)
        if len(plans) > MAX_OPTIMISER_PLANS:
            raise ValidationError(
                f"{len(plans)} candidate plans exceed the search limit of {MAX_OPTIMISER_PLANS}",
                hint="Increase the candidate step or search one stop count at a time.",
            )

        # One batched estimator call for every candidate of every compound order.
        evals = self._evaluate(plans, ctx, estimator, cmd.pit_loss_seconds, warnings, cmd.safety_car)
        by_sequence: dict[str, list[StrategyEvaluation]] = {}
        for e in evals:
            by_sequence.setdefault(e.plan.name, []).append(e)
        plan_results = [self._plan_result(name, "searched", rank_evaluations(group), total_laps, cmd.top_n)
                        for name, group in by_sequence.items()]
        ranked = self._rank_plans(plan_results)[: cmd.top_n]

        result = self._result(cmd, laps, total_laps, ctx, estimator, ranked, warnings)
        result["best_plan_label"] = "Fastest plan found by the search under these assumptions"
        result["assumptions"].insert(
            0, f"Searched every dry compound order for {' and '.join(f'{s}-stop' for s in sorted(set(cmd.stops)))} "
               f"plans with pit laps every {cmd.candidate_step} lap(s); showing the {len(ranked)} fastest orders.")
        result["search"] = {
            "stops": sorted(set(cmd.stops)),
            "compound_orders_evaluated": len(by_sequence),
            "candidates_evaluated": len(plans),
            "candidate_step": cmd.candidate_step,
        }
        return result

    # -- evaluation and result building --------------------------------------------
    @staticmethod
    def _evaluate(plans: list[StrategyPlan], ctx: SimulationContext, estimator: LapTimeEstimator,
                  pit_loss_seconds: float, warnings: list[str],
                  safety_car: SafetyCar | None = None) -> list[StrategyEvaluation]:
        # The estimator always simulates green-flag running; a safety-car scenario is applied on
        # top, so it never feeds slowed laps back into the model's inputs.
        est = estimator.estimate(plans, ctx)
        warnings.extend(est.warnings)
        evals = []
        for plan, raw in zip(plans, est.lap_times, strict=True):
            times, driving, pit, total, under_sc = plan_time(raw, est.first_lap, plan, pit_loss_seconds, safety_car)
            evals.append(StrategyEvaluation(plan, split_stints(plan, ctx.total_laps), times,
                                            est.first_lap, driving, pit, total,
                                            stops_under_safety_car=under_sc))
        return evals

    @staticmethod
    def _plan_result(name: str, mode: str, ranked: list[StrategyEvaluation], total_laps: int, top_n: int) -> dict:
        best = ranked[0]
        compounds = best.plan.compounds
        return {
            "name": name,
            "stops": best.plan.stops,
            "compounds": list(compounds),
            "pit_laps": list(best.plan.pit_laps),
            "pit_laps_mode": mode,
            "candidates_evaluated": len(ranked),
            "stints": [{"stint_number": s.stint_number, "compound": s.compound,
                        "start_lap": s.start_lap, "end_lap": s.end_lap, "laps": s.length}
                       for s in best.stints],
            "predicted_driving_time_seconds": _f(best.driving_time_seconds),
            "total_pit_loss_seconds": _f(best.pit_loss_seconds),
            "estimated_total_time_seconds": _f(best.total_time_seconds),
            "first_simulated_lap": best.first_simulated_lap,
            "lap_times_seconds": [_f(t) for t in best.lap_times],
            "dry_plan": all(c in DRY_COMPOUNDS for c in compounds),
            "alternatives": [
                {"pit_laps": list(e.plan.pit_laps),
                 "estimated_total_time_seconds": _f(e.total_time_seconds),
                 "delta_to_plan_best_seconds": _f(e.delta_to_best_seconds)}
                for e in ranked[1: 1 + top_n]
            ],
            "candidate_spread_seconds": _f(ranked[-1].total_time_seconds - best.total_time_seconds),
            "stops_under_safety_car": best.stops_under_safety_car,
            "_best": best,
        }

    def _result(self, cmd: CompareCommand | OptimiseCommand, laps: pd.DataFrame, total_laps: int,
                ctx: SimulationContext, estimator: LapTimeEstimator, plan_results: list[dict],
                warnings: list[str]) -> dict:
        actual_stints = stints_from_laps(laps)
        return {
            "season": cmd.season,
            "event_name": cmd.event_name,
            "session_name": cmd.session_name,
            "driver_code": cmd.driver_code.upper(),
            "total_laps": total_laps,
            "estimator": {"name": estimator.name, "description": estimator.description},
            "pit_loss_seconds": cmd.pit_loss_seconds,
            "min_stint_laps": cmd.min_stint_laps,
            "base_pace": {
                "seconds": _f(ctx.base_pace_seconds),
                "laps_used": list(ctx.base_pace_laps),
                "compound": ctx.base_compound,
                "mean_tyre_life": None if ctx.base_tyre_life is None else _f(ctx.base_tyre_life),
                "track_temp_c": None if ctx.track_temp is None else _f(ctx.track_temp),
                "note": "Retrospective: measured from this driver's opening laps of the historical "
                        "race. No later actual lap times are used.",
            },
            "plans": plan_results,
            "safety_car": None if cmd.safety_car is None else {
                "start_lap": cmd.safety_car.start_lap, "end_lap": cmd.safety_car.end_lap,
                "laps": cmd.safety_car.laps, "lap_time_factor": cmd.safety_car.lap_time_factor,
                "pit_loss_factor": cmd.safety_car.pit_loss_factor,
                "pit_loss_under_safety_car_seconds": _f(cmd.pit_loss_seconds * cmd.safety_car.pit_loss_factor),
            },
            "best_plan": plan_results[0]["name"],
            "best_plan_label": "Best among the simulated candidates under these assumptions",
            "historical_reference": {
                "label": "Retrospective reference only (what actually happened, incl. safety cars/traffic)",
                "stints": actual_stints,
                "pit_laps": [s["end_lap"] for s in actual_stints[:-1]],
            },
            "assumptions": [
                f"Pit-lane time loss of {cmd.pit_loss_seconds:.1f} s per stop (user-adjustable assumption; "
                "covers in-lap and out-lap losses).",
                "Every stint starts on a new set of tyres.",
                *self._safety_car_assumptions(cmd),
                f"Lap 1 (standing start) is identical across plans and excluded; projected time covers "
                f"laps 2-{total_laps}.",
                f"Minimum stint length {cmd.min_stint_laps} laps; dry plans must use two dry compounds.",
                "Projected times are educational estimates, not team strategy recommendations.",
            ],
            "warnings": sorted(set(warnings)),
        }

    @staticmethod
    def _safety_car_assumptions(cmd: CompareCommand | OptimiseCommand) -> list[str]:
        sc = cmd.safety_car
        if sc is None:
            return ["No safety cars, traffic, weather changes, damage or driver errors are modelled."]
        return [
            f"Hypothetical safety car on laps {sc.start_lap}-{sc.end_lap}: those laps run "
            f"{sc.lap_time_factor:.2f}x slower, and a stop whose in-lap is in that window costs "
            f"{sc.pit_loss_factor:.0%} of the normal pit loss "
            f"({cmd.pit_loss_seconds * sc.pit_loss_factor:.1f} s instead of {cmd.pit_loss_seconds:.1f} s).",
            "The safety car is a scenario applied on top of green-flag simulated laps; bunching of the "
            "field, track position, tyre cooling and slower wear behind the safety car are not modelled.",
            "No traffic, weather changes, damage or driver errors are modelled.",
        ]

    def _evaluate_spec(self, spec: PlanSpec, ctx: SimulationContext, estimator: LapTimeEstimator,
                       cmd: CompareCommand, warnings: list[str]) -> dict:
        stops = len(spec.compounds) - 1
        compounds = validate_compounds(spec.compounds, stops)
        if spec.pit_laps is not None:
            if len(spec.pit_laps) != stops:
                raise ValidationError(f"Plan '{spec.name}' needs {stops} pit lap(s)")
            candidates = [validate_pit_laps(spec.pit_laps, ctx.total_laps, cmd.min_stint_laps)]
        else:
            candidates = generate_candidates(stops, ctx.total_laps, cmd.min_stint_laps, cmd.candidate_step)
        plans = [StrategyPlan(spec.name, compounds, c) for c in candidates]
        evals = self._evaluate(plans, ctx, estimator, cmd.pit_loss_seconds, warnings, cmd.safety_car)
        mode = "fixed" if spec.pit_laps is not None else "searched"
        return self._plan_result(spec.name, mode, rank_evaluations(evals), ctx.total_laps, cmd.top_n)

    # -- persistence ---------------------------------------------------------------
    def save_run(self, cmd: CompareCommand, request: dict, result: dict, name: str | None) -> StrategyRun:
        run = StrategyRun(
            id=uuid.uuid4().hex,
            created_at=datetime.now(UTC),
            name=(name or f"{cmd.driver_code.upper()} · {cmd.event_name} {cmd.season}")[:120],
            season=cmd.season,
            event_name=cmd.event_name,
            session_name=cmd.session_name,
            driver_code=cmd.driver_code.upper(),
            request=request,
            result=result,
        )
        return self._repo.save(run)

    def get_run(self, run_id: str) -> StrategyRun:
        run = self._repo.get(run_id)
        if run is None:
            raise NotFoundError(f"Strategy run '{run_id}' not found")
        return run

    def list_runs(self, limit: int = 50, offset: int = 0, season: int | None = None,
                  event_name: str | None = None, driver_code: str | None = None) -> tuple[list[StrategyRun], int]:
        return self._repo.list(limit=limit, offset=offset, season=season, event_name=event_name,
                               driver_code=driver_code.upper() if driver_code else None)

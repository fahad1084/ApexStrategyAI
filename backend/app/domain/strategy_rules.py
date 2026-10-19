"""Pure, deterministic strategy rules: plan validation, candidates, stints, totals, ranking.

No ML or I/O here — lap times are supplied by a ``LapTimeEstimator``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from itertools import combinations, product

from app.data.schema import DRY_COMPOUNDS, KNOWN_COMPOUNDS
from app.domain.entities import SafetyCar, Stint, StrategyEvaluation, StrategyPlan
from app.domain.exceptions import ValidationError

MAX_STOPS = 2
MAX_CANDIDATES = 2500


def validate_compounds(compounds: Sequence[str], stops: int) -> tuple[str, ...]:
    if stops < 1 or stops > MAX_STOPS:
        raise ValidationError(f"Only 1- or 2-stop plans are supported (got {stops})")
    comps = tuple(c.upper() for c in compounds)
    if len(comps) != stops + 1:
        raise ValidationError(f"A {stops}-stop plan needs {stops + 1} compounds, got {len(comps)}")
    unknown = [c for c in comps if c not in KNOWN_COMPOUNDS]
    if unknown:
        raise ValidationError(f"Unknown compound(s) {unknown}; expected one of {KNOWN_COMPOUNDS}")
    # Sporting regulations: a dry race must use at least two different dry compounds.
    if all(c in DRY_COMPOUNDS for c in comps) and len(set(comps)) < 2:
        raise ValidationError("Dry-weather plans must use at least two different dry compounds")
    return comps


def compound_sequences(stops: int, compounds: Sequence[str] = DRY_COMPOUNDS) -> list[tuple[str, ...]]:
    """Every legal compound order for a plan with ``stops`` stops (same rules as validate_compounds)."""
    out = []
    for seq in product(compounds, repeat=stops + 1):
        try:
            out.append(validate_compounds(seq, stops))
        except ValidationError:
            continue
    return out


def validate_pit_laps(pit_laps: Sequence[int], total_laps: int, min_stint: int) -> tuple[int, ...]:
    laps = tuple(int(p) for p in pit_laps)
    if list(laps) != sorted(set(laps)):
        raise ValidationError("Pit laps must be strictly increasing")
    bounds = (0, *laps, total_laps)
    for i in range(len(bounds) - 1):
        length = bounds[i + 1] - bounds[i]
        if length < min_stint:
            raise ValidationError(
                f"Stint {i + 1} would be {length} laps; minimum stint length is {min_stint}"
            )
    return laps


def generate_candidates(stops: int, total_laps: int, min_stint: int, step: int = 1) -> list[tuple[int, ...]]:
    """All pit-lap tuples where every stint (incl. first/last) has >= min_stint laps."""
    if stops < 1 or stops > MAX_STOPS:
        raise ValidationError(f"Only 1- or 2-stop plans are supported (got {stops})")
    if step < 1:
        raise ValidationError("Candidate step must be >= 1")
    if total_laps < min_stint * (stops + 1):
        raise ValidationError(
            f"{total_laps} laps cannot fit {stops + 1} stints of at least {min_stint} laps"
        )
    laps = range(min_stint, total_laps - min_stint + 1, step)
    out = [c for c in combinations(laps, stops)
           if all(b - a >= min_stint for a, b in zip((0, *c), (*c, total_laps), strict=True))]
    if len(out) > MAX_CANDIDATES:
        raise ValidationError(
            f"{len(out)} candidates exceed the limit of {MAX_CANDIDATES}; increase the candidate step"
        )
    return out


def split_stints(plan: StrategyPlan, total_laps: int) -> list[Stint]:
    starts = (1, *(p + 1 for p in plan.pit_laps))
    ends = (*plan.pit_laps, total_laps)
    return [Stint(i + 1, plan.compounds[i], s, e) for i, (s, e) in enumerate(zip(starts, ends, strict=True))]


def per_lap_assignment(plan: StrategyPlan, total_laps: int) -> tuple[list[str], list[int], list[int]]:
    """Compound, tyre age (laps on set, 1 on first lap) and stint number for laps 1..total."""
    compounds, tyre_life, stint_no = [], [], []
    for st in split_stints(plan, total_laps):
        for k in range(st.length):
            compounds.append(st.compound)
            tyre_life.append(k + 1)  # assumes a new set at the start of each stint
            stint_no.append(st.stint_number)
    return compounds, tyre_life, stint_no


def total_time(lap_times: Sequence[float], stops: int, pit_loss_seconds: float) -> tuple[float, float, float]:
    """Return (driving time, total pit loss, total) in seconds."""
    if pit_loss_seconds < 0:
        raise ValidationError("Pit loss cannot be negative")
    driving = float(sum(lap_times))
    pit = float(stops * pit_loss_seconds)
    return driving, pit, driving + pit


MAX_SAFETY_CAR_LAPS = 15


def validate_safety_car(sc: SafetyCar, total_laps: int) -> SafetyCar:
    if not 1 <= sc.laps <= MAX_SAFETY_CAR_LAPS:
        raise ValidationError(f"Safety-car period must last 1-{MAX_SAFETY_CAR_LAPS} laps (got {sc.laps})")
    if sc.start_lap < 2 or sc.end_lap > total_laps:
        raise ValidationError(f"Safety car must run within laps 2-{total_laps} "
                              f"(got laps {sc.start_lap}-{sc.end_lap})")
    if not 1.0 <= sc.lap_time_factor <= 2.0:
        raise ValidationError("Safety-car lap-time factor must be between 1.0 and 2.0")
    if not 0.0 <= sc.pit_loss_factor <= 1.0:
        raise ValidationError("Safety-car pit-loss factor must be between 0 and 1")
    return sc


def plan_time(lap_times: Sequence[float], first_lap: int, plan: StrategyPlan, pit_loss_seconds: float,
              safety_car: SafetyCar | None = None) -> tuple[list[float], float, float, float, int]:
    """Apply an optional safety-car scenario to simulated lap times.

    Returns (lap times, driving time, total pit loss, total, stops under the safety car).
    Laps in the window are slowed by ``lap_time_factor``; a stop whose in-lap is in the window
    costs ``pit_loss_factor`` x the pit loss. Without a safety car this equals ``total_time``.
    """
    if pit_loss_seconds < 0:
        raise ValidationError("Pit loss cannot be negative")
    times = [float(t) for t in lap_times]
    under_sc = 0
    pit = float(plan.stops * pit_loss_seconds)
    if safety_car is not None:
        for i in range(len(times)):
            if safety_car.covers(first_lap + i):
                times[i] *= safety_car.lap_time_factor
        under_sc = sum(1 for p in plan.pit_laps if safety_car.covers(p))
        pit -= under_sc * pit_loss_seconds * (1 - safety_car.pit_loss_factor)
    driving = float(sum(times))
    return times, driving, pit, driving + pit, under_sc


def rank_evaluations(evals: Sequence[StrategyEvaluation]) -> list[StrategyEvaluation]:
    """Sort ascending by total time (ties: fewer stops, then earlier pit laps)."""
    ordered = sorted(evals, key=lambda e: (e.total_time_seconds, e.plan.stops, e.plan.pit_laps))
    if not ordered:
        return []
    best = ordered[0].total_time_seconds
    return [replace(e, rank=i + 1, delta_to_best_seconds=e.total_time_seconds - best)
            for i, e in enumerate(ordered)]

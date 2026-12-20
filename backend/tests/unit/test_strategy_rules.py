from __future__ import annotations

import pytest

from app.domain.entities import SafetyCar, StrategyEvaluation, StrategyPlan
from app.domain.exceptions import ValidationError
from app.domain.strategy_rules import (
    compound_sequences,
    generate_candidates,
    per_lap_assignment,
    plan_time,
    rank_evaluations,
    split_stints,
    validate_compounds,
    validate_pit_laps,
    validate_safety_car,
)


def test_one_stop_candidates_respect_min_stint():
    c = generate_candidates(1, total_laps=30, min_stint=8)
    assert c[0] == (8,) and c[-1] == (22,)
    assert len(c) == 15
    assert all(p >= 8 and 30 - p >= 8 for (p,) in c)


def test_two_stop_candidates_respect_all_stints():
    c = generate_candidates(2, total_laps=30, min_stint=8)
    assert (8, 16) in c and (14, 22) in c
    for a, b in c:
        assert a >= 8 and b - a >= 8 and 30 - b >= 8
    assert (8, 15) not in c


def test_candidate_step_and_limits():
    assert generate_candidates(1, 30, 8, step=5) == [(8,), (13,), (18,)]
    with pytest.raises(ValidationError):
        generate_candidates(2, total_laps=20, min_stint=8)
    with pytest.raises(ValidationError):
        generate_candidates(3, 60, 8)


@pytest.mark.parametrize("pits,ok", [([10], True), ([5], False), ([25], False), ([10, 20], True),
                                     ([20, 10], False), ([10, 12], False)])
def test_validate_pit_laps(pits, ok):
    if ok:
        assert validate_pit_laps(pits, 30, 8) == tuple(pits)
    else:
        with pytest.raises(ValidationError):
            validate_pit_laps(pits, 30, 8)


def test_compound_validation():
    assert validate_compounds(["medium", "hard"], 1) == ("MEDIUM", "HARD")
    with pytest.raises(ValidationError, match="two different dry"):
        validate_compounds(["HARD", "HARD"], 1)
    with pytest.raises(ValidationError, match="needs 3"):
        validate_compounds(["SOFT", "HARD"], 2)
    with pytest.raises(ValidationError, match="Unknown"):
        validate_compounds(["SUPERSOFT", "HARD"], 1)
    # wet compounds are exempt from the two-dry-compound rule
    assert validate_compounds(["INTERMEDIATE", "INTERMEDIATE"], 1)


def test_split_stints_and_lengths():
    plan = StrategyPlan("x", ("SOFT", "MEDIUM", "HARD"), (10, 25))
    st = split_stints(plan, 40)
    assert [(s.start_lap, s.end_lap, s.length) for s in st] == [(1, 10, 10), (11, 25, 15), (26, 40, 15)]
    assert sum(s.length for s in st) == 40


def test_per_lap_assignment_resets_tyre_age():
    comps, tyre, stint = per_lap_assignment(StrategyPlan("x", ("SOFT", "HARD"), (3,)), 6)
    assert comps == ["SOFT"] * 3 + ["HARD"] * 3
    assert tyre == [1, 2, 3, 1, 2, 3]
    assert stint == [1, 1, 1, 2, 2, 2]


def test_pit_loss_arithmetic():
    plan = StrategyPlan("B", ("SOFT", "MEDIUM", "HARD"), (2, 3))
    _, driving, pit, total, _ = plan_time([90.0, 91.0, 92.0], 2, plan, pit_loss_seconds=21.5)
    assert driving == 273.0 and pit == 43.0 and total == 316.0
    with pytest.raises(ValidationError):
        plan_time([90.0], 2, plan, -1)


def _ev(name: str, total: float, pits: tuple[int, ...]) -> StrategyEvaluation:
    return StrategyEvaluation(StrategyPlan(name, ("SOFT",) * (len(pits) + 1), pits), [], [], 2, total, 0, total)


def test_rank_sorts_by_total_and_computes_deltas():
    ranked = rank_evaluations([_ev("b", 100.5, (10,)), _ev("a", 99.0, (12,)), _ev("c", 101.0, (8, 20))])
    assert [e.plan.name for e in ranked] == ["a", "b", "c"]
    assert [e.rank for e in ranked] == [1, 2, 3]
    assert ranked[0].delta_to_best_seconds == 0
    assert ranked[2].delta_to_best_seconds == pytest.approx(2.0)


def test_rank_tie_prefers_fewer_stops():
    ranked = rank_evaluations([_ev("two", 100.0, (8, 20)), _ev("one", 100.0, (15,))])
    assert ranked[0].plan.name == "one"
    assert rank_evaluations([]) == []


def test_compound_sequences_follow_the_dry_compound_rule():
    one = compound_sequences(1)
    two = compound_sequences(2)
    assert len(one) == 6 and len(two) == 24  # 3^2 - 3 and 3^3 - 3 (all-same orders removed)
    assert ("MEDIUM", "HARD") in one and ("HARD", "HARD") not in one
    assert ("SOFT", "SOFT", "HARD") in two and ("MEDIUM", "MEDIUM", "MEDIUM") not in two
    assert all(len(set(seq)) >= 2 for seq in one + two)


def test_plan_time_without_safety_car_is_laps_plus_pit_loss():
    plan = StrategyPlan("A", ("MEDIUM", "HARD"), (20,))
    times = [90.0] * 49  # laps 2..50
    _, driving, pit, total, under = plan_time(times, 2, plan, 22.0)
    assert (driving, pit, total) == (4410.0, 22.0, 4432.0) and under == 0


def test_safety_car_slows_its_laps_and_discounts_stops_inside_it():
    sc = SafetyCar(start_lap=18, laps=4, lap_time_factor=1.5, pit_loss_factor=0.5)  # laps 18-21
    inside = StrategyPlan("in", ("MEDIUM", "HARD"), (20,))
    outside = StrategyPlan("out", ("MEDIUM", "HARD"), (30,))
    times = [90.0] * 49
    t_in, driving_in, pit_in, total_in, under_in = plan_time(times, 2, inside, 22.0, sc)
    _, _, pit_out, total_out, under_out = plan_time(times, 2, outside, 22.0, sc)
    assert t_in[16] == 135.0 and t_in[15] == 90.0 and t_in[20] == 90.0  # lap 18 slowed, 17 and 22 not
    assert driving_in == 90.0 * 45 + 135.0 * 4
    assert (under_in, pit_in) == (1, 11.0) and (under_out, pit_out) == (0, 22.0)
    assert total_out - total_in == 11.0  # pitting under the safety car saves half the pit loss


def test_safety_car_validation():
    assert validate_safety_car(SafetyCar(2, 3), 50).end_lap == 4
    for bad in (SafetyCar(1, 3), SafetyCar(48, 5), SafetyCar(10, 0), SafetyCar(10, 16),
                SafetyCar(10, 3, lap_time_factor=0.9), SafetyCar(10, 3, pit_loss_factor=1.5)):
        with pytest.raises(ValidationError):
            validate_safety_car(bad, 50)

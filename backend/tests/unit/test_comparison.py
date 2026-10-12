from __future__ import annotations

import pandas as pd
import pytest

from app.data.cleaning import annotate_validity
from app.data.schema import coerce_canonical
from app.domain.exceptions import NotFoundError, ValidationError
from app.services.comparison_service import (
    ComparisonService,
    completed_pit_laps,
    driver_statistics,
    pace_deltas,
    parse_driver_codes,
)


def _laps(driver: str, times: list[float | None], **cols) -> pd.DataFrame:
    n = len(times)
    base = {"season": 2023, "event_name": "Test GP", "session_name": "Race", "driver_code": driver,
            "lap_number": list(range(1, n + 1)), "lap_time_seconds": times, "track_status": ["1"] * n,
            "stint_number": [1] * n, "compound": ["MEDIUM"] * n, "tyre_life": list(range(1, n + 1))}
    base.update(cols)
    return annotate_validity(coerce_canonical(pd.DataFrame(base)))


class _FrameSource:
    """Minimal RaceDataSource over a DataFrame (test double)."""

    def __init__(self, df: pd.DataFrame) -> None:
        self.df = df

    def get_laps(self, season, event_name, session_name, driver_code=None):
        sub = self.df[(self.df["season"] == season) & (self.df["event_name"] == event_name)
                      & (self.df["session_name"] == session_name)]
        if sub.empty:
            raise NotFoundError("no such session")
        return sub


@pytest.mark.parametrize("raw,expected", [("ver,nor", ["VER", "NOR"]), (" VER , HAM ,LEC", ["VER", "HAM", "LEC"]),
                                          (["ver", "nor", "lec", "ham"], ["VER", "NOR", "LEC", "HAM"])])
def test_parse_driver_codes_ok(raw, expected):
    assert parse_driver_codes(raw) == expected


@pytest.mark.parametrize("raw,msg", [("VER", "between 2 and 4"), ("VER,NOR,LEC,HAM,SAI", "between 2 and 4"),
                                     ("VER,VER", "once"), ("VER,N0R", "Invalid"), ("", "between")])
def test_parse_driver_codes_rejects(raw, msg):
    with pytest.raises(ValidationError, match=msg):
        parse_driver_codes(raw)


def test_statistics_use_only_representative_laps():
    # lap 1 excluded (start), lap 5 a 107 % outlier, lap 6 missing time
    df = _laps("AAA", [95.0, 90.0, 91.0, 92.0, 120.0, None, 90.5])
    s = driver_statistics(df, total_laps=7)
    assert s["valid_laps"] == 4
    assert s["mean_lap_seconds"] == pytest.approx((90.0 + 91.0 + 92.0 + 90.5) / 4)
    assert s["median_lap_seconds"] == pytest.approx(90.75)
    assert s["best_lap_seconds"] == 90.0
    assert s["std_lap_seconds"] == pytest.approx(pd.Series([90.0, 91.0, 92.0, 90.5]).std(ddof=1))
    assert s["excluded_laps"] == 3 and s["exclusions"]["slow_outlier"] == 1
    assert s["missing_lap_times"] == 1 and s["laps_not_completed"] == 0


def test_statistics_with_no_valid_laps_and_retirement():
    s = driver_statistics(_laps("AAA", [95.0, None]), total_laps=10)
    assert s["valid_laps"] == 0 and s["mean_lap_seconds"] is None and s["std_lap_seconds"] is None
    assert s["laps_completed"] == 2 and s["laps_not_completed"] == 8 and not s["finished_all_laps"]


def test_pit_stops_require_in_and_out_lap():
    n = 8
    pit_in = [False] * n
    pit_out = [False] * n
    pit_in[2], pit_out[3] = True, True  # completed stop on lap 3
    pit_in[7] = True  # retired into the pits: no out-lap → not a completed stop
    df = _laps("AAA", [90.0] * n, pit_in=pit_in, pit_out=pit_out, stint_number=[1, 1, 1, 2, 2, 2, 2, 2])
    assert completed_pit_laps(df) == [3]
    s = driver_statistics(df, n)
    assert s["pit_stop_count"] == 1 and s["pit_count_reliable"] is True


def test_pit_count_unreliable_when_stints_disagree():
    df = _laps("AAA", [90.0] * 4, pit_in=[False, True, False, False], pit_out=[False, False, True, False],
               stint_number=[1, 1, 1, 1])
    assert driver_statistics(df, 4)["pit_count_reliable"] is False


def test_missing_tyre_data_is_reported():
    df = _laps("AAA", [90.0, 91.0, 92.0], compound=["SOFT", None, "SOFT"], tyre_life=[1.0, None, 3.0])
    s = driver_statistics(df, 3)
    assert s["compound_data_complete"] is False and s["tyre_life_data_complete"] is False


def test_pace_delta_only_on_comparable_laps_and_sign():
    series = {
        "REF": {1: {"lap_time_seconds": 90.0, "is_valid": True}, 2: {"lap_time_seconds": 90.0, "is_valid": True},
                3: {"lap_time_seconds": 99.0, "is_valid": False}},
        "SLO": {1: {"lap_time_seconds": 90.5, "is_valid": True}, 2: {"lap_time_seconds": 92.0, "is_valid": False},
                3: {"lap_time_seconds": 91.0, "is_valid": True}},
        "FST": {1: {"lap_time_seconds": 89.7, "is_valid": True}},  # missing laps 2-3
    }
    rows, summary = pace_deltas(series, "REF")
    assert rows[0]["deltas"] == {"SLO": 0.5, "FST": -0.3}  # positive = slower than reference
    assert rows[1]["deltas"] == {"SLO": None, "FST": None}  # SLO lap excluded, FST missing
    assert rows[2]["deltas"]["SLO"] is None  # reference lap excluded
    assert summary["SLO"] == {"comparable_laps": 1, "mean_delta_seconds": 0.5, "median_delta_seconds": 0.5}
    assert summary["FST"]["comparable_laps"] == 1


def test_compare_aligns_laps_and_marks_missing():
    df = pd.concat([_laps("AAA", [95.0, 90.0, 90.2, 90.4, 90.1]), _laps("BBB", [96.0, 90.6, 90.9])])
    out = ComparisonService(_FrameSource(df)).compare(2023, "Test GP", "Race", "AAA,BBB")
    assert out["total_laps"] == 5 and [r["lap_number"] for r in out["laps"]] == [1, 2, 3, 4, 5]
    assert out["laps"][4]["drivers"]["BBB"] is None  # BBB did not reach lap 5
    assert out["laps"][1]["drivers"]["BBB"]["lap_time_seconds"] == 90.6
    assert out["pace_delta_summary"]["BBB"]["comparable_laps"] == 2
    assert any("BBB completed 3 of 5" in w for w in out["warnings"])


def test_compare_validates_drivers_and_reference():
    df = pd.concat([_laps("AAA", [90.0] * 3), _laps("BBB", [91.0] * 3)])
    svc = ComparisonService(_FrameSource(df))
    with pytest.raises(NotFoundError, match="ZZZ"):
        svc.compare(2023, "Test GP", "Race", "AAA,ZZZ")
    with pytest.raises(ValidationError, match="Reference"):
        svc.compare(2023, "Test GP", "Race", "AAA,BBB", reference="CCC")
    with pytest.raises(NotFoundError):
        svc.compare(2023, "Other GP", "Race", "AAA,BBB")
    assert svc.compare(2023, "Test GP", "Race", "AAA,BBB", reference="bbb")["reference_driver"] == "BBB"

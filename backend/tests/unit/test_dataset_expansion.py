"""Dataset-expansion pipeline: schedule filtering, season parsing, season-based splits,
quality checks, normalisation/dedup and the resumable download manifest. No network."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from app.core.config import REPO_ROOT
from app.data.cleaning import annotate_validity
from app.data.fastf1_adapter import FastF1DataAdapter
from app.data.schema import coerce_canonical
from src.dataset import chronological_event_split, completed_races, parse_seasons
from src.quality import ambiguous_event_names, check_schema, drop_duplicates, regulation_era, season_report

NOW = pd.Timestamp("2026-10-12T00:00:00Z")


def _schedule() -> pd.DataFrame:
    return pd.DataFrame({
        "RoundNumber": [0, 1, 2, 3, 4],
        "EventName": ["Pre-Season Testing", "Bahrain Grand Prix", "Sprint GP", "Yesterday GP", "Future GP"],
        "EventFormat": ["testing", "conventional", "sprint_qualifying", "conventional", "conventional"],
        "Session5": ["Practice 3", "Race", "Race", "Race", "Race"],
        "Session5DateUtc": ["2026-02-20 07:00", "2026-03-08 15:00", "2026-04-01 15:00",
                            "2026-10-11 20:00", "2026-10-25 20:00"],
    })


def test_completed_races_filters_testing_future_and_too_recent():
    races = completed_races(_schedule(), 2026, NOW)
    assert [r.round for r in races] == [1, 2]  # testing, <6 h old and future races excluded
    assert races[1].event_name == "Sprint GP"  # sprint weekends still yield their main Race


@pytest.mark.parametrize("vals,expected", [(["2020-2022"], [2020, 2021, 2022]), (["2024", "2020"], [2020, 2024]),
                                           (["2025", "2024-2025"], [2024, 2025])])
def test_parse_seasons(vals, expected):
    assert parse_seasons(vals) == expected


def test_parse_seasons_rejects_reversed_range():
    with pytest.raises(ValueError):
        parse_seasons(["2026-2020"])


def _events(seasons: dict[int, int]) -> pd.DataFrame:
    rows = []
    for season, n in seasons.items():
        for r in range(1, n + 1):
            rows.append({"season": season, "event_name": f"GP{r}", "session_name": "Race", "round": r,
                         "event_date": f"{season}-{r:02d}-01"})
    return pd.DataFrame(rows)


def test_season_based_split_is_grouped_and_chronological():
    s = chronological_event_split(_events({2020: 3, 2024: 2, 2025: 2, 2026: 2}), test_seasons=[2026],
                                  n_val_events=0, val_seasons=[2025], train_seasons=[2020, 2024])
    assert all(e.startswith("2026") for e in s.test) and len(s.test) == 2
    assert all(e.startswith("2025") for e in s.val) and len(s.val) == 2
    assert len(s.train) == 5 and not (set(s.train) & set(s.val)) and not (set(s.val) & set(s.test))


def test_split_rejects_overlapping_or_non_chronological_seasons():
    df = _events({2024: 2, 2025: 2, 2026: 2})
    with pytest.raises(ValueError, match="differ"):
        chronological_event_split(df, [2026], 0, val_seasons=[2026])
    with pytest.raises(ValueError, match="chronological"):
        chronological_event_split(df, [2025], 0, val_seasons=[2026])
    with pytest.raises(ValueError, match="No events"):
        chronological_event_split(df, [2030], 0, val_seasons=[2025])


def _laps(season: int, event: str, rnd: int, n: int = 6, **extra) -> pd.DataFrame:
    base = {"season": season, "round": rnd, "event_name": event, "event_date": f"{season}-05-01",
            "session_name": "Race", "driver_code": "AAA", "lap_number": range(1, n + 1),
            "lap_time_seconds": [95.0] + [90.0] * (n - 1), "compound": "MEDIUM", "tyre_life": 5.0,
            "track_status": "1"}
    base.update(extra)
    return pd.DataFrame(base)


def test_normalisation_and_duplicate_removal_across_seasons():
    raw = pd.concat([_laps(2020, "A GP", 1), _laps(2020, "A GP", 1).head(2), _laps(2026, "B GP", 1)])
    df = coerce_canonical(raw)
    df, removed = drop_duplicates(df)
    assert removed == {2020: 2} and len(df) == 12
    assert df["pit_in"].isna().all()  # absent column → missing, not False
    assert ambiguous_event_names(df) == []
    clash = coerce_canonical(pd.concat([_laps(2021, "Same GP", 1), _laps(2021, "Same GP", 2)]))
    assert ambiguous_event_names(clash) == [{"season": 2021, "event_name": "Same GP"}]


def test_schema_check_reports_missing_and_extra_columns():
    issues = check_schema({"a.csv": pd.DataFrame({"season": [1], "Extra": [2]})})
    assert issues[0]["file"] == "a.csv" and "lap_number" in issues[0]["missing_columns"]
    assert issues[0]["unexpected_columns"] == ["Extra"]


def test_season_report_counts_and_feature_availability():
    df = annotate_validity(coerce_canonical(pd.concat([
        _laps(2020, "A GP", 1), _laps(2026, "B GP", 1, compound=[None, "SOFT", "SOFT", "SOFT", "SOFT", "SOFT"]),
    ])))
    manifest = {"2026-02-R": {"season": 2026, "status": "failed", "error": "no data"}}
    rep = {r["season"]: r for r in season_report(df, manifest, {2020: 3})}
    assert rep[2020]["raw_laps"] == 6 and rep[2020]["usable_laps"] == 5 and rep[2020]["excluded_laps"] == 1
    assert rep[2020]["duplicates_removed"] == 3 and rep[2020]["races"] == 1 and rep[2020]["sessions"] == 1
    assert rep[2026]["feature_availability"]["compound"] == pytest.approx(5 / 6, abs=1e-3)
    assert rep[2026]["sessions_failed_or_missing"] == [{"key": "2026-02-R", "error": "no data"}]
    assert "2026" in rep[2026]["regulation_era"] and regulation_era(2022).startswith("2022")


def test_adapter_detects_incomplete_fastf1_loads():
    from fastf1.exceptions import DataNotLoadedError

    class FakeSession:
        weather_data = pd.DataFrame({"AirTemp": [20.0]})
        track_status = pd.DataFrame({"Status": ["1"]})

        @property
        def race_control_messages(self):
            raise DataNotLoadedError("not loaded")

    assert FastF1DataAdapter.missing_components(FakeSession()) == ["race_control_messages"]


def _load_download_script():
    scripts = REPO_ROOT / "ml" / "scripts"
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location("download_data", scripts / "download_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_download_manifest_persists_and_resumes(tmp_path: Path):
    mod = _load_download_script()
    m = mod.Manifest(tmp_path / "m.json")
    m.record("2026-01-R", status="ok", season=2026, laps=900)
    m.record("2026-02-R", status="failed", season=2026, error="timeout")
    again = mod.Manifest(tmp_path / "m.json")  # new process reading the same file
    assert again.entries["2026-01-R"]["laps"] == 900 and again.entries["2026-02-R"]["status"] == "failed"
    assert json.loads((tmp_path / "m.json").read_text())["summary"] == {"ok": 1, "failed": 1}
    assert mod.slug("São Paulo Grand Prix") == "s_o_paulo_grand_prix"


def test_login_wall_is_explained(monkeypatch, caplog):
    import urllib.error
    import urllib.request

    mod = _load_download_script()

    def refuse(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    with caplog.at_level("ERROR"):
        mod.explain_login_wall([2026])
    assert "F1TV" in caplog.text and "--retry-failed" in caplog.text


def test_reachable_archive_adds_no_login_message(monkeypatch, caplog):
    import urllib.request

    mod = _load_download_script()
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=0: None)
    with caplog.at_level("ERROR"):
        mod.explain_login_wall([2026])
    assert "F1TV" not in caplog.text

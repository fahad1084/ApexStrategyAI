from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from app.data.cleaning import annotate_validity
from app.data.local_dataset_adapter import LocalDatasetAdapter
from app.data.schema import SchemaError, coerce_canonical
from app.domain.entities import StrategyRun
from app.domain.exceptions import DataUnavailableError, ModelUnavailableError, NotFoundError
from app.ml.model_loader import ModelRegistry, load_artifacts, validate_preprocessing
from app.repositories.sqlite_strategy_repository import SqliteStrategyRunRepository


def _run(i: int, driver: str = "VER", season: int = 2023) -> StrategyRun:
    return StrategyRun(id=f"{i:032x}", created_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=i),
                       name=f"run {i}", season=season, event_name="Bahrain Grand Prix",
                       session_name="Race", driver_code=driver, request={"i": i},
                       result={"best_plan": "One-stop", "plans": []})


@pytest.mark.parametrize("url_kind", ["memory", "file"])
def test_repository_save_get_list(tmp_path: Path, url_kind: str):
    url = "sqlite:///:memory:" if url_kind == "memory" else f"sqlite:///{(tmp_path / 'r.db').as_posix()}"
    repo = SqliteStrategyRunRepository(url)
    for i in range(3):
        repo.save(_run(i))
    repo.save(_run(9, driver="HAM", season=2024))
    got = repo.get(f"{1:032x}")
    assert got is not None and got.request == {"i": 1} and got.created_at.tzinfo is not None
    assert repo.get("f" * 32) is None
    runs, total = repo.list(limit=2, offset=0)
    assert total == 4 and [r.name for r in runs] == ["run 9", "run 2"]  # newest first
    runs, total = repo.list(limit=10, offset=0, driver_code="VER", season=2023)
    assert total == 3
    repo.dispose()


def test_repository_persists_across_instances(tmp_path: Path):
    url = f"sqlite:///{(tmp_path / 'p.db').as_posix()}"
    SqliteStrategyRunRepository(url).save(_run(1))
    assert SqliteStrategyRunRepository(url).get(f"{1:032x}") is not None


def test_local_adapter_missing_file_raises_503_error(tmp_path: Path):
    a = LocalDatasetAdapter(tmp_path / "nope.csv", name="x", description="x", is_sample=False)
    assert not a.is_available()
    with pytest.raises(DataUnavailableError):
        a.list_seasons()


def test_local_adapter_queries(sample_df: pd.DataFrame):
    from tests.conftest import SAMPLE_CSV

    a = LocalDatasetAdapter(SAMPLE_CSV, name="sample", description="s", is_sample=True)
    assert a.list_seasons() == [2023]
    assert [e.event_name for e in a.list_events(2023)] == ["Bahrain Grand Prix"]
    assert {d["driver_code"] for d in a.list_drivers(2023, "Bahrain Grand Prix", "Race")} >= {"VER", "HAM"}
    with pytest.raises(NotFoundError):
        a.list_events(1999)
    with pytest.raises(NotFoundError):
        a.get_laps(2023, "Bahrain Grand Prix", "Race", "XXX")


def test_local_adapter_reads_gzip_when_plain_csv_is_absent(tmp_path: Path):
    """The repository ships data/processed/laps.csv.gz; asking for laps.csv must find it."""
    import gzip

    from tests.conftest import SAMPLE_CSV

    with gzip.open(tmp_path / "laps.csv.gz", "wb") as out:
        out.write(SAMPLE_CSV.read_bytes())
    a = LocalDatasetAdapter(tmp_path / "laps.csv", name="processed", description="p", is_sample=False)
    assert a.is_available()
    assert a.info().path == "laps.csv.gz"
    plain = LocalDatasetAdapter(SAMPLE_CSV, name="sample", description="s", is_sample=True)
    assert a.info().lap_count == plain.info().lap_count


def test_schema_requires_columns_and_keeps_missing():
    with pytest.raises(SchemaError):
        coerce_canonical(pd.DataFrame({"season": [2023]}))
    df = coerce_canonical(pd.DataFrame({"season": [2023], "event_name": ["E"], "session_name": ["Race"],
                                        "driver_code": ["AAA"], "lap_number": [3],
                                        "lap_time_seconds": [90.0], "compound": ["UNKNOWN"]}))
    assert pd.isna(df.loc[0, "compound"]) and pd.isna(df.loc[0, "pit_in"]) and pd.isna(df.loc[0, "tyre_life"])


def test_cleaning_rules():
    base = {"season": 2023, "event_name": "E", "session_name": "Race", "driver_code": "AAA"}
    rows = [
        {**base, "lap_number": 1, "lap_time_seconds": 95.0},
        {**base, "lap_number": 2, "lap_time_seconds": 90.0, "track_status": "1"},
        {**base, "lap_number": 3, "lap_time_seconds": 90.5, "pit_in": True},
        {**base, "lap_number": 4, "lap_time_seconds": 110.0, "pit_out": True},
        {**base, "lap_number": 5, "lap_time_seconds": 105.0, "track_status": "14"},
        {**base, "lap_number": 6, "lap_time_seconds": None},
        {**base, "lap_number": 7, "lap_time_seconds": 90.2, "deleted": True},
        {**base, "lap_number": 8, "lap_time_seconds": 99.0},  # > 107% of median
        {**base, "lap_number": 9, "lap_time_seconds": 90.1, "is_accurate": False},
        {**base, "lap_number": 10, "lap_time_seconds": 90.3},
    ]
    df = annotate_validity(coerce_canonical(pd.DataFrame(rows)))
    reasons = df.set_index("lap_number")["exclusion_reason"].to_dict()
    assert reasons[1] == "first_lap" and reasons[3] == "pit_in_lap" and reasons[4] == "pit_out_lap"
    assert reasons[5] == "neutralised" and reasons[6] == "missing_lap_time" and reasons[7] == "deleted"
    assert reasons[8] == "slow_outlier" and reasons[9] == "inaccurate"
    assert pd.isna(reasons[2]) and pd.isna(reasons[10])
    assert df["is_valid"].sum() == 2


def test_missing_artifacts_raise_model_unavailable(tmp_path: Path):
    with pytest.raises(ModelUnavailableError, match="missing"):
        load_artifacts(tmp_path)
    reg = ModelRegistry(tmp_path)
    reg.load()
    assert reg.status["loaded"] is False and "missing" in reg.status["detail"]
    with pytest.raises(ModelUnavailableError):
        reg.get()


def test_preprocessing_contract_mismatch_rejected():
    with pytest.raises(ModelUnavailableError, match="contract"):
        validate_preprocessing({"feature_contract_version": "0.1"})
    real = Path(__file__).resolve().parents[3] / "ml" / "artifacts" / "preprocessing.json"
    if real.exists():
        pre = json.loads(real.read_text())
        validate_preprocessing(pre)  # committed artifacts match the code contract
        pre["step_features"] = list(reversed(pre["step_features"]))
        with pytest.raises(ModelUnavailableError, match="order"):
            validate_preprocessing(pre)

"""Season trends, season review, circuit guide and the replay circuit outline.

Trends and circuit profiles use the committed lap sample (2023 Bahrain GP, 6 drivers); results and
outlines use the committed open-data files (data/processed/results.json and circuits.json).
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.container import build_container
from app.factory import create_app
from app.services.trends_service import compound_order
from tests.conftest import make_settings
from tests.integration.test_api import API, assert_error


def test_compound_order_letters():
    stints = [{"compound": "MEDIUM"}, {"compound": "HARD"}, {"compound": None}]
    assert compound_order(stints) == "M-H-?"


def test_trends_summarise_the_season(client: TestClient):
    r = client.get(f"{API}/trends", params={"season": 2023})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [x["event_name"] for x in body["races"]] == ["Bahrain Grand Prix"]
    race = body["races"][0]
    assert sum(race["stops"].values()) == race["classified_drivers"] <= 6
    assert race["most_common_order"] and set(race["most_common_order"].split("-")) <= set("SMHIW?")
    shares = body["summary"]["stop_share"]
    assert abs(sum(shares.values()) - 1) < 0.01
    assert abs(sum(u["share"] for u in body["tyre_usage"]) - 1) < 0.01
    for p in body["teammates"]:
        assert p["a_faster"] + p["b_faster"] <= p["races"]
    assert_error(client.get(f"{API}/trends", params={"season": 1999}), 404, "not_found")


def test_season_review_from_results(client: TestClient):
    r = client.get(f"{API}/season/review", params={"season": 2023})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["complete"] and body["completed_races"] == body["scheduled_races"] == 22
    assert body["champion"]["code"] == "VER"
    assert body["constructors_champion"]["team"] == "Red Bull"
    assert body["winners"][0]["race_name"] == "Bahrain Grand Prix" and body["winners"][0]["winner"] == "VER"
    ver = next(d for d in body["drivers"] if d["code"] == "VER")
    assert ver["wins"] == 19  # 2023: Verstappen won 19 of 22 races
    prog = body["progression"]
    assert prog["drivers"][0] == "VER" and len(prog["rounds"]) == 22
    assert prog["rounds"][-1]["VER"] == ver["points"]  # race + sprint points add up to the final total
    assert_error(client.get(f"{API}/season/review", params={"season": 1990}), 404, "not_found")


def test_season_review_without_results_file(tmp_path: Path, artifacts_with_metrics: Path, fake_predictor):
    settings = make_settings(tmp_path, artifacts_with_metrics, results_path=tmp_path / "none.json")
    client = TestClient(create_app(settings, build_container(settings, predictor=fake_predictor)))
    resp = client.get(f"{API}/season/review", params={"season": 2023})
    assert_error(resp, 503, "data_unavailable")
    assert "fetch_open_data.py" in resp.json()["error"]["hint"]


def test_circuit_guide_profiles_and_outlines(client: TestClient):
    r = client.get(f"{API}/circuits")
    assert r.status_code == 200, r.text
    body = r.json()
    bahrain = next(c for c in body["circuits"] if c["circuit_id"] == "bahrain")
    assert bahrain["races"] == 1 and bahrain["seasons"] == [2023]
    assert bahrain["country"] == "Bahrain" and bahrain["outline"] and len(bahrain["outline"]) > 20
    assert all(0 <= x <= 1 and 0 <= y <= 1 for x, y in bahrain["outline"])
    assert 0 <= bahrain["safety_car_rate"] <= 1
    assert body["next_season"]["season"] == 2027
    assert any("bacinger" in n for n in body["notes"])


def test_replay_includes_the_real_circuit_outline(client: TestClient):
    body = client.get(f"{API}/replay", params={"season": 2023, "event": "Bahrain Grand Prix"}).json()
    assert body["circuit"]["circuit_id"] == "bahrain"
    assert len(body["circuit"]["outline"]) > 20
    # The committed outline starts on the start/finish line and runs in racing direction.
    assert body["circuit"]["oriented"] is True


def test_replay_without_circuit_data_falls_back(tmp_path: Path, artifacts_with_metrics: Path, fake_predictor):
    settings = make_settings(tmp_path, artifacts_with_metrics, circuits_path=tmp_path / "none.json")
    client = TestClient(create_app(settings, build_container(settings, predictor=fake_predictor)))
    body = client.get(f"{API}/replay", params={"season": 2023, "event": "Bahrain Grand Prix"}).json()
    assert body["circuit"] is None and body["laps"]

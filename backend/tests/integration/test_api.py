"""API integration tests on the committed sample dataset with a labelled fake predictor."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.container import build_container
from app.factory import create_app
from tests.conftest import SAMPLE_EVENT, make_settings

API = "/api/v1"
EV = {"season": 2023, "event": "Bahrain Grand Prix"}
COMPARE = {
    "season": 2023, "event_name": "Bahrain Grand Prix", "driver_code": "ver",
    "plans": [{"name": "One-stop", "compounds": ["MEDIUM", "HARD"]},
              {"name": "Two-stop", "compounds": ["SOFT", "HARD", "MEDIUM"]}],
    "pit_loss_seconds": 22.0, "candidate_step": 2,
}


def assert_error(resp, status: int, code: str):
    assert resp.status_code == status, resp.text
    body = resp.json()
    assert body["error"]["code"] == code
    assert body["error"]["request_id"]
    assert "Traceback" not in resp.text and ".py" not in body["error"]["message"]


# -- health / data -----------------------------------------------------------------------
def test_health_reports_sample_data_and_model_state(client: TestClient):
    r = client.get(f"{API}/health")
    assert r.status_code == 200
    body = r.json()
    assert body["data"]["is_sample"] is True and body["data"]["available"] is True
    assert body["model"]["loaded"] is False  # startup loading disabled in tests
    assert "not affiliated" in body["disclaimer"].lower()
    assert r.headers["X-Request-ID"]


def test_race_browsing_endpoints(client: TestClient):
    assert client.get(f"{API}/seasons").json()["seasons"] == [2023]
    events = client.get(f"{API}/events", params={"season": 2023}).json()["events"]
    assert events[0]["event_name"] == "Bahrain Grand Prix"
    sessions = client.get(f"{API}/sessions", params=EV).json()["sessions"]
    assert sessions[0]["session_name"] == "Race" and sessions[0]["total_laps"] == 57
    drivers = client.get(f"{API}/drivers", params=EV).json()["drivers"]
    assert {d["driver_code"] for d in drivers} == {"VER", "PER", "ALO", "SAI", "HAM", "STR"}


def test_laps_endpoint_with_stints_and_pagination(client: TestClient):
    r = client.get(f"{API}/laps", params={**EV, "driver": "ver", "limit": 10, "offset": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["driver_code"] == "VER" and len(body["laps"]) == 10 and body["laps"][0]["lap_number"] == 6
    assert body["total"] == 57 and len(body["stints"]) >= 2
    assert body["summary"]["valid_laps"] > 40
    lap1 = client.get(f"{API}/laps", params={**EV, "driver": "VER", "limit": 1}).json()["laps"][0]
    assert lap1["is_valid"] is False and lap1["exclusion_reason"] == "first_lap"


def test_race_errors(client: TestClient):
    assert_error(client.get(f"{API}/events", params={"season": 1999}), 404, "not_found")
    assert_error(client.get(f"{API}/drivers", params={"season": 2023, "event": "Nowhere GP"}), 404, "not_found")
    assert_error(client.get(f"{API}/laps", params={**EV, "driver": "XYZ"}), 404, "not_found")
    assert_error(client.get(f"{API}/laps", params={**EV, "driver": "TOOLONG"}), 422, "validation_error")
    assert_error(client.get(f"{API}/events", params={"season": "abc"}), 422, "validation_error")


def test_no_dataset_returns_503(tmp_path: Path, empty_artifacts: Path):
    settings = make_settings(tmp_path, empty_artifacts, data_source="processed")
    with TestClient(create_app(settings, build_container(settings))) as c:
        assert c.get(f"{API}/health").json()["data"]["available"] is False
        r = c.get(f"{API}/seasons")
        assert_error(r, 503, "data_unavailable")
        assert "download_data.py" in r.json()["error"]["hint"]


# -- prediction --------------------------------------------------------------------------
def test_prediction_with_test_predictor(client: TestClient):
    r = client.post(f"{API}/predictions/lap-time",
                    json={**SAMPLE_EVENT, "driver_code": "VER", "target_lap": 30})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["model_version"] == "test-fake-predictor"  # never presented as the real model
    assert [c["lap_number"] for c in body["context"]] == sorted(c["lap_number"] for c in body["context"])
    assert all(c["lap_number"] < 30 for c in body["context"])
    assert set(body["baselines"]) == {"previous_lap", "rolling_mean_3"}
    assert body["actual_lap_time_seconds"] is not None
    assert body["error_seconds"] == round(body["predicted_lap_time_seconds"] - body["actual_lap_time_seconds"], 3)


def test_prediction_override_and_validation(client: TestClient):
    base = {**SAMPLE_EVENT, "driver_code": "VER", "target_lap": 30}
    r = client.post(f"{API}/predictions/lap-time", json={**base, "compound": "soft", "tyre_life": 2})
    assert r.status_code == 200 and r.json()["target"]["compound"] == "SOFT"
    assert r.json()["target"]["compound_overridden"] is True
    assert_error(client.post(f"{API}/predictions/lap-time", json={**base, "target_lap": 3}), 422, "insufficient_data")
    assert_error(client.post(f"{API}/predictions/lap-time", json={**base, "target_lap": 1}), 422, "validation_error")
    assert_error(client.post(f"{API}/predictions/lap-time", json={**base, "target_lap": 90}), 400, "invalid_request")
    assert_error(client.post(f"{API}/predictions/lap-time", json={**base, "compound": "ULTRA"}), 400, "invalid_request")
    assert_error(client.post(f"{API}/predictions/lap-time", json={**base, "driver_code": "LEC"}), 404, "not_found")


def test_prediction_without_model_returns_503(client_no_model: TestClient):
    r = client_no_model.post(f"{API}/predictions/lap-time",
                             json={**SAMPLE_EVENT, "driver_code": "VER", "target_lap": 30})
    assert_error(r, 503, "model_unavailable")
    assert "train_model.py" in r.json()["error"]["hint"]
    assert_error(client_no_model.post(f"{API}/strategies/compare", json=COMPARE), 503, "model_unavailable")
    assert_error(client_no_model.get(f"{API}/model/metrics"), 503, "model_unavailable")


# -- strategies --------------------------------------------------------------------------
def test_compare_neural_with_test_predictor(client: TestClient):
    r = client.post(f"{API}/strategies/compare", json=COMPARE)
    assert r.status_code == 200, r.text
    body = r.json()
    plans = body["plans"]
    assert [p["rank"] for p in plans] == [1, 2]
    assert plans[0]["estimated_total_time_seconds"] <= plans[1]["estimated_total_time_seconds"]
    assert plans[0]["delta_to_best_seconds"] == 0
    assert body["best_plan"] == plans[0]["name"]
    assert "Best among the simulated candidates" in body["best_plan_label"]
    for p in plans:
        assert sum(s["laps"] for s in p["stints"]) == body["total_laps"]
        assert p["total_pit_loss_seconds"] == 22.0 * p["stops"]
        assert abs(p["predicted_driving_time_seconds"] + p["total_pit_loss_seconds"]
                   - p["estimated_total_time_seconds"]) < 0.01
        assert len(p["lap_times_seconds"]) == body["total_laps"] - 1  # lap 1 excluded
        assert p["pit_laps_mode"] == "searched" and p["candidates_evaluated"] > 1
    assert any("Pit-lane time loss" in a for a in body["assumptions"])
    assert body["base_pace"]["laps_used"] and max(body["base_pace"]["laps_used"]) <= 11
    assert body["run_id"] is None


def test_compare_fixed_pit_laps_and_degradation(client: TestClient):
    req = {**COMPARE, "estimator": "degradation",
           "plans": [{"name": "A", "compounds": ["MEDIUM", "HARD"], "pit_laps": [20]},
                     {"name": "B", "compounds": ["MEDIUM", "HARD"], "pit_laps": [35]}]}
    r = client.post(f"{API}/strategies/compare", json=req)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["estimator"]["name"] == "degradation"
    assert {p["name"]: p["pit_laps"] for p in body["plans"]} == {"A": [20], "B": [35]}
    assert all(p["candidates_evaluated"] == 1 for p in body["plans"])


def test_compare_validation_errors(client: TestClient):
    bad_pits = {**COMPARE, "plans": [{"name": "A", "compounds": ["MEDIUM", "HARD"], "pit_laps": [3]}]}
    assert_error(client.post(f"{API}/strategies/compare", json=bad_pits), 400, "invalid_request")
    same = {**COMPARE, "plans": [{"name": "A", "compounds": ["HARD", "HARD"]}]}
    assert_error(client.post(f"{API}/strategies/compare", json=same), 400, "invalid_request")
    dup = {**COMPARE, "plans": [COMPARE["plans"][0], COMPARE["plans"][0]]}
    assert_error(client.post(f"{API}/strategies/compare", json=dup), 400, "invalid_request")
    negative_loss = {**COMPARE, "pit_loss_seconds": -5}
    assert_error(client.post(f"{API}/strategies/compare", json=negative_loss), 422, "validation_error")
    assert_error(client.post(f"{API}/strategies/compare", json={**COMPARE, "driver_code": "LEC"}), 404, "not_found")


def test_save_list_reopen_export(client: TestClient):
    r = client.post(f"{API}/strategies/compare", json={**COMPARE, "save": True, "run_name": "demo run"})
    assert r.status_code == 200
    run_id = r.json()["run_id"]
    assert run_id and len(run_id) == 32

    listing = client.get(f"{API}/strategies", params={"driver": "VER"}).json()
    assert listing["total"] == 1 and listing["runs"][0]["id"] == run_id
    assert listing["runs"][0]["name"] == "demo run"

    detail = client.get(f"{API}/strategies/{run_id}").json()
    assert detail["result"]["plans"] == r.json()["plans"]
    assert detail["request"]["driver_code"] == "VER"

    csv = client.get(f"{API}/strategies/{run_id}/export.csv")
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    assert csv.text.splitlines()[0].startswith("rank,plan")
    assert len(csv.text.strip().splitlines()) == 3

    assert_error(client.get(f"{API}/strategies/{'0' * 32}"), 404, "not_found")
    assert_error(client.get(f"{API}/strategies/not-an-id"), 422, "validation_error")


# -- driver comparison -------------------------------------------------------------------
def test_driver_comparison_on_sample(client: TestClient):
    r = client.get(f"{API}/drivers/compare", params={**EV, "drivers": "ver,ham,alo", "reference": "HAM"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["reference_driver"] == "HAM"
    assert [d["driver_code"] for d in body["drivers"]] == ["VER", "HAM", "ALO"]
    assert len(body["laps"]) == body["total_laps"] == 57
    assert set(body["laps"][10]["drivers"]) == {"VER", "HAM", "ALO"}
    for d in body["drivers"]:
        assert d["valid_laps"] + d["excluded_laps"] == d["laps_completed"]
        assert d["median_lap_seconds"] is not None and d["best_lap_seconds"] <= d["median_lap_seconds"]
        assert len(d["stints"]) >= 2
    assert set(body["pace_delta_summary"]) == {"VER", "ALO"}
    assert "positive" in body["definitions"]["pace_delta"].lower()


def test_driver_comparison_errors(client: TestClient):
    url = f"{API}/drivers/compare"
    assert_error(client.get(url, params={**EV, "drivers": "VER"}), 400, "invalid_request")
    assert_error(client.get(url, params={**EV, "drivers": "VER,HAM,ALO,SAI,STR"}), 400, "invalid_request")
    r = client.get(url, params={**EV, "drivers": "VER,LEC"})
    assert_error(r, 404, "not_found")
    assert "Available drivers" in r.json()["error"]["hint"]
    nowhere = {"season": 2023, "event": "Nowhere GP", "drivers": "VER,HAM"}
    assert_error(client.get(url, params=nowhere), 404, "not_found")
    assert_error(client.get(url, params={**EV, "drivers": "VER,HAM", "reference": "ALO"}), 400, "invalid_request")
    assert_error(client.get(url, params={**EV}), 422, "validation_error")


# -- metrics -----------------------------------------------------------------------------
def test_metrics_endpoints_serve_artifact_files(client: TestClient):
    m = client.get(f"{API}/model/metrics").json()
    assert m["metrics"]["test"]["gru"]["mae_s"] == 1.0 and m["metadata"]["model_version"] == "fixture"
    h = client.get(f"{API}/model/training-history").json()
    assert [e["epoch"] for e in h["epochs"]] == [1, 2]
    t = client.get(f"{API}/model/test-predictions", params={"limit": 10}).json()
    assert t["total"] == 2


OPTIMISE = {"season": 2023, "event_name": "Bahrain Grand Prix", "driver_code": "VER",
            "pit_loss_seconds": 22.0, "candidate_step": 3}


def test_optimise_searches_every_compound_order(client: TestClient):
    r = client.post(f"{API}/strategies/optimise", json=OPTIMISE)
    assert r.status_code == 200, r.text
    body = r.json()
    search = body["search"]
    assert search["stops"] == [1, 2] and search["compound_orders_evaluated"] == 30
    plans = body["plans"]
    assert 1 <= len(plans) <= 5
    assert [p["rank"] for p in plans] == list(range(1, len(plans) + 1))
    totals = [p["estimated_total_time_seconds"] for p in plans]
    assert totals == sorted(totals) and plans[0]["delta_to_best_seconds"] == 0
    assert body["best_plan"] == plans[0]["name"]
    assert sum(p["candidates_evaluated"] for p in plans) <= search["candidates_evaluated"]
    for p in plans:
        assert len(set(p["compounds"])) >= 2  # dry plans use two compounds
        assert sum(s["laps"] for s in p["stints"]) == body["total_laps"]
        assert p["pit_laps_mode"] == "searched"
    assert "Fastest plan found" in body["best_plan_label"]


def test_optimise_best_plan_matches_compare(client: TestClient):
    best = client.post(f"{API}/strategies/optimise", json={**OPTIMISE, "estimator": "degradation"}).json()["plans"][0]
    # Re-running the winning order through /compare must give the same pit laps and time.
    req = {**COMPARE, "estimator": "degradation", "candidate_step": 3,
           "plans": [{"name": "Best", "compounds": best["compounds"]}]}
    again = client.post(f"{API}/strategies/compare", json=req).json()["plans"][0]
    assert again["pit_laps"] == best["pit_laps"]
    assert again["estimated_total_time_seconds"] == best["estimated_total_time_seconds"]


def test_optimise_validation_errors(client: TestClient):
    assert_error(client.post(f"{API}/strategies/optimise", json={**OPTIMISE, "stops": [3]}), 422, "validation_error")
    assert_error(client.post(f"{API}/strategies/optimise", json={**OPTIMISE, "stops": []}), 422, "validation_error")
    assert_error(client.post(f"{API}/strategies/optimise", json={**OPTIMISE, "driver_code": "LEC"}), 404, "not_found")


def test_compare_with_safety_car_scenario(client: TestClient):
    sc = {"start_lap": 20, "laps": 4}
    req = {**COMPARE, "estimator": "degradation",
           "plans": [{"name": "Under SC", "compounds": ["MEDIUM", "HARD"], "pit_laps": [21]},
                     {"name": "Green", "compounds": ["MEDIUM", "HARD"], "pit_laps": [35]}]}
    base = {p["name"]: p for p in client.post(f"{API}/strategies/compare", json=req).json()["plans"]}
    r = client.post(f"{API}/strategies/compare", json={**req, "safety_car": sc})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["safety_car"]["end_lap"] == 23 and body["safety_car"]["pit_loss_under_safety_car_seconds"] == 11.0
    plans = {p["name"]: p for p in body["plans"]}
    assert plans["Under SC"]["stops_under_safety_car"] == 1 and plans["Green"]["stops_under_safety_car"] == 0
    assert plans["Under SC"]["total_pit_loss_seconds"] == 11.0 and plans["Green"]["total_pit_loss_seconds"] == 22.0
    # Both plans drive the slow laps; only the stop under the safety car gets cheaper.
    assert plans["Green"]["estimated_total_time_seconds"] > base["Green"]["estimated_total_time_seconds"]
    assert any("Hypothetical safety car on laps 20-23" in a for a in body["assumptions"])
    assert body["best_plan"] == "Under SC"
    assert client.post(f"{API}/strategies/compare", json=COMPARE).json()["safety_car"] is None


def test_optimiser_moves_the_stop_into_the_safety_car(client: TestClient):
    sc = {"start_lap": 30, "laps": 5, "pit_loss_factor": 0.2}
    req = {**OPTIMISE, "estimator": "degradation", "candidate_step": 1, "stops": [1], "safety_car": sc}
    best = client.post(f"{API}/strategies/optimise", json=req).json()["plans"][0]
    assert 30 <= best["pit_laps"][0] <= 34 and best["stops_under_safety_car"] == 1


def test_safety_car_validation_errors(client: TestClient):
    late = {**COMPARE, "safety_car": {"start_lap": 55, "laps": 10}}
    assert_error(client.post(f"{API}/strategies/compare", json=late), 400, "invalid_request")
    lap_one = {**COMPARE, "safety_car": {"start_lap": 1, "laps": 3}}
    assert_error(client.post(f"{API}/strategies/compare", json=lap_one), 422, "validation_error")


# -- replay ------------------------------------------------------------------------------
def test_replay_rebuilds_running_order(client: TestClient):
    r = client.get(f"{API}/replay", params={**EV, "session": "Race"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["laps"]) == body["total_laps"] and body["laps"][0]["lap"] == 1
    for lap in body["laps"]:
        order = lap["order"]
        assert [o["position"] for o in order] == list(range(1, len(order) + 1))
        assert order[0]["gap_to_leader_seconds"] == 0 and order[0]["interval_seconds"] is None
        gaps = [o["cumulative_seconds"] for o in order]
        assert gaps == sorted(gaps)
        assert lap["track_state"] in {"green", "yellow", "vsc", "sc", "red"}
    codes = {d["driver_code"] for d in body["drivers"]}
    assert codes == {o["driver_code"] for o in body["laps"][0]["order"]}
    assert all(d["status"] in {"finished", "retired"} for d in body["drivers"])
    assert any("schematic" in n for n in body["notes"])
    assert_error(client.get(f"{API}/replay", params={"season": 2023, "event": "Nowhere Grand Prix"}), 404, "not_found")


def test_cors_allows_only_configured_origin(client: TestClient):
    ok = client.options(f"{API}/health", headers={"Origin": "http://localhost:5173",
                                                  "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options(f"{API}/health", headers={"Origin": "http://evil.example",
                                                   "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers


def test_openapi_lists_versioned_routes(client: TestClient):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ["/health", "/seasons", "/events", "/sessions", "/drivers", "/laps",
              "/predictions/lap-time", "/strategies/compare", "/strategies/optimise", "/replay",
              "/trends", "/season/review", "/circuits", "/strategies",
              "/strategies/{strategy_id}", "/model/metrics", "/drivers/compare"]:
        assert f"{API}{p}" in paths

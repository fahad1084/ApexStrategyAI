# Test plan

All automated tests run offline: they use the committed real sample (`data/sample/sample_laps.csv`) and, where a model is needed, an explicitly labelled `FakePredictor` (`model_version = "test-fake-predictor"`). One optional test loads the real trained model if `ml/artifacts/model.keras` exists.

## How to run

```bash
cd backend
../.venv/Scripts/python -m pytest            # Windows (macOS/Linux: ../.venv/bin/python)
../.venv/Scripts/python -m pytest -m "not model"   # skip the real-TensorFlow smoke test
cd ../frontend && npm test                   # Vitest
```

## Backend unit tests (`backend/tests/unit`)

| Area | File | What is checked |
|---|---|---|
| Feature sequence creation & ordering | `test_feature_builder.py` | shapes, oldest-first order, reference/delta, baselines use only past laps |
| No future-target leakage | `test_feature_builder.py` | context laps must precede target; changing a target's lap time leaves its own features unchanged |
| Missing-feature handling | `test_feature_builder.py` | NaN + missing flags (not zeros); unknown compound = all-zero one-hot |
| Vectorised builder parity | `test_feature_builder.py` | batch features identical to scalar features |
| Scaler | `test_feature_builder.py` | fit/transform/unscale round-trip; flags not rescaled; contract mismatch rejected |
| Strategy candidate generation | `test_strategy_rules.py` | min-stint compliance for 1/2 stops, step, impossible distances |
| Pit-lap validation & stint lengths | `test_strategy_rules.py` | ordering, min stint, stint split sums to race distance, tyre age reset |
| Pit-loss arithmetic | `test_strategy_rules.py` | driving + stops × loss; negative loss rejected |
| Comparison sorting | `test_strategy_rules.py` | ascending total, ranks, deltas, tie → fewer stops |
| Compound rules | `test_strategy_rules.py` | two dry compounds, unknown compounds, wet exemption |
| Estimators | `test_estimators.py` | rollout shape/seed, drift clamp + warning, early pit rejected, degradation arithmetic, missing coefficients |
| Repository save/retrieve | `test_repository_and_loading.py` | in-memory and file SQLite, filters, newest-first, persistence across instances |
| Model artifact missing | `test_repository_and_loading.py` | `ModelUnavailableError`, registry status, feature-order mismatch |
| Data adapter & schema & cleaning | `test_repository_and_loading.py` | missing file → 503 error, queries, every exclusion rule |
| ML pipeline | `test_ml_pipeline.py` | event-grouped chronological split (disjoint), sample building, degradation fit |

## Backend integration tests (`backend/tests/integration`)

| Area | Test |
|---|---|
| Health endpoint | `test_health_reports_sample_data_and_model_state` |
| Race/session/driver/lap endpoints on sample data | `test_race_browsing_endpoints`, `test_laps_endpoint_with_stints_and_pagination` |
| 404/422 errors, consistent JSON shape, no stack traces | `test_race_errors` |
| Dataset missing → 503 with setup hint | `test_no_dataset_returns_503` |
| Prediction with labelled test predictor | `test_prediction_with_test_predictor`, `test_prediction_override_and_validation` |
| Model missing → 503 (prediction, strategy, metrics) | `test_prediction_without_model_returns_503` |
| Strategy compare (neural + degradation, searched + fixed) | `test_compare_neural_with_test_predictor`, `test_compare_fixed_pit_laps_and_degradation`, `test_compare_validation_errors` |
| SQLite persistence: save → list → reopen → CSV export | `test_save_list_reopen_export` |
| Metrics endpoints | `test_metrics_endpoints_serve_artifact_files` |
| CORS restricted to configured origins | `test_cors_allows_only_configured_origin` |
| Versioned OpenAPI routes | `test_openapi_lists_versioned_routes` |
| Real trained model smoke test (optional, `-m model`) | `test_real_model.py` |

## Frontend tests (`frontend/src/test`)
- `client.test.ts` — API client: success + query building, 503 setup error with hint/request ID, 422 detail formatting, non-JSON error bodies, network failure message.
- `components.test.tsx` — `ErrorState` (setup vs generic, retry), `StintBar` proportions and accessible label, empty states, unknown compound label, time formatting.

## Manual verification checklist (performed in the browser)
| Screen | Check |
|---|---|
| Overview | status cards reflect `/health`; metrics loaded from backend; links work |
| Race explorer | selectors cascade; lap chart with excluded laps + pit markers; stint bar/table; lap table filter |
| Prediction | only eligible laps listed; result shows model version, baselines, actual, inputs |
| Strategy | compare returns ranked plans; save → URL `?run=<id>`; reopen from list; CSV export |
| Model evaluation | metrics, loss curves, scatter, per-race bars, split lists |
| Error states | backend stopped → "Cannot reach the API" with fix hint and Retry |
| Responsive | no horizontal page overflow at 375 px width on all six screens |

## Latest results
Recorded in the README "Verification" section with the exact commands and outcomes.

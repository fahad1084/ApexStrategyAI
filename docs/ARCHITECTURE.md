# Architecture

ApexStrategy AI is a **layered modular monolith** (ADR-001): one FastAPI process, one React SPA, and an offline ML pipeline. Diagrams: [`docs/uml/`](uml/) (component, deployment, sequence, class, use-case).

## 1. Layers and dependency flow

```
Presentation  frontend/src (pages → components/hooks → api client)
      │  HTTP JSON  /api/v1
API           backend/app/api (thin routers) + app/schemas (Pydantic DTOs) + api/errors.py
      │
Application   backend/app/services  RaceService · ComparisonService · PredictionService · StrategyService · MetricsService
      │                    depends on ports ▼
Domain        backend/app/domain    entities · strategy_rules · estimation (LapTimeEstimator port) · exceptions
      ▲ implements ports
Infrastructure backend/app/data (RaceDataSource port, LocalDatasetAdapter, FastF1DataAdapter, schema, cleaning)
               backend/app/ml   (feature_builder, model_loader, predictor, estimators)
               backend/app/repositories (StrategyRunRepository port, SqliteStrategyRunRepository)
Composition   backend/app/core/container.py builds the object graph; app/factory.py builds the FastAPI app
Offline ML    ml/scripts (CLI) → ml/src (dataset, features, model, train, evaluate, degradation)
```

Rules that the code follows:

- **Routers are thin.** Each route validates input via Pydantic, calls one service method and maps the result to a response schema. No business logic lives in `app/api`.
- **Services depend on ports, not implementations.** `RaceDataSource`, `LapTimePredictor`, `LapTimeEstimator` and `StrategyRunRepository` are `typing.Protocol`s. Concrete adapters are chosen only in `core/container.py`.
- **Domain is framework-free.** `strategy_rules.py` uses plain dataclasses — no FastAPI, SQLAlchemy, pandas or TensorFlow — and is unit-tested directly.
- **Errors are domain exceptions** (`NotFoundError`, `ValidationError`, `InsufficientDataError`, `DataUnavailableError`, `ModelUnavailableError`) mapped centrally to 404/400/422/503 in `api/errors.py`. Every error response has the shape `{"error": {code, message, hint?, request_id}}`; stack traces and file paths are never returned.
- **React components contain no business logic.** All calculations happen in the backend; the frontend formats and plots returned values.

## 2. Design principles and patterns (where and why)

| Principle / pattern | Where | Why it is there |
|---|---|---|
| Single Responsibility | one service per use case (`services/*.py`); `cleaning.py` only validity rules; `feature_builder.py` only features | each module has one reason to change |
| Dependency Inversion | services take Protocols in constructors; `container.py` injects concretes | tests inject `FakePredictor`, in-memory SQLite, sample data |
| Repository | `StrategyRunRepository` / `SqliteStrategyRunRepository` | strategy runs persist without the domain knowing about SQL |
| Adapter | `LocalDatasetAdapter`, `FastF1DataAdapter` behind `RaceDataSource` | app is decoupled from FastF1; offline CSV and live library share one interface |
| Strategy | `LapTimeEstimator` with `NeuralRolloutEstimator` and `DegradationModelEstimator`, selected per request | lets users compare a neural estimate with a transparent linear model; a genuine runtime choice, not decoration |
| DTO / schema validation | `app/schemas/*.py` | explicit, validated API contract and generated OpenAPI docs |
| Composition root / DI | `core/container.py`, `factory.create_app(settings, container)` | one place for wiring; app is constructible with test doubles |
| Load-once cache | `ModelRegistry` | TensorFlow model loaded once at start-up, thread-safe; failure reason exposed to `/health` |

## 3. Shared feature contract (train/serve skew prevention)

`backend/app/ml/feature_builder.py` is pure NumPy and is imported by **both** the training pipeline (`ml/src/features.py`) and the inference path. It defines `SEQ_LEN`, the ordered `STEP_FEATURES`/`CONTEXT_FEATURES`, and `FeatureScaler`. Training writes the feature order and contract version into `preprocessing.json`; `model_loader.validate_preprocessing` refuses artifacts whose order/version/length differs from the running code (503 instead of silently wrong predictions). Training code (Keras model definition, fitting, evaluation) lives only in `ml/`.

## 4. Strategy simulator

1. **Context** (`StrategyService.build_context`): base pace = median of the driver's representative laps 2–11 in the first stint of the historical race (labelled *retrospective*). No later actual lap times are used.
2. **Candidates** (`strategy_rules.generate_candidates`): all pit-lap tuples where every stint ≥ `min_stint_laps` (default 8), optional step, capped at 2,500. Fixed pit laps are validated instead.
3. **Lap estimates** (`LapTimeEstimator`, batch over all candidates):
   - *Neural*: laps 2–6 seeded with base pace; each later lap predicted by the GRU from the previous 5 simulated laps plus the plan's compound and tyre age (new set → age 1). Step changes are clamped to ±2 s and every clamp is reported as a warning.
   - *Degradation*: `base + fuel_coef·(progress − progress₀) + offset[c] + wear[c]·age − anchor`, coefficients fitted by least squares on training races (`degradation.json`); tyre age capped at the longest observed stint.
4. **Totals** (`strategy_rules.total_time`): driving time + stops × pit-loss assumption (default 22 s, user-adjustable, 0–60).
5. **Ranking** (`rank_evaluations`): ascending total time; ties → fewer stops. The output says "best among the simulated candidates under these assumptions".
6. **Rules enforced**: 1–2 stops, compounds valid, two different dry compounds in a dry plan, minimum stint lengths.

Lap 1 is excluded from all plans (identical standing start), so projected times cover laps 2–N.

## 5. Driver comparison

`GET /api/v1/drivers/compare` → `routes_comparison` (query validation only) → `ComparisonService.compare` (`app/services/comparison_service.py`). The service reuses the `RaceDataSource` port and the same representative-lap rules as the model, and is built from small pure functions that are unit-tested directly:

| Function | Responsibility |
|---|---|
| `parse_driver_codes` | 2–4 unique 3-letter codes, otherwise `ValidationError` (400) |
| `driver_statistics` | mean / median / best / sample std **over representative laps only**; counts of excluded laps, timing gaps (`missing_lap_times`) and laps never reached (`laps_not_completed`) kept separate |
| `completed_pit_laps` | in-lap immediately followed by an out-lap; cross-checked against stint changes (`pit_count_reliable`) |
| `pace_deltas` | driver − reference on the same lap, only when both laps are representative (positive = slower) |

Unknown drivers → 404 with the available codes in `hint`; unknown session → 404. The response aligns laps 1…N per driver (`null` = lap not reached), carries stints, SC/VSC laps from track status, plain-language `definitions` and data-gap `warnings`. The frontend (`DriverComparisonPage`) keeps colour assignment per driver (`utils/driverSelection.ts`) so removing a driver never repaints the others.

## 6. Data flow

```
FastF1 archive ──download_data.py──▶ data/cache (raw, gitignored) + data/interim/*.csv
                 prepare_dataset.py ─▶ data/processed/laps.csv + dataset_report.json (+ data/sample)
                 train_model.py ─────▶ ml/artifacts: model.keras, preprocessing.json, metadata.json,
                                       history.json, split.json, degradation.json, baseline_gbr.joblib
                 evaluate_model.py ──▶ ml/artifacts/metrics.json, test_predictions.csv, docs/results/*.png
Expanded (2020–2026): download_data.py --seasons 2020-2026 --out-dir data/expanded/interim (resumable, manifest)
                 → prepare_dataset.py → data/expanded/processed → train_model.py --out-dir ml/artifacts_expanded
                 → evaluate_model.py; promoted into data/processed + ml/artifacts only after validation
FastAPI ◀── reads processed CSV, artifacts; writes data/apexstrategy.db (SQLite)
```

## 7. Configuration

All settings have repository-relative defaults (`app/core/config.py`), overridable with `APEX_*` environment variables (see `.env.example`). CORS allows only the local Vite origins by default.

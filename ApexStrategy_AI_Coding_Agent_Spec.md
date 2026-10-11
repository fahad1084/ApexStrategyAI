# ApexStrategy AI — Full Project Specification for Claude Code / Codex

## 1. Your Role

Act as a senior full-stack engineer, machine learning engineer, and software architect. Build a complete, runnable semester project called **ApexStrategy AI — Formula 1 Race Strategy Simulator**.

This project is for two university subjects:
1. **Deep Learning (DL):** train and evaluate a genuine neural-network model for lap-time prediction.
2. **Software Architecture & Design (SAD):** implement a modular application, document architecture decisions and UML, apply suitable design principles/patterns, and test the system.

Team: 3–4 students. Timeline: 4–6 weeks. Target difficulty: intermediate.

Do not merely produce a static mockup, a notebook-only model, or a UI with hardcoded predictions. Deliver an end-to-end application with a working data pipeline, trained model workflow, API, strategy simulator, frontend, tests, and documentation.

## 2. Product Goal

Build a web app where a user can select an available historical Formula 1 race and driver, inspect lap/tire-stint data, predict lap time from historical context, and compare simplified one-stop and two-stop strategies.

The application is an educational simulator. It must clearly explain that results are estimates, not real team recommendations. Do not claim that it can predict safety cars, traffic, or race outcomes accurately unless those factors are explicitly modeled and validated.

## 3. Non-Negotiable Engineering Rules

- Start by inspecting the existing repository and runtime. Do not overwrite existing work blindly.
- If the repository is empty, scaffold the project as described below.
- Before substantial implementation, create `docs/IMPLEMENTATION_PLAN.md` with milestones and assumptions.
- Build incrementally. Keep the app runnable at each milestone.
- Do not invent race data, model metrics, test results, or successful commands.
- Do not return fabricated predictions when the model or dataset is missing. Return a clear, user-friendly error and document setup steps.
- The app must still support a demo using a small, explicitly identified sample dataset if external data retrieval is unavailable.
- Use official/documented FastF1 functionality where possible. Check current library APIs from installed package docs/help rather than assuming method names.
- Respect FastF1 and data-provider terms. Cache downloaded data. Explain data-source attribution and any access limitations in the README.
- Do not scrape unofficial sites if a supported package/API is available.
- Never commit API keys, secrets, local caches, private data, or huge raw datasets.
- Use deterministic seeds for training and reproducible evaluation where practical.
- Keep training code separate from production inference code.
- All user-facing charts must use real loaded or computed values, not decorative fake values.
- Use clean, readable code with type hints where reasonable and comments for non-obvious logic.
- Use sensible error messages, input validation, loading states, and empty states.
- Use a reasonable image upload/data input limit if image or file uploads are implemented. Image uploads are not required for this project.
- Prefer a modular monolith over microservices: the inference module is a separate component in code, but it can run in the same FastAPI process.

## 4. Recommended Technology Stack

### Frontend
- React
- TypeScript
- Vite
- A clean, responsive CSS system (plain CSS or a lightweight component library)
- Recharts or another maintained React charting library
- Fetch or Axios for API requests

### Backend
- Python 3.11 or a version supported by all chosen dependencies
- FastAPI
- Pydantic
- Uvicorn
- SQLAlchemy 2.x or a small repository abstraction using SQLite
- SQLite for saved strategy runs and optional prediction history
- pytest and HTTPX for API tests

### Deep Learning and data
- TensorFlow/Keras, if compatible with the current Python environment
- NumPy, pandas, scikit-learn, matplotlib
- FastF1 for historical F1 timing and telemetry data where available
- Joblib only if needed for preprocessing artifacts; save neural model in a supported Keras format

### Developer tools
- Git and GitHub
- Python virtual environment
- npm
- Optional Docker Compose only after local setup works
- No cloud account should be required for the basic demo

Before selecting dependency versions, check the actual environment and pin compatible versions in `requirements.txt` and frontend lockfile. If TensorFlow is incompatible with the current Python version, explain the issue and use a supported Python environment; do not silently replace the DL component with a non-neural model.

## 5. Functional Scope

### P0 — Required MVP
1. Health/status page or status indicator.
2. List available seasons/races/sessions from the local dataset/cache.
3. Select a race and driver that actually exist in the loaded data.
4. View lap-time history and available tire compound/stint information.
5. Predict lap time using the trained neural model.
6. Display model information and evaluation metrics, including MAE and RMSE.
7. Simulate and compare simplified one-stop vs two-stop plans.
8. Save a strategy run to SQLite and reopen it.
9. Show clear error/empty states when data is unavailable.
10. Provide a reproducible training/evaluation workflow.
11. Provide API docs via FastAPI OpenAPI/Swagger.
12. Provide architecture diagrams, tests, README, and final-report material.

### P1 — Add only after P0 works
- Compare multiple drivers on the same race.
- Export strategy comparison as CSV.
- Filter history by race and driver.
- Add a model comparison chart between baseline and neural network.
- Add a basic Docker setup if time allows.

### Explicitly out of scope for the MVP
- Live race prediction or real-time telemetry.
- Automatic safety-car forecasting.
- Predicting a full race winner/championship with unsupported accuracy claims.
- Complex multi-agent simulations.
- User registration, social features, payment features, or mobile app.
- Microservices and Kubernetes.
- Any claim that a simplified simulator replaces real F1 strategy software.

## 6. Data Source and Data Handling

Use FastF1 as the primary way to access historical F1 timing/session data where supported. Start with a small selection of completed races (for example, 2–4 races from recent seasons) to keep the project feasible. Confirm those races are available before relying on them.

Implement a `FastF1DataAdapter` behind an interface so the application is not tightly coupled to the external library. Cache downloads locally using FastF1's supported cache mechanism. Do not download all seasons by default.

Data pipeline requirements:
1. Load a chosen completed session.
2. Extract available lap-level fields such as:
   - season/year, event name, session identifier
   - driver identifier
   - lap number
   - lap time in seconds
   - stint number if available
   - tire compound if available
   - tire age/laps on tire if available
   - pit-in/pit-out indicators if available
   - available weather fields, e.g. air/track temperature and rainfall, only when present
3. Normalize field names into a documented internal schema.
4. Handle missing, invalid, duplicate, out-lap, in-lap, red-flag, and non-representative lap data carefully. Document any exclusions. Do not silently fill missing values with misleading defaults.
5. Save a compact processed dataset under a local `data/processed/` directory, but do not commit large raw timing cache files.
6. Add a small sample CSV with only the fields needed for a fallback demo if practical. Label it clearly as a sample and document its provenance.
7. The UI must display the data source, selected event/session, and data availability.

If network/data loading fails, the app should explain how to retry or use the sample data. Do not make the entire app crash.

### Proposed canonical lap schema

Use a typed/documented schema similar to:

- `season`: integer
- `event_name`: string
- `session_name`: string
- `driver_code`: string
- `lap_number`: integer
- `lap_time_seconds`: float
- `stint_number`: optional integer
- `compound`: optional string
- `tyre_life`: optional float/integer
- `pit_in`: optional boolean
- `pit_out`: optional boolean
- `air_temp`: optional float
- `track_temp`: optional float
- `rainfall`: optional boolean

Adapt the schema to the fields that are truly available. Clearly distinguish missing data from false/zero.

## 7. Deep Learning Task

### Primary task
Predict a driver's lap time in seconds from a short sequence of prior valid lap records and contextual features. This is a regression problem.

### Input features
Use only features available at prediction time. Candidate features:
- previous 3–5 valid lap times for the same driver/session
- lap number or normalized race progress
- tire compound, if available
- tire age, if available
- recent lap-time rolling mean/standard deviation
- weather values, only when present and correctly aligned
- optionally driver/session categorical encoding, if leakage is controlled

Do not use the target lap time or future information as an input. Do not accidentally use features derived from the future. Document all feature engineering.

### Models
1. **Baseline:** simple predictor such as previous-lap time or rolling mean; optionally compare with a RandomForest/GradientBoosting model for context.
2. **Deep Learning model:** a small LSTM or GRU implemented in TensorFlow/Keras using a sequence of previous laps. Keep the model appropriately small for the dataset.
3. Train only when enough usable sequences exist. If the chosen subset is too small, expand the historical data selection or clearly explain the limitation; do not fabricate training examples.
4. Add early stopping and model checkpointing where appropriate.
5. Save model and preprocessing artifacts with metadata: feature order, sequence length, units, version, training races, and timestamp.
6. Provide a `--help` CLI and sensible options for data path, output path, epochs, and seed.

### Data split and leakage prevention
- Split by whole race/session or event, not by randomly splitting individual laps from the same race.
- Prefer a chronological or event-grouped split when possible.
- Fit scalers/encoders on training data only.
- Keep the test split untouched until final evaluation.
- Use a deterministic seed.
- Clearly report when the data is too small for a reliable estimate.
- Avoid asserting that the neural model is better than the baseline unless the held-out results show that.

### Metrics and plots
Report at least:
- MAE in seconds
- RMSE in seconds
- optionally R², with explanation
- baseline vs neural model comparison
- training/validation loss curves
- actual vs predicted scatter or line plot
- error by event/driver if sample size permits

Save machine-readable metrics to `backend/artifacts/metrics.json` or a documented artifact directory and plots to `docs/results/` or `artifacts/`. The app should load the real metrics file and show an unavailable state if it does not exist. Never hardcode example metrics as real results.

### Model inference behavior
- Load the model once when the backend starts or through a safe cached loader.
- Validate feature availability and order.
- Return prediction, model version, and relevant context.
- If required model artifacts are absent, return a helpful 503 response with setup instructions.
- Never silently fall back to a fake value. A baseline predictor may be offered only if explicitly labeled as baseline.

## 8. Pit-Stop Strategy Simulator

The strategy simulator is a deterministic, transparent calculation module—not a neural network. The neural model estimates lap time; the simulator sums estimates across hypothetical stints.

### Inputs
- selected event/session and driver
- race distance or available lap count
- initial tire/compound choices when data supports them
- one-stop or two-stop plan
- assumed pit-lane time loss (clearly labeled as a user-adjustable assumption)
- optional simple tire-degradation adjustment, only if trained/validated and documented

### MVP strategy logic
1. Define candidate pit laps that respect minimum stint lengths and available race distance.
2. Split the race into stints according to each candidate plan.
3. Estimate lap times for each stint using the model and available features, with a clearly documented approach for future-lap features that are not known at decision time.
4. Add the user-specified pit-stop time loss to each stop.
5. Sum projected stint times.
6. Compare plans by projected total time and display the assumptions.
7. Do not label a plan “optimal” without qualification. Use “best among the simulated candidates under these assumptions.”
8. If tire compound, tire age, or degradation data are missing, explain that the comparison is simplified and avoid making unsupported tire-performance claims.

Important: prevent a circular or misleading prediction procedure. Do not use actual future lap times from the selected historical race as if they were known when simulating an alternative strategy. For an educational retrospective comparison, explicitly label any use of actual session context as retrospective analysis, not a live prediction. Prefer a simple documented degradation model or controlled simulation when the future context is unknown.

### Strategy output
Return:
- plan name
- pit lap(s)
- chosen compound/stint assumptions
- predicted driving time
- assumed total pit loss
- estimated total time
- assumptions/warnings
- comparison against other candidate plans

Add unit tests for pit-stop lap validation, stint lengths, pit-loss arithmetic, missing features, and comparison ordering.

## 9. Software Architecture

Use a **layered modular monolith**.

### Layers
1. **Presentation:** React pages/components and charts.
2. **API:** FastAPI routers and Pydantic request/response schemas.
3. **Application:** use cases such as `GetRaceCalendar`, `PredictLapTime`, `CompareStrategies`, `GetModelMetrics`.
4. **Domain:** race/lap/strategy entities, validation rules, strategy calculation.
5. **Infrastructure:** FastF1 adapter, file/cache data source, model loader, SQLite repository.

Keep route handlers thin. Business logic must not live inside React components or FastAPI route functions. Avoid a huge single Python file.

### Suggested backend structure

```text
backend/
  app/
    main.py
    api/
      routes_health.py
      routes_races.py
      routes_predictions.py
      routes_strategies.py
      routes_metrics.py
    schemas/
      race.py
      prediction.py
      strategy.py
      metrics.py
    domain/
      entities.py
      strategy_rules.py
      exceptions.py
    services/
      race_service.py
      prediction_service.py
      strategy_service.py
      metrics_service.py
    ml/
      model_loader.py
      feature_builder.py
      predictor.py
    repositories/
      strategy_repository.py
      sqlite_strategy_repository.py
    data/
      fastf1_adapter.py
      local_dataset_adapter.py
      schema.py
    core/
      config.py
      logging.py
  tests/
ml/
  scripts/
    download_data.py
    prepare_dataset.py
    train_model.py
    evaluate_model.py
  src/
    features.py
    dataset.py
    model.py
    train.py
    evaluate.py
  artifacts/
frontend/
  src/
    api/
    components/
    pages/
    hooks/
    types/
docs/
  uml/
  architecture-decisions/
  results/
```

Adjust the structure if there is a good reason, but preserve separation of concerns.

### Design principles and patterns
Use these meaningfully:
- **Single Responsibility Principle:** each service has one primary responsibility.
- **Dependency Inversion:** application services depend on interfaces/protocols for data and persistence.
- **Repository pattern:** strategy runs are stored/retrieved without coupling domain logic to SQLite.
- **Adapter pattern:** FastF1 and local sample data share a common interface.
- **Strategy pattern:** interchangeable strategy comparison policies or prediction implementations only if truly useful.
- **DTO/schema validation:** Pydantic models define API boundaries.
- Avoid adding patterns only for appearance. Document where each pattern is implemented and why.

### Architecture Decision Records
Create at least these short ADRs:
- ADR-001: Why a modular monolith rather than microservices.
- ADR-002: Why FastAPI and React.
- ADR-003: Why SQLite for the semester MVP.
- ADR-004: Why LSTM/GRU and how it is evaluated against a baseline.
- ADR-005: Why historical data is cached and what the app does when data is unavailable.

Each ADR should include context, decision, alternatives, consequences, and date.

## 10. API Contract

Use versioned endpoints under `/api/v1`. At minimum implement:

- `GET /api/v1/health`
- `GET /api/v1/seasons`
- `GET /api/v1/events?season=2024`
- `GET /api/v1/sessions?season=2024&event=...`
- `GET /api/v1/drivers?...`
- `GET /api/v1/laps?...`
- `POST /api/v1/predictions/lap-time`
- `POST /api/v1/strategies/compare`
- `GET /api/v1/strategies`
- `GET /api/v1/strategies/{strategy_id}`
- `GET /api/v1/model/metrics`

The exact filters can change based on actual data availability, but document the final API in the README and ensure the frontend uses it.

### API behavior
- Validate all IDs and query parameters.
- Return consistent JSON error responses.
- Use correct status codes, e.g. 400 for invalid request, 404 for unknown race/driver/run, 422 for schema validation where appropriate, and 503 for missing model/data dependency.
- Include request IDs or useful server logs if practical.
- Configure CORS only for the local/deployed frontend origins needed.
- Add pagination/limits for long histories if needed.
- Do not expose server file paths or stack traces to users.

## 11. Frontend Requirements

Create a polished, responsive motorsport analytics interface. Use a dark pit-wall/race-engineering visual style, but prioritize readability, contrast, and accessibility over decoration. Do not imitate official F1 logos or imply affiliation.

### Required screens
1. **Overview dashboard**
   - application title and short disclaimer
   - data/model status
   - selected race/session summary
   - model metrics loaded from the backend
   - links to race analysis and strategy simulator
2. **Race explorer**
   - season/event/session/driver selectors populated from the API
   - lap-time line chart
   - lap table
   - tire stint/compound view when data is available
   - clear “no data” messages
3. **Lap-time prediction**
   - choose valid driver/session/lap context
   - request prediction
   - display predicted seconds and model version
   - optionally compare against baseline
   - show limitations and input context
4. **Strategy simulator**
   - choose event/driver
   - select one-stop or two-stop candidate plan
   - configure pit-lane loss with sensible defaults clearly marked as assumptions
   - compare total projected times
   - show pit laps, stints, assumptions, and difference between plans
   - save and reopen runs
5. **Model evaluation**
   - MAE/RMSE and baseline comparison
   - training/validation curves and actual-vs-predicted plot when generated
   - show data split and races used
6. **About / methodology**
   - data source and attribution
   - model method
   - limitations
   - how to reproduce training

### UX requirements
- Show loading states while API calls run.
- Show actionable error messages.
- Avoid fake placeholder metrics or charts that appear real.
- If no artifacts exist, show setup instructions instead of invented charts.
- Keep layout responsive for laptop and mobile browser.
- Include units, especially lap time in seconds and time deltas in seconds.
- Provide legends, axis labels, tooltips, and accessible contrast.

## 12. UML and Documentation Deliverables

Create source files for diagrams in `docs/uml/` using Mermaid or PlantUML, and ensure they render correctly. Include:
1. Use-case diagram.
2. Sequence diagram for lap-time prediction.
3. Sequence diagram for strategy comparison (recommended).
4. Component diagram.
5. Deployment diagram.
6. Domain/class diagram for main entities (Race, Session, LapRecord, PredictionResult, StrategyPlan, StrategyRun).

Create:
- `README.md` with setup, data download, training, evaluation, running, tests, limitations, and troubleshooting.
- `docs/ARCHITECTURE.md` describing layers and dependency flow.
- `docs/IMPLEMENTATION_PLAN.md`.
- `docs/TEST_PLAN.md`.
- `docs/REPORT_OUTLINE.md` with a university-report structure.
- `docs/DEMO_SCRIPT.md` with a 5–7 minute demo plan.
- ADRs listed above.
- `.env.example` only if environment variables are needed; never add real secrets.

The report outline should include:
- Abstract
- Problem statement and objectives
- Scope and requirements
- Related work/background
- Dataset and preprocessing
- Model design and training
- Evaluation and discussion
- Architecture and design decisions
- UML diagrams
- Implementation
- Testing
- Limitations and future work
- Conclusion and references

## 13. Testing Requirements

### Unit tests
- feature sequence creation and ordering
- no future-target leakage in features
- input validation and missing-feature handling
- model artifact missing behavior
- strategy candidate generation
- pit-loss arithmetic
- strategy comparison sorting
- repository save/retrieve behavior

### Integration tests
- health endpoint
- race/session endpoints using local sample data
- prediction endpoint with a test predictor or available small artifact, without pretending it is a real trained model
- strategy compare endpoint
- SQLite strategy run persistence
- consistent errors when dataset/model artifacts are missing

### Frontend
- at least basic tests for API error handling and important components if practical
- manually verify each required screen and responsive layout

Tests must be runnable from documented commands. If a test requires external network access, mock or use local fixtures. Never make the standard test suite depend on downloading live race data.

## 14. Security, Reliability, and Responsible Claims

- Validate race, event, driver, lap, and strategy parameters.
- Restrict CORS to expected origins.
- Avoid logging large raw telemetry or sensitive environment data.
- No login system is required for MVP.
- Keep downloaded data and model artifacts out of Git if they are large; document how to obtain them.
- Do not imply official Formula 1 affiliation. Add a disclaimer that this is an independent educational project using historical data.
- Display uncertainty/limitations. Predicted lap times and simulated strategies are estimates.
- A model's softmax-like confidence is not relevant for this regression task; do not show fake “confidence percentages” for predicted lap times.
- Do not claim a pit plan is truly optimal in real race conditions.
- Be honest about missing data and small evaluation samples.

## 15. Suggested Milestones and Acceptance Criteria

### Milestone 1 — Repository and data foundation
- Backend and frontend scaffold run.
- Data adapter interface and local fixture exist.
- Data schema and assumptions are documented.
- Initial UML and implementation plan exist.

### Milestone 2 — DL pipeline
- Dataset preparation script runs.
- Train/validation/test split is event-grouped.
- Baseline and neural model can be trained/evaluated.
- Metrics and plots are generated from real outputs.
- Inference code loads the saved model.

### Milestone 3 — Backend
- Versioned API works with local data.
- Prediction and strategy services are separate from route handlers.
- Strategy runs persist to SQLite.
- Unit/integration tests pass.

### Milestone 4 — Frontend
- Required screens use live API data.
- Charts use actual loaded results.
- Loading, empty, and error states work.
- Strategy comparisons display assumptions.

### Milestone 5 — Finalization
- Setup from a clean clone is documented.
- Standard tests pass without external network.
- UML and ADRs match actual implementation.
- Demo script can be followed reliably.
- No fake metrics, TODO-only core features, or broken main flows remain.

## 16. Implementation Workflow for the Coding Agent

Follow this sequence and report progress clearly:

1. Inspect files, Python/Node versions, available tools, and existing code.
2. Create the implementation plan and list assumptions/risks.
3. Scaffold backend, frontend, tests, and documentation.
4. Implement the local sample-data path first so development works offline.
5. Implement FastF1 adapter and cache/download script.
6. Implement dataset preparation, leakage-safe splitting, baseline, neural model, evaluation, and artifact metadata.
7. Implement inference adapter and API.
8. Implement strategy simulator as independently testable domain logic.
9. Implement SQLite persistence.
10. Build frontend screens and connect them to actual endpoints.
11. Add UML/ADRs, unit and integration tests, and report/demo docs.
12. Run formatting/linting/tests/build where configured.
13. Fix failures; do not merely report them.
14. Provide a final summary listing:
    - what is implemented
    - exact commands to install/run/test/train
    - tests and builds actually run, with their results
    - any known limitations or incomplete features
    - where model artifacts and downloaded data are stored
    - how to demonstrate the app offline

Do not stop after creating a plan or scaffolding. Continue implementing until the MVP acceptance criteria are met or a real blocker prevents progress. If blocked, explain the exact blocker and finish other independent work.

## 17. Definition of Done

The project is ready for university demonstration when:

- The frontend starts and can communicate with the backend.
- The backend can load local sample or downloaded historical data.
- The DL pipeline can train and evaluate a genuine neural model from documented data.
- A saved model can produce a lap-time prediction using valid features.
- The strategy simulator compares candidate plans using transparent calculations and assumptions.
- Strategy runs can be saved and retrieved.
- UML, architecture decisions, tests, and report outline exist and match the implementation.
- The app gracefully handles missing data/model artifacts.
- The README provides reproducible commands for setup, data preparation, training, evaluation, running, and tests.

## 18. First Response Required from the Agent

Before coding, reply briefly with:
1. A summary of the existing repository/environment.
2. Any compatibility risks (especially Python/TensorFlow).
3. A proposed task breakdown.
4. Any critical assumptions.

Then create `docs/IMPLEMENTATION_PLAN.md` and begin implementation. Do not ask questions unless a genuine blocker prevents progress; make reasonable, documented decisions and proceed.

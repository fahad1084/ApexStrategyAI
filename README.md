# ApexStrategy AI — Formula 1 Race Strategy Simulator

An educational web app that lets you explore historical F1 lap data, predict lap times with a **GRU neural network**, and compare simplified **one-stop vs two-stop** pit strategies.

> **Disclaimer.** Independent university project (Deep Learning + Software Architecture & Design) using historical timing data. Not affiliated with Formula 1, the FIA or any team. Predicted lap times and simulated strategies are estimates — safety cars, traffic and weather changes are not modelled — and are not team recommendations.

| | |
|---|---|
| Backend | Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 / SQLite |
| Deep learning | TensorFlow 2.21 / Keras 3 (GRU), scikit-learn baselines |
| Data | FastF1 3.8 — 17 completed races (2023 + early 2024), cached locally |
| Frontend | React 19 · TypeScript · Vite · Recharts |

## Results at a glance (held-out 2024 races, 3,626 lap predictions)

| Model | MAE (s) | RMSE (s) |
|---|---|---|
| **GRU neural network** | **0.346** | **0.568** |
| Baseline: previous valid lap | 0.422 | 0.725 |
| Baseline: mean of last 3 laps | 0.448 | 0.707 |
| Gradient boosting (non-neural reference) | 0.342 | 0.539 |

The GRU beats the simple baselines on every test race but is *not* better than the gradient-boosting reference. Source: `ml/artifacts/metrics.json` (regenerate with `evaluate_model.py`). Details in [ADR-004](docs/architecture-decisions/ADR-004-gru-model.md).

---

## 1. Setup

### Requirements
- **Python 3.11–3.13.** TensorFlow has no wheels for Python 3.14. If your system Python is 3.14 (as on the development machine), install 3.12 side-by-side, e.g. with [uv](https://docs.astral.sh/uv/):
  ```bash
  python -m pip install uv
  python -m uv python install 3.12
  python -m uv venv .venv --python 3.12
  ```
  Otherwise: `python3.12 -m venv .venv`.
- **Node.js 20+** and npm (developed with Node 24.14 / npm 11.9).

### Install
From the repository root:
```bash
python -m uv pip install --python .venv/Scripts/python.exe -r requirements.txt
```
or, with the venv's own pip: `.venv/Scripts/python -m pip install -r requirements.txt` (macOS/Linux: `.venv/bin/python`).

```bash
cd frontend
npm ci
```

> Paths below use Windows-style `.venv/Scripts/python`; on macOS/Linux use `.venv/bin/python`.

## 2. Data download and preparation
The processed dataset can be rebuilt from scratch (needs network once; afterwards everything is offline):
```bash
.venv/Scripts/python ml/scripts/download_data.py      # FastF1 → data/cache (raw) + data/interim/*.csv
.venv/Scripts/python ml/scripts/prepare_dataset.py --write-sample
```
- Raw FastF1 responses are cached in `data/cache/` (gitignored, never commit).
- Output: `data/processed/laps.csv` (18,133 laps) and `data/processed/dataset_report.json` (exclusion counts).
- `--write-sample` refreshes `data/sample/sample_laps.csv` (real subset: 2023 Bahrain GP, 6 drivers).
- Custom races: `download_data.py --races 2023:Monaco:R 2024:Miami:R`. All scripts support `--help`.

Data rules and schema: [docs/DATASET.md](docs/DATASET.md).

## 3. Training and evaluation
```bash
.venv/Scripts/python ml/scripts/train_model.py --epochs 200 --seed 42
.venv/Scripts/python ml/scripts/evaluate_model.py
```
- Split: whole events, chronological — train 9 early-2023 races, validation 3 late-2023 races, test 5 races from 2024 (`--test-seasons`, `--val-events`).
- Artifacts (`ml/artifacts/`): `model.keras`, `preprocessing.json` (feature order + scaler fitted on train), `metadata.json` (version, races, timestamp, hyperparameters), `history.json`, `split.json`, `degradation.json`, `baseline_gbr.joblib`, then `metrics.json` and `test_predictions.csv` from evaluation.
- Plots: `docs/results/loss_curves.png`, `actual_vs_predicted.png`, `model_comparison.png`, `error_by_event.png`.
- Training runs on CPU in a few minutes (early stopping ended the reference run after 24 epochs at ~1 s/epoch; most of the time is sequence building and TensorFlow start-up).

## 4. Running the app
Terminal 1 — API (loads the model once at start-up, ~20–30 s):
```bash
cd backend
../.venv/Scripts/python -m uvicorn app.main:app --port 8000
```
Terminal 2 — frontend:
```bash
cd frontend
npm run dev
```
Open http://localhost:5173. Swagger/OpenAPI: http://localhost:8000/docs.

Production build of the frontend: `npm run build` (output in `frontend/dist/`, preview with `npm run preview`).

### Offline demo
Everything runs without network once `data/processed/laps.csv` and `ml/artifacts/` exist. If the processed data is missing, the API automatically serves the bundled sample (labelled **SAMPLE DATA** in the UI). Force it with:
```bash
# PowerShell:  $env:APEX_DATA_SOURCE="sample"     bash:  export APEX_DATA_SOURCE=sample
```
Configuration options: [.env.example](.env.example). No secrets are needed.

## 5. API (`/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | API, data-source and model status |
| GET | `/seasons` | seasons in the loaded dataset (+ data-source info) |
| GET | `/events?season=` | events of a season |
| GET | `/sessions?season=&event=` | sessions with lap count, weather/tyre availability |
| GET | `/drivers?season=&event=&session=` | drivers with lap / valid-lap counts |
| GET | `/laps?season=&event=&session=&driver=&limit=&offset=` | laps (validity, exclusion reason, prediction eligibility), stints, summary |
| GET | `/drivers/compare?season=&event=&session=&drivers=VER,LEC&reference=` | 2–4 drivers: aligned laps, statistics (representative laps only), stints, completed pit stops, pace delta vs reference (positive = slower), SC/VSC laps, data-gap warnings |
| GET | `/dataset/report` | processed-dataset report (per-season coverage, exclusions, missing values) |
| POST | `/predictions/lap-time` | GRU prediction + labelled baselines + retrospective actual |
| POST | `/strategies/compare` | compare plans (`save: true` persists the run) |
| GET | `/strategies` | saved runs (filters: season, event, driver; pagination) |
| GET | `/strategies/{id}` | reopen a saved run |
| GET | `/strategies/{id}/export.csv` | CSV export of a saved comparison |
| GET | `/model/metrics` | `metrics.json` + metadata + degradation coefficients |
| GET | `/model/training-history` | loss curves |
| GET | `/model/test-predictions` | sampled test predictions for plots |

Errors always look like `{"error": {"code", "message", "hint"?, "request_id"}}` with status 400 (invalid request), 404 (unknown race/driver/run), 422 (schema validation or insufficient lap context), 503 (dataset or model artifacts missing — the `hint` lists the setup commands). Every response carries an `X-Request-ID` header.

Example:
```bash
curl -X POST http://localhost:8000/api/v1/strategies/compare -H "Content-Type: application/json" -d '{"season":2024,"event_name":"Bahrain Grand Prix","driver_code":"VER","plans":[{"name":"One-stop","compounds":["MEDIUM","HARD"]},{"name":"Two-stop","compounds":["SOFT","HARD","MEDIUM"]}],"pit_loss_seconds":22}'
```

## 6. Tests and quality checks
```bash
cd backend
../.venv/Scripts/python -m pytest                     # 61 tests; add -m "not model" to skip the real-model smoke test
../.venv/Scripts/ruff check --config pyproject.toml . ../ml
cd ../frontend
npm test                                              # Vitest, 13 tests
npm run build                                         # type-check + production build
```
No test needs network access. Test inventory: [docs/TEST_PLAN.md](docs/TEST_PLAN.md).

### Verification (last run on the development machine, 2026-10-12)
| Command | Result |
|---|---|
| `pytest` (backend, incl. real-model smoke test) | 61 passed |
| `ruff check` (backend + ml) | all checks passed |
| `npm test` (frontend) | 13 passed |
| `npm run build` | succeeded |
| `download_data.py` (17 races) | 0 failures |
| `train_model.py` + `evaluate_model.py` | completed; metrics above |
| Manual browser check of all six screens incl. save/reopen/CSV and 375 px width | done |

## 7. Project structure
```
backend/app/        api/ (routers, errors) · schemas/ (DTOs) · services/ (use cases) · domain/ (entities, strategy rules, ports)
                    data/ (schema, cleaning, adapters) · ml/ (feature contract, loader, predictor, estimators)
                    repositories/ (SQLite) · core/ (config, container, logging) · factory.py · main.py
backend/tests/      unit/ · integration/
ml/scripts/         download_data · prepare_dataset · train_model · evaluate_model (CLI, --help)
ml/src/             dataset · features · model · train · evaluate · degradation
ml/artifacts/       trained model + metrics (small, committed)
frontend/src/       api/ · components/ · hooks/ · pages/ · types/ · utils/ · test/
data/               sample/ (committed) · processed/ · interim/ + cache/ (gitignored)
docs/               ARCHITECTURE · DATASET · IMPLEMENTATION_PLAN · TEST_PLAN · REPORT_OUTLINE · DEMO_SCRIPT
                    architecture-decisions/ (ADR-001…005) · uml/ (6 Mermaid diagrams) · results/ (plots)
```

## 8. Git and repository policy
The project is a local Git repository (branch `main`); no remote is configured.

```bash
git config --global user.name "Your Name"            # once per machine, if not set
git config --global user.email "you@example.com"
git status
git log --oneline
```
To publish, create an empty repository on GitHub, then `git remote add origin <url>` and `git push -u origin main` — this is deliberately left to the team.

**Tracked:** source, `requirements.txt`, `frontend/package-lock.json`, docs/UML/ADRs, `data/sample/` (small real sample), `data/processed/dataset_report.json`, small model artifacts in `ml/artifacts/` (`model.keras`, JSON metadata/metrics, `test_predictions.csv`) and plots.
**Ignored** (see `.gitignore`): `.venv/`, `node_modules/`, build output, `data/cache/` (FastF1 raw cache), `data/interim/`, `data/processed/*.csv`, `data/expanded/`, SQLite `*.db`, pickled `*.joblib` baselines (regenerated by `train_model.py`), candidate artifact folders, logs, `.env*` (except `.env.example`), editor/OS files.

A clean clone therefore runs on the bundled sample data with the committed model; run the data steps in §2 to rebuild the full dataset. `evaluate_model.py` needs `baseline_gbr.joblib`, so re-run `train_model.py` before re-evaluating.

## 9. Limitations
- No safety cars, traffic, overtaking, weather changes, damage or team orders in the simulator.
- Small dataset (17 races, one car-regulation era, mostly dry): estimates may not generalise.
- Tyre-compound effects in the degradation model are confounded by circuit and stint choice (offsets of the three dry compounds are within ~0.15 s of each other).
- The neural rollout follows recent pace closely and under-represents fuel burn over a full race; step changes are clamped (±2 s) and reported.
- Strategy "best plan" = best among simulated candidates under the stated assumptions, never truly optimal.
- No confidence percentages: this is regression; use the test MAE/RMSE as the error indication.

## 10. Troubleshooting
| Symptom | Fix |
|---|---|
| `pip install tensorflow` → "No matching distribution" | You are on Python 3.14 (or 32-bit). Use a 3.11–3.13 venv (see Setup). |
| UI: "Cannot reach the ApexStrategy API" | Start the backend; wait for "Application startup complete" (TensorFlow loads first). |
| UI: "Setup required … model artifacts missing" | Run `train_model.py` then `evaluate_model.py`, restart the API. |
| UI shows **SAMPLE DATA** | `data/processed/laps.csv` is missing — run the data steps in §2. |
| `download_data.py` fails for a race | Network or FastF1 outage; re-run later — completed sessions are skipped and cached. |
| "Model feature order does not match code" | Artifacts are from an older feature contract — retrain. |
| CORS error with a different frontend port | Set `APEX_CORS_ORIGINS='["http://localhost:PORT"]'`. |
| TensorFlow warns about GPU on Windows | Expected; CPU is sufficient for this model. |

## 11. Data source and attribution
Timing data originates from the Formula 1 live-timing archive and is accessed through the open-source [FastF1](https://docs.fastf1.dev/) package with its local cache. Data © Formula One World Championship Limited; used here for non-commercial educational purposes. Raw caches are not redistributed in this repository; the committed processed/sample CSVs are small lap-level extracts for reproducibility.

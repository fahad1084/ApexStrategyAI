# ApexStrategy AI — Formula 1 Race Strategy Simulator

[![CI](https://github.com/fahad1084/ApexStrategyAI/actions/workflows/ci.yml/badge.svg)](https://github.com/fahad1084/ApexStrategyAI/actions/workflows/ci.yml) [![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

**Live demo: [apex-strategy-ai.vercel.app](https://apex-strategy-ai.vercel.app)** (API docs at [/docs](https://apex-strategy-ai.vercel.app/docs)). The demo serves the full dataset: 148 races and 163,017 laps from 2020 to 2026.

A web app that lets you explore historical F1 lap data, compare 2–4 drivers in a race, replay a race lap by lap on the real circuit layout, predict lap times with a **GRU neural network**, simulate **pit strategies** (including a fastest-plan search and safety-car what-ifs), and look back on whole seasons: **season review**, **strategy trends** and a **circuit guide**.

> **Disclaimer.** Independent, non-commercial project using historical timing data. Not affiliated with Formula 1, the FIA or any team. Predicted lap times and simulated strategies are estimates — traffic and weather changes are not modelled, and safety cars only as an optional what-if scenario — and are not team recommendations.

| | |
|---|---|
| Backend | Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 / SQLite |
| Deep learning | TensorFlow 2.21 / Keras 3 (GRU), scikit-learn baselines; served with ONNX Runtime |
| Data | FastF1 — 148 races 2020 to 2026 round 17 (163,017 laps), cached locally · Jolpica F1 API — results 2020–2026 (all 154 races) · bacinger/f1-circuits — 32 circuit outlines |
| Frontend | React 19 · TypeScript · Vite · Recharts |

## Results at a glance (held-out 2026 races: 17 races, 13,740 lap predictions)

Trained on every completed race 2020–2024, validated on 2025, tested on the 2026 season so far (a new regulation era). Both the current and the original 17-race model were scored on **identical** test sequences.

| Model | MAE (s) | RMSE (s) |
|---|---|---|
| **GRU neural network (current, 2020–2024 data)** | **0.419** | 0.696 |
| GRU neural network (original 17-race model) | 0.427 | 0.701 |
| Gradient boosting (non-neural reference) | 0.432 | **0.696** |
| Baseline: previous valid lap | 0.496 | 0.820 |
| Baseline: mean of last 3 laps | 0.507 | 0.784 |

- More data improved the GRU by 0.008 s MAE (95 % race-level bootstrap CI −0.015 to −0.002; better on 11 of 17 races) — small but statistically supported.
- The GRU has the lowest MAE (beats gradient boosting on 16 of 17 races) but **ties gradient boosting on RMSE**; it is not "best" on every metric.
- 2026 is harder than earlier test sets (original model: 0.346 s on 2024 races vs 0.427 s on 2026).

Sources: `ml/artifacts/metrics.json`, `docs/results/expanded/model_comparison.json`. Details, leakage checks and interpretation: [ADR-004](docs/architecture-decisions/ADR-004-gru-model.md).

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
```bash
git clone https://github.com/fahad1084/ApexStrategyAI.git
cd ApexStrategyAI
```
From the repository root:
```bash
python -m uv pip install --python .venv/Scripts/python.exe -r requirements-dev.txt
```
or, with the venv's own pip: `.venv/Scripts/python -m pip install -r requirements-dev.txt` (macOS/Linux: `.venv/bin/python`).

`requirements-dev.txt` is everything (training, tests, tooling). `requirements.txt` holds only what the API needs at run time: it serves the model with ONNX Runtime, so deployments install no TensorFlow.

```bash
cd frontend
npm ci
```

> Paths below use Windows-style `.venv/Scripts/python`; on macOS/Linux use `.venv/bin/python`.

## 2. Data download and preparation
The processed dataset can be rebuilt from scratch (network needed once; afterwards everything is offline):
```bash
.venv/Scripts/python ml/scripts/download_data.py --seasons 2020-2026 --out-dir data/expanded/interim
.venv/Scripts/python ml/scripts/prepare_dataset.py --in-dir data/expanded/interim --out data/processed/laps.csv
```
- Only completed main **race** sessions from FastF1's schedule are fetched (no sprints/testing). 148 races: 2020–2025 complete, 2026 up to round 17 (Singapore).
- **F1TV account now required for new downloads.** Since October 2026 Formula 1's timing archive refuses anonymous access, so 2026 rounds 18–23 are not in the lap data. Fetching them needs an F1TV Access (or higher) subscription and FastF1 3.9+ (which adds the sign-in); the script detects the refusal and says so. Sessions already in `data/cache/` keep working without an account.
- **Resumable:** a manifest (`download_manifest.json`) records every session; re-running skips exported sessions. `--retry-failed` retries recorded failures; incomplete loads (e.g. weather or race-control messages missing after a network glitch) are rejected rather than stored.
- **Rate limits:** FastF1 allows 500 uncached API calls per hour; the script waits and retries (`--rate-limit-wait`, default 900 s) instead of stopping. A full fresh download takes several hours of mostly waiting.
- Raw FastF1 responses are cached in `data/cache/` (≈ 1 GB for 2020–2026; gitignored, never commit).
- Output: `data/processed/laps.csv` (163,017 laps, ~22 MB, gitignored) and `data/processed/dataset_report.json` (committed: per-season coverage, exclusions, missing values, schema checks).
- A gzip copy, `data/processed/laps.csv.gz` (1.8 MB), is committed, so a clean clone and the deployments have the full dataset; the API reads it whenever `laps.csv` is absent. After preparing a new dataset, refresh it:
  `.venv/Scripts/python -c "import gzip,shutil; shutil.copyfileobj(open('data/processed/laps.csv','rb'), gzip.GzipFile('data/processed/laps.csv.gz','wb',9,mtime=0))"`
- The original 17-race selection is still available: `download_data.py` without `--seasons`. `--write-sample` refreshes `data/sample/sample_laps.csv` (real subset: 2023 Bahrain GP, 6 drivers).

### Results and circuit outlines (free, no account)
```bash
.venv/Scripts/python ml/scripts/fetch_open_data.py            # default: seasons 2020-2026
.venv/Scripts/python ml/scripts/orient_circuits.py            # start/finish line + racing direction
```
- Race and sprint results, final standings and the next season's calendar from the [Jolpica F1 API](https://api.jolpi.ca/ergast/) (the community successor of Ergast) → `data/processed/results.json` (~570 KB, committed). This covers every 2026 round, including those missing from the lap data.
- Circuit outlines from [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits) (MIT licence), matched to each race by the circuit's coordinates → `data/processed/circuits.json` (~70 KB, committed).
- `orient_circuits.py` puts each outline in racing direction, starting at the start/finish line. It fits the track as driven on a lap (MultiViewer circuit API, the source FastF1 uses for track maps; rotation, scale and mirroring) onto the outline and reorders the outline's points; it stores no MultiViewer coordinates. 30 of 32 circuits are oriented (fit within ~1 % of the circuit's size, every numbered corner in order); Sepang and Madring have no MultiViewer track and stay approximate. Running it again changes nothing.
- Polite by default (1.5 s between requests) and backs off on HTTP 429. Re-run it once the next season's calendar is published; the circuit guide then follows that calendar.

Per-season coverage, rules and schema: [docs/DATASET.md](docs/DATASET.md).

## 3. Training and evaluation
```bash
.venv/Scripts/python ml/scripts/train_model.py --data data/processed/laps.csv --out-dir ml/artifacts_candidate     --train-seasons 2020 2021 2022 2023 2024 --val-seasons 2025 --test-seasons 2026 --seed 42
.venv/Scripts/python ml/scripts/evaluate_model.py --artifacts ml/artifacts_candidate --results-dir docs/results
# like-for-like: score the currently deployed model on the candidate's test races
.venv/Scripts/python ml/scripts/evaluate_model.py --artifacts ml/artifacts --split ml/artifacts_candidate/split.json     --output-dir ml/eval_current_on_candidate --results-dir docs/results/current_on_candidate
.venv/Scripts/python ml/scripts/compare_models.py --expanded ml/artifacts_candidate     --original-eval ml/eval_current_on_candidate --out docs/results/candidate_comparison.json
# after promoting a model to ml/artifacts/: export it for the API (checks ONNX = Keras outputs)
.venv/Scripts/python ml/scripts/export_onnx.py
```
- New models are trained into a separate folder and only copied to `ml/artifacts/` after the comparison supports it.
- The API serves `model.onnx` with ONNX Runtime (no TensorFlow needed to run it); `export_onnx.py` writes it from `model.keras` and fails if the two disagree by more than 1e-4. A test (`test_onnx_model_matches_keras_model`) checks the same on real laps.
- Split: whole races, chronological (train < validation < test). `compare_models.py` checks disjointness, ordering and that no test race was used in training; it exits non-zero if a leakage check fails.
- Artifacts: `model.keras` (+ `model.onnx` for serving), `preprocessing.json` (feature order + scaler fitted on train), `metadata.json` (version, races, split rule, hyperparameters), `history.json`, `split.json`, `degradation.json`, `baseline_gbr.joblib`, then `metrics.json` and `test_predictions.csv`.
- Plots: `docs/results/*.png` (current model); `docs/results/original_17race/` and `docs/results/original_on_2026/` keep the original model's metrics.
- Training on 84k sequences takes ~6 minutes on a laptop CPU (27 epochs, ~10 s/epoch, early stopping).

## 4. Running the app
Terminal 1 — API (loads the dataset and model once at start-up):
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

### With Docker
No Python or Node install needed — only Docker:
```bash
docker compose up --build
```
Open http://localhost:8080 (UI) or http://localhost:8000/docs (API). The API image contains the committed model and the full dataset (`laps.csv.gz`); saved strategy runs live in the `apex-db` volume. To point the UI at another API, rebuild the web image with `--build-arg VITE_API_BASE_URL=https://your-api/api/v1` and set `APEX_CORS_ORIGINS` on the API to the UI's address.

### Deployment
- **Vercel (UI + API on one domain, free Hobby plan).** Import the repository with the root directory left at the repository root; [vercel.json](vercel.json) does the rest. It builds the UI with `VITE_API_BASE_URL=/api/v1`, serves `frontend/dist`, and sends `/api/*`, `/docs` and `/openapi.json` to [api/index.py](api/index.py), a Python function running the FastAPI app with `requirements.txt` only (~280 MB installed, inside Vercel's 500 MB limit for Python). No CORS setup is needed because the UI and API share the domain. Vercel Web Analytics (cookieless page views) is switched on only in this build (`VITE_VERCEL_ANALYTICS=1`); Docker and local builds don't load it. Saved strategy runs live in SQLite under `/tmp` of one function instance, so they are short-lived there. With the full dataset a cold start takes about 5 s, and the circuit guide needs ~20 s the first time a new instance builds it.
- **Any Docker host.** On every push to `main`, CI publishes the tested API image (~560 MB, ~100 MB of memory at rest) to `ghcr.io/fahad1084/apexstrategy-api`. Run it with port `8000`, health check `/api/v1/health` and `APEX_CORS_ORIGINS` set to the UI's address, e.g. `["https://your-ui.example"]`; build the UI with `VITE_API_BASE_URL` pointing at it.

### Offline demo
Everything runs without network: the committed `data/processed/laps.csv.gz` and `ml/artifacts/` are all the API needs. If the processed data is missing, the API automatically serves the bundled sample (labelled **SAMPLE DATA** in the UI). Force it with:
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
| GET | `/replay?season=&event=&session=` | race replay: running order, gaps, tyres and pit flags after every lap (rebuilt from cumulative lap times), the track state (green/yellow/VSC/SC/red) per lap, and the circuit outline when available |
| GET | `/dataset/report` | processed-dataset report (per-season coverage, exclusions, missing values) |
| GET | `/season/review?season=` | champions, driver and constructor standings, every race's winner, podium and pole, and the points race (results data) |
| GET | `/trends?season=` | how a season was raced: stops per race, compound orders, first-stop timing, SC/VSC laps, tyre usage, teammate pace (lap data) |
| GET | `/circuits` | circuit guide: outline and race profile of every circuit in the data, plus the next season's calendar once published |
| POST | `/predictions/lap-time` | GRU prediction + labelled baselines + retrospective actual |
| POST | `/strategies/compare` | compare plans (`save: true` persists the run) |
| POST | `/strategies/optimise` | find the fastest plan (both strategy endpoints accept an optional `safety_car` scenario: `{start_lap, laps, pit_loss_factor}`): searches every dry compound order and pit lap for one- and two-stop plans; returns the fastest orders in the same shape as `/compare` plus the search size |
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
../.venv/Scripts/python -m pytest                     # 115 tests; add -m "not model" to skip the real-model smoke test
../.venv/Scripts/ruff check --config pyproject.toml . ../ml
cd ../frontend
npm test                                              # Vitest, 26 tests
npm run build                                         # type-check + production build
```
No test needs network access. Test inventory: [docs/TEST_PLAN.md](docs/TEST_PLAN.md).

**CI:** [GitHub Actions](.github/workflows/ci.yml) runs ruff, pytest, Vitest and the frontend build on every push and pull request, then builds both Docker images and checks that the API container answers `/health`.

### Verification (last run on the development machine, 2026-12-20)
| Command | Result |
|---|---|
| `pytest` (backend, incl. real-model smoke test) | 115 passed |
| `ruff check` (backend + ml) | all checks passed |
| `npm test` (frontend) | 26 passed |
| `npm run build` | succeeded |
| `download_data.py --seasons 2020-2026` | 148 races (to 2026 round 17); 2026 rounds 18–23 refused by the F1 timing archive without an F1TV login |
| `fetch_open_data.py` | results for all 154 races 2020–2026; 32/32 circuits matched to an outline |
| `train_model.py` + `evaluate_model.py` + `compare_models.py` | completed; metrics above; all leakage checks passed |
| Manual browser check of all screens incl. season review, trends, circuit guide, replay map and 375 px width | done |

## 7. Project structure
```
backend/app/        api/ (routers, errors) · schemas/ (DTOs) · services/ (use cases) · domain/ (entities, strategy rules, ports)
                    data/ (schema, cleaning, adapters) · ml/ (feature contract, loader, predictor, estimators)
                    repositories/ (SQLite) · core/ (config, container, logging) · factory.py · main.py
backend/tests/      unit/ · integration/
ml/scripts/         download_data · fetch_open_data · prepare_dataset · train_model · evaluate_model · compare_models (CLI, --help)
ml/src/             dataset · features · model · train · evaluate · degradation · quality · compare
ml/artifacts/       trained model + metrics (small, committed)
frontend/src/       api/ · components/ · hooks/ · pages/ · types/ · utils/ · test/
data/               sample/ (committed) · processed/ (report, results.json, circuits.json committed; CSV ignored) · expanded/ + interim/ + cache/ (gitignored)
docs/               ARCHITECTURE · DATASET · IMPLEMENTATION_PLAN · TEST_PLAN · DEMO_SCRIPT
                    architecture-decisions/ (ADR-001…005) · uml/ (7 Mermaid diagrams) · results/ (plots, model comparison)
.github/workflows/  ci.yml (lint, tests, build, Docker images)
backend/Dockerfile · frontend/Dockerfile + nginx.conf · docker-compose.yml
api/index.py · vercel.json        Vercel deployment (UI + API as a Python function)
```

## 8. Repository contents
Source code: [github.com/fahad1084/ApexStrategyAI](https://github.com/fahad1084/ApexStrategyAI) (branch `main`).

**Tracked:** source, `requirements.txt` + `requirements-dev.txt`, `frontend/package-lock.json`, docs/UML/ADRs, `data/sample/` (small real sample), `data/processed/laps.csv.gz` (full dataset, compressed), `dataset_report.json`, `results.json` and `circuits.json`, small model artifacts in `ml/artifacts/` (`model.keras` 119 KB, `model.onnx` 39 KB, JSON metadata/metrics, `test_predictions.csv` 1.2 MB) and plots/comparison reports in `docs/results/`.
**Ignored** (see `.gitignore`): `.venv/`, `node_modules/`, build output, `data/cache/` (FastF1 raw cache), `data/interim/`, `data/processed/*.csv`, `data/expanded/`, SQLite `*.db`, pickled `*.joblib` baselines (regenerated by `train_model.py`), candidate artifact folders (`ml/artifacts_*/`, `ml/eval_*/`), logs, `.env*` (except `.env.example`), editor/OS files.

A clean clone therefore runs on the full dataset (`laps.csv.gz`) with the committed model; run the data steps in §2 only to rebuild it. `evaluate_model.py` needs `baseline_gbr.joblib`, so re-run `train_model.py` before re-evaluating.

## 9. Limitations
- No traffic, overtaking, weather changes, damage or team orders in the simulator. A safety car can be added as a what-if scenario (slower laps and a cheaper stop inside the window); bunching of the field and track position are not modelled.
- Race replay rebuilds the running order from cumulative lap times (no position or GPS data). Cars move along the real circuit outline on their own lap times, from the real start/finish line in the racing direction (30 of 32 circuits), but within a lap their position is interpolated, not GPS.
- 2026 lap data stops at round 17, so the 2026 model test set, strategy trends and replay cover rounds 1–17 only; season review covers all 23 rounds from results data.
- The 2026 test set covers rounds 1–17 of a new regulation era; one partial season of a new era is limited evidence.
- The expanded model's improvement over the original is small (≈ 2 % MAE); on RMSE it ties gradient boosting.
- Tyre-compound effects in the degradation model are estimated across circuits; dry offsets differ by < 0.1 s and are only a rough guide. Wet races are included but rain is not a model feature.
- The served dataset is ~22 MB in memory; with it the API takes ~9 s to start (the ONNX model itself loads in well under a second).
- The neural rollout follows recent pace closely and under-represents fuel burn over a full race; step changes are clamped (±2 s) and reported.
- Strategy "best plan" = best among simulated candidates under the stated assumptions, never truly optimal.
- No confidence percentages: this is regression; use the test MAE/RMSE as the error indication.

## 10. Troubleshooting
| Symptom | Fix |
|---|---|
| `pip install tensorflow` → "No matching distribution" | You are on Python 3.14 (or 32-bit). Use a 3.11–3.13 venv (see Setup). |
| UI: "Cannot reach the ApexStrategy API" | Start the backend; wait for "Application startup complete". |
| UI: "Setup required … model artifacts missing" | Run `train_model.py`, `evaluate_model.py` and `export_onnx.py`, then restart the API. |
| UI shows **SAMPLE DATA** | Neither `data/processed/laps.csv` nor `laps.csv.gz` exists (or `APEX_DATA_SOURCE=sample` is set) — restore `laps.csv.gz` from Git or run the data steps in §2. |
| `download_data.py` fails with "No data for this session" | If the log ends with the F1TV message, the timing archive needs an F1TV Access account (FastF1 3.9+ sign-in). Otherwise it is a network or FastF1 outage: re-run later with `--retry-failed`; completed sessions are skipped. |
| Season review / circuit guide: "data unavailable" | Run `ml/scripts/fetch_open_data.py` (§2). |
| Circuit guide is slow right after start-up | It analyses every race once in the background (~20 s); later requests are instant. |
| "Model feature order does not match code" | Artifacts are from an older feature contract — retrain. |
| CORS error with a different frontend port | Set `APEX_CORS_ORIGINS='["http://localhost:PORT"]'`. |
| TensorFlow warns about GPU on Windows | Expected; CPU is sufficient for this model. |

## 11. Data source and attribution
Timing data originates from the Formula 1 live-timing archive and is accessed through the open-source [FastF1](https://docs.fastf1.dev/) package with its local cache. Data © Formula One World Championship Limited; used here for non-commercial purposes. Raw caches are not redistributed in this repository; the committed processed/sample CSVs are small lap-level extracts for reproducibility. Race results, standings and calendars come from the [Jolpica F1 API](https://api.jolpi.ca/ergast/). Circuit outlines come from [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits), © Tomislav Bacinger, MIT licence; their start/finish line and racing direction are fitted from the [MultiViewer](https://multiviewer.app/) circuit API.

## 12. Licence
The source code is released under the [MIT licence](LICENSE). The licence covers the code only: the timing data, results and circuit outlines described in §11 belong to their owners and keep their own terms.

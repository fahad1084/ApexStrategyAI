# ApexStrategy AI: Project Guide (A to Z)

This guide explains what the project is, how it works, and how to install, run, test and change it,
starting from an empty machine. For a shorter reference, see [README.md](README.md).

Repository: <https://github.com/fahad1084/ApexStrategyAI>

---

## Contents

1. [What this project is](#1-what-this-project-is)
2. [How it works](#2-how-it-works)
3. [Technology stack](#3-technology-stack)
4. [Repository map](#4-repository-map)
5. [Prerequisites](#5-prerequisites)
6. [Setup from scratch](#6-setup-from-scratch)
7. [Running the app](#7-running-the-app)
8. [Using each screen](#8-using-each-screen)
9. [The data pipeline](#9-the-data-pipeline)
10. [Training and evaluating the model](#10-training-and-evaluating-the-model)
11. [Testing](#11-testing)
12. [The API](#12-the-api)
13. [Configuration](#13-configuration)
14. [Software design and architecture](#14-software-design-and-architecture)
15. [Results](#15-results)
16. [Troubleshooting](#16-troubleshooting)
17. [Working with Git and GitHub](#17-working-with-git-and-github)
18. [Limitations](#18-limitations)
19. [Further documentation](#19-further-documentation)

---

## 1. What this project is

**ApexStrategy AI** is a web app for Formula 1 race strategy. It brings together two things:

| Part | What it is |
|---|---|
| **Deep learning** | A GRU (gated recurrent unit) neural network that predicts the next lap time from a driver's recent laps. It is trained on real race data and evaluated against baselines on races it never saw. |
| **Software architecture** | A layered web application with clear module boundaries, design patterns (Adapter, Strategy, Repository, Dependency Injection), architecture decision records (ADRs) and UML diagrams. |

What a user can do with it:

- **Explore** the lap times, tyre stints and pit stops of any driver in any race from 2020 to 2026.
- **Compare** 2–4 drivers in the same race.
- **Replay** a race lap by lap on the real circuit layout: running order, gaps, tyres, pit stops and safety-car laps.
- **Predict** a lap time with the GRU model and see how it compares with simple baselines and the real lap.
- **Simulate** pit strategies, search for the fastest plan, and test safety-car what-ifs.
- **Review** a whole season: champions, standings, every winner and the points race.
- **Spot trends** in how a season was raced: pit stops, tyre choices, safety cars and teammate pace.
- **Preview** every circuit: its layout, typical strategy and how often the safety car comes out.
- **Inspect** how accurate the model is on held-out races.

> **Disclaimer.** This is an independent, non-commercial project built on historical timing data. It is not affiliated
> with Formula 1, the FIA or any team. Predictions and simulated strategies are estimates, not team
> recommendations.

---

## 2. How it works

```
  FastF1 (online, once)            ml/scripts                       backend (FastAPI)          frontend (React)
 ┌────────────────────┐   ┌──────────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────┐
 │ Historical race    │──▶│ download → prepare → train → │──▶│ loads laps.csv + model    │◀─▶│ 9 screens in the │
 │ laps, weather,     │   │ evaluate                      │   │ serves /api/v1 endpoints │   │ browser          │
 │ race-control msgs  │   │ (data/processed, ml/artifacts)│   │ saves runs in SQLite     │   │                  │
 └────────────────────┘   └──────────────────────────────┘   └──────────────────────────┘   └──────────────────┘
```

1. **Collect.** `download_data.py` fetches every completed Grand Prix race from 2020 to 2026 through the
   FastF1 library and caches it locally. Only the race sessions are fetched: no practice, qualifying or
   sprints.
2. **Prepare.** `prepare_dataset.py` cleans the laps and marks each one as *representative* or *excluded*.
   Excluded laps are lap 1, pit in- and out-laps, safety-car laps, deleted laps, inaccurate laps and laps
   slower than 107 % of the driver's median.
3. **Learn.** `train_model.py` builds sequences of the previous 5 representative laps and trains the GRU to
   predict the next lap. The split is by whole race and in time order: train on 2020–2024, validate on 2025,
   test on 2026.
4. **Evaluate.** `evaluate_model.py` scores the GRU and the baselines on the test races and writes metrics and
   plots.
5. **Serve.** The FastAPI backend loads the dataset and model once at start-up and answers the frontend.
6. **Simulate.** The strategy simulator is a deterministic calculation, not a neural network. For every
   candidate pit lap it estimates every lap time, adds the pit-lane time loss and ranks the plans.

### The model in one paragraph

The input is the driver's last 5 representative laps. Each lap carries 12 features: the lap-time delta, tyre
compound (one-hot) and age, race progress, track temperature and missing-value flags. A context vector of 10
features describes the target lap: planned compound and tyre age, race progress and whether it starts a new
stint. A GRU with 32 units encodes the sequence; a dense branch encodes the context. Both are merged to
predict **the difference between the next lap and the mean of the 5 input laps**. Predicting this difference
lets one model work on circuits with 68-second laps and on circuits with 106-second laps. The model has 6,193
trainable parameters and uses Huber loss, the Adam optimiser, early stopping and seed 42. The feature code
lives in `backend/app/ml/feature_builder.py` and is shared by training and serving, so the two can never
drift apart.

---

## 3. Technology stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite, Uvicorn |
| Deep learning | TensorFlow 2.21 / Keras 3 (GRU), scikit-learn (gradient-boosting baseline), NumPy, pandas |
| Data | FastF1: 148 races (2020 to 2026 round 17), 163,017 laps, cached locally · Jolpica F1 API: results for all 154 races · bacinger/f1-circuits: 32 circuit outlines |
| Frontend | React 19, TypeScript, Vite, Recharts, React Router |
| Tests | pytest + httpx (backend), Vitest + Testing Library (frontend), ruff (lint) |

---

## 4. Repository map

```
ApexStrategyAI/
├── backend/                  FastAPI application
│   ├── app/
│   │   ├── api/              HTTP routes (thin) + error handling
│   │   ├── schemas/          request/response models (Pydantic)
│   │   ├── services/         use cases: races, comparison, replay, prediction, strategy, season review, trends, circuits, metrics
│   │   ├── domain/           entities, strategy rules, the LapTimeEstimator port
│   │   ├── data/             data-source port, local CSV adapter, FastF1 adapter, open-data adapter, cleaning
│   │   ├── ml/               feature builder, model loader, predictor, estimators
│   │   ├── repositories/     saved strategy runs (SQLite)
│   │   ├── core/             settings, dependency container, logging
│   │   ├── factory.py        builds the FastAPI app
│   │   └── main.py           entry point (uvicorn app.main:app)
│   └── tests/                unit/ and integration/ tests
├── ml/
│   ├── scripts/              command-line tools: download, fetch open data, prepare, train, evaluate, compare
│   ├── src/                  pipeline code used by the scripts
│   └── artifacts/            trained model + metrics (committed, small)
├── frontend/
│   ├── src/
│   │   ├── pages/            one file per screen
│   │   ├── components/       layout, charts, cards, logo, states
│   │   ├── api/              API client and endpoint functions
│   │   ├── hooks/            data fetching, race selection, animations
│   │   ├── styles/           design tokens (colours, fonts)
│   │   └── test/             Vitest tests
│   └── public/               favicons and app icons
├── data/
│   ├── sample/               small real sample (2023 Bahrain GP, 6 drivers), committed
│   ├── processed/            laps.csv (not committed; its 1.8 MB gzip copy laps.csv.gz is); dataset_report.json, results.json, circuits.json (committed)
│   └── cache/                FastF1 raw cache (not committed, about 1 GB)
├── docs/                     architecture, ADRs, UML, dataset, test plan, demo script
├── requirements.txt          API runtime dependencies (no TensorFlow; the model runs on ONNX Runtime)
├── requirements-dev.txt      everything for development: runtime + training + tests
├── README.md                 short reference
└── PROJECT_GUIDE.md          this file
```

---

## 5. Prerequisites

| Tool | Version | Why |
|---|---|---|
| **Python** | **3.11, 3.12 or 3.13** | TensorFlow has **no build for Python 3.14**. Developed on 3.12.15. |
| **Node.js** | 20 or newer (developed on 24) | Frontend build and dev server |
| **Git** | any recent version | Clone the repository |
| Disk space | about 3 GB | Python packages (TensorFlow is large) + node_modules; +1 GB if you download the full dataset |

Check what you have:

```bash
python --version
node --version
git --version
```

If `python --version` prints 3.14, install 3.12 next to it with **uv** (step 6.2). There is no need to
uninstall 3.14.

---

## 6. Setup from scratch

Commands below are for **Windows (Git Bash or PowerShell)**. On macOS or Linux, replace
`.venv/Scripts/python` with `.venv/bin/python`.

### 6.1 Get the code

```bash
git clone https://github.com/fahad1084/ApexStrategyAI.git
cd ApexStrategyAI
```

### 6.2 Create the Python environment

With Python 3.12 already installed:

```bash
python -m venv .venv
```

If your system Python is 3.14, use uv to install 3.12 and create the environment with it:

```bash
python -m pip install uv
python -m uv python install 3.12
python -m uv venv .venv --python 3.12
```

### 6.3 Install Python packages

```bash
python -m uv pip install --python .venv/Scripts/python.exe -r requirements-dev.txt
```

Without uv: `.venv/Scripts/python -m pip install -r requirements-dev.txt`. This takes a few minutes, mostly for
TensorFlow. (`requirements.txt` alone is enough to run the API, which serves the model with ONNX Runtime.)

Check it worked:

```bash
.venv/Scripts/python -c "import tensorflow, fastapi, fastf1; print('ok', tensorflow.__version__)"
```

### 6.4 Install frontend packages

```bash
cd frontend
npm ci
cd ..
```

### 6.5 What you have now

A fresh clone already contains:

- the **trained model** in `ml/artifacts/`, and
- a **small real sample** of race data in `data/sample/`.

So the app runs straight away on the sample (season review, trends for 2023 and the circuit guide work too,
because results and circuit outlines are committed). To get all 148 races of lap data, follow
[section 9](#9-the-data-pipeline).

---

## 7. Running the app

You need **two terminals**.

**Terminal 1: backend API**

```bash
cd backend
../.venv/Scripts/python -m uvicorn app.main:app --port 8000
```

Wait until the log says the application has started. Loading TensorFlow and the model takes 20–30 seconds.

**Terminal 2: frontend**

```bash
cd frontend
npm run dev
```

Then open **<http://localhost:5173>** in a browser.

| URL | What it is |
|---|---|
| <http://localhost:5173> | The web app |
| <http://localhost:5173/welcome> | Landing page |
| <http://localhost:8000/docs> | Interactive API documentation (Swagger) |
| <http://localhost:8000/api/v1/health> | Quick health check (JSON) |

The status pill in the top bar tells you what the app is running on:

| Pill | Meaning |
|---|---|
| **Data + model ready** | Full dataset and trained model loaded |
| **Sample data** | Running on the bundled sample (neither `data/processed/laps.csv` nor `laps.csv.gz` exists) |
| **API offline** | The backend is not running, or is on a different port |
| **Model unavailable** | Data loaded, but `ml/artifacts/` is missing or broken |

### Production build of the frontend

```bash
cd frontend
npm run build
npm run preview
```

The output goes to `frontend/dist/`.

---

## 8. Using each screen

Pick a **season, race, session and driver** in the top bar. Every screen uses that selection, and it is
remembered between visits.

Each data card carries a **provenance badge** so you always know where a number comes from:

| Badge | Meaning |
|---|---|
| **ACTUAL** (solid block) | Historical timing data |
| **PREDICTED** (dashed outline) | Output of the GRU model |
| **SIMULATED** (hatched block) | Output of the strategy simulator |

| Screen | What to do there |
|---|---|
| **Welcome** (`/welcome`) | Overview of the project and the dataset; links to the main features. Select the logo to come back here. |
| **Overview** (`/`) | Facts about the selected race, system status and the model's headline accuracy. |
| **Race explorer** (`/races`) | One driver's lap-time chart, tyre stint bar, stint summary and full lap table. Tick *Representative laps only* to hide excluded laps. |
| **Driver comparison** (`/compare`) | Choose 2–4 driver chips. See lap-time progression, statistics, stints and the pace gap to a reference driver. The selection is kept in the URL, so you can share it. |
| **Race replay** (`/replay`) | Watch the race lap by lap: press **Play** (0.5–4 laps per second) or drag the lap slider. The real circuit outline (or a schematic if none is available) places every car by its gap to the leader; the running-order table shows gaps, intervals, tyres, last lap and pit stops; the lap axis marks yellow, VSC, safety-car and red-flag laps above every driver's stint bar. The selected driver is highlighted. |
| **Lap-time prediction** (`/predict`) | Choose a target lap; optionally override the tyre compound or age. Select **Predict lap time** to see the GRU prediction, its error against the real lap, the baselines and the 5 input laps. |
| **Strategy simulator** (`/strategy`) | Set up 2–4 plans (stops, compounds, optional pit laps; leave pit laps blank to search all). Set the pit-loss assumption and estimator. Select **Compare strategies**. **Find fastest plan** searches every dry compound order and pit lap (one- and two-stop) under the same assumptions, shows the 5 fastest, and **Add to my plans** copies the winner into the editor. Tick **Add a safety-car period** to test a what-if: choose the start lap and length, and how much of the pit loss a stop under the safety car still costs. **Simulate & save run** stores the result; saved runs can be reopened or exported as CSV. |
| **Season review** (`/season`) | The season chosen in the top bar: drivers' and constructors' champions, full standings (points, wins, podiums, poles, DNFs), the points race for the top four, and every race's winner, podium and polesitter. Covers every round, even where lap data is missing. |
| **Strategy trends** (`/trends`) | How the chosen season was raced, from the lap data: pit stops per race (1 / 2 / 3+), the most common compound order and first-stop timing for each race, safety-car and VSC laps, tyre usage, and teammate pace head-to-heads. |
| **Circuit guide** (`/circuits`) | Every circuit raced since 2020 with its real layout, typical strategy, average stops, one-stop share, first-stop timing and how often a safety car or VSC came out. Search by name, city or country. Follows the next season's calendar once it is published. |
| **Model evaluation** (`/model`) | Test-set metrics, predicted-vs-actual scatter, loss curves, error by model, race and compound, data split and dataset coverage. |
| **About** (`/about`) | Data source, cleaning rules, model and simulator method, limitations. |

### Five-minute demo path

1. Open **Welcome**, then **Overview** with *2026 Australian Grand Prix* selected.
2. **Race explorer**: show one driver's stints and the lap chart.
3. **Driver comparison**: add a second driver and show the pace gap. Then **Race replay**: press Play and watch the order change through the pit stops.
4. **Lap-time prediction**: predict a mid-race lap and compare it with the actual lap and the baselines.
5. **Strategy simulator**: compare one-stop vs two-stop, then select **Find fastest plan**, add the winner and compare again. Move the pit-loss slider and repeat to see the answer change.
6. **Season review** and **Circuit guide**: the 2026 title fight, then the layout and typical strategy of next season's tracks.
7. **Model evaluation**: show MAE and RMSE against the baselines on unseen 2026 races.

A fuller script is in [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

---

## 9. The data pipeline

Only needed if you want the **full dataset** instead of the sample. It needs internet once; after that,
everything runs offline.

```bash
.venv/Scripts/python ml/scripts/download_data.py --seasons 2020-2026 --out-dir data/expanded/interim
.venv/Scripts/python ml/scripts/prepare_dataset.py --in-dir data/expanded/interim --out data/processed/laps.csv
```

| Fact | Detail |
|---|---|
| What is fetched | Every completed Grand Prix **race** session from 2020 to 2026: 148 races, 2026 up to round 17 (Singapore) |
| F1TV login | Since October 2026 Formula 1's timing archive refuses anonymous access, so 2026 rounds 18–23 could not be downloaded. Fetching them needs an F1TV Access (or higher) subscription and FastF1 3.9+, which adds the sign-in. The script detects the refusal and prints this explanation. Races already in `data/cache/` keep working without an account. |
| Time | Several hours, mostly waiting: FastF1 allows 500 uncached API calls per hour, and the script pauses and resumes by itself |
| Resumable | A manifest records each session, so re-running skips finished races. Add `--retry-failed` to retry failures. |
| Raw cache | `data/cache/`, about 1 GB, never committed |
| Output | `data/processed/laps.csv` (163,017 laps, about 22 MB; the committed `laps.csv.gz` is a 1.8 MB compressed copy) and `data/processed/dataset_report.json` (per-season coverage) |

### Results and circuit outlines (free, no account)

```bash
.venv/Scripts/python ml/scripts/fetch_open_data.py
.venv/Scripts/python ml/scripts/orient_circuits.py
```

| Fact | Detail |
|---|---|
| Results | Race and sprint results, final standings and the next season's calendar from the [Jolpica F1 API](https://api.jolpi.ca/ergast/), for 2020–2026 (all 154 races) → `data/processed/results.json` |
| Circuits | Outlines from [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits) (MIT licence), matched to each race by location → `data/processed/circuits.json`. `orient_circuits.py` then starts each outline at the start/finish line and puts it in racing direction, fitted from the MultiViewer circuit API (30 of 32 circuits) |
| Time | A few minutes; it waits 1.5 s between requests and backs off if rate-limited |
| When to re-run | When the next season's calendar is published, or to refresh results |

Both files are small and committed, so a fresh clone has them already.

Every script explains its options:

```bash
.venv/Scripts/python ml/scripts/download_data.py --help
```

Restart the backend after `laps.csv` appears. The pill should change from **Sample data** to
**Data + model ready**.

---

## 10. Training and evaluating the model

The committed model in `ml/artifacts/` is ready to use; retraining is optional. New models are trained into
a **separate folder** and only copied over the deployed one if the comparison shows they are better.

```bash
# 1. Train a candidate (about 6 minutes on a laptop CPU)
.venv/Scripts/python ml/scripts/train_model.py --data data/processed/laps.csv --out-dir ml/artifacts_candidate --train-seasons 2020 2021 2022 2023 2024 --val-seasons 2025 --test-seasons 2026 --seed 42

# 2. Evaluate it on the test races (metrics.json + plots)
.venv/Scripts/python ml/scripts/evaluate_model.py --artifacts ml/artifacts_candidate --results-dir docs/results

# 3. Score the currently deployed model on the same test races
.venv/Scripts/python ml/scripts/evaluate_model.py --artifacts ml/artifacts --split ml/artifacts_candidate/split.json --output-dir ml/eval_current_on_candidate --results-dir docs/results/current_on_candidate

# 4. Compare the two; this also runs the data-leakage checks
.venv/Scripts/python ml/scripts/compare_models.py --expanded ml/artifacts_candidate --original-eval ml/eval_current_on_candidate --out docs/results/candidate_comparison.json

# 5. After copying a better model into ml/artifacts/, export it for the API
.venv/Scripts/python ml/scripts/export_onnx.py
```

The API serves `model.onnx` with ONNX Runtime, so running it needs no TensorFlow. `export_onnx.py` writes the
ONNX file from `model.keras` and stops with an error if their outputs differ by more than 1e-4.

`compare_models.py` checks that no race appears in two splits, that the splits are in time order and that no
test race was used in training. It exits with an error if any check fails.

Files in a model folder:

| File | Contents |
|---|---|
| `model.keras` | The trained network |
| `model.onnx` | The same network exported for serving (written by `export_onnx.py`) |
| `preprocessing.json` | Feature order and the scaler fitted on training data |
| `metadata.json` | Version, races per split, hyperparameters |
| `history.json` | Loss per epoch |
| `metrics.json` | Test and validation scores (written by `evaluate_model.py`) |
| `test_predictions.csv` | Every test prediction |
| `degradation.json` | Linear tyre and fuel model used by the simulator |
| `baseline_gbr.joblib` | Gradient-boosting baseline (not committed; recreated by training) |

---

## 11. Testing

### Backend

```bash
cd backend
../.venv/Scripts/python -m pytest
```

This runs 115 tests: unit tests for strategy rules, feature building, estimators and the ML pipeline, plus
integration tests for every API endpoint. One test loads the real model; skip it for a faster run:

```bash
../.venv/Scripts/python -m pytest -m "not model"
```

Lint check:

```bash
../.venv/Scripts/ruff check --config pyproject.toml . ../ml
```

### Frontend

```bash
cd frontend
npm test
```

```bash
npm run build
```

`npm test` runs 26 Vitest tests (API client, components, driver comparison, race replay, the strategy optimiser and safety car, season review, strategy trends and the circuit guide). `npm run build`
type-checks and builds.

No test needs internet access. The full test inventory is in [docs/TEST_PLAN.md](docs/TEST_PLAN.md).

### Manual check

With both servers running, open each screen and check that it shows data and no error panel. Then run one
prediction and one strategy comparison. Also try the browser at phone width: no screen should scroll
sideways.

---

## 12. The API

Base URL: `http://localhost:8000/api/v1`. Try every endpoint at <http://localhost:8000/docs>.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | API, data and model status |
| GET | `/seasons` | Seasons in the dataset |
| GET | `/events?season=` | Races in a season |
| GET | `/sessions?season=&event=` | Sessions with lap count and data availability |
| GET | `/drivers?season=&event=&session=` | Drivers with lap counts |
| GET | `/laps?season=&event=&session=&driver=` | Laps, stints and summary for one driver |
| GET | `/drivers/compare?...&drivers=VER,LEC&reference=` | 2–4 driver comparison |
| GET | `/replay?season=&event=&session=` | Running order, gaps, tyres and track state after every lap |
| GET | `/dataset/report` | Dataset coverage report |
| GET | `/season/review?season=` | Champions, standings, winners and the points race |
| GET | `/trends?season=` | Stops, compound orders, SC/VSC laps, tyre usage and teammate pace |
| GET | `/circuits` | Circuit guide and the next season's calendar |
| POST | `/predictions/lap-time` | GRU prediction + baselines + actual lap |
| POST | `/strategies/compare` | Compare strategy plans (`"save": true` stores the run) |
| POST | `/strategies/optimise` | Find the fastest plan: every dry compound order x every pit lap (one- and two-stop) |
| | *both strategy endpoints* | Optional `"safety_car": {"start_lap", "laps", "pit_loss_factor"}` what-if scenario |
| GET | `/strategies` | List saved runs |
| GET | `/strategies/{id}` | Reopen a saved run |
| GET | `/strategies/{id}/export.csv` | Export a saved run as CSV |
| GET | `/model/metrics` | Evaluation metrics and model metadata |
| GET | `/model/training-history` | Loss curves |
| GET | `/model/test-predictions` | Sample of test predictions |

Example request:

```bash
curl -X POST http://localhost:8000/api/v1/strategies/compare -H "Content-Type: application/json" -d '{"season":2024,"event_name":"Bahrain Grand Prix","driver_code":"VER","plans":[{"name":"One-stop","compounds":["MEDIUM","HARD"]},{"name":"Two-stop","compounds":["SOFT","HARD","MEDIUM"]}],"pit_loss_seconds":22}'
```

Errors always have the same shape: `{"error": {"code", "message", "hint", "request_id"}}`.

| Status | Meaning |
|---|---|
| 400 | Invalid request |
| 404 | Unknown race, driver or run |
| 422 | Validation failed, or not enough laps for a prediction |
| 503 | Data or model missing; the `hint` field says which setup command to run |

---

## 13. Configuration

The app works with **no configuration and no secrets**. To change defaults, copy `.env.example` to
`backend/.env` and edit it.

| Variable | Default | Meaning |
|---|---|---|
| `APEX_DATA_SOURCE` | `auto` | `auto` uses full data if present, otherwise the sample; `processed` or `sample` forces one |
| `APEX_PROCESSED_DATA_PATH` | `../data/processed/laps.csv` | Full dataset location |
| `APEX_SAMPLE_DATA_PATH` | `../data/sample/sample_laps.csv` | Sample location |
| `APEX_ARTIFACTS_DIR` | `../ml/artifacts` | Model folder |
| `APEX_DATABASE_URL` | `sqlite:///../data/apexstrategy.db` | Where saved runs are stored |
| `APEX_CORS_ORIGINS` | `["http://localhost:5173"]` | Frontend origins allowed to call the API |
| `VITE_API_BASE_URL` (in `frontend/.env.local`) | `http://localhost:8000/api/v1` | API address used by the frontend |

To force the sample in one terminal session:

```bash
export APEX_DATA_SOURCE=sample
```

In PowerShell: `$env:APEX_DATA_SOURCE="sample"`.

---

## 14. Software design and architecture

**Style: layered modular monolith** ([ADR-001](docs/architecture-decisions/ADR-001-modular-monolith.md)).
One deployable backend with strict layers:

```
api (routes) → services (use cases) → domain (rules, ports) ← data / ml / repositories (adapters)
```

Routes stay thin, services hold the use cases, and the domain does not depend on FastAPI, pandas or
TensorFlow.

### Design patterns used

| Pattern | Where | Why |
|---|---|---|
| **Adapter** | `data/source.py` (`RaceDataSource`) with `local_dataset_adapter.py` and `fastf1_adapter.py` | Swap the data source without touching services |
| **Strategy** | `domain/estimation.py` (`LapTimeEstimator`) with `NeuralRolloutEstimator` and `DegradationModelEstimator` | The simulator can use the GRU or a transparent linear model |
| **Repository** | `repositories/strategy_repository.py` with a SQLite implementation | Persistence is hidden behind an interface |
| **Dependency Injection / Composition Root** | `core/container.py` | All objects are wired in one place; tests inject fakes |
| **Factory** | `factory.py` | Builds the FastAPI app with its settings |
| **DTO** | `schemas/` (Pydantic models) | Validated request and response contracts |

### Key decisions

| ADR | Decision |
|---|---|
| [ADR-001](docs/architecture-decisions/ADR-001-modular-monolith.md) | Layered modular monolith instead of microservices |
| [ADR-002](docs/architecture-decisions/ADR-002-fastapi-react.md) | FastAPI backend and React + TypeScript frontend |
| [ADR-003](docs/architecture-decisions/ADR-003-sqlite.md) | SQLite (via SQLAlchemy) for saved strategy runs |
| [ADR-004](docs/architecture-decisions/ADR-004-gru-model.md) | Small GRU model, evaluated against baselines on held-out races |
| [ADR-005](docs/architecture-decisions/ADR-005-cached-data.md) | Cache data locally; degrade gracefully when data or the model is missing |

### UML diagrams ([docs/uml/](docs/uml/))

These are Mermaid diagrams; GitHub renders them directly:

- use case
- prediction sequence
- strategy sequence
- component
- deployment
- domain class
- driver-comparison sequence

---

## 15. Results

Scores on the **held-out 2026 races** (rounds 1–17, the lap data available): 13,740 lap predictions the model never saw.

| Model | MAE (s) | RMSE (s) |
|---|---|---|
| **GRU neural network** | **0.419** | 0.696 |
| Gradient boosting (non-neural reference) | 0.432 | 0.696 |
| Baseline: previous valid lap | 0.496 | 0.820 |
| Baseline: mean of last 3 laps | 0.507 | 0.784 |

- On a typical lap, the GRU's prediction is off by about 0.42 seconds.
- It has the lowest MAE, beating gradient boosting on 16 of 17 races, but **ties** gradient boosting on RMSE.
- Training on the full 2020–2024 data improved MAE by 0.008 s over the earlier 17-race model. That gain is
  small but statistically supported.

Sources: `ml/artifacts/metrics.json` and `docs/results/`. The full discussion is in
[ADR-004](docs/architecture-decisions/ADR-004-gru-model.md).

---

## 16. Troubleshooting

| Problem | Cause and fix |
|---|---|
| `No matching distribution found for tensorflow` | Your Python is 3.14. Install 3.12 with uv (section 6.2). |
| `No Python at '...\uv\python\cpython-3.12...'` when starting the backend | The uv-managed Python the venv was built on was deleted. Run `python -m uv python install 3.12` to put it back. If that fails, recreate `.venv` (sections 6.2 and 6.3). |
| Top bar shows **API offline** | The backend isn't running or failed to start. Check terminal 1, and check that port 8000 is free. |
| Top bar shows **Sample data** | Neither `data/processed/laps.csv` nor `laps.csv.gz` exists. Restore `laps.csv.gz` from Git or run the data pipeline (section 9). |
| Error panel says **Setup required** (503) | Model artifacts are missing. Check `ml/artifacts/model.onnx` (or `model.keras`) exists, or retrain (section 10). |
| Backend takes several seconds to start | Normal: the dataset and the model load once at start-up. |
| Download fails with "No data for this session" and an F1TV message | Formula 1 now requires an F1TV Access account for its timing archive. Upgrade to FastF1 3.9+, sign in, and re-run with `--retry-failed`. |
| Season review or circuit guide says data is unavailable | Run `ml/scripts/fetch_open_data.py` (section 9). |
| Circuit guide is slow right after start-up | The API analyses every race once in the background (~20 s); after that it is instant. |
| Download stops with rate-limit messages | Normal: FastF1 allows 500 calls per hour. The script waits and continues; just leave it running. |
| Frontend can't reach the API on another port | Set `VITE_API_BASE_URL` in `frontend/.env.local` and `APEX_CORS_ORIGINS` in `backend/.env`. |
| `npm ci` fails | Use Node 20 or newer, and delete `frontend/node_modules` before retrying. |
| `evaluate_model.py` complains about `baseline_gbr.joblib` | It isn't committed. Run `train_model.py` first. |

---

## 17. Working with Git and GitHub

The project lives at <https://github.com/fahad1084/ApexStrategyAI> on branch `main`.

Daily workflow:

```bash
git pull
git checkout -b my-change
git add -A
git commit -m "describe the change"
git push -u origin my-change
```

Then open a pull request on GitHub, or merge into `main` locally and push.

**What is committed:** source code, docs, `requirements.txt`, `requirements-dev.txt`, `frontend/package-lock.json`, the small sample
data, the full dataset compressed (`data/processed/laps.csv.gz`), the dataset report, the trained model and metrics, and the result plots.

**What is not committed** (see `.gitignore`):

- `.venv/` and `node_modules/`
- the FastF1 cache and the uncompressed `data/processed/laps.csv`
- the SQLite database
- candidate model folders
- `.env` files
- `.claude/`

---

## 18. Limitations

- The simulator ignores traffic, overtaking, weather changes, damage and team orders. A safety car is only an optional what-if scenario: its laps run 40 % slower and a stop inside it costs less, but the field bunching up and track position are not modelled.
- Race replay rebuilds the order from cumulative lap times (there is no position or GPS data) and fills the 1.8 % of missing lap times with the field median. Cars move along the real circuit outline on their own lap times, from the real start/finish line in the racing direction (30 of 32 circuits), but within a lap their position is interpolated, not GPS.
- 2026 lap data stops at round 17 (F1TV login required for later rounds), so trends, replay and the model's test set cover rounds 1–17; the season review covers all 23 rounds from results data.
- "Best plan" means best among the simulated candidates under the stated assumptions, never truly optimal.
- 2026 is a new regulation era and the test set covers 17 of its 23 races, so the results are limited evidence.
- Tyre-compound effects are estimated across circuits and are only a rough guide.
- Rain is not a model feature.
- When the GRU predicts a whole race lap by lap, it under-represents fuel burn. Per-lap jumps are clamped
  to ±2 s and reported.
- No confidence percentages are shown. This is a regression task, so MAE and RMSE are the honest error
  measure.

---

## 19. Further documentation

| Document | Contents |
|---|---|
| [README.md](README.md) | Short reference: setup, commands, API, results |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture in detail |
| [docs/DATASET.md](docs/DATASET.md) | Dataset rules, schema and per-season coverage |
| [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) | Milestones, decisions and outcome log |
| [docs/TEST_PLAN.md](docs/TEST_PLAN.md) | Test inventory |
| [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | Step-by-step demo |
| [docs/architecture-decisions/](docs/architecture-decisions/) | ADR-001 to ADR-005 |
| [docs/uml/](docs/uml/) | Seven UML diagrams |

# ApexStrategy AI — Formula 1 Race Strategy Simulator

An educational web app that lets you explore historical F1 lap data, compare 2–4 drivers in a race, predict lap times with a **GRU neural network**, and compare simplified **one-stop vs two-stop** pit strategies.

> **Disclaimer.** Independent university project (Deep Learning + Software Architecture & Design) using historical timing data. Not affiliated with Formula 1, the FIA or any team. Predicted lap times and simulated strategies are estimates — traffic and weather changes are not modelled, and safety cars only as an optional what-if scenario — and are not team recommendations.

| | |
|---|---|
| Backend | Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 / SQLite |
| Deep learning | TensorFlow 2.21 / Keras 3 (GRU), scikit-learn baselines |
| Data | FastF1 3.8 — all 148 completed races 2020–2026 (163,017 laps), cached locally |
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
The processed dataset can be rebuilt from scratch (network needed once; afterwards everything is offline):
```bash
.venv/Scripts/python ml/scripts/download_data.py --seasons 2020-2026 --out-dir data/expanded/interim
.venv/Scripts/python ml/scripts/prepare_dataset.py --in-dir data/expanded/interim --out data/processed/laps.csv
```
- Only completed main **race** sessions from FastF1's schedule are fetched (no sprints/testing). 148 races as of 2026-10-12.
- **Resumable:** a manifest (`download_manifest.json`) records every session; re-running skips exported sessions. `--retry-failed` retries recorded failures; incomplete loads (e.g. weather or race-control messages missing after a network glitch) are rejected rather than stored.
- **Rate limits:** FastF1 allows 500 uncached API calls per hour; the script waits and retries (`--rate-limit-wait`, default 900 s) instead of stopping. A full fresh download takes several hours of mostly waiting.
- Raw FastF1 responses are cached in `data/cache/` (≈ 1 GB for 2020–2026; gitignored, never commit).
- Output: `data/processed/laps.csv` (163,017 laps, ~22 MB, gitignored) and `data/processed/dataset_report.json` (committed: per-season coverage, exclusions, missing values, schema checks).
- The original 17-race selection is still available: `download_data.py` without `--seasons`. `--write-sample` refreshes `data/sample/sample_laps.csv` (real subset: 2023 Bahrain GP, 6 drivers).

Per-season coverage, rules and schema: [docs/DATASET.md](docs/DATASET.md).

## 3. Training and evaluation
```bash
.venv/Scripts/python ml/scripts/train_model.py --data data/processed/laps.csv --out-dir ml/artifacts_candidate     --train-seasons 2020 2021 2022 2023 2024 --val-seasons 2025 --test-seasons 2026 --seed 42
.venv/Scripts/python ml/scripts/evaluate_model.py --artifacts ml/artifacts_candidate --results-dir docs/results
# like-for-like: score the currently deployed model on the candidate's test races
.venv/Scripts/python ml/scripts/evaluate_model.py --artifacts ml/artifacts --split ml/artifacts_candidate/split.json     --output-dir ml/eval_current_on_candidate --results-dir docs/results/current_on_candidate
.venv/Scripts/python ml/scripts/compare_models.py --expanded ml/artifacts_candidate     --original-eval ml/eval_current_on_candidate --out docs/results/candidate_comparison.json
```
- New models are trained into a separate folder and only copied to `ml/artifacts/` after the comparison supports it.
- Split: whole races, chronological (train < validation < test). `compare_models.py` checks disjointness, ordering and that no test race was used in training; it exits non-zero if a leakage check fails.
- Artifacts: `model.keras`, `preprocessing.json` (feature order + scaler fitted on train), `metadata.json` (version, races, split rule, hyperparameters), `history.json`, `split.json`, `degradation.json`, `baseline_gbr.joblib`, then `metrics.json` and `test_predictions.csv`.
- Plots: `docs/results/*.png` (current model); `docs/results/original_17race/` and `docs/results/original_on_2026/` keep the original model's plots.
- Training on 84k sequences takes ~6 minutes on a laptop CPU (27 epochs, ~10 s/epoch, early stopping).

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
| GET | `/replay?season=&event=&session=` | race replay: running order, gaps, tyres and pit flags after every lap (rebuilt from cumulative lap times) and the track state (green/yellow/VSC/SC/red) per lap |
| GET | `/dataset/report` | processed-dataset report (per-season coverage, exclusions, missing values) |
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
../.venv/Scripts/python -m pytest                     # 106 tests; add -m "not model" to skip the real-model smoke test
../.venv/Scripts/ruff check --config pyproject.toml . ../ml
cd ../frontend
npm test                                              # Vitest, 23 tests
npm run build                                         # type-check + production build
```
No test needs network access. Test inventory: [docs/TEST_PLAN.md](docs/TEST_PLAN.md).

### Verification (last run on the development machine, 2026-10-12)
| Command | Result |
|---|---|
| `pytest` (backend, incl. real-model smoke test) | 106 passed |
| `ruff check` (backend + ml) | all checks passed |
| `npm test` (frontend) | 23 passed |
| `npm run build` | succeeded |
| `download_data.py --seasons 2020-2026` | 148/148 races; 3 transient network failures recovered with `--retry-failed`; 0 final failures |
| `train_model.py` + `evaluate_model.py` + `compare_models.py` | completed; metrics above; all leakage checks passed |
| Manual browser check of all screens incl. driver comparison, save/reopen/CSV and 375 px width | done |

## 7. Project structure
```
backend/app/        api/ (routers, errors) · schemas/ (DTOs) · services/ (use cases) · domain/ (entities, strategy rules, ports)
                    data/ (schema, cleaning, adapters) · ml/ (feature contract, loader, predictor, estimators)
                    repositories/ (SQLite) · core/ (config, container, logging) · factory.py · main.py
backend/tests/      unit/ · integration/
ml/scripts/         download_data · prepare_dataset · train_model · evaluate_model · compare_models (CLI, --help)
ml/src/             dataset · features · model · train · evaluate · degradation · quality · compare
ml/artifacts/       trained model + metrics (small, committed)
frontend/src/       api/ · components/ · hooks/ · pages/ · types/ · utils/ · test/
data/               sample/ (committed) · processed/ (report committed, CSV ignored) · expanded/ + interim/ + cache/ (gitignored)
docs/               ARCHITECTURE · DATASET · IMPLEMENTATION_PLAN · TEST_PLAN · REPORT_OUTLINE · DEMO_SCRIPT
                    architecture-decisions/ (ADR-001…005) · uml/ (7 Mermaid diagrams) · results/ (plots, model comparison)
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

**Tracked:** source, `requirements.txt`, `frontend/package-lock.json`, docs/UML/ADRs, `data/sample/` (small real sample), `data/processed/dataset_report.json`, small model artifacts in `ml/artifacts/` (`model.keras` 119 KB, JSON metadata/metrics, `test_predictions.csv` 1.2 MB) and plots/comparison reports in `docs/results/`.
**Ignored** (see `.gitignore`): `.venv/`, `node_modules/`, build output, `data/cache/` (FastF1 raw cache), `data/interim/`, `data/processed/*.csv`, `data/expanded/`, SQLite `*.db`, pickled `*.joblib` baselines (regenerated by `train_model.py`), candidate artifact folders (`ml/artifacts_*/`, `ml/eval_*/`), logs, `.env*` (except `.env.example`), editor/OS files.

A clean clone therefore runs on the bundled sample data with the committed model; run the data steps in §2 to rebuild the full dataset. `evaluate_model.py` needs `baseline_gbr.joblib`, so re-run `train_model.py` before re-evaluating.

## 9. Limitations
- No traffic, overtaking, weather changes, damage or team orders in the simulator. A safety car can be added as a what-if scenario (slower laps and a cheaper stop inside the window); bunching of the field and track position are not modelled.
- Race replay rebuilds the running order from cumulative lap times (no position or GPS data) and shows a schematic track, not the real circuit layout.
- The 2026 test set covers only the 17 races run so far in a new regulation era; one season of a new era is limited evidence, and results may shift as the season completes.
- The expanded model's improvement over the original is small (≈ 2 % MAE); on RMSE it ties gradient boosting.
- Tyre-compound effects in the degradation model are estimated across circuits; dry offsets differ by < 0.1 s and are only a rough guide. Wet races are included but rain is not a model feature.
- The served dataset is ~22 MB in memory; API start-up takes ~9 s plus TensorFlow model loading.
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

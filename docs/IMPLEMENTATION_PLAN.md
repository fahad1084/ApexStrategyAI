# ApexStrategy AI — Implementation Plan

_Created: 2026-10-12. Living document — updated as milestones complete._

## 1. Environment findings (inspected before coding)

| Item | Finding | Consequence |
|---|---|---|
| Repository | Contained only `ApexStrategy_AI_Coding_Agent_Spec.md`; not a git repository | Full scaffold required; nothing to preserve except the spec |
| System Python | 3.14.4 only | **TensorFlow publishes no wheel for 3.14** (`pip index versions tensorflow` → "No matching distribution") |
| Resolution | Provisioned CPython 3.12.15 via `uv python install 3.12` (user-scoped) and created project venv `.venv` | TensorFlow 2.21.0 + Keras 3.15.1 install and import correctly. The DL component stays a genuine TF/Keras network |
| Node / npm | 24.14.0 / 11.9.0 | Vite + React + TypeScript frontend |
| FastF1 | 3.8.3; network access verified by loading 2023 Bahrain GP race (1056 laps, weather present) | Real historical data is used; sample CSV is extracted from that real data |

## 2. Key decisions and assumptions

1. **Data subset.** ~17 completed, mostly dry Grands Prix (2023 + early 2024) — enough sequences for an event-grouped split while keeping downloads small (laps + weather + race-control messages only, no telemetry).
2. **Chronological, event-grouped split.** Train = early 2023 races, validation = late 2023 races, test = 2024 races. No race contributes laps to more than one split.
3. **Lap validity.** Model inputs/targets use only "representative" laps: lap time present, not lap 1, not pit-in/pit-out, green-flag only (no SC/VSC/red-flag track status), not deleted, FastF1 `IsAccurate`, and within 107 % of the driver's session median. Exclusion counts are written to the processed dataset report.
4. **Track-agnostic target.** The network predicts the *delta* between the next lap and the mean of the previous 5 valid laps; the absolute prediction is `reference + delta`. This lets one model serve circuits with 68 s and 106 s laps.
5. **Shared feature contract.** `backend/app/ml/feature_builder.py` (pure NumPy, no TensorFlow) is the single source of truth for turning lap records into tensors. The training pipeline (`ml/src`) imports it, preventing train/serve skew. Training code itself lives only under `ml/`.
6. **Models.** Baselines: previous valid lap, rolling mean of last 3 laps, and a HistGradientBoosting regressor on flattened features (context only). Neural: small GRU sequence encoder + dense context branch (Keras functional API), Huber loss, early stopping, checkpointing, fixed seed.
7. **Strategy simulator.** Deterministic domain module. Two interchangeable lap-time estimators (Strategy pattern): (a) autoregressive rollout of the trained GRU, (b) transparent linear fuel/tyre-degradation model fitted on the training split. Base pace comes from the driver's opening valid laps in the historical race and is explicitly labelled *retrospective analysis*. Pit loss is a user-adjustable assumption (default 22 s).
8. **Persistence.** SQLite via SQLAlchemy 2.x behind a `StrategyRunRepository` protocol.
9. **Artifacts.** Model + preprocessing + metrics under `ml/artifacts/`; plots under `docs/results/`. Raw FastF1 cache (`data/cache/`) is never committed.
10. **No fabricated outputs.** If the dataset or model artifacts are missing the API returns 503 with setup instructions; the UI shows a setup state.

## 3. Risks

| Risk | Mitigation |
|---|---|
| Neural model may not beat simple baselines (lap times are highly autocorrelated) | Report honestly; ADR-004 discusses it |
| Autoregressive rollout can drift over 50+ laps | Per-step delta clamp, warnings in the result, degradation estimator as transparent alternative |
| FastF1/network outage | Committed sample CSV (real 2023 Bahrain subset) keeps the app demo-able offline |
| TensorFlow import is slow (~5–10 s) | Model loaded once at startup via cached loader; tests inject a labelled fake predictor |

## 4. Milestones

- [x] **M1 – Foundation:** backend/frontend scaffold, canonical schema, data-source interface, local sample adapter, FastF1 adapter, plan + initial UML.
- [x] **M2 – DL pipeline:** download → prepare → train → evaluate scripts with `--help`; event-grouped split; baselines + GRU; metrics/plots from real runs; inference loader.
- [x] **M3 – Backend:** versioned API, thin routers, services, strategy simulator, SQLite persistence, consistent errors, unit + integration tests.
- [x] **M4 – Frontend:** six screens on live API data, Recharts charts, loading/empty/error states, save/reopen runs.
- [x] **M5 – Finalization:** README, ARCHITECTURE, ADRs 001–005, UML (Mermaid), TEST_PLAN, REPORT_OUTLINE, DEMO_SCRIPT; full test + build run; honest summary.

## 5. Outcome log (2026-10-12)

- 17/17 races downloaded (0 failures); 18,133 laps, 15,683 representative.
- Training: 7,899 train / 2,238 val sequences; early stopping at epoch 24 (best epoch 4); 6,193 parameters.
- Test (5 races of 2024, 3,626 sequences): GRU MAE 0.346 s / RMSE 0.568 s; previous-lap 0.422 / 0.725; gradient boosting 0.342 / 0.539. The GRU does **not** beat the gradient-boosting reference.
- Performance fix found during UI testing: `model(x)` eager calls made a full two-stop search take 6.7 s; switching to `predict_on_batch` brought it to < 1 s.
- P1 items done: CSV export, saved-run filters (API), baseline/model comparison chart. Not done: Docker setup (multi-driver comparison added later).
- **2026-10-12 — expansion experiment:** 148/148 completed races 2020–2026 downloaded (3 transient network failures recovered, 0 final failures); 163,017 laps / 135,323 usable. Expanded GRU (train 2020–2024, val 2025, test 2026: 13,740 sequences) MAE 0.419 / RMSE 0.696 vs original GRU on the same sequences 0.427 / 0.701 (ΔMAE −0.008 s, 95 % CI [−0.015, −0.002]); gradient boosting 0.432 / 0.696. Leakage checks passed. Expanded model and data promoted; originals kept in Git history. Multi-driver comparison delivered (P1).
- Known gaps: frontend types are hand-mirrored (not generated from OpenAPI); no Alembic migrations; the neural rollout under-represents fuel burn (documented, clamped, alternative estimator provided).

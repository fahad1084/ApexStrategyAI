# Demo script (5–7 minutes)

## Before the demo (5 min, offline-safe)
1. Start the backend and wait for `Loaded model gru-…` + `Application startup complete` (TensorFlow takes ~20–30 s):
   ```bash
   cd backend
   ../.venv/Scripts/python -m uvicorn app.main:app --port 8000
   ```
2. In a second terminal start the frontend: `cd frontend && npm run dev`, open http://localhost:5173.
3. Optional: open http://localhost:8000/docs in another tab.
4. No network is needed: data comes from `data/processed/laps.csv`, the model from `ml/artifacts/`.

## Script

| Time | Screen | Say / do |
|---|---|---|
| 0:00–0:45 | **Overview** | Problem in one sentence. Point at the disclaimer. Status cards: FastF1 data (18,133 laps), model loaded with version, evaluation available. Model metrics are read from the backend, not hardcoded. |
| 0:45–1:45 | **Race Explorer** | Select 2024 → Bahrain GP → Race → VER. Lap-time chart: grey points are excluded laps (lap 1, in/out-laps, SC/VSC, deleted, outliers); vertical lines are pit stops. Show stint bar (Soft → Hard → Soft) and the exclusion summary. Toggle "Representative laps only". |
| 1:45–2:45 | **Lap Prediction** | Target lap 30. Explain: GRU sees previous 5 representative laps + target tyre context; only past laps. Click Predict → predicted vs actual (≈0.2 s apart), baselines alongside. Change compound override to SOFT, predict again: hypothetical scenario, labelled as override. |
| 2:45–4:30 | **Strategy Simulator** | Keep One-stop (Medium→Hard) and Two-stop (Soft→Hard→Medium), pit laps blank = search. Point at pit-loss slider labelled *assumption* (22 s). Click Compare: ranking table, Δ to best, candidates evaluated (42 / 595), stint bars incl. the *retrospective* actual strategy, lap chart, assumptions & warnings. Switch estimator to "Linear degradation model" and compare — explain why two estimators exist (Strategy pattern, transparency). Name the run and click "Simulate & save run"; URL gets `?run=…`; refresh the page → the run reopens from SQLite; download CSV. |
| 4:30–5:45 | **Model Evaluation** | Test races are all 2024 (never seen). MAE 0.346 s vs previous-lap 0.422 s; gradient boosting slightly better than the GRU (0.342 s) — we report it honestly. Loss curves (best epoch 4), actual-vs-predicted scatter, per-race MAE, data split lists. |
| 5:45–6:30 | **Architecture** | Open `docs/uml/04_component.md` (or slide): layers, ports and adapters, composition root. Mention 61 backend tests + 13 frontend tests run offline. |
| 6:30–7:00 | **About** | Limitations (no safety cars/traffic, confounded compound effects), data attribution, reproduction commands. |

## Fallbacks
- **Backend not starting / slow:** the frontend shows "Cannot reach the API" with the fix — use this to demonstrate error handling, then retry.
- **Processed data missing:** set `APEX_DATA_SOURCE=sample` — the UI shows "SAMPLE DATA" (2023 Bahrain, 6 drivers); every flow still works.
- **Model artifacts missing:** prediction/strategy show a "Setup required" card with the exact training commands (HTTP 503) instead of fake numbers; the degradation estimator also needs `degradation.json`.

# ADR-004: Small GRU sequence model, evaluated against baselines on held-out races

- **Status:** Accepted (amended 2026-10-12: retrained on 2020–2026 data — see *Amendment*)
- **Date:** 2026-10-12

## Context
The project's core goal is a genuine neural lap-time model. The task is regression: predict a driver's next lap time from recent laps. Lap times are strongly autocorrelated, so trivial baselines are strong. The dataset is modest (17 races → 13,763 usable sequences) and circuits differ by more than 30 s in absolute lap time.

## Decision
- **Model:** Keras functional model — GRU(32) over the previous 5 representative laps (12 features per step) plus a Dense(16) branch over 10 target-lap context features (compound, tyre age, race progress, new-stint flag), merged → Dense(32, ReLU) → Dropout(0.2) → 1 output. **6,193 trainable parameters.**
- **Target:** the delta between the next lap and the mean of the 5 input laps (track-agnostic); prediction = reference + delta. Huber loss on the standardised target, Adam (lr 1e-3), batch 64, early stopping (patience 20) restoring the best weights, checkpointing to `model.keras`, seed 42 with TensorFlow op determinism.
- **Why GRU rather than LSTM:** fewer parameters for very short sequences (length 5), which matters at this data size.
- **Evaluation protocol:** whole-event chronological split — train: 9 early-2023 races (7,899 sequences); validation: 3 late-2023 races (2,238); test: 5 races from 2024 (3,626), untouched until `evaluate_model.py`. Scalers are fitted on the training split only. All models are scored on identical test sequences: (a) previous valid lap, (b) mean of last 3 laps, (c) HistGradientBoosting on the same features (non-neural context model). Metrics: MAE, RMSE, median |error|, and R² on the delta (R² on absolute lap time would be ≈ 0.99 for any model because circuits differ).

## Original results (17-race model, test = 5 races of 2024)
| Model | MAE (s) | RMSE (s) | R² (delta) |
|---|---|---|---|
| GRU | 0.346 | 0.568 | 0.394 |
| Previous lap | 0.422 | 0.725 | 0.013 |
| Mean of last 3 laps | 0.448 | 0.707 | 0.059 |
| Gradient boosting (non-neural) | 0.342 | 0.539 | 0.454 |

The GRU beats both simple baselines on every test race (≈ 0.08 s lower MAE than previous-lap), but it is **not** better than the gradient-boosting model, which is marginally better on MAE and RMSE. We report this rather than claim neural superiority.

## Amendment — expanded dataset (2020–2026)

**Change.** Same architecture, features and hyper-parameters, retrained on every completed race 2020–2024 (107 races, 84,294 sequences), validated on all of 2025 (24 races, 19,868 sequences) and tested on the 17 completed 2026 races (13,740 sequences, 23 drivers) — a new technical-regulation era never seen in training.

**Like-for-like comparison** (`docs/results/expanded/model_comparison.json`): the original model was re-evaluated on exactly the same 2026 sequences (keys verified identical).

| Model | MAE (s) | RMSE (s) | R² (delta) |
|---|---|---|---|
| **GRU — expanded (2020–2024)** | **0.419** | 0.696 | 0.259 |
| GRU — original (17 races) | 0.427 | 0.701 | 0.249 |
| Gradient boosting — expanded | 0.432 | **0.696** | 0.260 |
| Gradient boosting — original | 0.443 | 0.721 | 0.206 |
| Baseline: previous lap | 0.496 | 0.820 | −0.027 |
| Baseline: mean of last 3 laps | 0.507 | 0.784 | 0.061 |

Paired cluster bootstrap over the 17 test races (2,000 resamples, 95 % CI; negative = first model better):

| Comparison | ΔMAE (s) | 95 % CI | Races where first is better |
|---|---|---|---|
| Expanded GRU − original GRU | −0.0081 | [−0.0147, −0.0020] | 11 / 17 |
| Expanded GRU − expanded gradient boosting | −0.0130 | [−0.0281, −0.0043] | 16 / 17 |
| Expanded GRU − previous lap | −0.0769 | [−0.0886, −0.0631] | 17 / 17 |
| Expanded GBR − original GBR | −0.0111 | [−0.0231, +0.0060] | 14 / 17 (not significant) |

**Interpretation.**
- More data gives a **small but statistically supported** GRU improvement (≈ 2 % MAE). The gain is modest because the delta target already transfers well across circuits; most remaining error is lap-to-lap noise (traffic, driver variation) the features cannot see.
- On 2026 the expanded GRU now has the **lowest MAE** of all models and beats gradient boosting on 16 of 17 races; on **RMSE the two are tied** (0.6963 vs 0.6957 s), i.e. gradient boosting is marginally better on the largest errors. We therefore claim "best MAE", not "best overall".
- All models are less accurate on 2026 (GRU 0.419 s) than the original model was on its 2024 test races (0.346 s). This is partly a harder era (new power units and aero) and partly a broader test set (all races incl. Monaco, Canada, rain-affected events) — the two numbers are not directly comparable.
- Validation (2025) MAE 0.347 s vs test (2026) 0.419 s confirms the out-of-era drop rather than overfitting to validation.
- The fitted degradation model also became physically plausible (dry offsets SOFT < MEDIUM < HARD), whereas the 17-race fit had SOFT slowest.

**Decision.** Promote the expanded model and dataset to `ml/artifacts/` and `data/processed/`. The original artifacts remain in Git history (commit `fbd2add`) and their plots in `docs/results/original_17race/`.

**Leakage checks (all passed):** splits disjoint; train < validation < test by event date; no 2026 race in either model's training/validation data; scalers and the gradient-boosting baseline fitted on the training split only.

## Alternatives considered
- **LSTM:** more parameters, no expected gain at sequence length 5.
- **Transformer:** far too data-hungry for ~8k training sequences.
- **Absolute lap-time target:** would mostly learn circuit identity and inflate R².

## Consequences
- ✅ One model serves all circuits; batched inference is fast enough for strategy rollouts.
- ⚠️ Validation loss plateaus early (original: best epoch 4 of 24; expanded: best epoch 7 of 27): beyond recent pace there is little extra signal in these features.
- ⚠️ Used autoregressively in the simulator the model tracks recent pace well but under-represents fuel burn over a full race; a per-lap clamp and an alternative transparent degradation estimator are provided (see `docs/ARCHITECTURE.md`).

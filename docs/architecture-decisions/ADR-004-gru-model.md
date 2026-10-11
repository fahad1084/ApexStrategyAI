# ADR-004: Small GRU sequence model, evaluated against baselines on held-out races

- **Status:** Accepted
- **Date:** 2026-10-12

## Context
The DL course requires a genuine neural network. The task is regression: predict a driver's next lap time from recent laps. Lap times are strongly autocorrelated, so trivial baselines are strong. The dataset is modest (17 races → 13,763 usable sequences) and circuits differ by more than 30 s in absolute lap time.

## Decision
- **Model:** Keras functional model — GRU(32) over the previous 5 representative laps (12 features per step) plus a Dense(16) branch over 10 target-lap context features (compound, tyre age, race progress, new-stint flag), merged → Dense(32, ReLU) → Dropout(0.2) → 1 output. **6,193 trainable parameters.**
- **Target:** the delta between the next lap and the mean of the 5 input laps (track-agnostic); prediction = reference + delta. Huber loss on the standardised target, Adam (lr 1e-3), batch 64, early stopping (patience 20) restoring the best weights, checkpointing to `model.keras`, seed 42 with TensorFlow op determinism.
- **Why GRU rather than LSTM:** fewer parameters for very short sequences (length 5), which matters at this data size.
- **Evaluation protocol:** whole-event chronological split — train: 9 early-2023 races (7,899 sequences); validation: 3 late-2023 races (2,238); test: 5 races from 2024 (3,626), untouched until `evaluate_model.py`. Scalers are fitted on the training split only. All models are scored on identical test sequences: (a) previous valid lap, (b) mean of last 3 laps, (c) HistGradientBoosting on the same features (non-neural context model). Metrics: MAE, RMSE, median |error|, and R² on the delta (R² on absolute lap time would be ≈ 0.99 for any model because circuits differ).

## Results (`ml/artifacts/metrics.json`, test split)
| Model | MAE (s) | RMSE (s) | R² (delta) |
|---|---|---|---|
| GRU | 0.346 | 0.568 | 0.394 |
| Previous lap | 0.422 | 0.725 | 0.013 |
| Mean of last 3 laps | 0.448 | 0.707 | 0.059 |
| Gradient boosting (non-neural) | 0.342 | 0.539 | 0.454 |

The GRU beats both simple baselines on every test race (≈ 0.08 s lower MAE than previous-lap), but it is **not** better than the gradient-boosting model, which is marginally better on MAE and RMSE. We report this rather than claim neural superiority.

## Alternatives considered
- **LSTM:** more parameters, no expected gain at sequence length 5.
- **Transformer:** far too data-hungry for ~8k training sequences.
- **Absolute lap-time target:** would mostly learn circuit identity and inflate R².

## Consequences
- ✅ One model serves all circuits; batched inference is fast enough for strategy rollouts.
- ⚠️ Validation loss plateaus early (best epoch 4 of 24): beyond recent pace there is little extra signal in these features.
- ⚠️ Used autoregressively in the simulator the model tracks recent pace well but under-represents fuel burn over a full race; a per-lap clamp and an alternative transparent degradation estimator are provided (see `docs/ARCHITECTURE.md`).

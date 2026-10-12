# Final report outline — ApexStrategy AI

Suggested length 25–35 pages. Bracketed items point to where the material already lives in the repository.

## 1. Abstract (≈ 200 words)
Problem, approach (GRU lap-time model + deterministic strategy simulator in a layered web app), data (148 races 2020–2026 via FastF1), headline result (2026 test: GRU MAE 0.419 s vs 0.496 s previous-lap; gradient boosting 0.432 s, RMSE tied; expanded vs original GRU −0.008 s, 95 % CI [−0.015, −0.002]), main limitation.

## 2. Problem statement and objectives
- Why pit strategy matters; why lap-time estimation is the building block.
- DL objective: genuine neural regression model evaluated against baselines on unseen races.
- SAD objective: modular, testable architecture with documented decisions.
- Explicit non-goals (live prediction, safety-car forecasting, real team advice).

## 3. Scope and requirements
- Functional requirements P0/P1 (spec §5) with implementation status table.
- Non-functional: offline demo, honesty about uncertainty, input validation, CORS, error handling.
- Use-case diagram [`docs/uml/01_use_case.md`].

## 4. Background and related work
- F1 strategy basics: tyre compounds, degradation, fuel burn, pit-loss, two-compound rule.
- Time-series regression with RNNs (LSTM vs GRU); strong naïve baselines in autocorrelated series.
- Gradient boosting as a tabular reference; FastF1 and the F1 timing archive.
- Brief survey of public F1 analytics / strategy simulators (cite sources you actually read).

## 5. Dataset and preprocessing [`docs/DATASET.md`, `data/processed/dataset_report.json`]
- Race selection rationale; download and caching.
- Canonical schema; missing-vs-false handling.
- Representative-lap rules and exclusion counts table.
- Feature engineering and leakage controls; delta target.
- Season-grouped chronological split: 2020–2024 / 2025 / 2026 (107 / 24 / 17 races; 84,294 / 19,868 / 13,740 sequences). Original pilot: 17 races (9/3/5).
- Per-season coverage and quality checks (`docs/DATASET.md`); regulation eras.

## 6. Model design and training [`ml/src/model.py`, ADR-004]
- Architecture figure (GRU branch + context branch), 6,193 parameters.
- Loss (Huber), optimiser, early stopping, checkpointing, seeds/determinism.
- Hyperparameters and why the model is kept small.
- Training curves [`docs/results/loss_curves.png`].

## 7. Evaluation and discussion [`ml/artifacts/metrics.json`, `docs/results/*.png`]
- Test metrics table: GRU vs previous-lap vs rolling-3 vs gradient boosting (MAE, RMSE, median, R² on delta) — explain why R² is computed on the delta.
- Actual-vs-predicted scatter; per-race MAE (Japan hardest, Bahrain/China easiest); per-compound breakdown.
- Honest interpretation: GRU beats naïve baselines on every test race but not gradient boosting; early validation plateau; what features might add signal (traffic, gaps, fuel).
- Strategy simulator behaviour: neural rollout vs degradation estimator; drift and clamping; confounded compound offsets.
- Dataset-size experiment: original (17 races) vs expanded (148 races) on identical 2026 sequences; paired race-level bootstrap (`docs/results/expanded/model_comparison.json`).
- Threats to validity: 2026 test = 17 races of a new era, single seed, rain not a feature, RMSE tie with gradient boosting.

## 8. Architecture and design decisions [`docs/ARCHITECTURE.md`, ADR-001…005]
- Layered modular monolith, dependency rule, composition root.
- Patterns with code references: Repository, Adapter, Strategy, DTOs, Dependency Inversion.
- Shared feature contract and artifact validation (train/serve skew).
- Error model and status codes.

## 9. UML diagrams [`docs/uml/`]
Use-case, sequence (prediction), sequence (strategy comparison), component, deployment, domain/class — each with a short narrative.

## 10. Implementation
- Backend structure and key modules; API table (README).
- ML pipeline CLI; artifact metadata.
- Frontend screens with screenshots; accessibility and responsive design choices; chart colour validation.

## 11. Testing [`docs/TEST_PLAN.md`]
- Unit / integration / frontend test inventory and results (counts from the README verification section).
- Leakage tests and missing-artifact tests as examples.
- Manual UI verification checklist.

## 12. Limitations and future work
- Limitations from the About page and ADR-004.
- Future: more seasons, traffic/gap features, probabilistic outputs (quantiles), safety-car scenarios, Docker Compose, OpenAPI-generated TS types, Alembic migrations.

## 13. Conclusion

## 14. References
FastF1 documentation; TensorFlow/Keras docs; FastAPI docs; papers on GRU/LSTM; any strategy-modelling sources consulted. Include the data attribution statement.

## Appendices
A. Reproduction commands (README). B. Full metrics JSON. C. Team contributions.

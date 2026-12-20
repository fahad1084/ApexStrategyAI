# ADR-001: Layered modular monolith instead of microservices

- **Status:** Accepted
- **Date:** 2026-10-12

## Context
One developer has to deliver data loading, a neural model, a strategy simulator, persistence and a web UI. The workload is a single-user local app with no independent scaling or deployment needs, but the code still needs clear module boundaries so each part can be changed and tested on its own.

## Decision
Build one FastAPI process organised in layers — API (`app/api`, `app/schemas`) → application services (`app/services`) → domain (`app/domain`) → infrastructure (`app/data`, `app/ml`, `app/repositories`) — wired in one composition root (`app/core/container.py`). Inference runs in-process as a separate *component* (`app/ml`), not a separate service. The offline training pipeline lives in `ml/` and shares only the feature contract (`app/ml/feature_builder.py`) and data schema with the backend.

## Alternatives considered
- **Microservices** (data, inference, strategy): network contracts, deployment and distributed failure handling would consume the timeline with no benefit at this scale.
- **Single-file script / notebook app:** quick to start but violates separation of concerns and is hard to test.

## Consequences
- ✅ One command starts the backend; tests use FastAPI's `TestClient` with injected fakes.
- ✅ Ports (Python `Protocol`s) keep boundaries explicit, so a component could be extracted later.
- ⚠️ TensorFlow import (~20 s) slows start-up; mitigated by loading the model once in the lifespan hook.
- ⚠️ Inference shares the API process; a large simulation occupies a worker. Acceptable for a single-user demo (a full two-stop search takes < 1 s).

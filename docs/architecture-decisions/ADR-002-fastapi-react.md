# ADR-002: FastAPI backend and React + TypeScript frontend

- **Status:** Accepted
- **Date:** 2026-10-12

## Context
The DL stack (TensorFlow, pandas, FastF1) is Python-only. The UI needs interactive charts, cascading selectors and several screens. The main skill set is Python, with basic JavaScript.

## Decision
- **Backend:** FastAPI + Pydantic v2 + Uvicorn. Pydantic schemas are the DTOs at the API boundary; OpenAPI/Swagger is generated at `/docs`.
- **Frontend:** React 19 + TypeScript + Vite, Recharts for charts, plain CSS, `fetch` wrapped in a typed client (`frontend/src/api`).

## Alternatives considered
- **Flask / Django:** Flask lacks built-in validation and OpenAPI; Django brings an ORM/admin we do not need.
- **Streamlit:** fastest for ML demos, but mixes UI with logic and leaves little room for a layered architecture.
- **Server-rendered templates:** poorer interactivity for charts and strategy editing.

## Consequences
- ✅ Request validation and consistent 422 errors for free; API docs always match the code.
- ✅ The typed frontend (`src/types/api.ts`) mirrors backend schemas; misuse surfaces at compile time.
- ⚠️ Two toolchains (Python + Node) to install — documented in the README.
- ⚠️ Types are mirrored by hand, not generated from OpenAPI, and must be kept in sync.

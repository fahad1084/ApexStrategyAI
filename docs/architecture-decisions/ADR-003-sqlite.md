# ADR-003: SQLite (via SQLAlchemy 2.x) for saved strategy runs

- **Status:** Accepted
- **Date:** 2026-10-12

## Context
The MVP must save a strategy comparison and reopen it later. Volume is tiny (one row per saved run), there is one local user, and no cloud account may be required.

## Decision
Store runs in a SQLite file (`data/apexstrategy.db`) through SQLAlchemy 2.x, behind the `StrategyRunRepository` Protocol (`app/repositories/strategy_repository.py`). `SqliteStrategyRunRepository` maps the `StrategyRun` entity to one table; the request and the full result are JSON columns, so a reopened run renders exactly as it was computed (even if the model is later retrained).

## Alternatives considered
- **PostgreSQL:** needs a server or container; unnecessary for one user.
- **JSON files on disk:** no filtering, no transactions, concurrency issues.
- **Browser localStorage:** not visible to the API, lost with browser data.

## Consequences
- ✅ Zero setup — the table is created at start-up. Tests use `sqlite:///:memory:` or a temp file.
- ✅ The repository pattern means moving to PostgreSQL needs only a new adapter and `APEX_DATABASE_URL`.
- ⚠️ JSON result columns are not normalised; querying inside results is not supported.
- ⚠️ No migration tool (Alembic) yet — acceptable while there is a single table.

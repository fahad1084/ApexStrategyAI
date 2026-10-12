# ADR-005: Cache historical data locally; degrade gracefully when data or model is missing

- **Status:** Accepted
- **Date:** 2026-10-12

## Context
FastF1 downloads from the public F1 live-timing archive; requests can be slow, rate-limited or unavailable, and responsible use is expected. A university demo must work offline and must never show invented data.

## Decision
1. **Download once, then work offline.** `ml/scripts/download_data.py` enables FastF1's documented cache (`fastf1.Cache.enable_cache("data/cache")`) and loads either an explicit allow-list (original: 17 races) or every completed race of the requested seasons from FastF1's schedule (current: 148 races, 2020–2026) with `telemetry=False`. Per-session canonical CSVs go to `data/expanded/interim/`, tracked by a resumable manifest; FastF1's 500-calls/hour limit is respected by waiting and retrying, and incomplete loads are rejected. `prepare_dataset.py` writes `data/processed/laps.csv` (≈ 22 MB, gitignored) and `dataset_report.json` (committed: per-season coverage and quality checks). The raw cache is ≈ 1.1 GB.
2. **The web app never calls FastF1.** It reads the processed CSV through `LocalDatasetAdapter`. `FastF1DataAdapter` implements the same `RaceDataSource` port and is used by the download script.
3. **Sample fallback.** `data/sample/sample_laps.csv` — a real subset (2023 Bahrain GP, 6 drivers, 342 laps) extracted from the FastF1 data — is served when the processed dataset is absent (`APEX_DATA_SOURCE=auto`). The API and UI label it "SAMPLE DATA".
4. **Explicit failure states.** Missing dataset → HTTP 503 `data_unavailable`; missing/incompatible model artifacts → HTTP 503 `model_unavailable`. Each carries a `hint` with the exact setup commands. No code path fabricates a prediction.

## Alternatives considered
- **Fetch from FastF1 per request:** slow, fragile and unfriendly to the data provider.
- **Commit the raw FastF1 cache:** large, and redistribution concerns.
- **Synthetic demo data:** would misrepresent results; rejected.

## Consequences
- ✅ After one download, everything (including training) works without network; the test suite needs only the committed sample.
- ⚠️ Adding races requires re-running download → prepare → train → evaluate; a fresh 2020–2026 download takes several hours because of the rate limit (re-runs are fast thanks to the cache and manifest).
- ⚠️ Attribution and non-commercial use are documented in the README.

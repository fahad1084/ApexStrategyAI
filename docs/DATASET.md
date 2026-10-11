# Dataset

## Source and provenance
- **Origin:** Formula 1 live-timing archive, accessed with the `fastf1` Python package (v3.8.3) using only documented APIs (`Cache.enable_cache`, `get_session`, `Session.load(laps=True, telemetry=False, weather=True, messages=True)`, `Session.laps`, `Laps.get_weather_data`).
- **Selection:** 17 completed race sessions (`ml/src/dataset.py: DEFAULT_RACES`).
  - 2023: Bahrain, Saudi Arabian, Azerbaijan, Miami, Spanish, Canadian, Austrian, British, Hungarian, Belgian, Italian, Singapore GPs
  - 2024: Bahrain, Saudi Arabian, Australian, Japanese, Chinese GPs
- **Size:** 18,133 laps, of which 15,683 are representative (see exclusions below). Generated report: `data/processed/dataset_report.json`.
- **Sample:** `data/sample/sample_laps.csv` — 342 laps, 2023 Bahrain GP, drivers VER, PER, ALO, SAI, HAM, STR. A verbatim subset of the processed FastF1 data (not synthetic), produced by `prepare_dataset.py --write-sample`. Used for offline demos and tests.
- **Attribution:** Data © Formula One World Championship Limited, accessed via FastF1 for non-commercial educational use. This project is not affiliated with Formula 1.

## Canonical lap schema (`backend/app/data/schema.py`)

| Column | Type | Notes |
|---|---|---|
| season, round | Int64 | |
| event_name, event_date, session_name | string | `event_date` (ISO) drives the chronological split |
| driver_code, team | string | 3-letter code |
| lap_number | Int64 | |
| lap_time_seconds | float | NaN if not recorded |
| stint_number | Int64 | nullable |
| compound | string | SOFT/MEDIUM/HARD/INTERMEDIATE/WET; anything else → missing |
| tyre_life | float | laps on the set (FastF1 counts laps used before the race, e.g. qualifying) |
| fresh_tyre, pit_in, pit_out, is_accurate, deleted, rainfall | nullable boolean | `pit_in`/`pit_out` = FastF1 PitIn/PitOut timestamp present |
| track_status | string | raw FastF1 code string, e.g. "1", "124" |
| air_temp, track_temp | float | per-lap weather sample from `get_weather_data` |
| is_valid, exclusion_reason | boolean / string | derived (below) |

Missing values remain missing (nullable dtypes). The model receives explicit `*_missing` flags; no value is silently replaced with 0 or False.

## Representative-lap rules (`backend/app/data/cleaning.py`)
First failing rule is recorded in `exclusion_reason`.

| Rule | Code | Count (all 17 races) |
|---|---|---|
| Lap time missing | `missing_lap_time` | 187 |
| Lap 1 (standing start) | `first_lap` | 333 |
| In-lap | `pit_in_lap` | 572 |
| Out-lap | `pit_out_lap` | 515 |
| SC / VSC / red flag during lap (status contains 4, 5, 6 or 7) | `neutralised` | 577 |
| Deleted by stewards | `deleted` | 255 |
| FastF1 timing inaccurate | `inaccurate` | 1 |
| > 107 % of driver's median representative lap in that race | `slow_outlier` | 10 |
| **Representative** | — | **15,683** |

Duplicates on (season, event, session, driver, lap) are dropped (0 found). Wet laps are kept but flagged via `rainfall` (98 laps, all in the 2023 Belgian GP).

## Feature engineering
See `backend/app/ml/feature_builder.py` (single source of truth):
- **Sequence** (5 previous representative laps, oldest first): lap-time delta vs. their mean, tyre age, race progress (lap/total laps), laps before target, track temperature, missing flags, compound one-hot.
- **Context** (target lap, known before it is driven): tyre age, race progress, laps since last context lap, tyre-age-missing flag, new-stint flag, compound one-hot.
- **Target:** target lap time − mean of the 5 context laps.
- A sample exists only if the 5 context laps lie within 10 laps of the target (allows one pit stop or a short neutralisation).
- Leakage controls: only laps strictly before the target are inputs (unit-tested); scalers are fitted on the training split; the split is by whole event and chronological.

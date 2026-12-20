# Dataset

## Source and provenance
- **Origin:** Formula 1 live-timing archive, accessed with the `fastf1` Python package (v3.8.3) using only documented APIs (`Cache.enable_cache`, `get_session`, `Session.load(laps=True, telemetry=False, weather=True, messages=True)`, `Session.laps`, `Laps.get_weather_data`).
- **Selection (current, served by the app):** every completed Grand Prix **race** session 2020–2026 according to FastF1's event schedule (`ml/src/dataset.py: completed_races`; a race counts as completed 6 h after its scheduled start). Sprint races and testing are excluded. As of 2026-10-12 this is **148 races** (2026: 17 of 23 scheduled).
- **Size:** **163,017 laps, 135,323 representative (83.0 %)**. Generated report: `data/processed/dataset_report.json` (per-season, per-event, missing values, schema issues).
- **Previous dataset:** the original 17-race selection (2023 + early 2024, 18,133 laps / 15,683 representative, `DEFAULT_RACES`) is still reproducible with `download_data.py` without `--seasons`; its model and plots are kept in Git history and in `docs/results/original_17race/`.
- **Sample:** `data/sample/sample_laps.csv` — 342 laps, 2023 Bahrain GP, drivers VER, PER, ALO, SAI, HAM, STR. A verbatim subset of the processed FastF1 data (not synthetic), produced by `prepare_dataset.py --write-sample`. Used for offline demos and tests.
- **Attribution:** Data © Formula One World Championship Limited, accessed via FastF1 for non-commercial use. This project is not affiliated with Formula 1.
- **2026 coverage:** lap data runs to round 17 (Singapore). Since October 2026 Formula 1's timing archive requires an F1TV Access account, so rounds 18–23 were not downloaded (FastF1 3.9+ adds the sign-in; `download_data.py` explains the refusal when it happens).
- **Results and circuits (separate, free sources):** race and sprint results, standings and calendars for 2020–2026 (all 154 races) come from the Jolpica F1 API, and 32 circuit outlines from bacinger/f1-circuits (MIT licence). `ml/scripts/fetch_open_data.py` writes them to `data/processed/results.json` and `circuits.json`; races are matched to outlines by the circuit's coordinates.

## Per-season coverage (expanded dataset, measured)

Download: 148/148 expected sessions exported; **0 final failures**. Three sessions failed once during network outages (2021 Abu Dhabi, 2022 Bahrain, 2026 Bahrain) and were recovered by `--retry-failed`. The manifest (`data/expanded/interim/download_manifest.json`, not committed) was checked against the FastF1 schedule: no missing or unexpected sessions.

| Season | Races (= sessions) | Drivers | Raw laps | Usable laps | Excluded | Usable % | Rain laps | Compound known | Tyre age known | Split |
|---|---|---|---|---|---|---|---|---|---|---|
| 2020 | 17 | 23 | 18,350 | 14,882 | 3,468 | 81.1 % | 21 | 100.0 % | 99.6 % | train |
| 2021 | 22 | 21 | 23,756 | 20,062 | 3,694 | 84.5 % | 548 | 99.8 % | 100.0 % | train |
| 2022 | 22 | 22 | 23,577 | 18,774 | 4,803 | 79.6 % | 1,308 | 98.6 % | 97.8 % | train |
| 2023 | 22 | 22 | 24,420 | 20,195 | 4,225 | 82.7 % | 699 | 99.9 % | 99.9 % | train |
| 2024 | 24 | 24 | 26,604 | 22,857 | 3,747 | 85.9 % | 1,571 | 100.0 % | 100.0 % | train |
| 2025 | 24 | 21 | 26,689 | 22,584 | 4,105 | 84.6 % | 433 | 98.5 % | 98.4 % | validation |
| 2026 | 17 | 23 | 19,621 | 15,969 | 3,652 | 81.4 % | 158 | 99.6 % | 98.7 % | test |
| **Total** | **148** | | **163,017** | **135,323** | **27,694** | **83.0 %** | 4,738 | | | |

Track/air temperature, track status, timing-accuracy and deleted-lap flags are available for 100 % of laps in every season (track status missing on 23 laps overall). Lowest usable-lap session: 2026 Bahrain GP (638 of 1,145) — 158 safety-car/VSC laps, 119 slow outliers and 102 laps without a time.

### Data-quality checks (all from `prepare_dataset.py`)
- **Schema consistency:** all 148 session files have exactly the canonical columns (0 schema issues).
- **Duplicates:** 0 duplicate (season, event, session, driver, lap) rows; no event name maps to two rounds within a season (e.g. 2020 Styrian vs Austrian, 2026 Barcelona vs Spanish GPs are distinct).
- **Missing values (all seasons):** lap time 2,941; tyre age 1,322; compound 924; stint 354; track status 23 — kept as missing, never filled.
- **Unknown compound labels:** none (only SOFT/MEDIUM/HARD/INTERMEDIATE/WET).
- **Split separation:** whole seasons, train 2020–2024 (107 races) < validation 2025 (24) < test 2026 (17); verified disjoint and chronological by `compare_models.py`.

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

| Rule | Code | Count (148 races) | Count (original 17) |
|---|---|---|---|
| Lap time missing | `missing_lap_time` | 2,941 | 187 |
| Lap 1 (standing start) | `first_lap` | 2,891 | 333 |
| In-lap | `pit_in_lap` | 4,944 | 572 |
| Out-lap | `pit_out_lap` | 4,442 | 515 |
| SC / VSC / red flag during lap (status contains 4, 5, 6 or 7) | `neutralised` | 7,716 | 577 |
| Deleted by stewards | `deleted` | 1,841 | 255 |
| FastF1 timing inaccurate | `inaccurate` | 68 | 1 |
| > 107 % of driver's median representative lap in that race | `slow_outlier` | 2,851 | 10 |
| **Representative** | — | **135,323** | **15,683** |

The rules are unchanged from the original dataset. The much larger slow-outlier count comes mainly from wet and mixed-condition races (e.g. 2021, 2022 and 2024 have hundreds to >1,500 rain laps), which the original dry-biased selection avoided. Wet laps that pass the rules are kept and flagged via `rainfall`.

## Regulation eras (relevant for the 2020–2026 expansion)

Labels come from `ml/src/quality.py: regulation_era` and appear in the per-season report.

| Seasons | Era | What changes for lap-time modelling |
|---|---|---|
| 2020–2021 | Wide-car aero rules (from 2017); 2021 trimmed floor downforce | Highest downforce of the period; 2020 calendar was COVID-reshaped (17 races, several circuits used twice, e.g. Austria/Styria, Bahrain/Sakhir) |
| 2022–2025 | Ground-effect cars, 18-inch tyres | Heavier cars and different tyre construction change degradation and warm-up behaviour; absolute lap times shifted at the 2022 reset |
| 2026 | New power-unit and chassis rules: roughly half the power electric, active aerodynamics, smaller and lighter cars | Energy deployment/harvesting shapes lap-to-lap pace in new ways; the 2026 test set is therefore a genuine out-of-era test |

Mitigations: the model predicts the **delta** to the driver's own recent laps, so absolute era-level pace shifts largely cancel; split is chronological (train 2020–2024, validate 2025, test 2026), so the 2026 score measures transfer to a new era rather than interpolation. The era is *not* a model input (keeping the feature contract unchanged lets the original model be evaluated on the same 2026 races).

Other notes: only the main **Race** session is used (sprint races excluded); wet and mixed-condition races are kept and flagged via `rainfall`; compounds are FastF1's normalised SOFT/MEDIUM/HARD/INTERMEDIATE/WET labels.

## Feature engineering
See `backend/app/ml/feature_builder.py` (single source of truth):
- **Sequence** (5 previous representative laps, oldest first): lap-time delta vs. their mean, tyre age, race progress (lap/total laps), laps before target, track temperature, missing flags, compound one-hot.
- **Context** (target lap, known before it is driven): tyre age, race progress, laps since last context lap, tyre-age-missing flag, new-stint flag, compound one-hot.
- **Target:** target lap time − mean of the 5 context laps.
- A sample exists only if the 5 context laps lie within 10 laps of the target (allows one pit stop or a short neutralisation).
- Leakage controls: only laps strictly before the target are inputs (unit-tested); scalers are fitted on the training split; the split is by whole event and chronological.

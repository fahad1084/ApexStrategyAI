# Domain / class diagram

Main entities from `backend/app/domain/entities.py` plus the key ports and services.

```mermaid
classDiagram
    class Race {
        +int season
        +int? round
        +str event_name
        +str? event_date
    }
    class Session {
        +Race race
        +str session_name
        +int total_laps
    }
    class LapRecord {
        +str driver_code
        +int lap_number
        +float? lap_time_seconds
        +int? stint_number
        +str? compound
        +float? tyre_life
        +bool? pit_in
        +bool? pit_out
        +bool is_valid
        +str? exclusion_reason
    }
    class PredictionResult {
        +float predicted_lap_time_seconds
        +str model_version
        +float reference_seconds
        +dict baselines
        +float? actual_lap_time_seconds
        +list~int~ context_laps
    }
    class StrategyPlan {
        +str name
        +tuple~str~ compounds
        +tuple~int~ pit_laps
        +stops() int
    }
    class Stint {
        +int stint_number
        +str compound
        +int start_lap
        +int end_lap
        +length() int
    }
    class StrategyEvaluation {
        +StrategyPlan plan
        +list~Stint~ stints
        +list~float~ lap_times
        +float driving_time_seconds
        +float pit_loss_seconds
        +float total_time_seconds
        +float delta_to_best_seconds
        +int rank
    }
    class StrategyRun {
        +str id
        +datetime created_at
        +str? name
        +int season
        +str event_name
        +str driver_code
        +dict request
        +dict result
    }
    class SimulationContext {
        +int total_laps
        +float base_pace_seconds
        +tuple base_pace_laps
        +str? base_compound
        +float? track_temp
    }
    class LapTimeEstimator {
        <<interface>>
        +estimate(plans, ctx) EstimationResult
    }
    class NeuralRolloutEstimator
    class DegradationModelEstimator
    class LapTimePredictor {
        <<interface>>
        +version str
        +predict_arrays(seqs, ctxs, refs) ndarray
    }
    class KerasLapTimePredictor
    class RaceDataSource {
        <<interface>>
        +list_seasons()
        +list_events(season)
        +list_sessions(season, event)
        +list_drivers(...)
        +get_laps(...)
    }
    class LocalDatasetAdapter
    class FastF1DataAdapter
    class StrategyRunRepository {
        <<interface>>
        +save(run)
        +get(id)
        +list(...)
    }
    class SqliteStrategyRunRepository
    class StrategyService {
        +compare(cmd) dict
        +save_run(...) StrategyRun
        +get_run(id) StrategyRun
    }
    class ComparisonService {
        +compare(season, event, session, drivers, reference) dict
    }
    class PredictionService {
        +predict(...) PredictionResult
    }

    Session "1" *-- "1" Race
    Session "1" o-- "*" LapRecord : laps
    StrategyEvaluation "1" *-- "1" StrategyPlan
    StrategyEvaluation "1" *-- "1..3" Stint
    StrategyRun ..> StrategyEvaluation : serialised result
    LapTimeEstimator <|.. NeuralRolloutEstimator
    LapTimeEstimator <|.. DegradationModelEstimator
    NeuralRolloutEstimator --> LapTimePredictor
    LapTimePredictor <|.. KerasLapTimePredictor
    RaceDataSource <|.. LocalDatasetAdapter
    RaceDataSource <|.. FastF1DataAdapter
    StrategyRunRepository <|.. SqliteStrategyRunRepository
    StrategyService --> RaceDataSource
    StrategyService --> LapTimeEstimator
    StrategyService --> StrategyRunRepository
    StrategyService ..> SimulationContext : builds
    StrategyService ..> StrategyEvaluation : ranks
    ComparisonService --> RaceDataSource
    ComparisonService ..> LapRecord : aligns by lap number
    PredictionService --> RaceDataSource
    PredictionService --> LapTimePredictor
    PredictionService ..> PredictionResult : returns
```

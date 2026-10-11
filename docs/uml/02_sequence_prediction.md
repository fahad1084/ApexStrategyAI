# Sequence diagram — lap-time prediction

Matches `POST /api/v1/predictions/lap-time` → `PredictionService.predict`.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as React PredictionPage
    participant R as routes_predictions
    participant S as PredictionService
    participant DS as RaceDataSource<br/>(LocalDatasetAdapter)
    participant FB as feature_builder
    participant P as KerasLapTimePredictor
    participant MR as ModelRegistry

    U->>UI: choose race, driver, target lap, then click Predict
    UI->>R: POST /predictions/lap-time (JSON)
    R->>R: Pydantic validation (422 on schema error)
    R->>S: predict(season, event, session, driver, lap, overrides)
    S->>DS: get_laps(session) / get_laps(driver)
    DS-->>S: canonical laps (or NotFoundError → 404)
    S->>FB: context_for_target(laps, lap)
    FB-->>S: previous 5 valid laps (strictly before target)
    S->>FB: build_features(context, target, total_laps)
    alt insufficient context
        FB-->>S: FeatureError
        S-->>R: InsufficientDataError
        R-->>UI: 422 {error: insufficient_data, hint}
    else features built
        FB-->>S: RawFeatures(sequence, context, reference, baselines)
        S->>P: predict_arrays(seq, ctx, ref)
        P->>MR: get()
        alt artifacts missing
            MR-->>P: ModelUnavailableError
            P-->>R: propagates
            R-->>UI: 503 {error: model_unavailable, hint: train steps}
        else model loaded (once, at startup)
            MR-->>P: ModelArtifacts(model, scaler)
            P->>P: scale → model.predict_on_batch → unscale delta
            P-->>S: reference + delta (seconds)
            S-->>R: PredictionResult + context
            R-->>UI: 200 LapTimePredictionResponse
            UI-->>U: predicted time, baselines, actual (retrospective), inputs
        end
    end
```

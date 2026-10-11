# Sequence diagram — strategy comparison (and save)

Matches `POST /api/v1/strategies/compare` → `StrategyService.compare` / `save_run`.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as React StrategyPage
    participant R as routes_strategies
    participant S as StrategyService
    participant DS as RaceDataSource
    participant RULES as strategy_rules (domain)
    participant EF as estimator_factory
    participant E as LapTimeEstimator<br/>(Neural or Degradation)
    participant REPO as SqliteStrategyRunRepository

    U->>UI: plans, pit-loss assumption, estimator, then click Compare (or Save)
    UI->>R: POST /strategies/compare {plans, pit_loss_seconds, save}
    R->>S: compare(CompareCommand)
    S->>DS: get_laps(session), get_laps(driver)
    S->>S: build_context() — base pace from opening laps 2–11 only
    S->>EF: estimator(name)
    EF-->>S: NeuralRolloutEstimator | DegradationModelEstimator
    loop each plan spec
        S->>RULES: validate_compounds / validate_pit_laps or generate_candidates
        RULES-->>S: candidate pit-lap tuples (min stint respected)
        S->>E: estimate(plans[N], ctx)
        Note over E: Neural: batch rollout, 1 model call per lap for all N candidates
        E-->>S: lap_times[N, laps 2..total] + warnings
        S->>RULES: total_time() per candidate, rank_evaluations()
    end
    S->>RULES: rank_evaluations(best of each plan)
    S-->>R: comparison dict (plans, assumptions, warnings, historical reference)
    opt save == true
        R->>S: save_run(cmd, request, result, name)
        S->>REPO: save(StrategyRun)
        REPO-->>S: persisted run (id)
    end
    R-->>UI: 200 StrategyComparisonResponse (+ run_id)
    UI-->>U: ranking table, stint bars, lap chart, assumptions
    U->>UI: open saved run later
    UI->>R: GET /strategies/{id}
    R->>S: get_run(id)
    S->>REPO: get(id)
    REPO-->>S: StrategyRun (or None → 404)
    R-->>UI: StrategyRunDetail
```

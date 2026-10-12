# Component diagram

Layered modular monolith. Arrows point in the direction of the dependency.
Dashed arrows are "implements" relationships onto ports (Protocols).

```mermaid
flowchart TB
    subgraph FE["Presentation — frontend (React + TypeScript)"]
        pages[pages/*Page.tsx]
        comps[components/ — Charts, RaceSelector, States]
        hooks[hooks/ — useApi, useRaceSelection]
        client[api/client.ts + endpoints.ts]
        pages --> comps
        pages --> hooks
        hooks --> client
    end

    subgraph API["API layer — app/api + app/schemas"]
        routes[routes_health / races / comparison / predictions / strategies / metrics]
        schemas[Pydantic DTOs]
        errors[errors.py — JSON errors, request IDs]
        routes --> schemas
    end

    subgraph APP["Application layer — app/services"]
        raceSvc[RaceService]
        predSvc[PredictionService]
        stratSvc[StrategyService]
        metSvc[MetricsService]
        cmpSvc[ComparisonService]
    end

    subgraph DOM["Domain — app/domain"]
        entities[entities.py]
        rules[strategy_rules.py]
        portsD[estimation.py — LapTimeEstimator port]
        exc[exceptions.py]
    end

    subgraph INFRA["Infrastructure"]
        sourcePort[data/source.py — RaceDataSource port]
        localAd[LocalDatasetAdapter]
        ff1Ad[FastF1DataAdapter]
        repoPort[repositories/strategy_repository.py — port]
        sqlRepo[SqliteStrategyRunRepository]
        fb[ml/feature_builder.py — shared feature contract]
        loader[ml/model_loader.py — ModelRegistry]
        predictor[ml/predictor.py — KerasLapTimePredictor]
        estim[ml/estimators.py — Neural / Degradation]
    end

    subgraph PIPE["Offline ML pipeline — ml/"]
        scripts[scripts/download, prepare, train, evaluate]
        mlsrc[src/dataset, features, model, train, evaluate, degradation]
        scripts --> mlsrc
    end

    container[core/container.py — composition root]

    client -- "HTTP JSON /api/v1" --> routes
    routes --> raceSvc & predSvc & stratSvc & metSvc & cmpSvc
    cmpSvc --> sourcePort
    raceSvc & predSvc & stratSvc --> sourcePort
    stratSvc --> rules
    stratSvc --> portsD
    stratSvc --> repoPort
    predSvc --> fb
    predSvc --> predictor
    localAd -.-> sourcePort
    ff1Ad -.-> sourcePort
    sqlRepo -.-> repoPort
    estim -.-> portsD
    estim --> predictor
    predictor --> loader
    container --> localAd & sqlRepo & loader & estim
    mlsrc --> fb
    mlsrc -- "writes artifacts" --> artifacts[(ml/artifacts/*.keras, *.json)]
    loader -- "reads" --> artifacts
    metSvc -- "reads" --> artifacts
    ff1Ad --> FastF1[(FastF1 + local cache)]
    scripts --> ff1Ad
    localAd --> csv[(data/processed/laps.csv<br/>data/sample/sample_laps.csv)]
    sqlRepo --> db[(SQLite apexstrategy.db)]
```

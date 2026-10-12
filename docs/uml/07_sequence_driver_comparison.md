# Sequence diagram — multi-driver comparison

Matches `GET /api/v1/drivers/compare` → `ComparisonService.compare`.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as React DriverComparisonPage
    participant R as routes_comparison
    participant S as ComparisonService
    participant DS as RaceDataSource

    U->>UI: choose season, event, session, then toggle 2-4 driver chips
    UI->>UI: reconcileSelection / assignSlots (colour follows driver)
    UI->>R: GET /drivers/compare?season&event&session&drivers=VER,LEC&reference=VER
    R->>R: query validation (422 on malformed params)
    R->>S: compare(season, event, session, drivers, reference)
    S->>S: parse_driver_codes (2-4, unique, 3 letters) else ValidationError 400
    S->>DS: get_laps(season, event, session)
    alt unknown session
        DS-->>S: NotFoundError
        S-->>R: 404 with message
    else session found
        DS-->>S: canonical laps (all drivers)
        S->>S: unknown driver codes? NotFoundError 404 with available drivers hint
        loop each selected driver
            S->>S: driver_statistics (representative laps only), completed_pit_laps, stints
        end
        S->>S: align laps 1..N (null = lap not reached)
        S->>S: pace_deltas vs reference (only both-representative laps, positive = slower)
        S->>S: neutralised laps from track status, data-gap warnings
        S-->>R: comparison dict
        R-->>UI: 200 DriverComparisonResponse
        UI-->>U: lap chart, statistics table, stint timelines, pace-delta chart, warnings
    end
```

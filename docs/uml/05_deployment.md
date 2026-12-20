# Deployment diagram

Single developer/demo machine. No cloud account is required.

```mermaid
flowchart LR
    subgraph browser["Node: Web browser"]
        spa["React SPA<br/>(Vite dev :5173 or static dist/)"]
    end

    subgraph host["Node: Local machine (Windows / macOS / Linux)"]
        subgraph py["Execution env: Python 3.12 venv (.venv)"]
            uvicorn["Uvicorn :8000<br/>FastAPI app (app.main:app)"]
            tf["TensorFlow 2.21 / Keras 3<br/>(in-process inference)"]
            uvicorn --- tf
        end
        subgraph fs["File system"]
            processed[("data/processed/laps.csv.gz")]
            sample[("data/sample/sample_laps.csv")]
            artifacts[("ml/artifacts/<br/>model.keras, preprocessing.json,<br/>metrics.json, degradation.json")]
            sqlite[("data/apexstrategy.db (SQLite)")]
            cache[("data/cache/ (FastF1 cache, not committed)")]
        end
        offline["Offline ML scripts<br/>(python ml/scripts/*.py)"]
    end

    internet[("FastF1 / F1 live-timing archive<br/>(only during data download)")]

    spa -- "HTTPS/HTTP JSON (CORS: localhost:5173)" --> uvicorn
    uvicorn --> processed
    uvicorn --> sample
    uvicorn --> artifacts
    uvicorn --> sqlite
    offline --> cache
    offline --> processed
    offline --> artifacts
    offline -. "download once" .-> internet
```

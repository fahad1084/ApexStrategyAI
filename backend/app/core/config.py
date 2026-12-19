"""Application configuration.

All paths default to locations inside the repository so a clean clone works
without any environment variables. Override with ``APEX_*`` env vars.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repository root is three parents above "app".
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APEX_", env_file=".env", extra="ignore")

    app_name: str = "ApexStrategy AI"
    api_prefix: str = "/api/v1"

    # Which local dataset to serve: "auto" prefers the processed FastF1 dataset
    # and falls back to the committed sample CSV.
    data_source: Literal["auto", "processed", "sample"] = "auto"
    processed_data_path: Path = REPO_ROOT / "data" / "processed" / "laps.csv"
    sample_data_path: Path = REPO_ROOT / "data" / "sample" / "sample_laps.csv"

    artifacts_dir: Path = REPO_ROOT / "ml" / "artifacts"
    # Results and circuit outlines from ml/scripts/fetch_open_data.py (small, committed).
    results_path: Path = REPO_ROOT / "data" / "processed" / "results.json"
    circuits_path: Path = REPO_ROOT / "data" / "processed" / "circuits.json"
    database_url: str = f"sqlite:///{(REPO_ROOT / 'data' / 'apexstrategy.db').as_posix()}"

    # Only the local Vite dev/preview servers by default.
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]

    # Load TensorFlow model at startup (disable in tests that inject fakes).
    load_model_on_startup: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()

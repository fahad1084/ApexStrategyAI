"""Adapter serving canonical laps from a local CSV (processed dataset or sample)."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from app.data.cleaning import annotate_validity
from app.data.schema import coerce_canonical
from app.data.source import DataSourceInfo, EventInfo
from app.domain.exceptions import DataUnavailableError, NotFoundError

logger = logging.getLogger(__name__)


def resolve_dataset_path(path: Path) -> Path:
    """Use ``<name>.gz`` when the plain CSV is absent (the repository ships laps.csv.gz)."""
    path = Path(path)
    gz = path.with_name(path.name + ".gz")
    return gz if not path.exists() and gz.exists() else path


class LocalDatasetAdapter:
    """Reads a canonical-schema CSV (plain or gzip-compressed) once and answers queries from memory."""

    def __init__(self, path: Path, *, name: str, description: str, is_sample: bool) -> None:
        self._path = resolve_dataset_path(path)
        self._name = name
        self._description = description
        self._is_sample = is_sample
        self._df: pd.DataFrame | None = None
        self._load_error: str | None = None
        self._load()

    # -- loading -----------------------------------------------------------------
    def _load(self) -> None:
        if not self._path.exists():
            self._load_error = f"Dataset file not found ({self._path.name})"
            return
        try:
            # Track status must stay textual ("12" means green then yellow).
            raw = pd.read_csv(self._path, dtype={"track_status": "string"})
            df = coerce_canonical(raw)
            if df["is_valid"].isna().all():
                df = annotate_validity(df)
            self._df = df.sort_values(
                ["season", "event_name", "session_name", "driver_code", "lap_number"]
            ).reset_index(drop=True)
            logger.info("Loaded %d laps from %s", len(self._df), self._path.name)
        except Exception as exc:  # corrupt file must not crash the app
            logger.exception("Failed to load dataset %s", self._path.name)
            self._load_error = f"Dataset could not be parsed: {exc.__class__.__name__}"

    def _frame(self) -> pd.DataFrame:
        if self._df is None:
            raise DataUnavailableError(
                self._load_error or "No dataset loaded",
                hint="Run `python ml/scripts/download_data.py` then "
                "`python ml/scripts/prepare_dataset.py`, or use the sample dataset.",
            )
        return self._df

    # -- RaceDataSource ------------------------------------------------------------
    def info(self) -> DataSourceInfo:
        return DataSourceInfo(
            name=self._name,
            description=self._description,
            path=self._path.name,
            is_sample=self._is_sample,
            lap_count=0 if self._df is None else len(self._df),
        )

    def is_available(self) -> bool:
        return self._df is not None and not self._df.empty

    def list_seasons(self) -> list[int]:
        return sorted(int(s) for s in self._frame()["season"].dropna().unique())

    def list_events(self, season: int) -> list[EventInfo]:
        df = self._frame()
        sub = df[df["season"] == season]
        if sub.empty:
            raise NotFoundError(f"Season {season} is not in the loaded dataset")
        events = (
            sub[["round", "event_name", "event_date"]]
            .drop_duplicates("event_name")
            .sort_values(["round", "event_name"], na_position="last")
        )
        return [
            EventInfo(
                season=season,
                round=None if pd.isna(r["round"]) else int(r["round"]),
                event_name=str(r["event_name"]),
                event_date=None if pd.isna(r["event_date"]) else str(r["event_date"]),
            )
            for _, r in events.iterrows()
        ]

    def list_sessions(self, season: int, event_name: str) -> list[str]:
        sub = self._event(season, event_name)
        return sorted(str(s) for s in sub["session_name"].dropna().unique())

    def list_drivers(self, season: int, event_name: str, session_name: str) -> list[dict]:
        sub = self._session(season, event_name, session_name)
        out = []
        for code, g in sub.groupby("driver_code", sort=True):
            team = g["team"].dropna()
            out.append(
                {
                    "driver_code": str(code),
                    "team": None if team.empty else str(team.iloc[0]),
                    "lap_count": int(len(g)),
                    "valid_lap_count": int(g["is_valid"].fillna(False).sum()),
                }
            )
        return out

    def get_laps(
        self, season: int, event_name: str, session_name: str, driver_code: str | None = None
    ) -> pd.DataFrame:
        sub = self._session(season, event_name, session_name)
        if driver_code is not None:
            sub = sub[sub["driver_code"] == driver_code.upper()]
            if sub.empty:
                raise NotFoundError(
                    f"Driver '{driver_code}' has no laps in {season} {event_name} {session_name}"
                )
        return sub.sort_values(["driver_code", "lap_number"]).reset_index(drop=True)

    # -- helpers -------------------------------------------------------------------
    def _event(self, season: int, event_name: str) -> pd.DataFrame:
        df = self._frame()
        sub = df[(df["season"] == season) & (df["event_name"] == event_name)]
        if sub.empty:
            raise NotFoundError(f"Event '{event_name}' ({season}) is not in the loaded dataset")
        return sub

    def _session(self, season: int, event_name: str, session_name: str) -> pd.DataFrame:
        sub = self._event(season, event_name)
        sub = sub[sub["session_name"] == session_name]
        if sub.empty:
            raise NotFoundError(f"Session '{session_name}' not found for {season} {event_name}")
        return sub

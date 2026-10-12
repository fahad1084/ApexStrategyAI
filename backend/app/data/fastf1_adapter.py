"""Adapter from the FastF1 library to the canonical lap schema.

Only documented FastF1 APIs are used: ``fastf1.Cache.enable_cache``,
``fastf1.get_session``, ``Session.load(laps=..., telemetry=..., weather=...)``,
``Session.laps`` and ``Laps.get_weather_data``. FastF1 is imported lazily so
the web backend does not require it at runtime.

Data © Formula One World Championship Limited, accessed through FastF1 for
non-commercial educational use. This project is not affiliated with F1.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from app.data.cleaning import annotate_validity
from app.data.schema import coerce_canonical
from app.data.source import DataSourceInfo, EventInfo
from app.domain.exceptions import DataUnavailableError, NotFoundError

logger = logging.getLogger(__name__)


def _seconds(td: pd.Series) -> pd.Series:
    return pd.to_timedelta(td).dt.total_seconds()


class FastF1DataAdapter:
    """Loads selected historical sessions through FastF1 with a local cache.

    ``races`` is an explicit allow-list of ``(season, event, session)`` so the
    adapter never downloads whole seasons by default.
    """

    def __init__(self, cache_dir: Path, races: Iterable[tuple[int, str, str]] = ()) -> None:
        self._cache_dir = Path(cache_dir)
        self._races = list(races)
        self._loaded: dict[tuple[int, str, str], pd.DataFrame] = {}
        self._ff1 = None

    # -- FastF1 access ---------------------------------------------------------------
    def _fastf1(self):
        if self._ff1 is None:
            try:
                import fastf1  # noqa: PLC0415 (optional heavy dependency)
            except ImportError as exc:  # pragma: no cover - environment specific
                raise DataUnavailableError(
                    "FastF1 is not installed", hint="pip install -r requirements.txt"
                ) from exc
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            fastf1.Cache.enable_cache(str(self._cache_dir))
            fastf1.set_log_level("WARNING")
            self._ff1 = fastf1
        return self._ff1

    @staticmethod
    def missing_components(s) -> list[str]:
        """Sub-datasets FastF1 failed to load. ``Session.load`` logs such failures
        instead of raising, so they must be checked explicitly."""
        from fastf1.exceptions import DataNotLoadedError  # noqa: PLC0415

        missing = []
        for name in ("weather_data", "race_control_messages", "track_status"):
            try:
                if getattr(s, name) is None:
                    missing.append(name)
            except DataNotLoadedError:
                missing.append(name)
        return missing

    def load_session_laps(self, season: int, event: str | int, session: str = "R",
                          *, require_complete: bool = False) -> pd.DataFrame:
        """Download (or read from cache) one session and return canonical laps.

        ``event`` may be a name or a round number. FastF1's ``RateLimitExceededError``
        is re-raised unchanged so callers can pause instead of hammering the API.
        With ``require_complete`` a session whose weather, race-control messages or
        track status failed to load is rejected rather than stored half-complete.
        """
        ff1 = self._fastf1()
        from fastf1.exceptions import RateLimitExceededError  # noqa: PLC0415

        try:
            s = ff1.get_session(season, event, session)
            # Telemetry is not needed for lap-level modelling; skipping it keeps
            # the cache small. Messages are needed for deleted-lap flags.
            s.load(laps=True, telemetry=False, weather=True, messages=True)
            laps = s.laps
        except RateLimitExceededError:
            raise
        except Exception as exc:
            raise DataUnavailableError(
                f"FastF1 could not load {season} {event} {session}: {exc}",
                hint="Check your network connection or retry later; cached sessions load offline.",
            ) from exc
        if laps is None or len(laps) == 0:
            raise DataUnavailableError(f"FastF1 returned no laps for {season} {event} {session}")
        if require_complete:
            missing = self.missing_components(s)
            if missing:
                raise DataUnavailableError(
                    f"Incomplete FastF1 load for {season} {event} {session}: missing {', '.join(missing)}",
                    hint="Usually a transient API/rate-limit problem; re-run the download later.",
                )

        weather = None
        try:
            weather = laps.get_weather_data().reset_index(drop=True)
        except Exception:  # weather is optional; absence stays NA
            logger.warning("No weather data for %s %s %s", season, event, session)

        laps = pd.DataFrame(laps).reset_index(drop=True)
        ev = s.event
        out = pd.DataFrame(
            {
                "season": season,
                "round": int(ev["RoundNumber"]),
                "event_name": str(ev["EventName"]),
                "event_date": pd.Timestamp(ev["EventDate"]).date().isoformat(),
                "session_name": str(s.name),
                "driver_code": laps["Driver"].astype("string"),
                "team": laps["Team"].astype("string"),
                "lap_number": laps["LapNumber"],
                "lap_time_seconds": _seconds(laps["LapTime"]),
                "stint_number": laps["Stint"],
                "compound": laps["Compound"],
                "tyre_life": laps["TyreLife"],
                "fresh_tyre": laps["FreshTyre"],
                # A recorded PitIn/PitOut timestamp marks in/out laps.
                "pit_in": laps["PitInTime"].notna(),
                "pit_out": laps["PitOutTime"].notna(),
                "track_status": laps["TrackStatus"].astype("string"),
                "is_accurate": laps["IsAccurate"],
                "deleted": laps["Deleted"],
            }
        )
        if weather is not None and len(weather) == len(out):
            out["air_temp"] = weather["AirTemp"].to_numpy()
            out["track_temp"] = weather["TrackTemp"].to_numpy()
            out["rainfall"] = weather["Rainfall"].to_numpy()
        return annotate_validity(coerce_canonical(out))

    # -- RaceDataSource over the allow-list -----------------------------------------
    def _all(self) -> pd.DataFrame:
        for key in self._races:
            if key not in self._loaded:
                self._loaded[key] = self.load_session_laps(*key)
        if not self._loaded:
            raise DataUnavailableError("No FastF1 sessions configured")
        return pd.concat(self._loaded.values(), ignore_index=True)

    def info(self) -> DataSourceInfo:
        n = sum(len(v) for v in self._loaded.values())
        return DataSourceInfo(
            name="fastf1-live-cache",
            description="Sessions loaded on demand through FastF1 (local cache)",
            path=None,
            is_sample=False,
            lap_count=n,
        )

    def is_available(self) -> bool:
        return bool(self._races)

    def list_seasons(self) -> list[int]:
        return sorted({k[0] for k in self._races})

    def list_events(self, season: int) -> list[EventInfo]:
        df = self._all()
        sub = df[df["season"] == season].drop_duplicates("event_name")
        if sub.empty:
            raise NotFoundError(f"Season {season} not configured")
        return [
            EventInfo(season, int(r["round"]), str(r["event_name"]), str(r["event_date"]))
            for _, r in sub.sort_values("round").iterrows()
        ]

    def list_sessions(self, season: int, event_name: str) -> list[str]:
        df = self._all()
        sub = df[(df["season"] == season) & (df["event_name"] == event_name)]
        if sub.empty:
            raise NotFoundError(f"Event '{event_name}' not configured")
        return sorted(sub["session_name"].unique().tolist())

    def list_drivers(self, season: int, event_name: str, session_name: str) -> list[dict]:
        laps = self.get_laps(season, event_name, session_name)
        return [
            {
                "driver_code": str(c),
                "team": None if g["team"].dropna().empty else str(g["team"].dropna().iloc[0]),
                "lap_count": int(len(g)),
                "valid_lap_count": int(g["is_valid"].fillna(False).sum()),
            }
            for c, g in laps.groupby("driver_code")
        ]

    def get_laps(
        self, season: int, event_name: str, session_name: str, driver_code: str | None = None
    ) -> pd.DataFrame:
        df = self._all()
        sub = df[
            (df["season"] == season)
            & (df["event_name"] == event_name)
            & (df["session_name"] == session_name)
        ]
        if driver_code:
            sub = sub[sub["driver_code"] == driver_code.upper()]
        if sub.empty:
            raise NotFoundError("No laps for the requested selection")
        return sub.sort_values(["driver_code", "lap_number"]).reset_index(drop=True)

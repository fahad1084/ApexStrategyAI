"""Race selection, dataset assembly and event-grouped chronological splitting."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

# Deliberately small, mostly dry selection of completed races. 2023 events feed
# train/validation; 2024 events are the untouched chronological test set.
DEFAULT_RACES: list[tuple[int, str, str]] = [
    (2023, "Bahrain", "R"),
    (2023, "Saudi Arabia", "R"),
    (2023, "Azerbaijan", "R"),
    (2023, "Miami", "R"),
    (2023, "Spain", "R"),
    (2023, "Canada", "R"),
    (2023, "Austria", "R"),
    (2023, "Great Britain", "R"),
    (2023, "Hungary", "R"),
    (2023, "Belgium", "R"),
    (2023, "Italy", "R"),
    (2023, "Singapore", "R"),
    (2024, "Bahrain", "R"),
    (2024, "Saudi Arabia", "R"),
    (2024, "Australia", "R"),
    (2024, "Japan", "R"),
    (2024, "China", "R"),
]

EVENT_KEY = ["season", "event_name", "session_name"]

# A race is treated as "completed" only once this long after its scheduled start,
# so in-progress or just-finished sessions (incomplete timing data) are skipped.
MIN_HOURS_AFTER_RACE_START = 6


@dataclass(frozen=True)
class RaceRef:
    season: int
    round: int
    event_name: str
    race_start_utc: str


def completed_races(schedule: pd.DataFrame, season: int, now_utc: pd.Timestamp) -> list[RaceRef]:
    """Completed Grand Prix races from a FastF1 ``EventSchedule`` (testing excluded).

    Uses the documented schedule columns ``RoundNumber``, ``EventName``,
    ``EventFormat``, ``Session5`` (the race in every format) and ``Session5DateUtc``.
    Sprint races are not included — only the main race session.
    """
    out = []
    for _, ev in schedule.iterrows():
        if str(ev.get("EventFormat", "")).lower() == "testing" or int(ev["RoundNumber"]) == 0:
            continue
        if str(ev.get("Session5", "")) != "Race":
            continue
        start = pd.Timestamp(ev["Session5DateUtc"])
        if pd.isna(start):
            continue
        if start.tzinfo is None:
            start = start.tz_localize("UTC")
        if start + pd.Timedelta(hours=MIN_HOURS_AFTER_RACE_START) > now_utc:
            continue
        out.append(RaceRef(season, int(ev["RoundNumber"]), str(ev["EventName"]), start.isoformat()))
    return out


def parse_seasons(values: list[str]) -> list[int]:
    """Accept ``2020 2021`` or ``2020-2026``."""
    seasons: list[int] = []
    for v in values:
        if "-" in v:
            a, b = (int(x) for x in v.split("-", 1))
            if a > b:
                raise ValueError(f"Invalid season range {v}")
            seasons.extend(range(a, b + 1))
        else:
            seasons.append(int(v))
    return sorted(set(seasons))


@dataclass(frozen=True)
class SplitAssignment:
    train: list[str]
    val: list[str]
    test: list[str]

    def as_dict(self) -> dict[str, list[str]]:
        return {"train": self.train, "val": self.val, "test": self.test}


def event_id(season: int, event_name: str, session_name: str) -> str:
    return f"{season} {event_name} ({session_name})"


def add_event_id(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["event_id"] = [
        event_id(int(s), str(e), str(n))
        for s, e, n in zip(out["season"], out["event_name"], out["session_name"], strict=True)
    ]
    return out


def chronological_event_split(
    df: pd.DataFrame, test_seasons: list[int], n_val_events: int,
    val_seasons: list[int] | None = None, train_seasons: list[int] | None = None,
) -> SplitAssignment:
    """Whole events go to exactly one split.

    Test = every event in ``test_seasons``. Validation = every event in
    ``val_seasons`` if given, otherwise the chronologically last ``n_val_events``
    of the remaining events. Train = the remaining events (optionally restricted to
    ``train_seasons``). Raises if the splits overlap or are not in time order.
    """
    events = (
        add_event_id(df)[["event_id", "season", "event_date", "round"]]
        .drop_duplicates("event_id")
        .sort_values(["event_date", "season", "round"])
    )
    test_mask = events["season"].isin(test_seasons)
    test = events[test_mask]["event_id"].tolist()
    if not test:
        raise ValueError(f"No events found for test seasons {test_seasons}")
    rest = events[~test_mask]
    if val_seasons:
        if set(val_seasons) & set(test_seasons):
            raise ValueError("Validation and test seasons must differ")
        val = rest[rest["season"].isin(val_seasons)]["event_id"].tolist()
        train_df = rest[~rest["season"].isin(val_seasons)]
        if not val:
            raise ValueError(f"No events found for validation seasons {val_seasons}")
    else:
        ids = rest["event_id"].tolist()
        if len(ids) <= n_val_events:
            raise ValueError(f"Need more than {n_val_events} non-test events for a validation split; got {len(ids)}")
        val = ids[-n_val_events:] if n_val_events > 0 else []
        train_df = rest[~rest["event_id"].isin(val)]
    if train_seasons:
        train_df = train_df[train_df["season"].isin(train_seasons)]
    train = train_df["event_id"].tolist()
    if not train:
        raise ValueError("Training split is empty")

    dates = events.set_index("event_id")["event_date"]
    if val and test and not (dates[train].max() < dates[val].min() and dates[val].max() < dates[test].min()):
        raise ValueError("Split is not chronological: train < validation < test must hold")
    return SplitAssignment(train=train, val=val, test=test)

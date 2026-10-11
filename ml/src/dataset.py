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
    df: pd.DataFrame, test_seasons: list[int], n_val_events: int
) -> SplitAssignment:
    """Whole events go to exactly one split.

    Test = every event in ``test_seasons``. Validation = the chronologically last
    ``n_val_events`` of the remaining events. Train = everything earlier.
    """
    events = (
        add_event_id(df)[["event_id", "season", "event_date", "round"]]
        .drop_duplicates("event_id")
        .sort_values(["event_date", "season", "round"])
    )
    test = events[events["season"].isin(test_seasons)]["event_id"].tolist()
    rest = events[~events["season"].isin(test_seasons)]["event_id"].tolist()
    if len(rest) <= n_val_events:
        raise ValueError(
            f"Need more than {n_val_events} non-test events for a validation split; got {len(rest)}"
        )
    val = rest[-n_val_events:] if n_val_events > 0 else []
    train = rest[: len(rest) - n_val_events]
    if not test:
        raise ValueError(f"No events found for test seasons {test_seasons}")
    return SplitAssignment(train=train, val=val, test=test)

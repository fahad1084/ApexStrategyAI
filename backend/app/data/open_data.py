"""Adapter for the small open-data files written by ``ml/scripts/fetch_open_data.py``.

``results.json`` holds race and sprint results, final standings and the next season's calendar
(Jolpica F1 API). ``circuits.json`` holds circuit names, locations and outlines (bacinger/
f1-circuits, MIT) plus the season|round -> circuit mapping. Both are read once and cached.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.domain.exceptions import DataUnavailableError

FETCH_HINT = "Run `python ml/scripts/fetch_open_data.py` to download results and circuit outlines."


class OpenDataStore:
    def __init__(self, results_path: Path, circuits_path: Path) -> None:
        self._results_path = results_path
        self._circuits_path = circuits_path
        self._results: dict | None = None
        self._circuits: dict | None = None

    def _load(self, path: Path) -> dict:
        if not path.exists():
            raise DataUnavailableError(f"{path.name} not found", hint=FETCH_HINT)
        return json.loads(path.read_text(encoding="utf-8"))

    @property
    def results(self) -> dict:
        if self._results is None:
            self._results = self._load(self._results_path)
        return self._results

    @property
    def circuits(self) -> dict:
        if self._circuits is None:
            self._circuits = self._load(self._circuits_path)
        return self._circuits

    def seasons(self) -> list[int]:
        return sorted(int(s) for s in self.results["seasons"])

    def season(self, season: int) -> dict | None:
        return self.results["seasons"].get(str(season))

    def next_season(self) -> dict:
        return self.results.get("next_season") or {"season": None, "races": []}

    def circuit_id(self, season: int, round_: int | None) -> str | None:
        if round_ is None:
            return None
        return self.circuits["events"].get(f"{season}|{round_}")

    def circuit(self, circuit_id: str | None) -> dict | None:
        if circuit_id is None:
            return None
        c = self.circuits["circuits"].get(circuit_id)
        return None if c is None else {"circuit_id": circuit_id, **c}

    def has_circuits(self) -> bool:
        return self._circuits_path.exists()

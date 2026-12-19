"""SeasonTrends use case: how races were actually run across a season, from recorded laps.

Per race: how many stops the classified drivers made, the most common compound order, when the
first stop came and how many laps were neutralised. Across the season: tyre usage and teammate
race-pace head-to-heads. Everything is derived from the lap data; no results feed is needed.
"""

from __future__ import annotations

import threading
from collections import Counter

import pandas as pd

from app.data.source import RaceDataSource
from app.domain.exceptions import NotFoundError
from app.services.comparison_service import completed_pit_laps
from app.services.race_service import stints_from_laps
from app.services.replay_service import track_state

# A driver counts as "classified" for strategy statistics when they completed this share of the
# race distance (lapped finishers included, early retirements excluded).
CLASSIFIED_SHARE = 0.9
# Teammate pace is compared only when both drivers have this many representative laps in the race.
MIN_PACE_LAPS = 10
LETTER = {"SOFT": "S", "MEDIUM": "M", "HARD": "H", "INTERMEDIATE": "I", "WET": "W"}


def compound_order(stints: list[dict]) -> str:
    """Compound letters in stint order, e.g. 'M-H' or 'S-H-M'; '?' for unknown compounds."""
    return "-".join(LETTER.get(s["compound"] or "", "?") for s in stints)


class TrendsService:
    def __init__(self, source: RaceDataSource) -> None:
        self._source = source
        self._cache: dict[int, dict] = {}  # the dataset is static while the API runs
        self._lock = threading.Lock()

    def season(self, season: int) -> dict:
        with self._lock:
            if season not in self._cache:
                self._cache[season] = self._build(season)
            return self._cache[season]

    def _build(self, season: int) -> dict:
        events = self._source.list_events(season)
        if not events:
            raise NotFoundError(f"No races for season {season}",
                                hint=f"Available seasons: {self._source.list_seasons()}")

        races, compound_laps = [], Counter()
        pace: dict[tuple[str, str], dict[str, float]] = {}  # (event, team) -> driver -> median pace
        for ev in events:
            if "Race" not in self._source.list_sessions(season, ev.event_name):
                continue
            laps = self._source.get_laps(season, ev.event_name, "Race")
            total = int(laps["lap_number"].max())
            compound_laps.update(laps["compound"].dropna().astype(str))

            stops, orders, first_stops = Counter(), Counter(), []
            for code, dl in laps.groupby("driver_code"):
                dl = dl.sort_values("lap_number")
                team = dl["team"].dropna()
                valid = dl.loc[dl["is_valid"].fillna(False), "lap_time_seconds"]
                if not team.empty and len(valid) >= MIN_PACE_LAPS:
                    pace.setdefault((ev.event_name, str(team.iloc[0])), {})[str(code)] = float(valid.median())
                if int(dl["lap_number"].max()) < CLASSIFIED_SHARE * total:
                    continue
                pits = completed_pit_laps(dl)
                stints = stints_from_laps(dl)
                stops[min(len(pits), 3)] += 1
                if stints:
                    orders[compound_order(stints)] += 1
                if pits:
                    first_stops.append(pits[0] / total)

            states = laps.groupby("lap_number")["track_status"].apply(
                lambda s: track_state([str(x) for x in s.dropna()]))
            classified = sum(stops.values())
            races.append({
                "round": ev.round,
                "event_name": ev.event_name,
                "event_date": ev.event_date,
                "total_laps": total,
                "classified_drivers": classified,
                "stops": {"0": stops[0], "1": stops[1], "2": stops[2], "3+": stops[3]},
                "most_common_order": orders.most_common(1)[0][0] if orders else None,
                "orders": [{"order": o, "drivers": n} for o, n in orders.most_common(4)],
                "median_first_stop_share": (None if not first_stops
                                            else round(float(pd.Series(first_stops).median()), 3)),
                "sc_laps": int((states == "sc").sum()),
                "vsc_laps": int((states == "vsc").sum()),
                "red_flag": bool((states == "red").any()),
            })

        all_stops = Counter()
        for r in races:
            for k, v in r["stops"].items():
                all_stops[k] += v
        drivers_total = sum(all_stops.values())
        laps_total = sum(compound_laps.values())
        return {
            "season": season,
            "races": races,
            "summary": {
                "races": len(races),
                "classified_starts": drivers_total,
                "stop_share": {k: (round(v / drivers_total, 3) if drivers_total else 0.0)
                               for k, v in all_stops.items()},
                "average_stops": round(sum((3 if k == "3+" else int(k)) * v for k, v in all_stops.items())
                                       / drivers_total, 2) if drivers_total else None,
                "races_with_safety_car": sum(1 for r in races if r["sc_laps"] > 0),
                "races_with_vsc": sum(1 for r in races if r["vsc_laps"] > 0),
            },
            "tyre_usage": [{"compound": c, "laps": n, "share": round(n / laps_total, 3)}
                           for c, n in compound_laps.most_common()] if laps_total else [],
            "teammates": self._teammates(pace),
            "notes": [
                "Strategy counts use drivers who completed at least 90% of the race distance.",
                "Stops are completed pit stops (in-lap followed by an out-lap); drive-throughs may count as stops.",
                "Teammate pace is the median representative lap per race; races where either driver has fewer "
                f"than {MIN_PACE_LAPS} representative laps are skipped.",
            ],
        }

    @staticmethod
    def _teammates(pace: dict[tuple[str, str], dict[str, float]]) -> list[dict]:
        pairs: dict[tuple[str, str, str], list[float]] = {}
        for (_event, team), drivers in pace.items():
            if len(drivers) != 2:
                continue  # skip races where a team had a substitute or only one valid driver
            a, b = sorted(drivers)
            pairs.setdefault((team, a, b), []).append(drivers[a] - drivers[b])
        out = []
        for (team, a, b), gaps in pairs.items():
            s = pd.Series(gaps)
            out.append({
                "team": team, "driver_a": a, "driver_b": b, "races": len(gaps),
                "a_faster": int((s < 0).sum()), "b_faster": int((s > 0).sum()),
                "median_gap_seconds": round(float(s.median()), 3),  # a minus b: negative = a faster
            })
        return sorted(out, key=lambda p: (p["team"], -p["races"]))

"""CircuitGuide use case: a profile of every circuit raced in the dataset, for previewing a season.

Each profile combines the circuit's outline and location (open data) with how its races actually
went (recorded laps, via TrendsService): typical stops and compound order, first-stop timing and
how often a safety car or VSC came out. When the next season's calendar is published, the guide
follows its order and flags circuits with no history in the data.
"""

from __future__ import annotations

import threading
from collections import Counter
from statistics import median

from app.data.open_data import OpenDataStore
from app.data.source import RaceDataSource
from app.services.trends_service import TrendsService


class CircuitService:
    def __init__(self, source: RaceDataSource, store: OpenDataStore, trends: TrendsService) -> None:
        self._source = source
        self._store = store
        self._trends = trends
        self._guide: dict | None = None
        self._lock = threading.Lock()

    def guide(self) -> dict:
        with self._lock:
            if self._guide is None:
                self._guide = self._build()
            return self._guide

    def _build(self) -> dict:
        history: dict[str, list[dict]] = {}
        for season in self._source.list_seasons():
            for race in self._trends.season(season)["races"]:
                cid = self._store.circuit_id(season, race["round"])
                if cid is not None:
                    history.setdefault(cid, []).append({**race, "season": season})

        profiles = {cid: self._profile(cid, races) for cid, races in history.items()}
        nxt = self._store.next_season()
        calendar = [{**r, "has_history": r["circuit_id"] in profiles,
                     "circuit_name": (self._store.circuit(r["circuit_id"]) or {}).get("name")}
                    for r in nxt["races"]]
        ordered = sorted(profiles.values(), key=lambda p: (-p["last_season"], p["name"]))
        return {
            "circuits": ordered,
            "next_season": {"season": nxt["season"], "published": bool(calendar), "calendar": calendar},
            "notes": [
                "Profiles summarise the races in this dataset (lap data 2020 onwards), not all-time history.",
                "Stops and compound orders count drivers who completed at least 90% of the race.",
                self._store.circuits["note"],
                self._store.circuits["source"],
            ],
        }

    def _profile(self, cid: str, races: list[dict]) -> dict:
        info = self._store.circuit(cid) or {"name": cid}
        stops, orders = Counter(), Counter()
        for r in races:
            for k, v in r["stops"].items():
                stops[k] += v
            for o in r["orders"]:
                orders[o["order"]] += o["drivers"]
        drivers = sum(stops.values())
        first = [r["median_first_stop_share"] for r in races if r["median_first_stop_share"] is not None]
        return {
            "circuit_id": cid,
            "name": info.get("name", cid),
            "locality": info.get("locality"),
            "country": info.get("country"),
            "length_m": info.get("length_m"),
            "outline": info.get("outline"),
            "seasons": sorted({r["season"] for r in races}),
            "last_season": max(r["season"] for r in races),
            "races": len(races),
            "typical_laps": int(median(r["total_laps"] for r in races)),
            "average_stops": round(sum((3 if k == "3+" else int(k)) * v for k, v in stops.items()) / drivers, 2)
            if drivers else None,
            "one_stop_share": round(stops["1"] / drivers, 3) if drivers else None,
            "common_orders": [{"order": o, "drivers": n} for o, n in orders.most_common(3)],
            "median_first_stop_share": round(median(first), 3) if first else None,
            "safety_car_rate": round(sum(r["sc_laps"] > 0 for r in races) / len(races), 3),
            "vsc_rate": round(sum(r["vsc_laps"] > 0 for r in races) / len(races), 3),
            "red_flags": sum(r["red_flag"] for r in races),
        }

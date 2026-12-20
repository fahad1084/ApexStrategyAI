"""ReplayRace use case: the running order lap by lap, reconstructed from recorded lap times.

The dataset has lap times but no position or timing-loop data, so the order after each lap is
rebuilt from every driver's cumulative race time (how a lap chart is drawn). A missing lap time
is filled with the field's median for that lap and flagged as estimated, so one gap does not
drop a driver from the order. The track outline, when available, comes from the open circuit data.
"""

from __future__ import annotations

import math

import pandas as pd

from app.data.open_data import OpenDataStore
from app.data.source import RaceDataSource
from app.domain.exceptions import DataUnavailableError, InsufficientDataError

# FastF1 TrackStatus codes (see app.data.cleaning): strongest state first.
TRACK_STATES: list[tuple[str, str]] = [("5", "red"), ("4", "sc"), ("6", "vsc"), ("7", "vsc"), ("2", "yellow")]


def track_state(codes: list[str]) -> str:
    """Strongest neutralisation recorded on a lap by any driver: red > sc > vsc > yellow > green."""
    joined = "".join(codes)
    for code, state in TRACK_STATES:
        if code in joined:
            return state
    return "green"


def _opt(v: object) -> object:
    if v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v)):
        return None
    return v


class ReplayService:
    def __init__(self, source: RaceDataSource, store: OpenDataStore | None = None) -> None:
        self._source = source
        self._store = store

    def replay(self, season: int, event_name: str, session_name: str) -> dict:
        df = self._source.get_laps(season, event_name, session_name).sort_values(["driver_code", "lap_number"])
        total_laps = int(df["lap_number"].max())
        times = df.pivot_table(index="driver_code", columns="lap_number", values="lap_time_seconds", aggfunc="first")
        times = times.reindex(columns=range(1, total_laps + 1))
        field_median = times.median(axis=0)
        last_lap = df.groupby("driver_code")["lap_number"].max()
        if field_median.isna().all():
            raise InsufficientDataError("No lap times recorded for this session")

        # Cumulative race time per driver, gaps filled with the field median for that lap.
        cumulative: dict[str, list[float]] = {}
        estimated: dict[str, set[int]] = {}
        for code, row in times.iterrows():
            n = int(last_lap[code])
            own_median = float(row.median()) if row.notna().any() else float(field_median.median())
            total, cum, est = 0.0, [], set()
            for lap in range(1, n + 1):
                t = row[lap]
                if pd.isna(t):
                    t = field_median[lap] if not pd.isna(field_median[lap]) else own_median
                    est.add(lap)
                total += float(t)
                cum.append(total)
            cumulative[str(code)] = cum
            estimated[str(code)] = est

        info = {(str(r.driver_code), int(r.lap_number)): r for r in df.itertuples(index=False)}
        winner_total = min(c[total_laps - 1] for c in cumulative.values() if len(c) == total_laps) \
            if any(len(c) == total_laps for c in cumulative.values()) else None

        laps_out = []
        for lap in range(1, total_laps + 1):
            running = sorted((c[lap - 1], code) for code, c in cumulative.items() if len(c) >= lap)
            if not running:
                continue
            leader_time = running[0][0]
            order = []
            for pos, (cum, code) in enumerate(running, start=1):
                r = info.get((code, lap))
                order.append({
                    "driver_code": code,
                    "position": pos,
                    "cumulative_seconds": round(cum, 3),
                    "gap_to_leader_seconds": round(cum - leader_time, 3),
                    "interval_seconds": None if pos == 1 else round(cum - running[pos - 2][0], 3),
                    "lap_time_seconds": None if r is None else _opt(r.lap_time_seconds),
                    "lap_time_estimated": lap in estimated[code],
                    "compound": None if r is None else _opt(r.compound),
                    "tyre_life": None if r is None else _opt(r.tyre_life),
                    "pit_in": r is not None and bool(_opt(r.pit_in)),
                    "pit_out": r is not None and bool(_opt(r.pit_out)),
                })
            codes = [str(info[(c, lap)].track_status) for _, c in running
                     if (c, lap) in info and _opt(info[(c, lap)].track_status) is not None]
            leader = cumulative[running[0][1]]
            laps_out.append({
                "lap": lap,
                "track_state": track_state(codes),
                "leader_lap_time_seconds": round(leader[lap - 1] - (leader[lap - 2] if lap > 1 else 0.0), 3),
                "order": order,
            })

        drivers = []
        teams = df.groupby("driver_code")["team"].agg(lambda s: s.dropna().iloc[0] if s.notna().any() else None)
        for code, cum in cumulative.items():
            # Classified if the driver was still running when the winner finished (lapped cars
            # finish with fewer laps); otherwise the car retired.
            finished = winner_total is not None and (len(cum) == total_laps or cum[-1] >= winner_total - 1.0)
            drivers.append({
                "driver_code": code,
                "team": _opt(teams.get(code)),
                "laps_completed": len(cum),
                "status": "finished" if finished else "retired",
                "estimated_laps": sorted(estimated[code]),
            })
        final = {o["driver_code"]: o["position"] for o in laps_out[-1]["order"]} if laps_out else {}
        drivers.sort(key=lambda d: (d["status"] != "finished", -d["laps_completed"], final.get(d["driver_code"], 99)))

        return {
            "season": season,
            "event_name": event_name,
            "session_name": session_name,
            "total_laps": total_laps,
            "circuit": self._circuit(season, df),
            "drivers": drivers,
            "laps": laps_out,
            "estimated_lap_times": sum(len(e) for e in estimated.values()),
            "notes": [
                "Running order after each lap is rebuilt from cumulative lap times; it can differ from "
                "official positions when cars are a lap down or times are missing.",
                "Missing lap times are filled with the field's median for that lap and marked as estimated.",
                "The track view uses the circuit's real outline when one is available (otherwise a schematic). "
                "Each car moves along it on its own lap times; within a lap its position is interpolated.",
            ],
        }

    def _circuit(self, season: int, df: pd.DataFrame) -> dict | None:
        """The circuit outline for this race, or None when open data is missing or has no match."""
        if self._store is None or df["round"].dropna().empty:
            return None
        try:
            c = self._store.circuit(self._store.circuit_id(season, int(df["round"].dropna().iloc[0])))
        except DataUnavailableError:
            return None
        if c is None or not c.get("outline"):
            return None
        return {"circuit_id": c["circuit_id"], "name": c["name"], "length_m": c.get("length_m"),
                "outline": c["outline"], "oriented": bool(c.get("oriented"))}

"""SeasonReview use case: champions, standings, race winners and the points race, from results.

Results come from the open-data file (Jolpica F1 API), so a season can be reviewed in full even
where lap-by-lap timing is not available.
"""

from __future__ import annotations

from collections import defaultdict

from app.data.open_data import OpenDataStore
from app.domain.exceptions import NotFoundError

PROGRESSION_DRIVERS = 4  # drivers in the points-race chart (one per series colour)


class ReviewService:
    def __init__(self, store: OpenDataStore) -> None:
        self._store = store

    def review(self, season: int) -> dict:
        data = self._store.season(season)
        if data is None:
            raise NotFoundError(f"No results for season {season}", hint=f"Available: {self._store.seasons()}")
        races = [r for r in data["races"] if r["results"]]
        scheduled = len(data["races"])

        stats: dict[str, dict] = defaultdict(lambda: {"wins": 0, "podiums": 0, "poles": 0, "dnfs": 0, "starts": 0,
                                                      "sprint_wins": 0, "best_finish": None})
        names, teams = {}, {}
        cumulative: dict[str, float] = defaultdict(float)
        progression = []
        winners = []
        for race in races:
            for r in race["results"]:
                s = stats[r["code"]]
                names[r["code"]], teams[r["code"]] = r["driver"], r["team"]
                s["starts"] += 1
                s["wins"] += r["position"] == 1
                s["podiums"] += r["position"] <= 3
                s["poles"] += r["grid"] == 1
                # Classified finishers have a numeric position text; anything else (R, D, W, ...) did not finish.
                s["dnfs"] += not r["position_text"].isdigit()
                if r["position_text"].isdigit():
                    s["best_finish"] = min(s["best_finish"] or 99, r["position"])
                cumulative[r["code"]] += r["points"]
            for r in race["sprint"]:
                cumulative[r["code"]] += r["points"]
                stats[r["code"]]["sprint_wins"] += r["position"] == 1
            progression.append({"round": race["round"], "points": dict(cumulative)})
            top3 = race["results"][:3]
            pole = next((r for r in race["results"] if r["grid"] == 1), None)
            winners.append({
                "round": race["round"], "race_name": race["race_name"], "date": race["date"],
                "winner": top3[0]["code"], "winner_name": top3[0]["driver"], "team": top3[0]["team"],
                "podium": [r["code"] for r in top3],
                "pole": None if pole is None else pole["code"],
                "from_pole": pole is not None and pole["code"] == top3[0]["code"],
                "had_sprint": bool(race["sprint"]),
            })

        standings = data["driver_standings"]
        top = [s["code"] for s in standings[:PROGRESSION_DRIVERS]] or sorted(
            cumulative, key=cumulative.get, reverse=True)[:PROGRESSION_DRIVERS]
        drivers = [{
            "code": s["code"], "driver": s["driver"], "team": s["team"], "position": s["position"],
            "points": s["points"], **{k: v for k, v in stats[s["code"]].items()},
        } for s in standings]
        complete = len(races) == scheduled and data["standings_after_round"] == scheduled
        return {
            "season": season,
            "scheduled_races": scheduled,
            "completed_races": len(races),
            "complete": complete,
            "champion": standings[0] if standings and complete else None,
            "constructors_champion": (data["constructor_standings"][0]
                                      if data["constructor_standings"] and complete else None),
            "leader": standings[0] if standings else None,
            "drivers": drivers,
            "constructors": data["constructor_standings"],
            "winners": winners,
            "different_winners": len({w["winner"] for w in winners}),
            "progression": {
                "drivers": top,
                "names": {c: names.get(c, c) for c in top},
                "rounds": [{"round": p["round"], **{c: p["points"].get(c, 0.0) for c in top}} for p in progression],
            },
            "source": self._store.results["source"],
            "fetched_at": self._store.results.get("fetched_at"),
        }

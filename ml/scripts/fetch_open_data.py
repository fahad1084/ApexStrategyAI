"""Fetch race results and circuit outlines from free, public sources (no F1TV account needed).

* Results, sprint results, final standings and calendars come from the Jolpica F1 API, the
  community successor of the Ergast API (https://api.jolpi.ca/ergast/).
* Circuit outlines come from the ``bacinger/f1-circuits`` GeoJSON dataset (MIT licence,
  https://github.com/bacinger/f1-circuits). Each race is matched to its outline by the circuit's
  coordinates, so no hand-written name mapping is needed.

Outputs (small, committed): ``<out-dir>/results.json`` and ``<out-dir>/circuits.json``.

Examples:
    python ml/scripts/fetch_open_data.py                       # seasons 2020-2026
    python ml/scripts/fetch_open_data.py --seasons 2024-2026 --delay 0.5
"""

from __future__ import annotations

import argparse
import json
import math
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

JOLPICA = "https://api.jolpi.ca/ergast/f1"
GEOJSON_URL = "https://raw.githubusercontent.com/bacinger/f1-circuits/master/f1-circuits.geojson"
USER_AGENT = "ApexStrategyAI/1.0 (open-data fetch; non-commercial)"
MAX_MATCH_KM = 5.0  # a circuit's API coordinates must be this close to its outline
MAX_OUTLINE_POINTS = 400


def get_json(url: str, delay: float, retries: int = 6) -> dict:
    """GET a JSON document politely: pause before each request and back off on HTTP 429."""
    for attempt in range(retries + 1):
        time.sleep(delay)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == retries:
                raise
            wait = int(e.headers.get("Retry-After") or 0) or min(30 * 2 ** attempt, 600)
            print(f"  rate limited; waiting {wait} s before retrying")
            time.sleep(wait)
    raise RuntimeError("unreachable")


def paged(path: str, table: str, key: str, delay: float) -> list[dict]:
    """All rows of a Jolpica table, following its limit/offset paging."""
    out, offset = [], 0
    while True:
        data = get_json(f"{JOLPICA}/{path}.json?limit=100&offset={offset}", delay)["MRData"]
        rows = data[table][key]
        out.extend(rows)
        offset += int(data["limit"])
        if offset >= int(data["total"]) or not rows:
            return out


def merge_races(rows: list[dict], field: str) -> dict[int, list[dict]]:
    """Paged result tables can split one race across pages; merge them by round."""
    by_round: dict[int, list[dict]] = {}
    for race in rows:
        by_round.setdefault(int(race["round"]), []).extend(race.get(field, []))
    return by_round


def result_row(r: dict) -> dict:
    d, c = r["Driver"], r["Constructor"]
    return {
        "position": int(r["position"]),
        "position_text": r["positionText"],  # "R" retired, "D" disqualified, ...
        "code": d.get("code") or d["familyName"][:3].upper(),
        "driver": f"{d['givenName']} {d['familyName']}",
        "team": c["name"],
        "grid": int(r.get("grid") or 0),
        "laps": int(r.get("laps") or 0),
        "status": r.get("status", ""),
        "points": float(r.get("points") or 0),
    }


def fetch_season(season: int, delay: float) -> dict:
    schedule = get_json(f"{JOLPICA}/{season}.json", delay)["MRData"]["RaceTable"]["Races"]
    results = merge_races(paged(f"{season}/results", "RaceTable", "Races", delay), "Results")
    sprints = merge_races(paged(f"{season}/sprint", "RaceTable", "Races", delay), "SprintResults")
    ds = get_json(f"{JOLPICA}/{season}/driverstandings.json", delay)["MRData"]["StandingsTable"]["StandingsLists"]
    cs = get_json(f"{JOLPICA}/{season}/constructorstandings.json", delay)["MRData"]["StandingsTable"]["StandingsLists"]
    races = []
    for race in schedule:
        rnd = int(race["round"])
        races.append({
            "round": rnd,
            "race_name": race["raceName"],
            "date": race["date"],
            "circuit_id": race["Circuit"]["circuitId"],
            "results": [result_row(r) for r in results.get(rnd, [])],
            "sprint": [result_row(r) for r in sprints.get(rnd, [])],
        })
    return {
        "races": races,
        "standings_after_round": int(ds[0]["round"]) if ds else None,
        "driver_standings": [{
            "position": int(s.get("position") or 0),
            "code": s["Driver"].get("code") or s["Driver"]["familyName"][:3].upper(),
            "driver": f"{s['Driver']['givenName']} {s['Driver']['familyName']}",
            "team": s["Constructors"][-1]["name"] if s["Constructors"] else None,
            "points": float(s["points"]), "wins": int(s["wins"]),
        } for s in (ds[0]["DriverStandings"] if ds else [])],
        "constructor_standings": [{
            "position": int(s.get("position") or 0), "team": s["Constructor"]["name"],
            "points": float(s["points"]), "wins": int(s["wins"]),
        } for s in (cs[0]["ConstructorStandings"] if cs else [])],
    }


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def normalised_outline(coords: list[list[float]]) -> list[list[float]]:
    """Project lon/lat to a flat local plane, flip y for screen drawing and scale into a unit box."""
    lat0 = sum(c[1] for c in coords) / len(coords)
    k = math.cos(math.radians(lat0))
    pts = [(c[0] * k, -c[1]) for c in coords]
    step = max(1, math.ceil(len(pts) / MAX_OUTLINE_POINTS))
    pts = pts[::step]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    return [[round((x - min(xs)) / span, 4), round((y - min(ys)) / span, 4)] for x, y in pts]


def build_circuits(seasons_data: dict[int, dict], seasons: list[int], delay: float) -> dict:
    features = get_json(GEOJSON_URL, 0)["features"]
    api_circuits: dict[str, dict] = {}
    for season in seasons:
        for c in get_json(f"{JOLPICA}/{season}/circuits.json?limit=100", delay)["MRData"]["CircuitTable"]["Circuits"]:
            api_circuits[c["circuitId"]] = c

    circuits = {}
    for cid, c in api_circuits.items():
        lat, lon = float(c["Location"]["lat"]), float(c["Location"]["long"])
        best, best_km = None, math.inf
        for f in features:
            coords = f["geometry"]["coordinates"]
            clat = sum(p[1] for p in coords) / len(coords)
            clon = sum(p[0] for p in coords) / len(coords)
            km = haversine_km(lat, lon, clat, clon)
            if km < best_km:
                best, best_km = f, km
        match = best if best_km <= MAX_MATCH_KM else None
        circuits[cid] = {
            "name": c["circuitName"],
            "locality": c["Location"]["locality"],
            "country": c["Location"]["country"],
            "length_m": match["properties"].get("length") if match else None,
            "outline": normalised_outline(match["geometry"]["coordinates"]) if match else None,
            "outline_source_id": match["properties"]["id"] if match else None,
        }
    events = {f"{s}|{r['round']}": r["circuit_id"] for s, d in seasons_data.items() for r in d["races"]}
    return {
        "source": "Outlines: bacinger/f1-circuits (MIT licence, (c) Tomislav Bacinger). "
                  "Circuit names and locations: Jolpica F1 API.",
        "note": "Outlines are drawn from mapping data; the start/finish point and direction of travel are approximate.",
        "circuits": circuits,
        "events": events,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seasons", default="2020-2026", help="season range, e.g. 2020-2026")
    ap.add_argument("--out-dir", default="data/processed")
    ap.add_argument("--delay", type=float, default=1.5, help="seconds between API requests")
    args = ap.parse_args()
    a, _, b = args.seasons.partition("-")
    seasons = list(range(int(a), int(b or a) + 1))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    seasons_data = {}
    for s in seasons:
        seasons_data[s] = fetch_season(s, args.delay)
        d = seasons_data[s]
        print(f"{s}: {len(d['races'])} races, standings after round {d['standings_after_round']}", flush=True)
    nxt = seasons[-1] + 1
    nxt_races = get_json(f"{JOLPICA}/{nxt}.json", args.delay)["MRData"]["RaceTable"]["Races"]
    print(f"{nxt} calendar: {len(nxt_races)} races published")

    fetched_at = datetime.now(UTC).isoformat(timespec="seconds")
    results = {
        "source": "Jolpica F1 API (https://api.jolpi.ca/ergast/), community successor of the Ergast API.",
        "fetched_at": fetched_at,
        "seasons": {str(s): d for s, d in seasons_data.items()},
        "next_season": {"season": nxt, "races": [
            {"round": int(r["round"]), "race_name": r["raceName"], "date": r["date"],
             "circuit_id": r["Circuit"]["circuitId"]} for r in nxt_races]},
    }
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    circuits = build_circuits(seasons_data, seasons + ([nxt] if nxt_races else []), args.delay)
    circuits["fetched_at"] = fetched_at
    text = json.dumps(circuits, ensure_ascii=False, separators=(",", ":"))
    (out / "circuits.json").write_text(text, encoding="utf-8")
    matched = sum(1 for c in circuits["circuits"].values() if c["outline"])
    print(f"circuits: {matched}/{len(circuits['circuits'])} matched to an outline")


if __name__ == "__main__":
    main()

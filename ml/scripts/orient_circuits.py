"""Put each circuit outline in racing direction, starting at the start/finish line.

The bacinger/f1-circuits outlines in ``data/processed/circuits.json`` have no defined start point or
direction of travel. The MultiViewer circuit API (the one FastF1 uses for track maps) returns each
track as driven on a real lap: in racing order, beginning at the timing line, with numbered corners.
This script fits that track onto our outline (rotation, scale and mirroring), then reorders the
outline's points so the first point is the start/finish line and the order is the racing direction.
Only the order of the MIT-licensed outline points changes (plus one point inserted on the line);
no MultiViewer coordinates are stored.

Examples:
    python ml/scripts/orient_circuits.py
    python ml/scripts/orient_circuits.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
MV_API = "https://api.multiviewer.app/api/v1/circuits"
USER_AGENT = "ApexStrategyAI/1.0 (open-source F1 strategy simulator)"
MAX_FIT = 0.08  # mean distance between the fitted track and the outline, in outline radii
SNAP = 0.004  # start within this distance (unit box) of an outline point reuses that point

# Jolpica circuit id -> F1 circuit key used by the MultiViewer API (see its /circuits list).
MV_CIRCUIT_KEYS = {
    "albert_park": 10, "americas": 9, "bahrain": 63, "baku": 144, "catalunya": 15, "hungaroring": 4,
    "imola": 6, "interlagos": 14, "istanbul": 59, "jeddah": 149, "losail": 150, "marina_bay": 61,
    "miami": 151, "monaco": 22, "monza": 39, "mugello": 146, "nurburgring": 72, "portimao": 147,
    "red_bull_ring": 19, "ricard": 28, "rodriguez": 65, "shanghai": 49, "silverstone": 2, "sochi": 79,
    "spa": 7, "suzuka": 46, "vegas": 152, "villeneuve": 23, "yas_marina": 70, "zandvoort": 55,
}


# -- geometry ----------------------------------------------------------------------------------
def resample(points: np.ndarray, n: int) -> np.ndarray:
    """n points evenly spaced along a closed polyline."""
    closed = np.vstack([points, points[:1]])
    cum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(closed, axis=0).T))])
    s = np.linspace(0.0, cum[-1], n, endpoint=False)
    return np.column_stack([np.interp(s, cum, closed[:, 0]), np.interp(s, cum, closed[:, 1])])


def frame(points: np.ndarray) -> tuple[np.ndarray, float]:
    """Centre and radius of a closed curve, measured on evenly spaced points."""
    even = resample(points, 512)
    centre = even.mean(axis=0)
    return centre, float(np.sqrt(((even - centre) ** 2).sum(axis=1).mean()))


def _rotate(points: np.ndarray, angle: float, mirror: bool) -> np.ndarray:
    p = points * np.array([1.0, -1.0]) if mirror else points
    c, s = math.cos(angle), math.sin(angle)
    return p @ np.array([[c, s], [-s, c]])


def _cost(moving: np.ndarray, target: np.ndarray) -> float:
    d = np.sqrt(((moving[:, None, :] - target[None, :, :]) ** 2).sum(axis=2))
    return float(d.min(axis=1).mean())


def fit(outline: np.ndarray, track: np.ndarray) -> tuple[np.ndarray, float]:
    """Map the track onto the outline's coordinates. Returns (mapped track points, mean misfit in radii)."""
    oc, orad = frame(outline)
    tc, trad = frame(track)
    target = (resample(outline, 400) - oc) / orad
    probe = (resample(track, 120) - tc) / trad
    best = (math.inf, 0.0, False, 1.0)
    for mirror in (False, True):
        for deg in range(360):
            c = _cost(_rotate(probe, math.radians(deg), mirror), target)
            if c < best[0]:
                best = (c, math.radians(deg), mirror, 1.0)
    _, angle, mirror, _ = best
    for a in np.radians(np.arange(-1.5, 1.51, 0.1)) + angle:  # refine angle and scale
        for k in (0.96, 0.98, 1.0, 1.02, 1.04):
            c = _cost(_rotate(probe, a, mirror) * k, target)
            if c < best[0]:
                best = (c, a, mirror, k)
    cost, angle, mirror, k = best
    mapped = _rotate((track - tc) / trad, angle, mirror) * k * orad + oc
    return mapped, cost


def project(outline: np.ndarray, point: np.ndarray) -> tuple[int, np.ndarray, float]:
    """Closest point on the closed outline: (segment index i from vertex i to i+1, the point, distance)."""
    a = outline
    b = np.roll(outline, -1, axis=0)
    ab = b - a
    t = np.clip(((point - a) * ab).sum(axis=1) / np.maximum((ab * ab).sum(axis=1), 1e-12), 0.0, 1.0)
    q = a + ab * t[:, None]
    d = np.hypot(*(q - point).T)
    i = int(d.argmin())
    return i, q[i], float(d[i])


def arc_position(outline: np.ndarray, point: np.ndarray) -> float:
    """Fraction of the lap (0..1, from vertex 0 in point order) at the closest point on the outline."""
    seg = np.hypot(*(np.roll(outline, -1, axis=0) - outline).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    i, q, _ = project(outline, point)
    return float((cum[i] + np.hypot(*(q - outline[i]))) / cum[-1])


def orient(outline: list[list[float]], track: list[list[float]]) -> tuple[list[list[float]], dict]:
    """Reorder `outline` to start at the track's first point and follow the track's direction."""
    pts = np.asarray(outline, float)
    mapped, misfit = fit(pts, np.asarray(track, float))
    # Direction: walk the track and see which way its closest outline positions move.
    pos = np.array([arc_position(pts, p) for p in mapped[:: max(1, len(mapped) // 150)]])
    steps = (np.diff(pos) + 0.5) % 1.0 - 0.5
    forward = bool(np.median(steps) > 0)
    # Start: begin at the start/finish point. Reuse a vertex that is practically on it (so running
    # the script again changes nothing); otherwise insert the point on its segment.
    i, start, _ = project(pts, mapped[0])
    near = np.hypot(*(pts - start).T)
    if near.min() <= SNAP:
        j = int(near.argmin())
        ring = np.vstack([pts[j:], pts[:j]])
    else:
        ring = np.vstack([start, pts[i + 1:], pts[: i + 1]])  # start, then onward in the old order
    # Drop the copy of the start when it fell exactly on an existing point.
    keep = np.ones(len(ring), bool)
    keep[1:] = np.hypot(*(ring[1:] - ring[:-1]).T) > 1e-9
    if np.hypot(*(ring[-1] - ring[0])) <= 1e-9:
        keep[-1] = False
    ring = ring[keep]
    if not forward:
        ring = np.vstack([ring[:1], ring[1:][::-1]])
    return [[round(float(x), 4), round(float(y), 4)] for x, y in ring], {
        "fit": round(misfit, 4), "reversed": not forward, "mapped": mapped,
    }


def corner_order_errors(outline: list[list[float]], corners: list[np.ndarray]) -> int:
    """How many consecutive corners appear out of order along the (oriented) outline."""
    pts = np.asarray(outline, float)
    pos = [arc_position(pts, c) for c in corners]
    return sum(1 for a, b in zip(pos, pos[1:], strict=False) if b < a)


def visual_direction(outline: list[list[float]]) -> str:
    """Clockwise or anticlockwise as drawn (y down, north up)."""
    p = np.asarray(outline, float)
    x, y = p[:, 0], -p[:, 1]  # back to y-up for the shoelace formula
    area = 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
    return "anticlockwise" if area > 0 else "clockwise"


# -- data --------------------------------------------------------------------------------------
def get_json(url: str, delay: float) -> dict | None:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(delay)
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            logging.warning("HTTP %s for %s (attempt %d)", exc.code, url, attempt + 1)
        except (urllib.error.URLError, TimeoutError) as exc:
            logging.warning("%s for %s (attempt %d)", exc, url, attempt + 1)
        time.sleep(2.0 * (attempt + 1))
    return None


def track_for(key: int, years: list[int], delay: float) -> tuple[dict, int] | tuple[None, None]:
    for year in years:
        data = get_json(f"{MV_API}/{key}/{year}", delay)
        if data and len(data.get("x") or []) > 50:
            return data, year
    return None, None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--circuits", default=str(REPO_ROOT / "data" / "processed" / "circuits.json"))
    p.add_argument("--delay", type=float, default=0.5, help="seconds between API requests")
    p.add_argument("--dry-run", action="store_true", help="report only; do not rewrite circuits.json")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    path = Path(args.circuits)
    doc = json.loads(path.read_text(encoding="utf-8"))
    seasons_by_circuit: dict[str, list[int]] = {}
    for event, cid in doc.get("events", {}).items():
        seasons_by_circuit.setdefault(cid, []).append(int(event.split("|")[0]))
    listing = get_json(MV_API, args.delay) or {}
    listed_years = {int(k): v.get("years", []) for k, v in listing.items()}

    done = 0
    for cid, c in sorted(doc["circuits"].items()):
        key = MV_CIRCUIT_KEYS.get(cid)
        if not c.get("outline") or key is None:
            logging.info("%-14s no outline or no MultiViewer circuit: left as is", cid)
            c["oriented"] = False
            continue
        years = sorted(set(seasons_by_circuit.get(cid, [])) | set(listed_years.get(key, [])), reverse=True)
        data, year = track_for(key, years, args.delay)
        if data is None:
            logging.warning("%-14s no MultiViewer track for years %s: left as is", cid, years)
            c["oriented"] = False
            continue
        track = list(zip(data["x"], data["y"], strict=True))
        new, info = orient(c["outline"], track)
        if info["fit"] > MAX_FIT:
            logging.warning("%-14s track does not fit the outline (misfit %.3f): left as is", cid, info["fit"])
            c["oriented"] = False
            continue
        # Sanity check: numbered corners must follow each other along the oriented outline.
        corners = sorted(data.get("corners") or [], key=lambda k: (k["number"], k.get("letter") or ""))
        # Place each corner with the same fit by taking the mapped track point closest to it.
        tr = np.asarray(track, float)
        corner_pts = []
        for k in corners:
            at = np.array([k["trackPosition"]["x"], k["trackPosition"]["y"]], float)
            corner_pts.append(info["mapped"][int(np.hypot(*(tr - at).T).argmin())])
        errors = corner_order_errors(new, corner_pts)
        logging.info("%-14s year %d  misfit %.3f  %s  start moved, corners out of order: %d/%d  -> %s",
                     cid, year, info["fit"], "reversed" if info["reversed"] else "kept order", errors,
                     max(len(corners) - 1, 0), visual_direction(new))
        c["outline"] = new
        c["oriented"] = True
        c["orientation"] = {"source": "MultiViewer circuit API", "year": year, "misfit": info["fit"],
                            "direction": visual_direction(new)}
        done += 1

    logging.info("Oriented %d of %d circuits", done, len(doc["circuits"]))
    if args.dry_run:
        return 0
    doc["source"] = doc.get("source", "").rstrip() + (
        " Start/finish line and racing direction: fitted from the MultiViewer circuit API (track as driven on a lap)."
        if "MultiViewer" not in doc.get("source", "") else "")
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    logging.info("Wrote %s", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

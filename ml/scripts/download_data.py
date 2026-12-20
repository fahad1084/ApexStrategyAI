"""Download historical race sessions with FastF1 and store canonical laps (resumable).

Raw FastF1 responses are cached in ``data/cache`` (never committed) via FastF1's
documented cache, so re-runs only hit the network for sessions not yet cached.
One canonical CSV per session is written to ``--out-dir``; a JSON manifest records
every attempt (ok / failed / incomplete, lap counts, errors, timestamps), so an
interrupted run resumes where it stopped and failures are never silently ignored.

FastF1 enforces a 500-uncached-calls-per-hour limit. When it is reached the
script waits (``--rate-limit-wait``) and retries the same session instead of
stopping — the polite way to fetch many seasons.

Examples:
    python ml/scripts/download_data.py                              # original 17-race list
    python ml/scripts/download_data.py --seasons 2020-2026 --out-dir data/expanded/interim
    python ml/scripts/download_data.py --races 2023:Bahrain:R 2024:Japan:R
    python ml/scripts/download_data.py --seasons 2026 --out-dir data/expanded/interim --retry-failed
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import _bootstrap  # noqa: F401
import pandas as pd
from _bootstrap import REPO_ROOT

from app.data.fastf1_adapter import FastF1DataAdapter
from app.domain.exceptions import DataUnavailableError
from src.dataset import DEFAULT_RACES, RaceRef, completed_races, parse_seasons


def parse_race(text: str) -> tuple[int, str, str]:
    parts = text.split(":")
    if len(parts) not in (2, 3):
        raise argparse.ArgumentTypeError("Race must look like 2023:Bahrain or 2023:Bahrain:R")
    session = parts[2] if len(parts) == 3 else "R"
    return int(parts[0]), parts[1], session


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


class Manifest:
    """Per-session download log persisted after every attempt (atomic replace)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: dict[str, dict] = {}
        if path.exists():
            self.entries = json.loads(path.read_text(encoding="utf-8")).get("sessions", {})

    def record(self, key: str, **fields) -> None:
        self.entries[key] = {**self.entries.get(key, {}), **fields,
                             "updated_at": datetime.now(UTC).isoformat(timespec="seconds")}
        self.save()

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        summary = pd.Series([e.get("status") for e in self.entries.values()]).value_counts().to_dict()
        tmp.write_text(json.dumps({"summary": summary, "sessions": dict(sorted(self.entries.items()))},
                                  indent=2), encoding="utf-8")
        os.replace(tmp, self.path)


def resolve_targets(args, adapter: FastF1DataAdapter) -> list[dict]:
    """List of {key, season, event (name or round), session, label, file} to fetch."""
    targets = []
    if args.seasons:
        ff1 = adapter._fastf1()  # noqa: SLF001 (shared cache/log configuration)
        now = pd.Timestamp.now(tz="UTC")
        for season in parse_seasons(args.seasons):
            schedule = ff1.get_event_schedule(season, include_testing=False)
            races: list[RaceRef] = completed_races(schedule, season, now)
            logging.info("season %d: %d completed races in schedule", season, len(races))
            for r in races:
                targets.append({"key": f"{season}-{r.round:02d}-R", "season": season, "event": r.round,
                                "session": "R", "label": f"{season} R{r.round:02d} {r.event_name}",
                                "file": f"{season}_{r.round:02d}_{slug(r.event_name)}_r.csv"})
    for season, event, session in args.races or ([] if args.seasons else DEFAULT_RACES):
        targets.append({"key": f"{season}-{slug(event)}-{session}", "season": season, "event": event,
                        "session": session, "label": f"{season} {event} {session}",
                        "file": f"{season}_{slug(event)}_{slug(session)}.csv"})
    return targets


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seasons", nargs="*", default=None,
                   help="seasons to fetch from the FastF1 schedule, e.g. 2020-2026 or 2024 2025")
    p.add_argument("--races", nargs="*", type=parse_race, default=None,
                   help="explicit season:event[:session] triples (default without --seasons: built-in 17 races)")
    p.add_argument("--cache-dir", default=str(REPO_ROOT / "data" / "cache"), help="FastF1 cache dir")
    p.add_argument("--out-dir", default=str(REPO_ROOT / "data" / "interim"), help="per-session CSV dir")
    p.add_argument("--manifest", default=None, help="manifest JSON (default: <out-dir>/download_manifest.json)")
    p.add_argument("--overwrite", action="store_true", help="re-export sessions already present")
    p.add_argument("--retry-failed", action="store_true", help="retry sessions previously recorded as failed")
    p.add_argument("--rate-limit-wait", type=int, default=900, help="seconds to wait after a FastF1 rate limit")
    p.add_argument("--max-rate-limit-retries", type=int, default=8)
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = Manifest(Path(args.manifest) if args.manifest else out_dir / "download_manifest.json")
    adapter = FastF1DataAdapter(Path(args.cache_dir))
    from fastf1.exceptions import RateLimitExceededError

    targets = resolve_targets(args, adapter)
    logging.info("%d session(s) to check", len(targets))
    counts = {"ok": 0, "skipped": 0, "failed": 0}
    for i, t in enumerate(targets, 1):
        target = out_dir / t["file"]
        prev = manifest.entries.get(t["key"], {})
        prefix = f"[{i}/{len(targets)}] {t['label']}"
        if target.exists() and not args.overwrite:
            counts["skipped"] += 1
            if prev.get("status") != "ok":  # CSV from an earlier run without manifest
                manifest.record(t["key"], status="ok", file=t["file"], season=t["season"], note="pre-existing file")
            logging.info("%s: skip (already exported)", prefix)
            continue
        if prev.get("status") == "failed" and not args.retry_failed:
            counts["skipped"] += 1
            logging.info("%s: skip (failed before: %s; use --retry-failed)", prefix, prev.get("error", "")[:80])
            continue

        for attempt in range(args.max_rate_limit_retries + 1):
            t0 = time.time()
            try:
                laps = adapter.load_session_laps(t["season"], t["event"], t["session"], require_complete=True)
            except RateLimitExceededError as exc:
                logging.warning("%s: FastF1 rate limit reached (%s); waiting %ds (attempt %d)",
                                prefix, exc, args.rate_limit_wait, attempt + 1)
                manifest.record(t["key"], status="rate_limited", season=t["season"], error=str(exc))
                time.sleep(args.rate_limit_wait)
                continue
            except DataUnavailableError as exc:
                counts["failed"] += 1
                status = "incomplete" if "Incomplete" in exc.message else "failed"
                manifest.record(t["key"], status="failed", reason=status, season=t["season"],
                                error=exc.message, attempts=prev.get("attempts", 0) + 1)
                logging.error("%s: FAILED — %s", prefix, exc.message)
                break
            laps.to_csv(target, index=False)
            counts["ok"] += 1
            manifest.record(t["key"], status="ok", season=t["season"], file=t["file"],
                            event_name=str(laps["event_name"].iloc[0]), laps=int(len(laps)),
                            valid_laps=int(laps["is_valid"].sum()), seconds=round(time.time() - t0, 1),
                            error=None)
            logging.info("%s: %d laps (%d valid) in %.1fs", prefix, len(laps), int(laps["is_valid"].sum()),
                         time.time() - t0)
            break
        else:
            counts["failed"] += 1
            logging.error("%s: giving up after repeated rate limits; re-run later to resume", prefix)

    logging.info("done: %s; manifest: %s", counts, manifest.path)
    if counts["failed"]:
        explain_login_wall(sorted({t["season"] for t in targets}))
    return 1 if counts["failed"] else 0


LIVETIMING_INDEX = "https://livetiming.formula1.com/static/{season}/Index.json"


def explain_login_wall(seasons: list[int]) -> None:
    """FastF1 reports a login-protected archive as "No data for this session". Probe the archive once
    and, if it refuses anonymous access, say what is really wrong and how to fix it."""
    import urllib.error
    import urllib.request

    import fastf1

    url = LIVETIMING_INDEX.format(season=seasons[-1])
    try:
        urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20)
        return  # reachable: the failures have another cause (see the manifest)
    except urllib.error.HTTPError as exc:
        if exc.code not in (401, 403):
            return
    except OSError:
        logging.error("Could not reach the F1 timing archive (%s); check the network connection.", url)
        return
    version = tuple(int(p) for p in fastf1.__version__.split(".")[:2] if p.isdigit())
    logging.error(
        "The F1 timing archive refused anonymous access (HTTP 401/403). Since October 2026 Formula 1 requires "
        "an F1TV Access (or higher) account to download timing data; FastF1 reports this as 'No data for this "
        "session'. To fetch these sessions: %sthen sign in with FastF1 (see its docs, 'F1TV account') and re-run "
        "with --retry-failed. Sessions already in the cache (data/cache) still load without an account.",
        "" if version >= (3, 9) else f"upgrade FastF1 (installed {fastf1.__version__}; 3.9+ supports the login), ")


if __name__ == "__main__":
    sys.exit(main())

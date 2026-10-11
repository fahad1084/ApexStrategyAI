"""Download selected historical race sessions with FastF1 and store canonical laps.

Raw FastF1 responses are cached in ``data/cache`` (never committed). One
canonical CSV per session is written to ``data/interim``.

Examples:
    python ml/scripts/download_data.py                  # default race list
    python ml/scripts/download_data.py --races 2023:Bahrain:R 2024:Japan:R
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time

import _bootstrap  # noqa: F401
from _bootstrap import REPO_ROOT

from app.data.fastf1_adapter import FastF1DataAdapter
from app.domain.exceptions import DataUnavailableError
from src.dataset import DEFAULT_RACES


def parse_race(text: str) -> tuple[int, str, str]:
    parts = text.split(":")
    if len(parts) not in (2, 3):
        raise argparse.ArgumentTypeError("Race must look like 2023:Bahrain or 2023:Bahrain:R")
    session = parts[2] if len(parts) == 3 else "R"
    return int(parts[0]), parts[1], session


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--races", nargs="*", type=parse_race, default=None,
                   help="season:event[:session] triples (default: built-in list of 17 races)")
    p.add_argument("--cache-dir", default=str(REPO_ROOT / "data" / "cache"), help="FastF1 cache dir")
    p.add_argument("--out-dir", default=str(REPO_ROOT / "data" / "interim"), help="per-session CSV dir")
    p.add_argument("--overwrite", action="store_true", help="re-export sessions already present")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    races = args.races or DEFAULT_RACES
    from pathlib import Path

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    adapter = FastF1DataAdapter(Path(args.cache_dir))

    failures = 0
    for season, event, session in races:
        target = out_dir / f"{season}_{slug(event)}_{slug(session)}.csv"
        if target.exists() and not args.overwrite:
            logging.info("skip %s (exists)", target.name)
            continue
        t0 = time.time()
        try:
            laps = adapter.load_session_laps(season, event, session)
        except DataUnavailableError as exc:
            failures += 1
            logging.error("FAILED %s %s %s: %s", season, event, session, exc.message)
            continue
        laps.to_csv(target, index=False)
        logging.info("%s: %s -> %d laps (%d valid) in %.1fs", target.name,
                     laps["event_name"].iloc[0], len(laps), int(laps["is_valid"].sum()), time.time() - t0)
    logging.info("done; %d failure(s)", failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

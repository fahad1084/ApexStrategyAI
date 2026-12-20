"""Orienting a circuit outline from a track recorded in racing order (ml/scripts/orient_circuits.py)."""

from __future__ import annotations

import math
import sys

import numpy as np

from app.core.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "ml" / "scripts"))
from orient_circuits import corner_order_errors, orient, visual_direction  # noqa: E402


def _shape(n: int = 90) -> np.ndarray:
    """An irregular closed shape (no symmetry, so rotation and mirroring are unambiguous)."""
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    r = 1 + 0.35 * np.cos(2 * t) + 0.2 * np.sin(3 * t) + 0.1 * np.cos(5 * t)
    return np.column_stack([r * np.cos(t), r * np.sin(t)])


def _to_outline(points: np.ndarray) -> list[list[float]]:
    p = (points - points.min(axis=0)) / (points.max(axis=0) - points.min(axis=0)).max()
    return p.tolist()


def _track_from(outline: np.ndarray, start: int, reverse: bool, angle: float, mirror: bool, scale: float):
    """A 'recorded lap' of the same circuit: other start, maybe other direction, other frame."""
    order = np.roll(outline, -start, axis=0)
    if reverse:
        order = np.vstack([order[:1], order[1:][::-1]])
    p = order * np.array([1.0, -1.0]) if mirror else order
    c, s = math.cos(angle), math.sin(angle)
    return (p @ np.array([[c, s], [-s, c]])) * scale + np.array([500.0, -300.0])


def test_orient_starts_at_the_track_start_and_follows_its_direction():
    shape = _shape()
    outline = _to_outline(shape)
    base = np.asarray(outline)
    for reverse in (False, True):
        for mirror in (False, True):
            track = _track_from(base, start=37, reverse=reverse, angle=1.1, mirror=mirror, scale=8000)
            new, info = orient(outline, track.tolist())
            assert info["fit"] < 0.02
            assert info["reversed"] is reverse
            assert np.allclose(new[0], base[37], atol=5e-3)  # starts on the track's first point
            # The following points step through the outline in the track's direction.
            idx = [int(np.hypot(*(base - p).T).argmin()) for p in np.asarray(new[:8])]
            steps = {(b - a) % len(base) for a, b in zip(idx, idx[1:], strict=False) if a != b}
            assert steps == ({len(base) - 1} if reverse else {1})
            assert len(new) in (len(base), len(base) + 1)  # one point inserted on the line at most


def test_corner_order_and_drawn_direction():
    outline = _to_outline(_shape())
    pts = np.asarray(outline)
    corners = [pts[10], pts[30], pts[60]]
    assert corner_order_errors(outline, corners) == 0
    assert corner_order_errors(outline, corners[::-1]) == 2
    # Points go anticlockwise in maths axes; drawn with y down that is clockwise on screen.
    assert visual_direction(outline) == "clockwise"
    assert visual_direction(outline[::-1]) == "anticlockwise"

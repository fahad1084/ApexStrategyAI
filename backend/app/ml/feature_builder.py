"""Feature contract shared by training (ml/src) and inference (backend).

Pure NumPy/pandas — no TensorFlow — so it is cheap to unit-test and import.

Model input for predicting lap ``t`` of one driver in one session:

* **sequence** ``[SEQ_LEN, len(STEP_FEATURES)]`` built from the last ``SEQ_LEN``
  *valid* laps strictly before ``t`` (oldest first). Only past laps are used,
  so the target lap time can never leak into the inputs.
* **context** ``[len(CONTEXT_FEATURES)]`` describing lap ``t`` itself using only
  information known before the lap is driven: lap number, race distance,
  planned compound and tyre age.

The target is ``lap_time(t) - reference`` where ``reference`` is the mean of
the sequence lap times. Predicting a delta makes one model usable on circuits
with very different absolute lap times.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.data.schema import KNOWN_COMPOUNDS

FEATURE_CONTRACT_VERSION = "1.0"
SEQ_LEN = 5
# The oldest context lap must be at most this many laps before the target.
# Allows one pit stop (in-lap + out-lap excluded) or a short neutralisation.
MAX_WINDOW_SPAN = 10

_COMPOUND_COLS = [f"compound_{c.lower()}" for c in KNOWN_COMPOUNDS]

STEP_FEATURES: list[str] = [
    "lap_delta_s",  # lap time minus reference (s)
    "tyre_life",  # laps on this set (NaN -> filled, see tyre_life_missing)
    "race_progress",  # lap_number / total race laps
    "laps_before_target",
    "track_temp_c",
    "tyre_life_missing",
    "track_temp_missing",
    *_COMPOUND_COLS,
]
CONTEXT_FEATURES: list[str] = [
    "tyre_life",
    "race_progress",
    "laps_since_last_context",
    "tyre_life_missing",
    "new_stint",  # 1 if a pit stop happened between last context lap and target
    *_COMPOUND_COLS,
]
# Indices standardised with train-split statistics; the rest are 0/1 flags.
STEP_CONTINUOUS = [0, 1, 2, 3, 4]
CONTEXT_CONTINUOUS = [0, 1, 2]


@dataclass(frozen=True)
class ContextLap:
    lap_number: int
    lap_time_seconds: float
    compound: str | None = None
    tyre_life: float | None = None
    stint_number: int | None = None
    track_temp: float | None = None


@dataclass(frozen=True)
class TargetLap:
    lap_number: int
    compound: str | None = None
    tyre_life: float | None = None
    stint_number: int | None = None


@dataclass
class RawFeatures:
    sequence: np.ndarray  # [SEQ_LEN, n_step]
    context: np.ndarray  # [n_ctx]
    reference: float  # seconds
    baselines: dict[str, float] = field(default_factory=dict)


class FeatureError(ValueError):
    """Raised when valid model features cannot be built (insufficient context)."""


def _isnan(v: object) -> bool:
    return v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v))


def _compound_onehot(compound: str | None) -> list[float]:
    # Unknown compound -> all zeros (explicitly "unknown", not "SOFT").
    return [1.0 if compound == c else 0.0 for c in KNOWN_COMPOUNDS]


def build_features(context: Sequence[ContextLap], target: TargetLap, total_laps: int) -> RawFeatures:
    """Build unscaled features. Raises FeatureError if the context is unusable."""
    if len(context) != SEQ_LEN:
        raise FeatureError(f"Need exactly {SEQ_LEN} previous valid laps, got {len(context)}")
    if total_laps <= 0:
        raise FeatureError("total_laps must be positive")
    laps = list(context)
    numbers = [c.lap_number for c in laps]
    if numbers != sorted(numbers) or len(set(numbers)) != SEQ_LEN:
        raise FeatureError("Context laps must be strictly increasing by lap number")
    if numbers[-1] >= target.lap_number:
        raise FeatureError("Context laps must all precede the target lap (no future data)")
    if target.lap_number - numbers[0] > MAX_WINDOW_SPAN:
        raise FeatureError(
            f"Context window spans {target.lap_number - numbers[0]} laps (max {MAX_WINDOW_SPAN})"
        )
    times = np.array([c.lap_time_seconds for c in laps], dtype=float)
    if not np.all(np.isfinite(times)) or np.any(times <= 0):
        raise FeatureError("Context lap times must be positive finite numbers")

    reference = float(times.mean())
    seq = np.zeros((SEQ_LEN, len(STEP_FEATURES)), dtype=np.float32)
    for i, c in enumerate(laps):
        tl_missing = _isnan(c.tyre_life)
        tt_missing = _isnan(c.track_temp)
        seq[i, :7] = [
            c.lap_time_seconds - reference,
            np.nan if tl_missing else float(c.tyre_life),
            c.lap_number / total_laps,
            target.lap_number - c.lap_number,
            np.nan if tt_missing else float(c.track_temp),
            float(tl_missing),
            float(tt_missing),
        ]
        seq[i, 7:] = _compound_onehot(c.compound)

    last = laps[-1]
    tl_missing = _isnan(target.tyre_life)
    new_stint = (
        target.stint_number is not None
        and last.stint_number is not None
        and not _isnan(target.stint_number)
        and not _isnan(last.stint_number)
        and int(target.stint_number) != int(last.stint_number)
    )
    ctx = np.array(
        [
            np.nan if tl_missing else float(target.tyre_life),
            target.lap_number / total_laps,
            target.lap_number - last.lap_number,
            float(tl_missing),
            float(new_stint),
            *_compound_onehot(target.compound),
        ],
        dtype=np.float32,
    )
    baselines = {
        "previous_lap": float(times[-1]),
        "rolling_mean_3": float(times[-3:].mean()),
    }
    return RawFeatures(sequence=seq, context=ctx, reference=reference, baselines=baselines)


def compound_index(compound: str | None) -> int:
    """Index into KNOWN_COMPOUNDS, or -1 for unknown."""
    return KNOWN_COMPOUNDS.index(compound) if compound in KNOWN_COMPOUNDS else -1


def build_feature_batch(
    times: np.ndarray,  # [N, SEQ_LEN] context lap times (s)
    lap_numbers: np.ndarray,  # [SEQ_LEN] context lap numbers (shared by the batch)
    compound_idx: np.ndarray,  # [N, SEQ_LEN] int, -1 = unknown
    tyre_life: np.ndarray,  # [N, SEQ_LEN] float, NaN = unknown
    stint: np.ndarray,  # [N, SEQ_LEN] int, -1 = unknown
    track_temp: float | None,
    target_lap: int,
    target_compound_idx: np.ndarray,  # [N]
    target_tyre_life: np.ndarray,  # [N]
    target_stint: np.ndarray,  # [N]
    total_laps: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorised equivalent of :func:`build_features` for strategy rollouts.

    Produces identical values (verified by unit test) for N candidates at once.
    """
    n = times.shape[0]
    n_comp = len(KNOWN_COMPOUNDS)
    ref = times.mean(axis=1)
    seq = np.zeros((n, SEQ_LEN, len(STEP_FEATURES)), dtype=np.float32)
    seq[:, :, 0] = times - ref[:, None]
    seq[:, :, 1] = tyre_life
    seq[:, :, 2] = lap_numbers[None, :] / total_laps
    seq[:, :, 3] = target_lap - lap_numbers[None, :]
    tt_missing = track_temp is None or _isnan(track_temp)
    seq[:, :, 4] = np.nan if tt_missing else float(track_temp)
    seq[:, :, 5] = np.isnan(tyre_life)
    seq[:, :, 6] = float(tt_missing)
    for k in range(n_comp):
        seq[:, :, 7 + k] = compound_idx == k

    ctx = np.zeros((n, len(CONTEXT_FEATURES)), dtype=np.float32)
    ctx[:, 0] = target_tyre_life
    ctx[:, 1] = target_lap / total_laps
    ctx[:, 2] = target_lap - lap_numbers[-1]
    ctx[:, 3] = np.isnan(target_tyre_life)
    last_stint = stint[:, -1]
    ctx[:, 4] = (target_stint >= 0) & (last_stint >= 0) & (target_stint != last_stint)
    for k in range(n_comp):
        ctx[:, 5 + k] = target_compound_idx == k
    return seq, ctx, ref


def _row_to_context(row: pd.Series) -> ContextLap:
    return ContextLap(
        lap_number=int(row["lap_number"]),
        lap_time_seconds=float(row["lap_time_seconds"]),
        compound=None if _isnan(row.get("compound")) else str(row["compound"]),
        tyre_life=None if _isnan(row.get("tyre_life")) else float(row["tyre_life"]),
        stint_number=None if _isnan(row.get("stint_number")) else int(row["stint_number"]),
        track_temp=None if _isnan(row.get("track_temp")) else float(row["track_temp"]),
    )


def _row_to_target(row: pd.Series) -> TargetLap:
    return TargetLap(
        lap_number=int(row["lap_number"]),
        compound=None if _isnan(row.get("compound")) else str(row["compound"]),
        tyre_life=None if _isnan(row.get("tyre_life")) else float(row["tyre_life"]),
        stint_number=None if _isnan(row.get("stint_number")) else int(row["stint_number"]),
    )


def context_for_target(driver_laps: pd.DataFrame, target_lap: int) -> list[ContextLap]:
    """Last SEQ_LEN valid laps strictly before ``target_lap`` (oldest first)."""
    prior = driver_laps[
        (driver_laps["lap_number"] < target_lap) & (driver_laps["is_valid"].fillna(False))
    ].sort_values("lap_number")
    return [_row_to_context(r) for _, r in prior.tail(SEQ_LEN).iterrows()]


def eligible_target_laps(driver_laps: pd.DataFrame) -> set[int]:
    """Lap numbers (2..last) for which a valid prediction context exists."""
    laps = driver_laps.sort_values("lap_number")
    valid_numbers = laps.loc[laps["is_valid"].fillna(False), "lap_number"].astype(int).tolist()
    out: set[int] = set()
    for n in laps["lap_number"].astype(int):
        prior = [v for v in valid_numbers if v < n][-SEQ_LEN:]
        if len(prior) == SEQ_LEN and n - prior[0] <= MAX_WINDOW_SPAN:
            out.add(n)
    return out


def iter_training_samples(driver_laps: pd.DataFrame, total_laps: int):
    """Yield ``(target_row, RawFeatures)`` for every valid target lap with usable context.

    ``driver_laps`` must contain one driver in one session.
    """
    laps = driver_laps.sort_values("lap_number").reset_index(drop=True)
    valid = laps[laps["is_valid"].fillna(False)].reset_index(drop=True)
    # Convert each row once; the window then slides over the converted laps.
    rows = [r for _, r in valid.iterrows()]
    contexts = [_row_to_context(r) for r in rows]
    for i in range(SEQ_LEN, len(rows)):
        try:
            feats = build_features(contexts[i - SEQ_LEN : i], _row_to_target(rows[i]), total_laps)
        except FeatureError:
            continue
        yield rows[i], feats


def target_spec_from_row(row: pd.Series) -> TargetLap:
    return _row_to_target(row)


# ---------------------------------------------------------------------------------
# Scaling (fitted on the training split only; persisted as JSON)
# ---------------------------------------------------------------------------------
@dataclass
class FeatureScaler:
    step_mean: list[float]
    step_std: list[float]
    ctx_mean: list[float]
    ctx_std: list[float]
    target_mean: float
    target_std: float

    @classmethod
    def fit(cls, seqs: np.ndarray, ctxs: np.ndarray, targets: np.ndarray) -> FeatureScaler:
        flat = seqs.reshape(-1, seqs.shape[-1])
        sm = np.nanmean(flat, axis=0)
        ss = np.nanstd(flat, axis=0)
        cm = np.nanmean(ctxs, axis=0)
        cs = np.nanstd(ctxs, axis=0)
        # Only continuous features are standardised.
        step_mean = [float(sm[i]) if i in STEP_CONTINUOUS else 0.0 for i in range(flat.shape[1])]
        step_std = [float(ss[i]) or 1.0 if i in STEP_CONTINUOUS else 1.0 for i in range(flat.shape[1])]
        ctx_mean = [float(cm[i]) if i in CONTEXT_CONTINUOUS else 0.0 for i in range(ctxs.shape[1])]
        ctx_std = [float(cs[i]) or 1.0 if i in CONTEXT_CONTINUOUS else 1.0 for i in range(ctxs.shape[1])]
        return cls(step_mean, step_std, ctx_mean, ctx_std,
                   float(np.mean(targets)), float(np.std(targets)) or 1.0)

    def transform(self, seqs: np.ndarray, ctxs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        s = (seqs - np.asarray(self.step_mean, np.float32)) / np.asarray(self.step_std, np.float32)
        c = (ctxs - np.asarray(self.ctx_mean, np.float32)) / np.asarray(self.ctx_std, np.float32)
        # Missing continuous values become the training mean (0 after scaling);
        # the accompanying *_missing flag tells the model the value was unknown.
        return np.nan_to_num(s, nan=0.0).astype(np.float32), np.nan_to_num(c, nan=0.0).astype(np.float32)

    def scale_target(self, y: np.ndarray) -> np.ndarray:
        return ((y - self.target_mean) / self.target_std).astype(np.float32)

    def unscale_target(self, y: np.ndarray) -> np.ndarray:
        return y * self.target_std + self.target_mean

    def to_dict(self) -> dict:
        return {
            "step_mean": self.step_mean, "step_std": self.step_std,
            "ctx_mean": self.ctx_mean, "ctx_std": self.ctx_std,
            "target_mean": self.target_mean, "target_std": self.target_std,
        }

    @classmethod
    def from_dict(cls, d: dict) -> FeatureScaler:
        scaler = cls(**{k: d[k] for k in (
            "step_mean", "step_std", "ctx_mean", "ctx_std", "target_mean", "target_std")})
        if len(scaler.step_mean) != len(STEP_FEATURES) or len(scaler.ctx_mean) != len(CONTEXT_FEATURES):
            raise FeatureError("Scaler dimensions do not match the current feature contract")
        return scaler

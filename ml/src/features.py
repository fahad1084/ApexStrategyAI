"""Turn the processed lap table into model tensors using the shared feature contract."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.ml.feature_builder import CONTEXT_FEATURES, SEQ_LEN, STEP_FEATURES, iter_training_samples
from src.dataset import add_event_id


@dataclass
class SampleSet:
    seqs: np.ndarray  # [N, SEQ_LEN, n_step] unscaled
    ctxs: np.ndarray  # [N, n_ctx] unscaled
    targets: np.ndarray  # [N] delta seconds (lap_time - reference)
    meta: pd.DataFrame  # event_id, driver_code, lap_number, actual, reference, baselines...

    def __len__(self) -> int:
        return len(self.targets)

    def subset(self, mask: np.ndarray) -> SampleSet:
        return SampleSet(self.seqs[mask], self.ctxs[mask], self.targets[mask],
                         self.meta[mask].reset_index(drop=True))


def build_samples(laps: pd.DataFrame) -> SampleSet:
    """Build one sample per valid target lap that has SEQ_LEN valid prior laps."""
    laps = add_event_id(laps)
    seqs, ctxs, targets, rows = [], [], [], []
    for event_id, ev in laps.groupby("event_id", sort=False):
        total_laps = int(ev["lap_number"].max())
        for driver, dl in ev.groupby("driver_code", sort=True):
            for row, f in iter_training_samples(dl, total_laps):
                actual = float(row["lap_time_seconds"])
                seqs.append(f.sequence)
                ctxs.append(f.context)
                targets.append(actual - f.reference)
                rows.append({
                    "event_id": event_id, "driver_code": driver, "lap_number": int(row["lap_number"]),
                    "compound": row["compound"] if pd.notna(row["compound"]) else None,
                    "actual": actual, "reference": f.reference, **f.baselines,
                })
    if not seqs:
        return SampleSet(np.zeros((0, SEQ_LEN, len(STEP_FEATURES)), np.float32),
                         np.zeros((0, len(CONTEXT_FEATURES)), np.float32), np.zeros(0, np.float32),
                         pd.DataFrame(rows))
    return SampleSet(np.stack(seqs).astype(np.float32), np.stack(ctxs).astype(np.float32),
                     np.asarray(targets, np.float32), pd.DataFrame(rows))

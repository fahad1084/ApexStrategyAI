"""Put ``backend/`` and ``ml/`` on sys.path so scripts run from any directory.

The ML pipeline imports the shared feature contract and data schema from the
backend package (``app.ml.feature_builder``, ``app.data``) to prevent
train/serve skew.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for p in (REPO_ROOT / "backend", REPO_ROOT / "ml"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

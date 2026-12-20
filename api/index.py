"""Vercel entry point: serves the FastAPI app (backend/app) as one Python function.

vercel.json sends /api/*, /docs and /openapi.json here; the UI is the static build of
frontend/. Vercel's file system is read-only outside /tmp, so the SQLite database of
saved strategy runs lives there: it belongs to one function instance and is not kept
between deployments.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
os.environ.setdefault("APEX_DATABASE_URL", "sqlite:////tmp/apexstrategy.db")
# Load the model here rather than in the app's start-up hook, and skip the background
# cache warm-up thread: serverless instances may freeze between requests.
os.environ.setdefault("APEX_LOAD_MODEL_ON_STARTUP", "false")

from app.main import app  # noqa: E402

app.state.container.registry.load()

__all__ = ["app"]

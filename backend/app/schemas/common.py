from __future__ import annotations

from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str
    hint: str | None = None
    request_id: str | None = None
    details: list[dict] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


DISCLAIMER = (
    "Independent, non-commercial project using historical timing data. Not affiliated with Formula 1. "
    "Predicted lap times and simulated strategies are estimates, not team recommendations."
)

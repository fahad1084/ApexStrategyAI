"""Domain/application exceptions. The API layer maps them to HTTP status codes."""

from __future__ import annotations


class ApexError(Exception):
    """Base class. ``code`` is a stable machine-readable identifier."""

    code = "apex_error"

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class NotFoundError(ApexError):
    code = "not_found"


class ValidationError(ApexError):
    """Request is well-formed but semantically invalid (HTTP 400)."""

    code = "invalid_request"


class InsufficientDataError(ApexError):
    """Not enough valid laps to build model context (HTTP 422)."""

    code = "insufficient_data"


class DataUnavailableError(ApexError):
    """No dataset is loaded (HTTP 503)."""

    code = "data_unavailable"


class ModelUnavailableError(ApexError):
    """Model artifacts are missing or failed to load (HTTP 503)."""

    code = "model_unavailable"

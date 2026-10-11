"""Reusable constrained types for request validation."""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints

Season = Annotated[int, Field(ge=1950, le=2100)]
EventName = Annotated[str, StringConstraints(min_length=2, max_length=100, strip_whitespace=True)]
SessionName = Annotated[str, StringConstraints(min_length=1, max_length=40, strip_whitespace=True)]
DriverCode = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z]{3}$", strip_whitespace=True),
    AfterValidator(str.upper),
]

"""Consistent JSON error responses and request-ID middleware."""

from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.domain.exceptions import (
    ApexError,
    DataUnavailableError,
    InsufficientDataError,
    ModelUnavailableError,
    NotFoundError,
    ValidationError,
)

logger = logging.getLogger("app.api")

STATUS_BY_ERROR: dict[type[ApexError], int] = {
    ValidationError: 400,
    NotFoundError: 404,
    InsufficientDataError: 422,
    DataUnavailableError: 503,
    ModelUnavailableError: 503,
}


def _rid(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _body(code: str, message: str, request: Request, hint: str | None = None,
          details: list | None = None) -> dict:
    err = {"code": code, "message": message, "request_id": _rid(request)}
    if hint:
        err["hint"] = hint
    if details is not None:
        err["details"] = details
    return {"error": err}


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response

    @app.exception_handler(ApexError)
    async def apex_error(request: Request, exc: ApexError):
        status = next((s for t, s in STATUS_BY_ERROR.items() if isinstance(exc, t)), 500)
        logger.info("rid=%s %s %s -> %d %s", _rid(request), request.method, request.url.path,
                    status, exc.code)
        return JSONResponse(_body(exc.code, exc.message, request, exc.hint), status_code=status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [{"loc": list(e.get("loc", ())), "msg": e.get("msg", "")} for e in exc.errors()]
        return JSONResponse(_body("validation_error", "Request parameters are invalid", request,
                                  details=details), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code = "not_found" if exc.status_code == 404 else "http_error"
        return JSONResponse(_body(code, str(exc.detail), request), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        # Never expose stack traces or file paths to clients; log them server-side.
        logger.exception("rid=%s unhandled error on %s", _rid(request), request.url.path)
        return JSONResponse(_body("internal_error", "An unexpected error occurred", request),
                            status_code=500)

"""FastAPI application factory (the ASGI instance lives in app.main)."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    errors,
    routes_comparison,
    routes_health,
    routes_metrics,
    routes_predictions,
    routes_races,
    routes_strategies,
)
from app.core.config import Settings, get_settings
from app.core.container import Container, build_container
from app.core.logging import configure_logging
from app.schemas.common import DISCLAIMER

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging()
    container = container or build_container(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.load_model_on_startup:
            # Load the Keras model once; failures are recorded, not raised, so the
            # rest of the API stays usable and /health explains what is missing.
            container.registry.load()
        yield

    app = FastAPI(
        title="ApexStrategy AI API",
        version="1.0.0",
        description=f"Formula 1 lap-time prediction and pit-strategy simulator. {DISCLAIMER}",
        lifespan=lifespan,
    )
    app.state.container = container
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )
    errors.install(app)
    for r in (routes_health, routes_comparison, routes_races, routes_predictions, routes_strategies, routes_metrics):
        app.include_router(r.router, prefix=settings.api_prefix)
    return app

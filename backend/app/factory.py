"""FastAPI application factory (the ASGI instance lives in app.main)."""
from __future__ import annotations

import logging
import threading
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
    routes_season,
    routes_strategies,
)
from app.core.config import Settings, get_settings
from app.core.container import Container, build_container
from app.core.logging import configure_logging
from app.schemas.common import DISCLAIMER

logger = logging.getLogger(__name__)


def _warm_caches(container: Container) -> None:
    try:
        container.circuit_service.guide()  # also fills the per-season trends cache
        logger.info("Season trends and circuit guide cached")
    except Exception as exc:  # noqa: BLE001 - open data may be missing; the endpoints report it
        logger.warning("Could not pre-compute season trends / circuit guide: %s", exc)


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
            # Season trends and the circuit guide analyse every race once (~20 s in all); do it in
            # the background so the API starts immediately and those pages are instant later.
            threading.Thread(target=_warm_caches, args=(container,), daemon=True, name="warm-caches").start()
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
    for r in (routes_health, routes_comparison, routes_races, routes_season, routes_predictions, routes_strategies,
              routes_metrics):
        app.include_router(r.router, prefix=settings.api_prefix)
    return app

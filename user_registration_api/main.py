"""Application entry point: FastAPI app factory and lifespan.

Exposes ``app`` so the server can be started with::

    uvicorn user_registration_api.main:app
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import httpx2
from fastapi import FastAPI
from pydantic import BaseModel

from user_registration_api import __version__
from user_registration_api.infrastructure.db import DatabaseSettings, close_pool, create_pool
from user_registration_api.infrastructure.email import EmailSettings
from user_registration_api.infrastructure.rest.errors import register_exception_handlers
from user_registration_api.infrastructure.rest.routes import router
from user_registration_api.infrastructure.settings import ActivationSettings

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

__all__ = ["HealthResponse", "app", "create_app"]


class HealthResponse(BaseModel):
    """Liveness probe payload."""

    status: str = "ok"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open shared resources on startup; close them on shutdown."""
    email_settings = EmailSettings()
    app.state.pool = await create_pool(DatabaseSettings())
    app.state.email_client = httpx2.AsyncClient(timeout=email_settings.timeout_seconds)
    app.state.email_settings = email_settings
    app.state.activation_settings = ActivationSettings()
    try:
        yield
    finally:
        await app.state.email_client.aclose()
        await close_pool(app.state.pool)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(title="User Registration API", version=__version__, lifespan=lifespan)
    register_exception_handlers(app)
    app.include_router(router)

    @app.get("/health", tags=["monitoring"])
    async def health() -> HealthResponse:
        """Return a liveness status."""
        return HealthResponse()

    return app


app = create_app()

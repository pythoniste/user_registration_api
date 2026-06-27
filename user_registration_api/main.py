"""Application entry point: FastAPI app factory and lifespan.

Exposes ``app`` so the server can be started with::

    uvicorn user_registration_api.main:app
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from pydantic import BaseModel

from user_registration_api import __version__

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

__all__ = ["HealthResponse", "app", "create_app"]


class HealthResponse(BaseModel):
    """Liveness probe payload."""

    status: str = "ok"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown.

    Placeholder for now: the asyncpg connection pool will be opened here on
    startup and closed on shutdown once the database layer is added.
    """
    # Startup: acquire resources (e.g. open the asyncpg pool).
    yield
    # Shutdown: release resources (e.g. close the asyncpg pool).


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title="User Registration API",
        version=__version__,
        lifespan=lifespan,
    )

    @app.get("/health", tags=["monitoring"])
    async def health() -> HealthResponse:
        """Return a liveness status."""
        return HealthResponse()

    return app


app = create_app()

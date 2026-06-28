"""asyncpg connection-pool lifecycle."""

from __future__ import annotations

from typing import TYPE_CHECKING

import asyncpg

from user_registration_api.infrastructure.db.schema import apply_schema

if TYPE_CHECKING:
    from user_registration_api.infrastructure.db.settings import DatabaseSettings

__all__ = ["close_pool", "create_pool"]


async def create_pool(settings: DatabaseSettings) -> asyncpg.Pool:
    """Create the connection pool and ensure the schema exists."""
    pool = await asyncpg.create_pool(
        settings.url,
        min_size=settings.pool_min_size,
        max_size=settings.pool_max_size,
    )
    async with pool.acquire() as connection:
        await apply_schema(connection)
    return pool


async def close_pool(pool: asyncpg.Pool) -> None:
    """Close the connection pool, releasing all connections."""
    await pool.close()

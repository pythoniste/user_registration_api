"""Apply the SQL schema to a connection."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import asyncpg

__all__ = ["apply_schema"]

_SCHEMA_SQL = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")


async def apply_schema(connection: asyncpg.Connection) -> None:
    """Create the tables and indexes if they do not already exist."""
    await connection.execute(_SCHEMA_SQL)

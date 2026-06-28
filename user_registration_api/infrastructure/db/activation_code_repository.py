"""PostgreSQL adapter for the ``ActivationCodeRepository`` port (hand-written SQL)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.domain import ActivationCode

if TYPE_CHECKING:
    from uuid import UUID

    import asyncpg

__all__ = ["SqlActivationCodeRepository"]


class SqlActivationCodeRepository:
    """Persists and retrieves activation codes with raw SQL."""

    def __init__(self, connection: asyncpg.Connection) -> None:
        """Bind the repository to a connection (typically owned by a unit of work)."""
        self._connection = connection

    async def add(self, activation_code: ActivationCode) -> None:
        """Persist a new activation code."""
        await self._connection.execute(
            "INSERT INTO activation_codes (user_public_id, code, created_at, expires_at) "
            "VALUES ($1, $2, $3, $4)",
            activation_code.user_public_id,
            activation_code.code,
            activation_code.created_at,
            activation_code.expires_at,
        )

    async def get_latest_for_user(self, user_public_id: UUID) -> ActivationCode | None:
        """Return the most recent code for a user, or ``None`` if absent."""
        record = await self._connection.fetchrow(
            "SELECT user_public_id, code, created_at, expires_at FROM activation_codes "
            "WHERE user_public_id = $1 ORDER BY created_at DESC LIMIT 1",
            user_public_id,
        )
        return ActivationCode.model_validate(dict(record)) if record is not None else None

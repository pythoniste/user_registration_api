"""PostgreSQL adapter for the ``UserRepository`` port (hand-written SQL)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.domain import User

if TYPE_CHECKING:
    import asyncpg

__all__ = ["SqlUserRepository"]


class SqlUserRepository:
    """Persists and retrieves users with raw SQL over an asyncpg connection."""

    def __init__(self, connection: asyncpg.Connection) -> None:
        """Bind the repository to a connection (typically owned by a unit of work)."""
        self._connection = connection

    async def add(self, user: User) -> None:
        """Persist a new user."""
        await self._connection.execute(
            "INSERT INTO users (public_id, email, password_hash, status, created_at, activated_at) "
            "VALUES ($1, $2, $3, $4, $5, $6)",
            user.public_id,
            str(user.email),
            user.password_hash,
            user.status.value,
            user.created_at,
            user.activated_at,
        )

    async def get_by_email(self, email: str) -> User | None:
        """Return the user with ``email``, or ``None`` if absent."""
        record = await self._connection.fetchrow(
            "SELECT public_id, email, password_hash, status, created_at, activated_at "
            "FROM users WHERE email = $1",
            email,
        )
        return User.model_validate(dict(record)) if record is not None else None

    async def update(self, user: User) -> None:
        """Persist changes to an existing user."""
        await self._connection.execute(
            "UPDATE users SET email = $2, password_hash = $3, status = $4, activated_at = $5 "
            "WHERE public_id = $1",
            user.public_id,
            str(user.email),
            user.password_hash,
            user.status.value,
            user.activated_at,
        )

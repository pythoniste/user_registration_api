"""Output port: persistence of ``User`` aggregates."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from user_registration_api.domain.entities import User

__all__ = ["UserRepository"]


@runtime_checkable
class UserRepository(Protocol):
    """Persists and retrieves :class:`User` aggregates."""

    async def add(self, user: User) -> None:
        """Persist a new user."""
        ...

    async def get_by_email(self, email: str) -> User | None:
        """Return the user with ``email``, or ``None`` if absent."""
        ...

    async def update(self, user: User) -> None:
        """Persist changes to an existing user."""
        ...

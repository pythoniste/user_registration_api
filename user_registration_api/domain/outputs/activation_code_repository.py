"""Output port: persistence of ``ActivationCode`` entities."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID

    from user_registration_api.domain.entities import ActivationCode

__all__ = ["ActivationCodeRepository"]


@runtime_checkable
class ActivationCodeRepository(Protocol):
    """Persists and retrieves :class:`ActivationCode` entities."""

    async def add(self, activation_code: ActivationCode) -> None:
        """Persist a new activation code."""
        ...

    async def get_latest_for_user(self, user_public_id: UUID) -> ActivationCode | None:
        """Return the most recent code for a user, or ``None`` if absent."""
        ...

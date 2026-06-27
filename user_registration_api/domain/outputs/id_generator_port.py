"""Output port: mints unique identifiers for new entities."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID

__all__ = ["IdGenerator"]


@runtime_checkable
class IdGenerator(Protocol):
    """Mints unique identifiers for new entities."""

    def new_id(self) -> UUID:
        """Return a fresh unique identifier (a UUIDv7 in production)."""
        ...

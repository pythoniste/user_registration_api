"""Output port: publishes domain events."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from user_registration_api.domain.events import DomainEvent

__all__ = ["EventPublisher"]


@runtime_checkable
class EventPublisher(Protocol):
    """Publishes domain events to the outside world."""

    async def publish(self, event: DomainEvent) -> None:
        """Publish a single domain event."""
        ...

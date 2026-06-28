"""Domain events: immutable facts emitted as aggregates change.

Events are part of the domain's ubiquitous language. Publishing them is the
caller's responsibility (handled in the application layer via an event port).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import ConfigDict

from user_registration_api.domain.base import DomainModel

__all__ = ["DomainEvent", "UserActivatedEvent", "UserRegisteredEvent"]


class DomainEvent(DomainModel):
    """Base class for domain events.

    Attributes:
        occurred_at: When the event happened (timezone-aware, UTC).
    """

    model_config = ConfigDict(frozen=True)

    occurred_at: datetime


class UserRegisteredEvent(DomainEvent):
    """A new user was registered and is awaiting activation."""

    user_public_id: UUID
    email: str


class UserActivatedEvent(DomainEvent):
    """A user account was activated."""

    user_public_id: UUID

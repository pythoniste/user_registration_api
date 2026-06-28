"""Logging event publisher (no message broker in scope)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from user_registration_api.domain import DomainEvent

__all__ = ["LoggingEventPublisher"]

_logger = logging.getLogger(__name__)


class LoggingEventPublisher:
    """Publishes domain events by logging them.

    A placeholder for a real message broker or transactional outbox — the seam
    where event delivery would plug in.
    """

    async def publish(self, event: DomainEvent) -> None:
        """Log the published event."""
        _logger.info("Domain event published: %s", type(event).__name__)

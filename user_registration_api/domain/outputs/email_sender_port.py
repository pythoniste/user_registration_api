"""Output port: sends activation emails via a third-party service."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

__all__ = ["EmailSender"]


@runtime_checkable
class EmailSender(Protocol):
    """Sends activation emails through a third-party service."""

    async def send_activation_code(self, *, email: str, code: str) -> None:
        """Send ``code`` to ``email``.

        Raises:
            EmailDeliveryError: If the third-party service fails.
        """
        ...

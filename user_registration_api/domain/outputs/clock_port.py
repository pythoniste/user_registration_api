"""Output port: a clock providing the current time."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime

__all__ = ["Clock"]


@runtime_checkable
class Clock(Protocol):
    """Provides the current time (injectable for deterministic tests)."""

    def now(self) -> datetime:
        """Return the current timezone-aware UTC time."""
        ...

"""Base protocol for application services (input / driving ports)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

__all__ = ["Service"]


@runtime_checkable
class Service(Protocol):
    """Marker base protocol for driving ports (use-case services).

    Concrete service contracts (e.g. ``RegisterUserService``) extend this and
    declare the operations the inbound adapters depend on. Their implementations
    live in the application layer.
    """

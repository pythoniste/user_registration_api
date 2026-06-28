"""Output port: hashes and verifies passwords."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

__all__ = ["PasswordHasher"]


@runtime_checkable
class PasswordHasher(Protocol):
    """Hashes and verifies passwords."""

    def hash(self, plain_password: str) -> str:
        """Return a secure hash of ``plain_password``."""
        ...

    def verify(self, plain_password: str, password_hash: str) -> bool:
        """Return whether ``plain_password`` matches ``password_hash``."""
        ...

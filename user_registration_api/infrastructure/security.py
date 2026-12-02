"""Password hashing adapter (Argon2)."""

from __future__ import annotations

from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import VerifyMismatchError

__all__ = ["Argon2PasswordHasher"]


class Argon2PasswordHasher:
    """Hashes and verifies passwords using Argon2."""

    def __init__(self) -> None:
        """Initialise the underlying Argon2 hasher with default parameters."""
        self._hasher = Argon2Hasher()

    def hash(self, plain_password: str) -> str:
        """Return an Argon2 hash of ``plain_password``."""
        return self._hasher.hash(plain_password)

    def verify(self, plain_password: str, password_hash: str) -> bool:
        """Return whether ``plain_password`` matches ``password_hash``."""
        try:
            return self._hasher.verify(password_hash, plain_password)
        except VerifyMismatchError:
            return False

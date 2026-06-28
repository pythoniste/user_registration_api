"""Identifier and activation-code generators."""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING
from uuid import uuid7

if TYPE_CHECKING:
    from uuid import UUID

__all__ = ["SecretsCodeGenerator", "Uuid7Generator"]

_CODE_UPPER_BOUND = 10_000  # 4-digit codes: 0000..9999


class Uuid7Generator:
    """Mints time-ordered UUIDv7 identifiers."""

    def new_id(self) -> UUID:
        """Return a fresh UUIDv7."""
        return uuid7()


class SecretsCodeGenerator:
    """Generates 4-digit activation codes with the ``secrets`` module."""

    def generate(self) -> str:
        """Return a cryptographically-random, zero-padded 4-digit code."""
        return f"{secrets.randbelow(_CODE_UPPER_BOUND):04d}"

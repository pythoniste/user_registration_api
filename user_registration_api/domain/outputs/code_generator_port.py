"""Output port: generates activation codes."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

__all__ = ["CodeGenerator"]


@runtime_checkable
class CodeGenerator(Protocol):
    """Generates activation codes."""

    def generate(self) -> str:
        """Return a freshly generated 4-digit activation code."""
        ...

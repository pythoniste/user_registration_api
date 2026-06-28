"""Shared base for domain models."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["DomainModel"]


class DomainModel(BaseModel):
    """Base for domain models with strict, integrity-focused defaults.

    Subtypes refine this: events add ``frozen=True`` (immutable facts), entities
    add ``validate_assignment=True`` (re-validate on mutation). Wire conventions
    (e.g. camelCase aliases) live on the REST DTO base, never in the domain.
    """

    model_config = ConfigDict(
        extra="forbid",
        validate_default=True,
        str_strip_whitespace=True,
    )

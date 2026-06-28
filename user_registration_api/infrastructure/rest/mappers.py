"""Mappers between domain entities and REST schemas."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.infrastructure.rest.schemas import UserResponse

if TYPE_CHECKING:
    from user_registration_api.domain import User

__all__ = ["to_user_response"]


def to_user_response(user: User) -> UserResponse:
    """Map a domain ``User`` to its API representation."""
    return UserResponse(
        public_id=user.public_id,
        email=user.email,
        status=user.status,
        created_at=user.created_at,
        activated_at=user.activated_at,
    )

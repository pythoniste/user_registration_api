"""REST request/response schemas (camelCase wire format)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr
from pydantic.alias_generators import to_camel

from user_registration_api.domain import UserStatus

__all__ = ["ActivationRequest", "RegisterRequest", "UserResponse"]


class _WireModel(BaseModel):
    """Base for wire DTOs: camelCase aliases on the wire, strict input."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class RegisterRequest(_WireModel):
    """Payload to register a new user."""

    email: EmailStr
    password: str


class ActivationRequest(_WireModel):
    """Payload to activate an account (credentials come from Basic Auth)."""

    code: str


class UserResponse(_WireModel):
    """A user as exposed over the API (never includes the password hash)."""

    public_id: UUID
    email: EmailStr
    status: UserStatus
    created_at: datetime
    activated_at: datetime | None = None

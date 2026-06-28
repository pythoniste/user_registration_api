"""Wire protocol for the ZeroMQ adapter: the request and reply envelopes.

The protocol is intentionally **snake_case** and self-contained — wire
conventions are an adapter concern (the REST adapter uses camelCase), and the
domain stays unaware of either.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from user_registration_api.domain.entities import User

__all__ = ["CommandRequest", "CommandResponse", "ErrorBody", "UserResult"]


class CommandRequest(BaseModel):
    """An inbound command received on the REP socket.

    ``email`` / ``password`` are the credentials (the ZeroMQ equivalent of the
    REST Basic Auth header); ``code`` is required only by ``activate``.
    """

    model_config = ConfigDict(extra="forbid")

    command: Literal["register", "activate", "resend"]
    email: str
    password: str
    code: str | None = None


class UserResult(BaseModel):
    """The user view returned by ``register`` and ``activate``."""

    public_id: UUID
    email: str
    status: str

    @classmethod
    def from_user(cls, user: User) -> UserResult:
        """Build the wire result from a domain ``User``."""
        return cls(public_id=user.public_id, email=user.email, status=str(user.status))


class ErrorBody(BaseModel):
    """A typed error, rendered from a domain error or a malformed request."""

    type: str
    detail: str
    context: dict[str, object] = Field(default_factory=dict)


class CommandResponse(BaseModel):
    """The reply envelope: a ``result`` on success, an ``error`` otherwise."""

    ok: bool
    result: UserResult | None = None
    error: ErrorBody | None = None

"""Domain entities: the ``User`` aggregate root and the ``ActivationCode`` entity."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from pydantic import ConfigDict, EmailStr, Field

from user_registration_api.domain.base import DomainModel
from user_registration_api.domain.exceptions import AccountAlreadyActiveError

__all__ = ["ACTIVATION_CODE_TTL", "ActivationCode", "User", "UserStatus"]

# How long an activation code stays valid (a domain rule).
ACTIVATION_CODE_TTL = timedelta(minutes=1)


class UserStatus(StrEnum):
    """Lifecycle status of a user account."""

    PENDING_ACTIVATION = "pending_activation"
    ACTIVE = "active"


class User(DomainModel):
    """A user account, identified externally by ``public_id``.

    The internal database primary key never crosses the system boundary;
    ``public_id`` is the only identifier exposed to the outside world.
    """

    model_config = ConfigDict(validate_assignment=True)

    public_id: UUID
    email: EmailStr
    password_hash: str
    status: UserStatus = UserStatus.PENDING_ACTIVATION
    created_at: datetime
    activated_at: datetime | None = None

    @property
    def is_active(self) -> bool:
        """Return whether the account has been activated."""
        return self.status is UserStatus.ACTIVE

    def activate(self, at: datetime) -> None:
        """Activate the account.

        Args:
            at: The activation timestamp (timezone-aware, UTC).

        Raises:
            AccountAlreadyActiveError: If the account is already active.
        """
        if self.status is UserStatus.ACTIVE:
            raise AccountAlreadyActiveError
        self.status = UserStatus.ACTIVE
        self.activated_at = at


class ActivationCode(DomainModel):
    """A short-lived 4-digit code used to activate a user account."""

    model_config = ConfigDict(frozen=True)  # issued once, never mutated

    user_public_id: UUID
    code: str = Field(pattern=r"^\d{4}$")
    created_at: datetime
    expires_at: datetime

    def is_expired(self, now: datetime) -> bool:
        """Return whether the code has expired at ``now`` (expiry is inclusive)."""
        return now >= self.expires_at

    def matches(self, candidate: str) -> bool:
        """Return whether ``candidate`` equals the code, using a constant-time compare."""
        return secrets.compare_digest(self.code, candidate)

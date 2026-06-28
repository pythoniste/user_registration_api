"""Input port: the resend-activation-code driving contract."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from user_registration_api.domain.inputs.services import Service

__all__ = ["ResendActivationCodeService"]


@runtime_checkable
class ResendActivationCodeService(Service, Protocol):
    """Issues and emails a fresh activation code for a pending account (Basic Auth)."""

    async def resend(self, email: str, password: str) -> None:
        """Generate a new activation code and email it.

        Raises:
            InvalidCredentialsError: If the credentials do not match a user.
            AccountAlreadyActiveError: If the account is already active.
            EmailDeliveryError: If the activation email cannot be delivered.
        """
        ...

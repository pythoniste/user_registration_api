"""Input port: the account-activation driving contract."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from user_registration_api.domain.inputs.services import Service

__all__ = ["ActivateAccountService"]


@runtime_checkable
class ActivateAccountService(Service, Protocol):
    """Activates a user account with a 4-digit code (Basic Auth)."""

    async def activate(self, email: str, password: str, code: str) -> None:
        """Activate the account identified by ``email`` / ``password``.

        Raises:
            InvalidCredentialsError: If the credentials do not match a user.
            AccountAlreadyActiveError: If the account is already active.
            InvalidActivationCodeError: If the code does not match.
            ActivationCodeExpiredError: If the code has expired.
        """
        ...

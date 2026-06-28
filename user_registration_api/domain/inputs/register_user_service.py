"""Input port: the user-registration driving contract."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from user_registration_api.domain.inputs.services import Service

if TYPE_CHECKING:
    from user_registration_api.domain.entities import User

__all__ = ["RegisterUserService"]


@runtime_checkable
class RegisterUserService(Service, Protocol):
    """Registers a new user and triggers activation-code delivery."""

    async def register(self, email: str, password: str) -> User:
        """Register a user and send them an activation code.

        Raises:
            EmailAlreadyRegisteredError: If the email is already registered.
            EmailDeliveryError: If the activation email cannot be delivered.
        """
        ...

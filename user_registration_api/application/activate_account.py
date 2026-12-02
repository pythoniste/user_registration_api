"""Use case: activate a user account with a 4-digit code (Basic Auth)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.domain import (
    AccountAlreadyActiveError,
    ActivationCodeExpiredError,
    InvalidActivationCodeError,
    InvalidCredentialsError,
    UserActivatedEvent,
)

if TYPE_CHECKING:
    from user_registration_api.domain import User
    from user_registration_api.domain.outputs import Clock, EventPublisher, PasswordHasher, UnitOfWork

__all__ = ["ActivateAccount"]


class ActivateAccount:
    """Activates a user account from Basic Auth credentials and a 4-digit code.

    Implements :class:`ActivateAccountService`. Checks run in order — credentials,
    already-active, code match, expiry — so the most appropriate error surfaces.
    The ``UserActivatedEvent`` is published only after a successful commit.
    """

    def __init__(
        self,
        *,
        uow: UnitOfWork,
        clock: Clock,
        password_hasher: PasswordHasher,
        event_publisher: EventPublisher,
    ) -> None:
        """Initialize with the ports the use case depends on."""
        self._uow = uow
        self._clock = clock
        self._password_hasher = password_hasher
        self._event_publisher = event_publisher

    async def activate(self, email: str, password: str, code: str) -> User:
        """Activate the account identified by ``email`` / ``password``."""
        now = self._clock.now()
        async with self._uow as uow:
            user = await uow.users.get_by_email(email)
            if user is None or not self._password_hasher.verify(password, user.password_hash):
                raise InvalidCredentialsError
            if user.is_active:
                raise AccountAlreadyActiveError
            activation_code = await uow.activation_codes.get_latest_for_user(user.public_id)
            if activation_code is None or not activation_code.matches(code):
                raise InvalidActivationCodeError
            if activation_code.is_expired(now):
                raise ActivationCodeExpiredError
            user.activate(now)
            await uow.users.update(user)
        await self._event_publisher.publish(
            UserActivatedEvent(occurred_at=now, user_public_id=user.public_id),
        )
        return user

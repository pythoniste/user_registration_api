"""Use case: resend a fresh activation code (atomic; email sent within the transaction)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.domain import (
    ACTIVATION_CODE_TTL,
    AccountAlreadyActiveError,
    ActivationCode,
    InvalidCredentialsError,
)

if TYPE_CHECKING:
    from datetime import timedelta

    from user_registration_api.domain.outputs import Clock, CodeGenerator, EmailSender, PasswordHasher, UnitOfWork

__all__ = ["ResendActivationCode"]


class ResendActivationCode:
    """Issues a fresh activation code for a pending account and emails it.

    Implements :class:`ResendActivationCodeService`. Like registration, the new
    code is persisted and the email is sent within a single transaction; if the
    third-party email fails, the transaction rolls back and no code is stored.
    """

    def __init__(  # noqa: PLR0913
        self,
        *,
        uow: UnitOfWork,
        clock: Clock,
        password_hasher: PasswordHasher,
        code_generator: CodeGenerator,
        email_sender: EmailSender,
        code_ttl: timedelta = ACTIVATION_CODE_TTL,
    ) -> None:
        """Initialize with the ports the use case depends on."""
        self._uow = uow
        self._clock = clock
        self._password_hasher = password_hasher
        self._code_generator = code_generator
        self._email_sender = email_sender
        self._code_ttl = code_ttl

    async def resend(self, email: str, password: str) -> None:
        """Generate a new activation code and email it."""
        now = self._clock.now()
        async with self._uow as uow:
            user = await uow.users.get_by_email(email)
            if user is None or not self._password_hasher.verify(password, user.password_hash):
                raise InvalidCredentialsError
            if user.is_active:
                raise AccountAlreadyActiveError
            code = ActivationCode(
                user_public_id=user.public_id,
                code=self._code_generator.generate(),
                created_at=now,
                expires_at=now + self._code_ttl,
            )
            await uow.activation_codes.add(code)
            await self._email_sender.send_activation_code(email=user.email, code=code.code)

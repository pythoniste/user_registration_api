"""Use case: register a new user (atomic; email sent within the transaction)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.domain import (
    ACTIVATION_CODE_TTL,
    ActivationCode,
    EmailAlreadyRegisteredError,
    User,
    UserRegisteredEvent,
)

if TYPE_CHECKING:
    from datetime import timedelta

    from user_registration_api.domain.outputs import (
        Clock,
        CodeGenerator,
        EmailSender,
        EventPublisher,
        IdGenerator,
        PasswordHasher,
        UnitOfWork,
    )

__all__ = ["RegisterUser"]


class RegisterUser:
    """Registers a new user and triggers activation-code delivery.

    Implements :class:`RegisterUserService`. Registration is atomic: the user
    and the code are persisted, and the activation email is sent, all within a
    single transaction. If the third-party email fails, the transaction rolls
    back and no user is created. The ``UserRegisteredEvent`` is published only
    after a successful commit.
    """

    def __init__(  # noqa: PLR0913
        self,
        *,
        uow: UnitOfWork,
        clock: Clock,
        id_generator: IdGenerator,
        password_hasher: PasswordHasher,
        code_generator: CodeGenerator,
        email_sender: EmailSender,
        event_publisher: EventPublisher,
        code_ttl: timedelta = ACTIVATION_CODE_TTL,
    ) -> None:
        """Initialize with the ports the use case depends on."""
        self._uow = uow
        self._clock = clock
        self._id_generator = id_generator
        self._password_hasher = password_hasher
        self._code_generator = code_generator
        self._email_sender = email_sender
        self._event_publisher = event_publisher
        self._code_ttl = code_ttl

    async def register(self, email: str, password: str) -> User:
        """Register a user and send them an activation code."""
        now = self._clock.now()
        async with self._uow as uow:
            if await uow.users.get_by_email(email) is not None:
                raise EmailAlreadyRegisteredError(email=email)
            user = User(
                public_id=self._id_generator.new_id(),
                email=email,
                password_hash=self._password_hasher.hash(password),
                created_at=now,
            )
            code = ActivationCode(
                user_public_id=user.public_id,
                code=self._code_generator.generate(),
                created_at=now,
                expires_at=now + self._code_ttl,
            )
            await uow.users.add(user)
            await uow.activation_codes.add(code)
            await self._email_sender.send_activation_code(email=user.email, code=code.code)
        await self._event_publisher.publish(
            UserRegisteredEvent(occurred_at=now, user_public_id=user.public_id, email=user.email),
        )
        return user

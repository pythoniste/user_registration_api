"""Unit tests for the RegisterUser use case."""

from datetime import UTC, datetime, timedelta
from uuid import uuid7

import pytest

from tests.fakes import (
    FakePasswordHasher,
    FixedClock,
    FixedCodeGenerator,
    FixedIdGenerator,
    InMemoryUnitOfWork,
    RecordingEmailSender,
    RecordingEventPublisher,
)
from user_registration_api.application import RegisterUser
from user_registration_api.domain import (
    EmailAlreadyRegisteredError,
    EmailDeliveryError,
    User,
    UserRegisteredEvent,
    UserStatus,
)
from user_registration_api.domain.inputs import RegisterUserService

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
_USER_ID = uuid7()
_EMAIL = "alice@example.com"


def _make_use_case(*, uow, email_sender=None, event_publisher=None):
    return RegisterUser(
        uow=uow,
        clock=FixedClock(_NOW),
        id_generator=FixedIdGenerator(_USER_ID),
        password_hasher=FakePasswordHasher(),
        code_generator=FixedCodeGenerator("0042"),
        email_sender=email_sender or RecordingEmailSender(),
        event_publisher=event_publisher or RecordingEventPublisher(),
    )


async def test_register_creates_pending_user_and_sends_code():
    uow = InMemoryUnitOfWork()
    email_sender = RecordingEmailSender()
    event_publisher = RecordingEventPublisher()
    use_case = _make_use_case(uow=uow, email_sender=email_sender, event_publisher=event_publisher)

    user = await use_case.register(_EMAIL, "s3cret")

    assert isinstance(user, User)
    assert user.public_id == _USER_ID
    assert user.status is UserStatus.PENDING_ACTIVATION
    assert user.password_hash == "hashed:s3cret"

    stored = await uow.users.get_by_email(_EMAIL)
    assert stored is not None
    code = await uow.activation_codes.get_latest_for_user(_USER_ID)
    assert code is not None
    assert code.code == "0042"
    assert code.expires_at == _NOW + timedelta(minutes=1)

    assert email_sender.sent == [(_EMAIL, "0042")]
    assert len(event_publisher.published) == 1
    assert isinstance(event_publisher.published[0], UserRegisteredEvent)
    assert uow.committed is True


async def test_register_rejects_duplicate_email():
    uow = InMemoryUnitOfWork()
    use_case = _make_use_case(uow=uow)
    await use_case.register(_EMAIL, "s3cret")

    with pytest.raises(EmailAlreadyRegisteredError):
        await use_case.register(_EMAIL, "another")


async def test_register_is_atomic_when_email_fails():
    uow = InMemoryUnitOfWork()
    email_sender = RecordingEmailSender(fail=True)
    event_publisher = RecordingEventPublisher()
    use_case = _make_use_case(uow=uow, email_sender=email_sender, event_publisher=event_publisher)

    with pytest.raises(EmailDeliveryError):
        await use_case.register(_EMAIL, "s3cret")

    assert await uow.users.get_by_email(_EMAIL) is None
    assert await uow.activation_codes.get_latest_for_user(_USER_ID) is None
    assert event_publisher.published == []
    assert uow.rolled_back is True


async def test_register_honors_configured_code_ttl():
    uow = InMemoryUnitOfWork()
    use_case = RegisterUser(
        uow=uow,
        clock=FixedClock(_NOW),
        id_generator=FixedIdGenerator(_USER_ID),
        password_hasher=FakePasswordHasher(),
        code_generator=FixedCodeGenerator("0042"),
        email_sender=RecordingEmailSender(),
        event_publisher=RecordingEventPublisher(),
        code_ttl=timedelta(seconds=5),
    )

    await use_case.register(_EMAIL, "s3cret")

    code = await uow.activation_codes.get_latest_for_user(_USER_ID)
    assert code is not None
    assert code.expires_at == _NOW + timedelta(seconds=5)


def test_register_user_satisfies_its_contract():
    use_case = _make_use_case(uow=InMemoryUnitOfWork())

    assert isinstance(use_case, RegisterUserService)

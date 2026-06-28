"""Unit tests for the ActivateAccount use case."""

from datetime import UTC, datetime, timedelta
from uuid import uuid7

import pytest

from tests.fakes import (
    FakePasswordHasher,
    FixedClock,
    InMemoryUnitOfWork,
    RecordingEventPublisher,
)
from user_registration_api.application import ActivateAccount
from user_registration_api.domain import (
    AccountAlreadyActiveError,
    ActivationCode,
    ActivationCodeExpiredError,
    InvalidActivationCodeError,
    InvalidCredentialsError,
    User,
    UserActivatedEvent,
)
from user_registration_api.domain.inputs import ActivateAccountService

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
_USER_ID = uuid7()
_EMAIL = "alice@example.com"
_PASSWORD = "s3cret"


async def _seed_user(uow, *, active=False):
    hasher = FakePasswordHasher()
    user = User(
        public_id=_USER_ID,
        email=_EMAIL,
        password_hash=hasher.hash(_PASSWORD),
        created_at=_NOW,
    )
    if active:
        user.activate(_NOW)
    await uow.users.add(user)
    return user


async def _seed_code(uow, *, code="0042", created_at=_NOW):
    activation_code = ActivationCode(
        user_public_id=_USER_ID,
        code=code,
        created_at=created_at,
        expires_at=created_at + timedelta(minutes=1),
    )
    await uow.activation_codes.add(activation_code)
    return activation_code


def _make_use_case(uow, *, event_publisher=None, now=_NOW):
    return ActivateAccount(
        uow=uow,
        clock=FixedClock(now),
        password_hasher=FakePasswordHasher(),
        event_publisher=event_publisher or RecordingEventPublisher(),
    )


async def test_activate_marks_user_active_and_emits_event():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    await _seed_code(uow)
    event_publisher = RecordingEventPublisher()
    use_case = _make_use_case(uow, event_publisher=event_publisher)

    await use_case.activate(_EMAIL, _PASSWORD, "0042")

    user = await uow.users.get_by_email(_EMAIL)
    assert user is not None
    assert user.is_active is True
    assert user.activated_at == _NOW
    assert len(event_publisher.published) == 1
    assert isinstance(event_publisher.published[0], UserActivatedEvent)
    assert uow.committed is True


async def test_activate_with_wrong_password_raises_invalid_credentials():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    await _seed_code(uow)
    use_case = _make_use_case(uow)

    with pytest.raises(InvalidCredentialsError):
        await use_case.activate(_EMAIL, "wrong", "0042")


async def test_activate_unknown_email_raises_invalid_credentials():
    uow = InMemoryUnitOfWork()
    use_case = _make_use_case(uow)

    with pytest.raises(InvalidCredentialsError):
        await use_case.activate("ghost@example.com", _PASSWORD, "0042")


async def test_activate_already_active_account_raises():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow, active=True)
    await _seed_code(uow)
    use_case = _make_use_case(uow)

    with pytest.raises(AccountAlreadyActiveError):
        await use_case.activate(_EMAIL, _PASSWORD, "0042")


async def test_activate_with_wrong_code_raises_invalid_code():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    await _seed_code(uow, code="0042")
    use_case = _make_use_case(uow)

    with pytest.raises(InvalidActivationCodeError):
        await use_case.activate(_EMAIL, _PASSWORD, "9999")


async def test_activate_with_expired_code_raises_expired():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    await _seed_code(uow, created_at=_NOW)
    use_case = _make_use_case(uow, now=_NOW + timedelta(minutes=1))

    with pytest.raises(ActivationCodeExpiredError):
        await use_case.activate(_EMAIL, _PASSWORD, "0042")


def test_activate_account_satisfies_its_contract():
    use_case = _make_use_case(InMemoryUnitOfWork())

    assert isinstance(use_case, ActivateAccountService)

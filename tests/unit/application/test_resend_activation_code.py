"""Unit tests for the ResendActivationCode use case."""

from datetime import UTC, datetime, timedelta
from uuid import uuid7

import pytest

from tests.fakes import (
    FakePasswordHasher,
    FixedClock,
    FixedCodeGenerator,
    InMemoryUnitOfWork,
    RecordingEmailSender,
)
from user_registration_api.application import ResendActivationCode
from user_registration_api.domain import (
    AccountAlreadyActiveError,
    EmailDeliveryError,
    InvalidCredentialsError,
    User,
)
from user_registration_api.domain.inputs import ResendActivationCodeService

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


def _make_use_case(uow, *, email_sender=None):
    return ResendActivationCode(
        uow=uow,
        clock=FixedClock(_NOW),
        password_hasher=FakePasswordHasher(),
        code_generator=FixedCodeGenerator("1357"),
        email_sender=email_sender or RecordingEmailSender(),
    )


async def test_resend_persists_new_code_and_sends_email():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    email_sender = RecordingEmailSender()
    use_case = _make_use_case(uow, email_sender=email_sender)

    await use_case.resend(_EMAIL, _PASSWORD)

    code = await uow.activation_codes.get_latest_for_user(_USER_ID)
    assert code is not None
    assert code.code == "1357"
    assert code.expires_at == _NOW + timedelta(minutes=1)
    assert email_sender.sent == [(_EMAIL, "1357")]
    assert uow.committed is True


async def test_resend_with_wrong_password_raises_invalid_credentials():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    use_case = _make_use_case(uow)

    with pytest.raises(InvalidCredentialsError):
        await use_case.resend(_EMAIL, "wrong")


async def test_resend_unknown_email_raises_invalid_credentials():
    uow = InMemoryUnitOfWork()
    use_case = _make_use_case(uow)

    with pytest.raises(InvalidCredentialsError):
        await use_case.resend("ghost@example.com", _PASSWORD)


async def test_resend_for_active_account_raises():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow, active=True)
    use_case = _make_use_case(uow)

    with pytest.raises(AccountAlreadyActiveError):
        await use_case.resend(_EMAIL, _PASSWORD)


async def test_resend_is_atomic_when_email_fails():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    use_case = _make_use_case(uow, email_sender=RecordingEmailSender(fail=True))

    with pytest.raises(EmailDeliveryError):
        await use_case.resend(_EMAIL, _PASSWORD)

    assert await uow.activation_codes.get_latest_for_user(_USER_ID) is None
    assert uow.rolled_back is True


async def test_resend_honors_configured_code_ttl():
    uow = InMemoryUnitOfWork()
    await _seed_user(uow)
    use_case = ResendActivationCode(
        uow=uow,
        clock=FixedClock(_NOW),
        password_hasher=FakePasswordHasher(),
        code_generator=FixedCodeGenerator("1357"),
        email_sender=RecordingEmailSender(),
        code_ttl=timedelta(seconds=5),
    )

    await use_case.resend(_EMAIL, _PASSWORD)

    code = await uow.activation_codes.get_latest_for_user(_USER_ID)
    assert code is not None
    assert code.expires_at == _NOW + timedelta(seconds=5)


def test_resend_activation_code_satisfies_its_contract():
    use_case = _make_use_case(InMemoryUnitOfWork())

    assert isinstance(use_case, ResendActivationCodeService)

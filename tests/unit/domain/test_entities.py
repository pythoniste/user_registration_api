"""Unit tests for the domain entities."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

import pytest
from pydantic import ValidationError

from user_registration_api.domain.entities import ActivationCode, User, UserStatus
from user_registration_api.domain.exceptions import AccountAlreadyActiveError

_CREATED_AT = datetime(2026, 1, 1, tzinfo=UTC)


def _make_user(**overrides):
    data = {
        "public_id": uuid7(),
        "email": "alice@example.com",
        "password_hash": "hashed",
        "created_at": _CREATED_AT,
    }
    data.update(overrides)
    return User(**data)


def _make_code(**overrides):
    created_at = overrides.pop("created_at", _CREATED_AT)
    data = {
        "user_public_id": uuid7(),
        "code": "0042",
        "created_at": created_at,
        "expires_at": created_at + timedelta(minutes=1),
    }
    data.update(overrides)
    return ActivationCode(**data)


def test_new_user_is_pending_and_inactive():
    user = _make_user()
    assert user.status is UserStatus.PENDING_ACTIVATION
    assert user.is_active is False
    assert isinstance(user.public_id, UUID)


def test_activate_sets_status_and_timestamp():
    user = _make_user()
    activated_at = datetime(2026, 1, 2, tzinfo=UTC)

    user.activate(activated_at)

    assert user.status is UserStatus.ACTIVE
    assert user.is_active is True
    assert user.activated_at == activated_at


def test_activating_an_active_account_raises():
    user = _make_user()
    user.activate(datetime(2026, 1, 2, tzinfo=UTC))

    with pytest.raises(AccountAlreadyActiveError):
        user.activate(datetime(2026, 1, 3, tzinfo=UTC))


@pytest.mark.parametrize("invalid", ["12", "12345", "abcd", "12a4", ""])
def test_code_rejects_non_four_digit_values(invalid):
    with pytest.raises(ValidationError):
        _make_code(code=invalid)


def test_code_accepts_leading_zeros():
    assert _make_code(code="0007").code == "0007"


def test_code_expiry_is_inclusive():
    code = _make_code(created_at=_CREATED_AT)

    assert code.is_expired(_CREATED_AT) is False
    assert code.is_expired(_CREATED_AT + timedelta(seconds=59)) is False
    assert code.is_expired(_CREATED_AT + timedelta(minutes=1)) is True


def test_code_matches_exact_value_only():
    code = _make_code(code="0042")

    assert code.matches("0042") is True
    assert code.matches("9999") is False

"""Unit tests for the ZeroMQ command dispatcher (stubbed use cases, no socket)."""

import json
from datetime import UTC, datetime
from uuid import uuid7

from user_registration_api.domain import (
    AccountAlreadyActiveError,
    EmailAlreadyRegisteredError,
    InvalidActivationCodeError,
    User,
)
from user_registration_api.infrastructure.zmq import CommandDispatcher

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
_EMAIL = "alice@example.com"
_PASSWORD = "s3cret"


def _make_user(*, active=False):
    user = User(public_id=uuid7(), email=_EMAIL, password_hash="hashed", created_at=_NOW)
    if active:
        user.activate(_NOW)
    return user


class _StubRegister:
    def __init__(self, *, returns=None, raises=None):
        self._returns = returns
        self._raises = raises

    async def register(self, email, password):
        if self._raises is not None:
            raise self._raises
        return self._returns


class _StubActivate:
    def __init__(self, *, returns=None, raises=None):
        self._returns = returns
        self._raises = raises

    async def activate(self, email, password, code):
        if self._raises is not None:
            raise self._raises
        return self._returns


class _StubResend:
    def __init__(self, *, raises=None):
        self._raises = raises

    async def resend(self, email, password):
        if self._raises is not None:
            raise self._raises


def _dispatcher(*, register=None, activate=None, resend=None):
    return CommandDispatcher(
        register_user=register or _StubRegister(),
        activate_account=activate or _StubActivate(),
        resend_activation_code=resend or _StubResend(),
    )


async def _handle(dispatcher, payload):
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return json.loads(await dispatcher.handle(raw))


async def test_register_returns_user_result():
    user = _make_user()
    dispatcher = _dispatcher(register=_StubRegister(returns=user))

    response = await _handle(dispatcher, {"command": "register", "email": _EMAIL, "password": _PASSWORD})

    assert response["ok"] is True
    assert response["result"]["public_id"] == str(user.public_id)
    assert response["result"]["email"] == _EMAIL
    assert response["result"]["status"] == "pending_activation"
    assert "error" not in response


async def test_activate_returns_active_user():
    dispatcher = _dispatcher(activate=_StubActivate(returns=_make_user(active=True)))

    response = await _handle(
        dispatcher,
        {"command": "activate", "email": _EMAIL, "password": _PASSWORD, "code": "0042"},
    )

    assert response["ok"] is True
    assert response["result"]["status"] == "active"


async def test_resend_returns_ok_without_result():
    dispatcher = _dispatcher(resend=_StubResend())

    response = await _handle(dispatcher, {"command": "resend", "email": _EMAIL, "password": _PASSWORD})

    assert response == {"ok": True}


async def test_duplicate_email_renders_domain_error():
    dispatcher = _dispatcher(register=_StubRegister(raises=EmailAlreadyRegisteredError(email=_EMAIL)))

    response = await _handle(dispatcher, {"command": "register", "email": _EMAIL, "password": _PASSWORD})

    assert response["ok"] is False
    assert response["error"]["type"] == "email-already-registered"
    assert response["error"]["context"] == {"email": _EMAIL}
    assert "result" not in response


async def test_invalid_code_renders_domain_error():
    dispatcher = _dispatcher(activate=_StubActivate(raises=InvalidActivationCodeError()))

    response = await _handle(
        dispatcher,
        {"command": "activate", "email": _EMAIL, "password": _PASSWORD, "code": "9999"},
    )

    assert response["error"]["type"] == "invalid-activation-code"


async def test_already_active_renders_domain_error():
    dispatcher = _dispatcher(resend=_StubResend(raises=AccountAlreadyActiveError()))

    response = await _handle(dispatcher, {"command": "resend", "email": _EMAIL, "password": _PASSWORD})

    assert response["error"]["type"] == "account-already-active"


async def test_activate_without_code_is_invalid_request():
    response = await _handle(_dispatcher(), {"command": "activate", "email": _EMAIL, "password": _PASSWORD})

    assert response["ok"] is False
    assert response["error"]["type"] == "invalid-request"


async def test_unknown_command_is_invalid_request():
    response = await _handle(_dispatcher(), {"command": "delete", "email": _EMAIL, "password": _PASSWORD})

    assert response["error"]["type"] == "invalid-request"


async def test_unexpected_field_is_invalid_request():
    response = await _handle(
        _dispatcher(),
        {"command": "register", "email": _EMAIL, "password": _PASSWORD, "role": "admin"},
    )

    assert response["error"]["type"] == "invalid-request"


async def test_malformed_json_is_invalid_request():
    response = await _handle(_dispatcher(), b"{ not json")

    assert response["error"]["type"] == "invalid-request"

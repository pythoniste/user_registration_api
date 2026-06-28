"""REST endpoint tests (in-process TestClient with stubbed use cases).

The use-case dependencies are overridden with stubs that either return a user or
raise a domain error, so these tests focus on the HTTP layer: status codes,
schemas, error mapping, and Basic Auth — no database or email service involved.
"""

from datetime import UTC, datetime
from uuid import uuid7

from fastapi.testclient import TestClient

from user_registration_api.domain import (
    AccountAlreadyActiveError,
    ActivationCodeExpiredError,
    EmailAlreadyRegisteredError,
    InvalidActivationCodeError,
    InvalidCredentialsError,
    User,
)
from user_registration_api.infrastructure.rest.dependencies import (
    provide_activate_account,
    provide_register_user,
    provide_resend_activation_code,
)
from user_registration_api.main import create_app

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
_EMAIL = "alice@example.com"
_PASSWORD = "s3cret"


def _make_user(*, active=False):
    user = User(public_id=uuid7(), email=_EMAIL, password_hash="hashed", created_at=_NOW)
    if active:
        user.activate(_NOW)
    return user


class _StubRegisterService:
    def __init__(self, *, returns=None, raises=None):
        self._returns = returns
        self._raises = raises

    async def register(self, email, password):
        if self._raises is not None:
            raise self._raises
        return self._returns


class _StubActivateService:
    def __init__(self, *, returns=None, raises=None):
        self._returns = returns
        self._raises = raises

    async def activate(self, email, password, code):
        if self._raises is not None:
            raise self._raises
        return self._returns


class _StubResendService:
    def __init__(self, *, raises=None):
        self._raises = raises

    async def resend(self, email, password):
        if self._raises is not None:
            raise self._raises


def _client(*, register=None, activate=None, resend=None):
    app = create_app()
    if register is not None:
        app.dependency_overrides[provide_register_user] = lambda: register
    if activate is not None:
        app.dependency_overrides[provide_activate_account] = lambda: activate
    if resend is not None:
        app.dependency_overrides[provide_resend_activation_code] = lambda: resend
    return TestClient(app)


def test_register_returns_201_with_user():
    user = _make_user()
    client = _client(register=_StubRegisterService(returns=user))

    response = client.post("/api/v1/users", json={"email": _EMAIL, "password": _PASSWORD})

    assert response.status_code == 201
    body = response.json()
    assert body["publicId"] == str(user.public_id)
    assert body["email"] == _EMAIL
    assert body["status"] == "pending_activation"
    assert "passwordHash" not in body


def test_register_invalid_email_returns_422():
    client = _client(register=_StubRegisterService(returns=_make_user()))

    response = client.post("/api/v1/users", json={"email": "not-an-email", "password": _PASSWORD})

    assert response.status_code == 422


def test_register_duplicate_email_returns_409():
    client = _client(register=_StubRegisterService(raises=EmailAlreadyRegisteredError(email=_EMAIL)))

    response = client.post("/api/v1/users", json={"email": _EMAIL, "password": _PASSWORD})

    assert response.status_code == 409


def test_activate_returns_200_with_active_user():
    client = _client(activate=_StubActivateService(returns=_make_user(active=True)))

    response = client.post("/api/v1/users/activation", json={"code": "0042"}, auth=(_EMAIL, _PASSWORD))

    assert response.status_code == 200
    assert response.json()["status"] == "active"


def test_activate_without_credentials_returns_401():
    client = _client(activate=_StubActivateService(returns=_make_user(active=True)))

    response = client.post("/api/v1/users/activation", json={"code": "0042"})

    assert response.status_code == 401


def test_activate_invalid_credentials_returns_401():
    client = _client(activate=_StubActivateService(raises=InvalidCredentialsError()))

    response = client.post("/api/v1/users/activation", json={"code": "0042"}, auth=(_EMAIL, "wrong"))

    assert response.status_code == 401


def test_activate_invalid_code_returns_400():
    client = _client(activate=_StubActivateService(raises=InvalidActivationCodeError()))

    response = client.post("/api/v1/users/activation", json={"code": "9999"}, auth=(_EMAIL, _PASSWORD))

    assert response.status_code == 400


def test_activate_expired_code_returns_410():
    client = _client(activate=_StubActivateService(raises=ActivationCodeExpiredError()))

    response = client.post("/api/v1/users/activation", json={"code": "0042"}, auth=(_EMAIL, _PASSWORD))

    assert response.status_code == 410


def test_activate_already_active_returns_409():
    client = _client(activate=_StubActivateService(raises=AccountAlreadyActiveError()))

    response = client.post("/api/v1/users/activation", json={"code": "0042"}, auth=(_EMAIL, _PASSWORD))

    assert response.status_code == 409


def test_resend_returns_202():
    client = _client(resend=_StubResendService())

    response = client.post("/api/v1/users/activation-code", auth=(_EMAIL, _PASSWORD))

    assert response.status_code == 202


def test_resend_without_credentials_returns_401():
    client = _client(resend=_StubResendService())

    response = client.post("/api/v1/users/activation-code")

    assert response.status_code == 401


def test_resend_invalid_credentials_returns_401():
    client = _client(resend=_StubResendService(raises=InvalidCredentialsError()))

    response = client.post("/api/v1/users/activation-code", auth=(_EMAIL, "wrong"))

    assert response.status_code == 401


def test_resend_for_active_account_returns_409():
    client = _client(resend=_StubResendService(raises=AccountAlreadyActiveError()))

    response = client.post("/api/v1/users/activation-code", auth=(_EMAIL, _PASSWORD))

    assert response.status_code == 409

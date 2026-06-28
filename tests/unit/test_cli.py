"""Unit tests for the ura-cli client (httpx2 mocked, no network)."""

from types import SimpleNamespace

import httpx2

from user_registration_api.cli import main


def _fake_response(status_code):
    return SimpleNamespace(status_code=status_code, text="{}", is_success=200 <= status_code < 300)


def test_user_command_posts_registration(monkeypatch):
    calls = []
    monkeypatch.setattr(httpx2, "post", lambda url, **kwargs: calls.append((url, kwargs)) or _fake_response(201))

    exit_code = main(["user", "alice@example.com"])

    assert exit_code == 0
    url, kwargs = calls[0]
    assert url.endswith("/api/v1/users")
    assert kwargs["json"]["email"] == "alice@example.com"
    assert kwargs["json"]["password"]


def test_code_command_posts_activation_with_basic_auth(monkeypatch):
    calls = []
    monkeypatch.setattr(httpx2, "post", lambda url, **kwargs: calls.append((url, kwargs)) or _fake_response(200))

    exit_code = main(["code", "alice@example.com", "1234"])

    assert exit_code == 0
    url, kwargs = calls[0]
    assert url.endswith("/api/v1/users/activation")
    assert kwargs["json"] == {"code": "1234"}
    assert kwargs["auth"][0] == "alice@example.com"


def test_resend_command_posts_with_basic_auth_and_no_body(monkeypatch):
    calls = []
    monkeypatch.setattr(httpx2, "post", lambda url, **kwargs: calls.append((url, kwargs)) or _fake_response(202))

    exit_code = main(["resend", "alice@example.com"])

    assert exit_code == 0
    url, kwargs = calls[0]
    assert url.endswith("/api/v1/users/activation-code")
    assert kwargs["json"] is None
    assert kwargs["auth"][0] == "alice@example.com"


def test_failure_status_returns_nonzero(monkeypatch):
    monkeypatch.setattr(httpx2, "post", lambda url, **kwargs: _fake_response(409))

    assert main(["user", "alice@example.com"]) == 1

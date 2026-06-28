"""End-to-end test: register -> read the code from Mailpit -> activate.

Runs the real application (real PostgreSQL pool, real HTTP email client) against
the ephemeral stack started by ``make test-e2e`` / ``make check``. Skips when the
stack is not reachable, so a bare ``pytest`` stays green without Docker.
"""

import os
import re
import socket
import time
from uuid import uuid7

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, scenarios, then, when

from user_registration_api.main import create_app

pytestmark = pytest.mark.e2e

_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://app:app@localhost:5433/user_registration")
_MAILPIT_URL = os.environ.get("TEST_MAILPIT_URL", "http://localhost:8125")
_PASSWORD = "e2e-secret-pw"

scenarios("features/registration.feature")


def _postgres_reachable():
    try:
        with socket.create_connection(("localhost", 5433), timeout=2.0):
            return True
    except OSError:
        return False


def _wait_for_mailpit():
    for _ in range(20):
        try:
            httpx2.get(f"{_MAILPIT_URL}/api/v1/messages", timeout=1.0)
        except httpx2.HTTPError:
            time.sleep(0.5)
        else:
            return True
    return False


def _read_latest_code():
    listing = httpx2.get(f"{_MAILPIT_URL}/api/v1/messages", timeout=5.0).json()
    message_id = listing["messages"][0]["ID"]
    text = httpx2.get(f"{_MAILPIT_URL}/api/v1/message/{message_id}", timeout=5.0).json()["Text"]
    match = re.search(r"\d{4}", text)
    assert match is not None
    return match.group()


@pytest.fixture
def context():
    return {}


@pytest.fixture
def client(monkeypatch):
    if not _postgres_reachable():
        pytest.skip("PostgreSQL is not available for E2E")
    if not _wait_for_mailpit():
        pytest.skip("Mailpit is not available for E2E")
    httpx2.delete(f"{_MAILPIT_URL}/api/v1/messages", timeout=2.0)
    monkeypatch.setenv("DATABASE_URL", _DATABASE_URL)
    monkeypatch.setenv("EMAIL_API_URL", f"{_MAILPIT_URL}/api/v1/send")
    monkeypatch.setenv("EMAIL_FROM_ADDRESS", "noreply@e2e.test")
    with TestClient(create_app()) as test_client:
        yield test_client


@given("the API is running against the real stack")
def _given_stack(client):
    assert client is not None


@when("I register with a fresh email and password")
def _register(client, context):
    email = f"e2e-{uuid7().hex[:12]}@example.com"
    context["email"] = email
    context["response"] = client.post("/api/v1/users", json={"email": email, "password": _PASSWORD})


@then("the registration succeeds")
def _registration_succeeds(context):
    assert context["response"].status_code == 201


@when("I activate with the code from the mailbox")
def _activate(client, context):
    code = _read_latest_code()
    context["response"] = client.post(
        "/api/v1/users/activation",
        json={"code": code},
        auth=(context["email"], _PASSWORD),
    )


@then("the account is active")
def _account_active(context):
    assert context["response"].status_code == 200
    assert context["response"].json()["status"] == "active"

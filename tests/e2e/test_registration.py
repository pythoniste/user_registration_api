"""End-to-end tests: register -> read the code from Mailpit -> activate.

Runs the real application (real PostgreSQL pool, real HTTP email client) against
the ephemeral stack started by ``make test-e2e`` / ``make check``. Skips when the
stack is not reachable, so a bare ``pytest`` stays green without Docker.

The activation-code TTL is driven by a single knob, ``URA_E2E_TTL_SECONDS``
(default 3s): it is injected into the app (``ACTIVATION_CODE_TTL_SECONDS``) *and*
read by ``_wait_past_ttl``. The very same step functions therefore exercise
expiry whether the suite runs fast (a short TTL) or against the real one-minute
window (``URA_E2E_TTL_SECONDS=60``) — same test on, same test off.
"""

import asyncio
import os
import re
import socket
import time
from uuid import uuid7

import asyncpg
import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, scenarios, then, when

from user_registration_api.domain import UserStatus
from user_registration_api.main import create_app

pytestmark = pytest.mark.e2e

_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://app:app@localhost:5433/user_registration")
_MAILPIT_URL = os.environ.get("TEST_MAILPIT_URL", "http://localhost:8125")
_PASSWORD = "e2e-secret-pw"
_TTL_SECONDS = float(os.environ.get("URA_E2E_TTL_SECONDS", "3"))

scenarios("features/registration.feature")


# --- auxiliaries -----------------------------------------------------------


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


def _latest_email(previous_id=None):
    """Return the (id, 4-digit code) of the newest email, polling until one whose
    id differs from ``previous_id`` shows up. With ``previous_id=None`` it returns
    the current newest email; otherwise it waits for a freshly delivered one.
    """
    for _ in range(25):
        messages = httpx2.get(f"{_MAILPIT_URL}/api/v1/messages", timeout=5.0).json()["messages"]
        if messages and messages[0]["ID"] != previous_id:
            message_id = messages[0]["ID"]
            text = httpx2.get(f"{_MAILPIT_URL}/api/v1/message/{message_id}", timeout=5.0).json()["Text"]
            match = re.search(r"\d{4}", text)
            assert match is not None
            return message_id, match.group()
        time.sleep(0.2)
    pytest.fail("expected a (new) activation email in the mailbox")


def _wait_past_ttl():
    time.sleep(_TTL_SECONDS + 1.0)


def _activate_with_latest_code(client, context):
    _, code = _latest_email()
    context["response"] = client.post(
        "/api/v1/users/activation",
        json={"code": code},
        auth=(context["email"], _PASSWORD),
    )


def _assert_code_created(context, *, new):
    """One helper for both 'an activation code is created' (new=False) and
    'a new activation code is created' (new=True).
    """
    previous_id = context.get("message_id") if new else None
    message_id, code = _latest_email(previous_id)
    context["message_id"] = message_id
    context["code"] = code


def _assert_activation(context, *, succeeds):
    """One helper for both 'the activation succeeds' and 'the activation fails'."""
    assert (context["response"].status_code == 200) is succeeds


async def _fetch_account_status(email):
    connection = await asyncpg.connect(_DATABASE_URL)
    try:
        return await connection.fetchval("SELECT status FROM users WHERE email = $1", email)
    finally:
        await connection.close()


def _assert_account_active(context, *, active):
    """One helper for both 'the account is active' and 'the account is not active'.

    Checked against the persisted state in PostgreSQL, so it holds whatever the
    last HTTP response was — re-activating an already-active account returns a
    409 yet leaves the account active.
    """
    status = asyncio.run(_fetch_account_status(context["email"]))
    assert (status == UserStatus.ACTIVE) is active


# --- fixtures --------------------------------------------------------------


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
    monkeypatch.setenv("ACTIVATION_CODE_TTL_SECONDS", str(_TTL_SECONDS))
    with TestClient(create_app()) as test_client:
        yield test_client


# --- steps -----------------------------------------------------------------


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


@then("an activation code is created")
def _code_created(context):
    _assert_code_created(context, new=False)


@then("a new activation code is created")
def _new_code_created(context):
    _assert_code_created(context, new=True)


@when("I activate with the code from the mailbox")
def _activate(client, context):
    _activate_with_latest_code(client, context)


@when("I activate with the code from the mailbox again")
def _activate_again(client, context):
    _activate_with_latest_code(client, context)


@when("I wait for more than one minute and activate with the code from the mailbox")
def _wait_then_activate(client, context):
    _wait_past_ttl()
    _activate_with_latest_code(client, context)


@when("I regenerate the activation code")
def _regenerate(client, context):
    context["response"] = client.post(
        "/api/v1/users/activation-code",
        auth=(context["email"], _PASSWORD),
    )


@then("the activation succeeds")
def _activation_succeeds(context):
    _assert_activation(context, succeeds=True)


@then("the activation fails")
def _activation_fails(context):
    _assert_activation(context, succeeds=False)


@then("the account is active")
def _account_active(context):
    _assert_account_active(context, active=True)


@then("the account is not active")
def _account_not_active(context):
    _assert_account_active(context, active=False)

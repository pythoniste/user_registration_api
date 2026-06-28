"""Integration test: the ZeroMQ adapter driving real use cases over PostgreSQL.

The real use cases run against the real asyncpg repositories with a **recording
email sender** (no Mailpit), so this stays an integration test of the adapter +
database, not a full-stack e2e. The commands travel through a real ZeroMQ socket.
Skips when PostgreSQL is unreachable (via the ``pg_pool`` fixture).
"""

import asyncio
import contextlib
import json

import pytest
import zmq
import zmq.asyncio
from hamcrest import assert_that, equal_to

from tests.fakes import RecordingEmailSender
from user_registration_api.application import ActivateAccount, RegisterUser, ResendActivationCode
from user_registration_api.infrastructure.clock import SystemClock
from user_registration_api.infrastructure.db import SqlUnitOfWork
from user_registration_api.infrastructure.events import LoggingEventPublisher
from user_registration_api.infrastructure.identifiers import SecretsCodeGenerator, Uuid7Generator
from user_registration_api.infrastructure.security import Argon2PasswordHasher
from user_registration_api.infrastructure.zmq import CommandDispatcher, ZmqReplyServer

pytestmark = pytest.mark.integration

_EMAIL = "zmq-user@example.com"
_PASSWORD = "zmq-secret-pw"


def _build_dispatcher(pool, email_sender):
    return CommandDispatcher(
        register_user=RegisterUser(
            uow=SqlUnitOfWork(pool),
            clock=SystemClock(),
            id_generator=Uuid7Generator(),
            password_hasher=Argon2PasswordHasher(),
            code_generator=SecretsCodeGenerator(),
            email_sender=email_sender,
            event_publisher=LoggingEventPublisher(),
        ),
        activate_account=ActivateAccount(
            uow=SqlUnitOfWork(pool),
            clock=SystemClock(),
            password_hasher=Argon2PasswordHasher(),
            event_publisher=LoggingEventPublisher(),
        ),
        resend_activation_code=ResendActivationCode(
            uow=SqlUnitOfWork(pool),
            clock=SystemClock(),
            password_hasher=Argon2PasswordHasher(),
            code_generator=SecretsCodeGenerator(),
            email_sender=email_sender,
        ),
    )


async def _request(dispatcher, payload):
    async with ZmqReplyServer(dispatcher, "tcp://127.0.0.1:*") as server:
        task = asyncio.create_task(server.serve_forever())
        context = zmq.asyncio.Context()
        client = context.socket(zmq.REQ)
        client.connect(server.endpoint)
        try:
            await client.send(json.dumps(payload).encode())
            return json.loads(await client.recv())
        finally:
            client.close(linger=0)
            context.term()
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


async def test_register_then_activate_over_zmq(pg_pool):
    email_sender = RecordingEmailSender()
    dispatcher = _build_dispatcher(pg_pool, email_sender)

    registered = await _request(dispatcher, {"command": "register", "email": _EMAIL, "password": _PASSWORD})

    assert_that(registered["result"]["email"], equal_to(_EMAIL))
    assert_that(registered["result"]["status"], equal_to("pending_activation"))
    persisted = await pg_pool.fetchval("SELECT status FROM users WHERE email = $1", _EMAIL)
    assert_that(persisted, equal_to("pending_activation"))

    _, code = email_sender.sent[-1]
    activated = await _request(
        dispatcher,
        {"command": "activate", "email": _EMAIL, "password": _PASSWORD, "code": code},
    )

    assert_that(activated["result"]["status"], equal_to("active"))
    persisted = await pg_pool.fetchval("SELECT status FROM users WHERE email = $1", _EMAIL)
    assert_that(persisted, equal_to("active"))


async def test_duplicate_email_is_reported_over_zmq(pg_pool):
    dispatcher = _build_dispatcher(pg_pool, RecordingEmailSender())

    await _request(dispatcher, {"command": "register", "email": _EMAIL, "password": _PASSWORD})
    duplicate = await _request(dispatcher, {"command": "register", "email": _EMAIL, "password": _PASSWORD})

    assert_that(duplicate["error"]["type"], equal_to("email-already-registered"))

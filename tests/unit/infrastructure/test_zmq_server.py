"""Unit test for the ZeroMQ REP server loop (real socket, stubbed use case)."""

import asyncio
import contextlib
import json
from datetime import UTC, datetime
from uuid import uuid7

import zmq
import zmq.asyncio

from user_registration_api.domain import User
from user_registration_api.infrastructure.zmq import CommandDispatcher, ZmqReplyServer

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
_EMAIL = "alice@example.com"
_PASSWORD = "s3cret"


class _StubRegister:
    def __init__(self, user):
        self._user = user

    async def register(self, email, password):
        return self._user


class _StubActivate:
    async def activate(self, email, password, code): ...


class _StubResend:
    async def resend(self, email, password): ...


async def test_request_reply_round_trip_over_a_socket():
    user = User(public_id=uuid7(), email=_EMAIL, password_hash="hashed", created_at=_NOW)
    dispatcher = CommandDispatcher(
        register_user=_StubRegister(user),
        activate_account=_StubActivate(),
        resend_activation_code=_StubResend(),
    )

    async with ZmqReplyServer(dispatcher, "tcp://127.0.0.1:*") as server:
        task = asyncio.create_task(server.serve_forever())
        context = zmq.asyncio.Context()
        client = context.socket(zmq.REQ)
        client.connect(server.endpoint)
        try:
            await client.send(json.dumps({"command": "register", "email": _EMAIL, "password": _PASSWORD}).encode())
            reply = json.loads(await client.recv())
        finally:
            client.close(linger=0)
            context.term()
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    assert reply["ok"] is True
    assert reply["result"]["email"] == _EMAIL

"""Unit tests for HttpEmailSender (httpx2 MockTransport — no real network)."""

import json

import httpx2
import pytest

from user_registration_api.domain import EmailDeliveryError
from user_registration_api.domain.outputs import EmailSender
from user_registration_api.infrastructure.email import HttpEmailSender

_API_URL = "http://email.test/api/v1/send"
_FROM = "noreply@test.local"


def _ok_handler(request):
    return httpx2.Response(200)


async def test_posts_activation_email():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx2.Response(200)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
        sender = HttpEmailSender(client=client, api_url=_API_URL, from_address=_FROM)
        await sender.send_activation_code(email="alice@example.com", code="0042")

    assert len(seen) == 1
    assert str(seen[0].url) == _API_URL
    body = json.loads(seen[0].content)
    assert body["From"] == {"Email": _FROM}
    assert body["To"] == [{"Email": "alice@example.com"}]
    assert "0042" in body["Text"]


async def test_raises_on_non_2xx_response():
    def handler(request):
        return httpx2.Response(500)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
        sender = HttpEmailSender(client=client, api_url=_API_URL, from_address=_FROM)
        with pytest.raises(EmailDeliveryError):
            await sender.send_activation_code(email="alice@example.com", code="0042")


async def test_raises_on_transport_error():
    def handler(request):
        raise httpx2.ConnectError("connection refused")

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
        sender = HttpEmailSender(client=client, api_url=_API_URL, from_address=_FROM)
        with pytest.raises(EmailDeliveryError):
            await sender.send_activation_code(email="alice@example.com", code="0042")


async def test_satisfies_email_sender_port():
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(_ok_handler)) as client:
        sender = HttpEmailSender(client=client, api_url=_API_URL, from_address=_FROM)

        assert isinstance(sender, EmailSender)

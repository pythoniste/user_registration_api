"""Third-party email sender: posts the activation code to an HTTP API.

The SMTP service is modelled as an external HTTP API (Mailpit-compatible
``/api/v1/send``). Any transport error, timeout, or non-2xx response is surfaced
as ``EmailDeliveryError`` — which, during registration, rolls the transaction back.
"""

from __future__ import annotations

import httpx2

from user_registration_api.domain import EmailDeliveryError

__all__ = ["HttpEmailSender"]


class HttpEmailSender:
    """Sends activation emails by calling a third-party HTTP email API."""

    def __init__(self, *, client: httpx2.AsyncClient, api_url: str, from_address: str) -> None:
        """Bind the sender to an HTTP client, the endpoint, and the sender address."""
        self._client = client
        self._api_url = api_url
        self._from_address = from_address

    async def send_activation_code(self, *, email: str, code: str) -> None:
        """POST the activation code to the third-party service."""
        payload = {
            "From": {"Email": self._from_address},
            "To": [{"Email": email}],
            "Subject": "Your activation code",
            "Text": f"Your activation code is {code}. It is valid for one minute.",
        }
        try:
            response = await self._client.post(self._api_url, json=payload)
            response.raise_for_status()
        except httpx2.HTTPError as exc:
            raise EmailDeliveryError from exc

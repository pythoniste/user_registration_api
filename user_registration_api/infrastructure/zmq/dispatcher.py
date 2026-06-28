"""ZeroMQ command dispatcher: the transport-neutral core of the adapter.

It turns a raw request envelope into a reply envelope by routing the command to
the matching **input port**, so the socket server stays a thin recv/send loop.
Domain errors are rendered from what ``DomainError`` already carries (its type,
message, and context) — the same structure the REST adapter maps to an HTTP
status and that RFC 9457 would render as ``problem+json``.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from pydantic import ValidationError

from user_registration_api.domain import DomainError
from user_registration_api.infrastructure.zmq.protocol import (
    CommandRequest,
    CommandResponse,
    ErrorBody,
    UserResult,
)

if TYPE_CHECKING:
    from user_registration_api.domain.inputs import (
        ActivateAccountService,
        RegisterUserService,
        ResendActivationCodeService,
    )

__all__ = ["CommandDispatcher"]

_CAMEL_BOUNDARY = re.compile(r"(?<!^)(?=[A-Z])")


def _slug(error_type: type[BaseException]) -> str:
    name = error_type.__name__.removesuffix("Error")
    return _CAMEL_BOUNDARY.sub("-", name).lower()


def _invalid_request(detail: str) -> CommandResponse:
    return CommandResponse(ok=False, error=ErrorBody(type="invalid-request", detail=detail))


def _domain_error(exc: DomainError) -> CommandResponse:
    return CommandResponse(
        ok=False,
        error=ErrorBody(type=_slug(type(exc)), detail=exc.message, context=exc.context),
    )


class CommandDispatcher:
    """Routes a parsed command envelope to the matching input port and renders the reply."""

    def __init__(
        self,
        *,
        register_user: RegisterUserService,
        activate_account: ActivateAccountService,
        resend_activation_code: ResendActivationCodeService,
    ) -> None:
        """Initialize with the input ports the adapter drives."""
        self._register_user = register_user
        self._activate_account = activate_account
        self._resend_activation_code = resend_activation_code

    async def handle(self, raw: bytes) -> bytes:
        """Parse one request envelope, run the command, and return the encoded reply."""
        try:
            request = CommandRequest.model_validate_json(raw)
        except ValidationError as exc:
            response = _invalid_request(f"{exc.error_count()} validation error(s) in the command envelope")
        else:
            try:
                response = await self._route(request)
            except DomainError as exc:
                response = _domain_error(exc)
        return response.model_dump_json(exclude_none=True).encode()

    async def _route(self, request: CommandRequest) -> CommandResponse:
        if request.command == "register":
            user = await self._register_user.register(email=request.email, password=request.password)
            return CommandResponse(ok=True, result=UserResult.from_user(user))
        if request.command == "activate":
            if request.code is None:
                return _invalid_request("the 'activate' command requires a 'code' field")
            user = await self._activate_account.activate(
                email=request.email,
                password=request.password,
                code=request.code,
            )
            return CommandResponse(ok=True, result=UserResult.from_user(user))
        await self._resend_activation_code.resend(email=request.email, password=request.password)
        return CommandResponse(ok=True)

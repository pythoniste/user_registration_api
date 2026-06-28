"""Map domain errors to HTTP responses."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi.responses import JSONResponse

from user_registration_api.domain import (
    AccountAlreadyActiveError,
    ActivationCodeExpiredError,
    DomainError,
    EmailAlreadyRegisteredError,
    EmailDeliveryError,
    InvalidActivationCodeError,
    InvalidCredentialsError,
)

if TYPE_CHECKING:
    from fastapi import FastAPI, Request

__all__ = ["register_exception_handlers"]

_UNAUTHORIZED = 401

# Most specific first; DomainError is the catch-all.
_STATUS_BY_ERROR: list[tuple[type[DomainError], int]] = [
    (EmailAlreadyRegisteredError, 409),
    (InvalidCredentialsError, _UNAUTHORIZED),
    (AccountAlreadyActiveError, 409),
    (InvalidActivationCodeError, 400),
    (ActivationCodeExpiredError, 410),
    (EmailDeliveryError, 502),
    (DomainError, 400),
]


def _status_for(exc: Exception) -> int:
    for error_type, status_code in _STATUS_BY_ERROR:
        if isinstance(exc, error_type):
            return status_code
    return 400


async def _handle_domain_error(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
    status_code = _status_for(exc)
    headers = {"WWW-Authenticate": "Basic"} if status_code == _UNAUTHORIZED else None
    return JSONResponse(status_code=status_code, content={"detail": str(exc)}, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    """Register a single handler for ``DomainError`` that maps each subtype to its status."""
    app.add_exception_handler(DomainError, _handle_domain_error)

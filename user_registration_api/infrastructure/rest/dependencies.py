"""REST dependency injection: use cases and Basic Auth.

Each use case is built per request from the shared resources held in
``app.state`` (the asyncpg pool and the HTTP email client) and the stateless
adapters. The dependency return types are the domain **input ports**, so mypy
statically checks that the concrete use cases satisfy their contracts here.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from user_registration_api.application import ActivateAccount, RegisterUser, ResendActivationCode
from user_registration_api.domain.inputs import (
    ActivateAccountService,
    RegisterUserService,
    ResendActivationCodeService,
)
from user_registration_api.infrastructure.clock import SystemClock
from user_registration_api.infrastructure.db import SqlUnitOfWork
from user_registration_api.infrastructure.email import HttpEmailSender
from user_registration_api.infrastructure.events import LoggingEventPublisher
from user_registration_api.infrastructure.identifiers import SecretsCodeGenerator, Uuid7Generator
from user_registration_api.infrastructure.security import Argon2PasswordHasher

__all__ = [
    "ActivateAccountDep",
    "BasicAuthDep",
    "RegisterUserDep",
    "ResendActivationCodeDep",
    "provide_activate_account",
    "provide_register_user",
    "provide_resend_activation_code",
]

_basic_auth = HTTPBasic()


def _email_sender(request: Request) -> HttpEmailSender:
    state = request.app.state
    return HttpEmailSender(
        client=state.email_client,
        api_url=state.email_settings.api_url,
        from_address=state.email_settings.from_address,
    )


def provide_register_user(request: Request) -> RegisterUserService:
    """Build the ``RegisterUser`` use case from the app's shared resources."""
    return RegisterUser(
        uow=SqlUnitOfWork(request.app.state.pool),
        clock=SystemClock(),
        id_generator=Uuid7Generator(),
        password_hasher=Argon2PasswordHasher(),
        code_generator=SecretsCodeGenerator(),
        email_sender=_email_sender(request),
        event_publisher=LoggingEventPublisher(),
        code_ttl=request.app.state.activation_settings.code_ttl,
    )


def provide_activate_account(request: Request) -> ActivateAccountService:
    """Build the ``ActivateAccount`` use case from the app's shared resources."""
    return ActivateAccount(
        uow=SqlUnitOfWork(request.app.state.pool),
        clock=SystemClock(),
        password_hasher=Argon2PasswordHasher(),
        event_publisher=LoggingEventPublisher(),
    )


def provide_resend_activation_code(request: Request) -> ResendActivationCodeService:
    """Build the ``ResendActivationCode`` use case from the app's shared resources."""
    return ResendActivationCode(
        uow=SqlUnitOfWork(request.app.state.pool),
        clock=SystemClock(),
        password_hasher=Argon2PasswordHasher(),
        code_generator=SecretsCodeGenerator(),
        email_sender=_email_sender(request),
        code_ttl=request.app.state.activation_settings.code_ttl,
    )


RegisterUserDep = Annotated[RegisterUserService, Depends(provide_register_user)]
ActivateAccountDep = Annotated[ActivateAccountService, Depends(provide_activate_account)]
ResendActivationCodeDep = Annotated[ResendActivationCodeService, Depends(provide_resend_activation_code)]
BasicAuthDep = Annotated[HTTPBasicCredentials, Depends(_basic_auth)]

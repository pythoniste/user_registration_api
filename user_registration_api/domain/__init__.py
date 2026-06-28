"""Domain layer: entities, events, and errors — pure and infrastructure-free."""

from .entities import ACTIVATION_CODE_TTL, ActivationCode, User, UserStatus
from .events import DomainEvent, UserActivatedEvent, UserRegisteredEvent
from .exceptions import (
    AccountAlreadyActiveError,
    ActivationCodeExpiredError,
    DomainError,
    EmailAlreadyRegisteredError,
    EmailDeliveryError,
    InvalidActivationCodeError,
    InvalidCredentialsError,
)

__all__ = [
    "ACTIVATION_CODE_TTL",
    "AccountAlreadyActiveError",
    "ActivationCode",
    "ActivationCodeExpiredError",
    "DomainError",
    "DomainEvent",
    "EmailAlreadyRegisteredError",
    "EmailDeliveryError",
    "InvalidActivationCodeError",
    "InvalidCredentialsError",
    "User",
    "UserActivatedEvent",
    "UserRegisteredEvent",
    "UserStatus",
]

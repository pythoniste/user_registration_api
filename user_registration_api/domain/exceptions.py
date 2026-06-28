"""Domain error hierarchy.

Each error class carries a ``str.format`` ``_template`` and declares the keyword
keys it accepts in ``_allowed_keys``. The message is the template rendered with
the keyword arguments passed at construction; ``DomainError`` provides a generic
template that subclasses override.

The REST layer maps each error type to an HTTP status code (see
``infrastructure/rest``), keeping the domain free of transport concerns.
"""

from __future__ import annotations

__all__ = [
    "AccountAlreadyActiveError",
    "ActivationCodeExpiredError",
    "DomainError",
    "EmailAlreadyRegisteredError",
    "EmailDeliveryError",
    "InvalidActivationCodeError",
    "InvalidCredentialsError",
]


class DomainError(Exception):
    """Base class for all domain errors.

    Class attributes:
        _template: A ``str.format`` template rendered into the message.
        _allowed_keys: The keyword keys accepted by ``__init__``.

    Attributes:
        context: The keyword arguments used to render the message.
        message: The rendered, human-readable message.
    """

    _template: str = "A domain error occurred."
    _allowed_keys: frozenset[str] = frozenset()

    def __init__(self, **context: object) -> None:
        """Render the message from the template and the given context.

        Raises:
            TypeError: If ``context`` holds a key outside ``_allowed_keys``.
        """
        unexpected = context.keys() - self._allowed_keys
        if unexpected:
            message = (
                f"{type(self).__name__} got unexpected context key(s) "
                f"{sorted(unexpected)}; allowed keys are {sorted(self._allowed_keys)}."
            )
            raise TypeError(message)
        self.context: dict[str, object] = dict(context)
        self.message = self._template.format(**context)
        super().__init__(self.message)

    def __str__(self) -> str:
        """Return the rendered message."""
        return self.message


class EmailAlreadyRegisteredError(DomainError):
    """Registration attempted with an already-registered email. Maps to HTTP 409."""

    _template = "Email address '{email}' is already registered."
    _allowed_keys = frozenset({"email"})


class InvalidCredentialsError(DomainError):
    """Basic Auth credentials did not match a user. Maps to HTTP 401."""

    _template = "Invalid email or password."


class AccountAlreadyActiveError(DomainError):
    """Activation attempted on an already-active account. Maps to HTTP 409."""

    _template = "This account is already active."


class InvalidActivationCodeError(DomainError):
    """The provided activation code does not match. Maps to HTTP 400."""

    _template = "Invalid activation code."


class ActivationCodeExpiredError(DomainError):
    """The activation code is past its expiry. Maps to HTTP 410."""

    _template = "The activation code has expired."


class EmailDeliveryError(DomainError):
    """The third-party email service failed to deliver. Maps to HTTP 502."""

    _template = "Failed to deliver the activation email."

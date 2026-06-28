"""Unit tests for the domain error hierarchy."""

import pytest

from user_registration_api.domain.exceptions import (
    AccountAlreadyActiveError,
    ActivationCodeExpiredError,
    DomainError,
    EmailAlreadyRegisteredError,
    EmailDeliveryError,
    InvalidActivationCodeError,
    InvalidCredentialsError,
)

STATIC_ERRORS = [
    (InvalidCredentialsError, "Invalid email or password."),
    (AccountAlreadyActiveError, "This account is already active."),
    (InvalidActivationCodeError, "Invalid activation code."),
    (ActivationCodeExpiredError, "The activation code has expired."),
    (EmailDeliveryError, "Failed to deliver the activation email."),
]

ALL_ERRORS = [cls for cls, _ in STATIC_ERRORS] + [EmailAlreadyRegisteredError]


@pytest.mark.parametrize(("error_cls", "expected"), STATIC_ERRORS)
def test_static_error_renders_its_template(error_cls, expected):
    assert str(error_cls()) == expected


def test_generic_domain_error_has_a_template():
    assert str(DomainError()) == "A domain error occurred."


def test_template_is_rendered_from_context():
    error = EmailAlreadyRegisteredError(email="alice@example.com")

    assert str(error) == "Email address 'alice@example.com' is already registered."
    assert error.context == {"email": "alice@example.com"}


def test_unexpected_context_key_raises_type_error():
    with pytest.raises(TypeError, match="unexpected context key"):
        InvalidCredentialsError(unexpected="boom")


@pytest.mark.parametrize("error_cls", ALL_ERRORS)
def test_every_error_derives_from_domain_error(error_cls):
    assert issubclass(error_cls, DomainError)

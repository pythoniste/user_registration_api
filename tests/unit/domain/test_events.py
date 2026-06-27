"""Unit tests for the domain events."""

from datetime import UTC, datetime
from uuid import uuid7

import pytest
from pydantic import ValidationError

from user_registration_api.domain.events import UserActivatedEvent, UserRegisteredEvent

_OCCURRED_AT = datetime(2026, 1, 1, tzinfo=UTC)


def test_user_registered_carries_its_data():
    public_id = uuid7()

    event = UserRegisteredEvent(occurred_at=_OCCURRED_AT, user_public_id=public_id, email="alice@example.com")

    assert event.occurred_at == _OCCURRED_AT
    assert event.user_public_id == public_id
    assert event.email == "alice@example.com"


def test_user_activated_carries_its_data():
    public_id = uuid7()

    event = UserActivatedEvent(occurred_at=_OCCURRED_AT, user_public_id=public_id)

    assert event.user_public_id == public_id


def test_events_are_immutable():
    event = UserActivatedEvent(occurred_at=_OCCURRED_AT, user_public_id=uuid7())

    with pytest.raises(ValidationError):
        event.user_public_id = uuid7()

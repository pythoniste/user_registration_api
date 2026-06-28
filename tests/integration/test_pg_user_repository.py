"""Integration test: SqlUserRepository against a real PostgreSQL."""

from datetime import UTC, datetime
from uuid import uuid7

import pytest
from hamcrest import assert_that, equal_to, is_, none, not_none

from user_registration_api.domain import User, UserStatus
from user_registration_api.infrastructure.db import SqlUserRepository

pytestmark = pytest.mark.integration

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _make_user(**overrides):
    data = {
        "public_id": uuid7(),
        "email": "alice@example.com",
        "password_hash": "hashed",
        "created_at": _NOW,
    }
    data.update(overrides)
    return User(**data)


async def test_add_then_get_by_email_round_trips(pg_connection):
    repo = SqlUserRepository(pg_connection)
    user = _make_user()

    await repo.add(user)
    fetched = await repo.get_by_email(user.email)

    assert_that(fetched, is_(not_none()))
    assert_that(fetched.public_id, equal_to(user.public_id))
    assert_that(fetched.email, equal_to(user.email))
    assert_that(fetched.status, equal_to(UserStatus.PENDING_ACTIVATION))


async def test_get_by_email_returns_none_when_absent(pg_connection):
    repo = SqlUserRepository(pg_connection)

    assert_that(await repo.get_by_email("ghost@example.com"), is_(none()))


async def test_update_persists_activation(pg_connection):
    repo = SqlUserRepository(pg_connection)
    user = _make_user()
    await repo.add(user)

    user.activate(_NOW)
    await repo.update(user)

    fetched = await repo.get_by_email(user.email)
    assert_that(fetched.is_active, is_(True))
    assert_that(fetched.activated_at, equal_to(_NOW))

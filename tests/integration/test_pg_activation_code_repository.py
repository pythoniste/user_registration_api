"""Integration test: SqlActivationCodeRepository against a real PostgreSQL."""

from datetime import UTC, datetime, timedelta
from uuid import uuid7

import pytest
from hamcrest import assert_that, equal_to, is_, none, not_none

from user_registration_api.domain import ActivationCode, User
from user_registration_api.infrastructure.db import SqlActivationCodeRepository, SqlUserRepository

pytestmark = pytest.mark.integration

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


async def _seed_user(connection):
    user = User(public_id=uuid7(), email="alice@example.com", password_hash="hashed", created_at=_NOW)
    await SqlUserRepository(connection).add(user)
    return user


def _make_code(user, *, code="0042", created_at=_NOW):
    return ActivationCode(
        user_public_id=user.public_id,
        code=code,
        created_at=created_at,
        expires_at=created_at + timedelta(minutes=1),
    )


async def test_add_then_get_latest_round_trips(pg_connection):
    user = await _seed_user(pg_connection)
    repo = SqlActivationCodeRepository(pg_connection)

    await repo.add(_make_code(user))
    latest = await repo.get_latest_for_user(user.public_id)

    assert_that(latest, is_(not_none()))
    assert_that(latest.code, equal_to("0042"))
    assert_that(latest.expires_at, equal_to(_NOW + timedelta(minutes=1)))


async def test_get_latest_returns_the_most_recent(pg_connection):
    user = await _seed_user(pg_connection)
    repo = SqlActivationCodeRepository(pg_connection)
    await repo.add(_make_code(user, code="1111", created_at=_NOW))
    await repo.add(_make_code(user, code="2222", created_at=_NOW + timedelta(seconds=30)))

    latest = await repo.get_latest_for_user(user.public_id)

    assert_that(latest.code, equal_to("2222"))


async def test_get_latest_returns_none_when_absent(pg_connection):
    repo = SqlActivationCodeRepository(pg_connection)

    assert_that(await repo.get_latest_for_user(uuid7()), is_(none()))

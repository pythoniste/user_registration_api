"""Integration test: SqlUnitOfWork commit/rollback against a real PostgreSQL."""

from datetime import UTC, datetime
from uuid import uuid7

import pytest
from hamcrest import assert_that, is_, none, not_none

from user_registration_api.domain import User
from user_registration_api.infrastructure.db import SqlUnitOfWork

pytestmark = pytest.mark.integration

_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


class _BoomError(Exception):
    """Test-only error raised inside a transaction to trigger a rollback."""


def _make_user():
    return User(public_id=uuid7(), email="alice@example.com", password_hash="hashed", created_at=_NOW)


async def _add_user_then_fail(pool, user):
    async with SqlUnitOfWork(pool) as uow:
        await uow.users.add(user)
        raise _BoomError


async def test_commit_persists_changes(pg_pool):
    user = _make_user()

    async with SqlUnitOfWork(pg_pool) as uow:
        await uow.users.add(user)

    async with SqlUnitOfWork(pg_pool) as uow:
        fetched = await uow.users.get_by_email(user.email)
    assert_that(fetched, is_(not_none()))


async def test_rollback_discards_changes_on_error(pg_pool):
    user = _make_user()

    with pytest.raises(_BoomError):
        await _add_user_then_fail(pg_pool, user)

    async with SqlUnitOfWork(pg_pool) as uow:
        fetched = await uow.users.get_by_email(user.email)
    assert_that(fetched, is_(none()))

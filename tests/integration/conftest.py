"""Fixtures for integration tests: a real PostgreSQL pool and connection.

If PostgreSQL is unreachable, every integration test is skipped — so the full
suite (and ``make check``) stays green without Docker. ``make test-integration``
spins up an ephemeral database for these tests.
"""

import os

import asyncpg
import pytest

from user_registration_api.infrastructure.db.schema import apply_schema

_TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://app:app@localhost:5433/user_registration",
)

# Named tuple to dodge a ruff-format bug that strips the parentheses from an
# inline ``except (A, B):`` clause, turning it into invalid Python 3 syntax.
_DB_UNAVAILABLE = (OSError, asyncpg.PostgresError)


@pytest.fixture
async def pg_pool():
    try:
        pool = await asyncpg.create_pool(_TEST_DATABASE_URL, min_size=1, max_size=5)
    except _DB_UNAVAILABLE:
        pytest.skip("PostgreSQL is not available for integration tests")
    try:
        async with pool.acquire() as connection:
            await apply_schema(connection)
            await connection.execute("TRUNCATE users, activation_codes RESTART IDENTITY CASCADE")
        yield pool
    finally:
        await pool.close()


@pytest.fixture
async def pg_connection(pg_pool):
    async with pg_pool.acquire() as connection:
        yield connection

"""PostgreSQL unit of work: one connection and transaction per scope."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.infrastructure.db.activation_code_repository import SqlActivationCodeRepository
from user_registration_api.infrastructure.db.user_repository import SqlUserRepository

if TYPE_CHECKING:
    from types import TracebackType
    from typing import Self

    import asyncpg

__all__ = ["SqlUnitOfWork"]


class SqlUnitOfWork:
    """Transactional unit of work over a single asyncpg connection.

    Acquires a connection and starts a transaction on enter; commits on a clean
    exit, rolls back if an exception propagates, and always releases the
    connection. Both repositories share the connection, so their writes are
    atomic.
    """

    users: SqlUserRepository
    activation_codes: SqlActivationCodeRepository

    def __init__(self, pool: asyncpg.Pool) -> None:
        """Bind the unit of work to a connection pool."""
        self._pool = pool

    async def __aenter__(self) -> Self:
        """Acquire a connection and open a transaction."""
        self._connection = await self._pool.acquire()
        self._transaction = self._connection.transaction()
        await self._transaction.start()
        self.users = SqlUserRepository(self._connection)
        self.activation_codes = SqlActivationCodeRepository(self._connection)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Commit on success, roll back on exception, then release the connection."""
        try:
            if exc_type is not None:
                await self._transaction.rollback()
            else:
                await self._transaction.commit()
        finally:
            await self._pool.release(self._connection)

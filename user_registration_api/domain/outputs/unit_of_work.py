"""Output port: transactional unit of work grouping the repositories."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from types import TracebackType
    from typing import Self

    from user_registration_api.domain.outputs.activation_code_repository import ActivationCodeRepository
    from user_registration_api.domain.outputs.user_repository import UserRepository

__all__ = ["UnitOfWork"]


@runtime_checkable
class UnitOfWork(Protocol):
    """Transactional boundary grouping the repositories.

    Used as an async context manager: changes commit on a clean exit and roll
    back if an exception propagates — which is what makes registration atomic.
    """

    @property
    def users(self) -> UserRepository:
        """The user repository bound to this transaction."""
        ...

    @property
    def activation_codes(self) -> ActivationCodeRepository:
        """The activation-code repository bound to this transaction."""
        ...

    async def __aenter__(self) -> Self:
        """Enter the transactional context."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Commit on success, roll back on exception."""
        ...

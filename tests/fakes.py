"""In-memory fakes for the domain output ports, used by use-case unit tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from user_registration_api.domain import ActivationCode, DomainEvent, EmailDeliveryError, User

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID


class InMemoryUserRepository:
    def __init__(self, store: dict[str, User]) -> None:
        self._store = store

    async def add(self, user: User) -> None:
        self._store[user.email] = user

    async def get_by_email(self, email: str) -> User | None:
        return self._store.get(email)

    async def update(self, user: User) -> None:
        self._store[user.email] = user


class InMemoryActivationCodeRepository:
    def __init__(self, store: dict[UUID, list[ActivationCode]]) -> None:
        self._store = store

    async def add(self, activation_code: ActivationCode) -> None:
        self._store.setdefault(activation_code.user_public_id, []).append(activation_code)

    async def get_latest_for_user(self, user_public_id: UUID) -> ActivationCode | None:
        codes = self._store.get(user_public_id)
        return codes[-1] if codes else None


class InMemoryUnitOfWork:
    """Fake unit of work that really rolls back: it snapshots the stores on
    enter and restores them if an exception propagates.
    """

    def __init__(self) -> None:
        self._users_store: dict[str, User] = {}
        self._codes_store: dict[UUID, list[ActivationCode]] = {}
        self._users_snapshot: dict[str, User] = {}
        self._codes_snapshot: dict[UUID, list[ActivationCode]] = {}
        self.users = InMemoryUserRepository(self._users_store)
        self.activation_codes = InMemoryActivationCodeRepository(self._codes_store)
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self):
        self._users_snapshot = dict(self._users_store)
        self._codes_snapshot = {key: list(value) for key, value in self._codes_store.items()}
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        if exc_type is not None:
            self._users_store.clear()
            self._users_store.update(self._users_snapshot)
            self._codes_store.clear()
            self._codes_store.update(self._codes_snapshot)
            self.rolled_back = True
        else:
            self.committed = True


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class FixedIdGenerator:
    def __init__(self, value: UUID) -> None:
        self._value = value

    def new_id(self) -> UUID:
        return self._value


class FixedCodeGenerator:
    def __init__(self, code: str = "0042") -> None:
        self._code = code

    def generate(self) -> str:
        return self._code


class FakePasswordHasher:
    _PREFIX = "hashed:"

    def hash(self, plain_password: str) -> str:
        return f"{self._PREFIX}{plain_password}"

    def verify(self, plain_password: str, password_hash: str) -> bool:
        return password_hash == f"{self._PREFIX}{plain_password}"


class RecordingEmailSender:
    def __init__(self, *, fail: bool = False) -> None:
        self._fail = fail
        self.sent: list[tuple[str, str]] = []

    async def send_activation_code(self, *, email: str, code: str) -> None:
        if self._fail:
            raise EmailDeliveryError
        self.sent.append((email, code))


class RecordingEventPublisher:
    def __init__(self) -> None:
        self.published: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.published.append(event)

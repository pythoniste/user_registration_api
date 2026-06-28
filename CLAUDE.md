# User Registration API — Engineering Standard

## What This Is

A small, production-grade HTTP API that handles **user registration and activation**:

- create a user (email + password),
- send a 4-digit activation code by email,
- activate the account with that code (Basic Auth), valid for **1 minute**.

Built as a focused, standalone service following **hexagonal architecture** (ports & adapters).

## Test Constraints (respect to the letter)

- **Python only**, **FastAPI mandatory** — async/await, `Depends`, Pydantic (request/response), exception handlers, lifespan events.
- **No ORM** (no SQLAlchemy ORM, Tortoise, etc.) — the data access layer is **hand-written SQL**.
- DBMS: **PostgreSQL** (not SQLite). Driver: **asyncpg** (raw, parameterized SQL).
- **SMTP is a third-party service**: modelled behind a port, called like an external API (mock / console / container). Failures handled explicitly.
- Code is **tested**, runs in **Docker** (nothing to install but docker/compose), ships an **architecture schema**, and is built with **iterative commits**.

## Commands (local dev)

All via `make` (wraps `uv`):

- `make install` — sync dependencies
- `make test-unit` / `make test-integration` / `make test-all`
- `make quality` — lint + format-check + typecheck + security
- `make check` — quality + ALL tests incl. integration (spins up an ephemeral PostgreSQL); the local gate
- `make run` — run the API locally
- `make up` / `make down` — local infrastructure (PostgreSQL) via Docker

## Tooling

- **Python >= 3.13**, **uv** (never `pip`), **hatchling** build backend.
- **ruff** lint + format, `select = ["ALL"]`. **mypy strict** + `pydantic.mypy`. **bandit** security.
- **pytest** + pytest-asyncio (`asyncio_mode = "auto"`), **pytest-cov**.

## Architecture: Ports & Adapters

```
user_registration_api/
├── domain/          # Pure: entities, value objects, events, errors, and ports
│   ├── inputs/      # driving ports (primary): base Service protocol, use-case contracts
│   └── outputs/     # driven ports (secondary): repositories, unit of work, gateways
├── application/     # Use-case implementations (RegisterUser, ActivateAccount) + DTOs
├── infrastructure/
│   ├── db/          # asyncpg pool, hand-written SQL repository (implements the port)
│   ├── email/       # third-party SMTP adapter + in-memory fake
│   └── rest/        # FastAPI routes, request/response schemas, exception handlers, Basic Auth, deps
└── main.py          # app factory + lifespan (pool startup/shutdown)
```

The **domain never imports infrastructure**. Every external dependency sits behind a port.

## Conventions

- **Pydantic only** — entities, DTOs, settings (`pydantic-settings`). No dataclasses.
- **Model config is layered**: domain models extend `DomainModel` (`extra="forbid"`, `validate_default`, `str_strip_whitespace`); events add `frozen=True`, entities add `validate_assignment=True`. Wire conventions (camelCase via `to_camel`) live on the REST DTO base — never in the domain.
- **Ports are `@runtime_checkable` Protocols** in the domain, split into `domain/inputs/` (driving / primary) and `domain/outputs/` (driven / secondary). Infrastructure adapters implement the output ports structurally. Gateway ports use a `_port.py` file suffix; repositories and the unit of work do not.
- **Exception hierarchy → HTTP**: domain errors use keyword-only `__init__`; a single REST handler module maps each error to its status code.
- **Async everywhere** (asyncpg, FastAPI).
- **Identity**: the external identifier is a **UUIDv7** `public_id`, minted via the `IdGenerator` port (time-ordered → better index locality on PostgreSQL); the database primary key never leaves the system boundary.
- **Security**: passwords hashed with **Argon2**; activation codes generated with `secrets`, never `random`.
- **Google docstrings**, `__all__` per module, `from __future__ import annotations`.

## Testing Strategy

Three levels, mirroring the hexagonal framework:

- **Unit** (default, `tests/unit/`): no infrastructure. In-memory fakes for the repository and email ports; the asyncpg pool is mocked. The function under test is the only real code that runs.
- **Integration** (`@pytest.mark.integration`, `tests/integration/`): **one adapter at a time** against its real infrastructure (PostgreSQL via Docker). **One file per adapter.**
- **E2E** (`@pytest.mark.e2e`, `tests/e2e/`): **pytest-bdd** with Gherkin `.feature` files in `features/`, step definitions alongside, covering the full user journey (registration → activation).

**Assertion library**: integration and E2E tests MUST use **PyHamcrest** (`from hamcrest import ...`) for richer failure diagnostics. Unit tests may use plain `assert` or PyHamcrest.

## Bonus (final, optional commit)

Alternative data adapters behind the **same repository port**, **not** wired into DI (except their own tests), to demonstrate that the abstraction lets the data layer be swapped:

- a **SQLAlchemy Core** adapter (SQL toolkit / expression language — *not* the ORM),
- a **SQLAlchemy Core upsert** via `insert(...).on_conflict_do_update()`.

Clearly framed as optional: the delivered solution stays on **asyncpg / raw SQL** and respects the **no-ORM** constraint.

# User Registration API

A small, production-grade API to **register and activate users**, built with **FastAPI** and **hexagonal architecture**.

## Use cases

- Create a user with an email and a password.
- Send the user a 4-digit activation code by email.
- Activate the account with that code (Basic Auth) — the code is valid for **1 minute**.

## Tech

Python · FastAPI · asyncpg · PostgreSQL · Docker.
**No ORM**: the data access layer is hand-written SQL behind a port (ports & adapters).

## Why Python 3.14 (and not 3.15)

The project targets **Python 3.14**, the latest stable release at the time of writing.

Python **3.15** is already in beta (feature-frozen), but it is not yet usable here: the
project's two **compiled** dependencies do not ship `cp315` wheels yet, and Pydantic is
the backbone of the codebase.

- **`pydantic-core`** (the Rust engine behind Pydantic) — no `cp315` wheel, so it would
  have to be built from source (Rust toolchain required).
- **`asyncpg`** (C extension) — no `cp315` wheel either; it ships `cp314` wheels since
  [0.31.0](https://pypi.org/project/asyncpg/) (Nov. 2025).

This is the usual beta pattern: pure-Python packages follow quickly, compiled (C/Rust)
ones publish their wheels closer to the release candidate. Bumping to 3.15 will be a
one-line change once those wheels are available.

Sources: [asyncpg on PyPI](https://pypi.org/project/asyncpg/) ·
[Python 3.15 wheel readiness table](https://status.fedoralovespython.org/wheels_py315/).

## Build roadmap

The project is built in small, reviewable steps (one or more commits each):

- [x] **Step 0 — Foundations** — tooling, CI, Makefile, test harness, runnable shell, local infra.
- [x] **Step 1 — Domain** — entities, value objects, events, errors, and ports (inputs/outputs).
- [x] **Step 2 — Application** — use cases (`RegisterUser`, `ActivateAccount`).
- [x] **Step 3 — Database** — asyncpg pool + hand-written SQL repositories.
- [ ] **Step 4 — Email** — third-party SMTP adapter (treated as an external service).
- [ ] **Step 5 — REST** — FastAPI endpoints, request/response schemas, Basic Auth, exception handlers.
- [ ] **Step 6 — Docker** — deliverable Dockerfile + Compose (app + PostgreSQL).
- [ ] **Step 7 — Docs** — architecture diagram + final run instructions.
- [ ] **Step 8 — Bonus** — alternative data adapters (SQLAlchemy Core) behind the same port.

## Foundations (step 0)

Before any business logic, this step establishes the engineering baseline the rest of the
project builds on:

- **Architecture** — hexagonal (ports & adapters); the domain stays free of infrastructure.
  See [CLAUDE.md](./CLAUDE.md).
- **No ORM** — the data access layer will be hand-written SQL over **asyncpg** (a test
  constraint, respected to the letter).
- **Tooling** — **uv** (env + deps), **ruff** (`select = ["ALL"]`), **mypy strict**,
  **bandit**; a single `Makefile` as the developer interface.
- **Tests, three levels** — unit (plain `assert`), integration (**one file per adapter**),
  and end-to-end (**pytest-bdd** Gherkin features); integration and E2E use **PyHamcrest**.
  `--import-mode=importlib` lets same-named test files coexist across levels.
- **CI** — GitHub Actions runs lint, format check, types, security and unit tests on every push.
- **Runnable shell** — a minimal FastAPI app (`create_app()` factory + lifespan + `GET /health`)
  so `make run` works and the real app already has its seams (DB pool → lifespan, routers → later).
- **Local infrastructure** — a PostgreSQL service (`docker/compose.local.yml`, Compose project
  `ura`) for `make up`.
- **License** — BSD-3-Clause.

## Domain (step 1)

The pure core — no infrastructure, no framework. Following hexagonal architecture, the
domain holds both the model and the ports:

- **Entities** — `User` (aggregate root, mutated via `activate()`) and `ActivationCode`
  (frozen; 4-digit, 1-minute expiry, constant-time comparison). Identity is a **UUIDv7**
  `public_id`, minted through a port.
- **Events** — `UserRegisteredEvent`, `UserActivatedEvent` (immutable facts).
- **Errors** — a `DomainError` hierarchy where each class carries a message template and its
  accepted context keys; each error maps to an HTTP status at the REST boundary.
- **Ports** — `domain/inputs/` (driving: base `Service`) and `domain/outputs/` (driven:
  repositories, unit of work, and gateways — clock, id/code generators, password hasher,
  email sender, event publisher).
- **Layered model config** — a strict `DomainModel` base (`extra="forbid"`, …); events add
  `frozen`, the mutable `User` adds `validate_assignment`.

Everything here is covered by unit tests; the ports are validated structurally once adapters
implement them (steps 2–3).

## Application (step 2)

The use-case layer — pure orchestration over the domain ports, still no infrastructure:

- **Use cases** — `RegisterUser` and `ActivateAccount`, concrete service classes with their
  ports injected at construction (clock, id/code generators, password hasher, the unit of
  work, email sender, event publisher).
- **Atomic registration** — the user and the activation code are persisted, and the
  third-party email is sent, all within a single transaction; if the email fails, everything
  rolls back and no user is created. `UserRegisteredEvent` is published only **after** a
  successful commit (never on rollback).
- **Activation** — checks run in order: credentials → already-active → code match → expiry,
  so the most specific error surfaces (401 / 409 / 400 / 410).
- **Driving ports** — `domain/inputs/` declares the contracts (`RegisterUserService`,
  `ActivateAccountService`) the inbound adapters depend on; the application classes implement
  them structurally.
- **Tests** — every path covered with in-memory fakes (including a unit of work that really
  rolls back) plus contract-conformance checks. Fully deterministic, zero infrastructure.

## Database (step 3)

The first infrastructure adapters — hand-written SQL over **asyncpg**, no ORM:

- **Schema** — two tables applied idempotently from `schema.sql`: `users` keyed by its
  `public_id` (UUIDv7 → good index locality) and `activation_codes` referencing it, plus an
  index for the "latest code" lookup.
- **Repositories** — `SqlUserRepository` and `SqlActivationCodeRepository` run parameterised
  SQL and rebuild domain entities with `model_validate`; only entity columns are selected, so
  the table internals never leak.
- **Unit of work** — `SqlUnitOfWork` owns one connection and one transaction; both
  repositories share it, so their writes commit or roll back together.
- **Tests** — one integration file per adapter (PyHamcrest), including a real commit-vs-rollback
  check. They **skip automatically when no database is reachable**, so `make check` stays green
  without Docker; `make test-integration` spins up an ephemeral PostgreSQL (tmpfs) to run them
  for real.

## Quickstart

> Requires only **Docker** and **Docker Compose**.

```bash
make up        # start PostgreSQL
make run       # run the API on http://localhost:8000
```

Interactive API docs: <http://localhost:8000/docs>

_(So far the API only exposes `GET /health`; the registration endpoints come next.)_

## Development

```bash
make install   # sync dependencies (uv)
make check     # quality (lint + format + types + security) + all tests
make test-unit # unit tests only
```

See [CLAUDE.md](./CLAUDE.md) for the full engineering standard and architecture.

## License

BSD-3-Clause © 2026 Sébastien Chazallet — see [LICENSE](./LICENSE).

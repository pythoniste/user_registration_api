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

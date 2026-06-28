# User Registration API

A small, production-grade API to **register and activate users**, built with **FastAPI** and **hexagonal architecture**.

## Use cases

- Create a user with an email and a password.
- Send the user a 4-digit activation code by email.
- Activate the account with that code (Basic Auth) — the code is valid for **1 minute**.

## Tech

Python · FastAPI · asyncpg · PostgreSQL · Docker.
**No ORM**: the data access layer is hand-written SQL behind a port (ports & adapters).

## Architecture

Hexagonal (**ports & adapters**): a pure domain at the centre, driving/driven adapters around it.
Full write-up with diagrams — ports & adapters, the register/activate and expiry/resend
sequences, and the Docker deployment — in **[docs/architecture.md](./docs/architecture.md)**.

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
- [x] **Step 4 — Email** — third-party email adapter over HTTP, captured locally with Mailpit.
- [x] **Step 5 — REST** — FastAPI endpoints, request/response schemas, Basic Auth, exception handlers.
- [x] **Step 6 — Docker** — deliverable Dockerfile + Compose (app + PostgreSQL + Mailpit).
- [x] **Step 7 — Docs** — architecture diagrams ([docs/architecture.md](./docs/architecture.md)) + final run instructions.
- [x] **Step 8 — Bonus** — a second inbound transport (**ZeroMQ REP**) over the same input ports ([docs/bonus.md](./docs/bonus.md)).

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
  check. They **skip automatically when no database is reachable** (a bare `pytest` stays green
  without Docker); `make check` and `make test-integration` spin up an ephemeral PostgreSQL
  (tmpfs) to run them for real.

## Email (step 4)

The third-party email adapter — the SMTP service is modelled as an external **HTTP API**:

- **`HttpEmailSender`** — posts the activation code to a configurable endpoint via **httpx2**;
  any transport error, timeout, or non-2xx response becomes `EmailDeliveryError`, which (during
  registration) rolls the whole transaction back.
- **Local capture** — `docker/compose.local.yml` runs **Mailpit**; the sender targets its
  `/api/v1/send` API and the message is readable in the Mailpit UI at <http://localhost:8025>.
- **Config** — `EmailSettings` (`EMAIL_API_URL`, `EMAIL_FROM_ADDRESS`, `EMAIL_TIMEOUT_SECONDS`);
  the timeout bounds how long the registration transaction stays open during the external call.
- **Tests** — unit tests via **httpx2 `MockTransport`** (request shape, error mapping, port
  conformity); no network required.

## REST (step 5)

The HTTP boundary — FastAPI wired to the use cases:

- **Endpoints** — `POST /api/v1/users` (register → `201` + `UserResponse`),
  `POST /api/v1/users/activation` (activate → `200`; **Basic Auth** carries the credentials,
  the body carries the code), and `POST /api/v1/users/activation-code` (resend a fresh code for a
  pending account → `202`; **Basic Auth**, no body — handy once the 1-minute code has expired).
- **Schemas** — request/response DTOs on a **camelCase** wire base; `UserResponse` never
  exposes the password hash.
- **Error mapping** — a single handler turns each `DomainError` into its HTTP status
  (409 / 401 / 400 / 410 / 502), with a `WWW-Authenticate: Basic` challenge on 401.
- **Wiring** — the lifespan opens the asyncpg pool and the httpx2 email client; per-request
  `Depends` build the use cases, typed on the **input ports**, so mypy checks the
  adapter↔contract conformity at the injection site.
- **Gateway adapters** — `SystemClock`, `Uuid7Generator`, `SecretsCodeGenerator` (`secrets`),
  `Argon2PasswordHasher`, `LoggingEventPublisher`.
- **Configurable code TTL** — `ActivationSettings` exposes `ACTIVATION_CODE_TTL_SECONDS`
  (default `60`, i.e. the one-minute policy), injected into the register/resend use cases so the
  production default stays the énoncé's one minute.
- **Tests** — in-process endpoint tests (TestClient + stubbed use cases) cover every status,
  schema, and error mapping; the full real-stack journey lives in the
  [end-to-end](#end-to-end-tests) suite.

## Docker (step 6)

The deliverable: the whole stack runs with **nothing installed but Docker** (a test
requirement, respected to the letter).

- **Multi-stage `Dockerfile`** — a `uv` builder syncs the locked dependencies into a venv
  (`--frozen --no-install-project --no-dev`, bytecode-compiled); the slim runtime stage copies
  only that venv and the application source (`PYTHONPATH=/app`). Dependency layers are cached on
  the lockfile, so source edits rebuild fast. A `HEALTHCHECK` polls `/health`; the container runs
  `uvicorn user_registration_api.main:app`.
- **Deliverable `compose.yaml`** — three services: `app`, `postgres` (17-alpine), and `mailpit`.
  The app waits for PostgreSQL to be **healthy** (`pg_isready`) before starting, and the database
  schema is applied automatically at startup (lifespan). All wiring is via environment
  (`DATABASE_URL`, `EMAIL_API_URL`, `EMAIL_FROM_ADDRESS`); only the API (`8000`) and the Mailpit
  UI (`8025`) are published.
- **Make targets** — `make build` / `make start` (detached) / `make stop` / `make stack-logs`
  wrap the deliverable stack, distinct from the dev-infra targets (`make up` / `make run`) and the
  ephemeral test stack used by `make check`.

```bash
docker compose up --build      # or: make start
```

## Documentation & architecture (step 7)

The final step gathers the deliverable documentation, so the project can be read, run, and
reviewed without spelunking the code:

- **Architecture** — [docs/architecture.md](./docs/architecture.md) lays out the dependency rule
  and the layer map, with four **Mermaid** diagrams (rendered natively by GitHub): the ports &
  adapters overview, the register→activate sequence (showing the atomic transaction and the
  ordered activation checks), the expiry→resend→re-activation sequence, and the Docker Compose
  deployment.
- **Run & test instructions** — the [Quickstart](#quickstart) and [Development](#development)
  sections below, plus a step-by-step [manual-test walkthrough](./docs/manual-test.md) (`curl` and
  `ura-cli`, with an error-case table).
- **Engineering standard** — [CLAUDE.md](./CLAUDE.md) records the conventions the whole codebase
  follows (hexagonal layering, the three test levels, lint/type/security gates).
- **Technical notes & evolutions** — [docs/improvements.md](./docs/improvements.md) explains the
  deliberate trade-offs (atomicity) and how they would scale to production: transactional outbox,
  event-driven email, RabbitMQ pub/sub, and cross-cutting concerns (observability, security,
  RFC 9457 error bodies).

## Bonus — a second transport: ZeroMQ REP (step 8)

A demonstration that the use cases are **transport-agnostic**: alongside the REST adapter, a
**ZeroMQ `REP`** adapter drives the very same input ports over a request/reply socket — the domain
and application are untouched. It is intentionally **not wired into the running app** (REST
dependency injection is unchanged, `pyzmq` is a dev-only dependency absent from the runtime image);
it is validated by **unit and integration tests** only. The wire protocol, the error rendering, the
`ROUTER`/`DEALER` concurrency variant, and the rationale are in
**[docs/bonus.md](./docs/bonus.md)**.

## Quickstart

> Requires only **Docker** and **Docker Compose** — nothing else to install.

```bash
docker compose up --build      # API + PostgreSQL + Mailpit
```

- API: <http://localhost:8000> · interactive docs: <http://localhost:8000/docs>
- Mailpit (captured activation emails): <http://localhost:8025>

Try it: `POST /api/v1/users` to register, read the 4-digit code in Mailpit, then
`POST /api/v1/users/activation` (Basic Auth) to activate. The schema is created automatically
on startup.

See [docs/manual-test.md](./docs/manual-test.md) for a full step-by-step walkthrough — with
`curl` and the **`ura-cli`** client (`uv run ura-cli user <email>` / `code <email> <code>` /
`resend <email>`).

### Local development (running the API outside a container)

```bash
make up         # start PostgreSQL + Mailpit
make run        # run the API locally on http://localhost:8000
make check      # quality + all tests
```

## Command-line client (`ura-cli`)

A thin Python client over the HTTP API, for manual testing and demos — exposed as a console
script (`[project.scripts]`), so no extra install is needed beyond `make install`:

```bash
uv run ura-cli user alice@example.com        # register                (POST /users)
uv run ura-cli code alice@example.com 0042   # activate with the code  (POST /users/activation)
uv run ura-cli resend alice@example.com      # email a fresh code      (POST /users/activation-code)
```

Each command prints the HTTP status and response body and exits non-zero on failure (handy in
scripts). It is configurable through `URA_CLI_BASE_URL` (default `http://localhost:8000`) and
`URA_CLI_PASSWORD` (the fixed demo password). See
[docs/manual-test.md](./docs/manual-test.md) for the full walkthrough.

## End-to-end tests

Two **pytest-bdd** (Gherkin) scenarios run the real application — real asyncpg pool, real HTTP
email client — against the ephemeral PostgreSQL + Mailpit stack, registering and activating over
HTTP exactly as a client would, and reading the 4-digit code straight from the **Mailpit** API:

- **Happy path** — register → a code is emailed → activate → the account is active.
- **Expiry, resend & re-activation** — let the code lapse (`410`), regenerate a fresh one, let it
  lapse again, then finally activate; re-activating an already-active account returns `409` while
  the account stays active. Account state is asserted against the **persisted PostgreSQL row**, not
  the last HTTP response, so it holds even after an error.

The step definitions share **parametrized auxiliaries** (`succeeds=…`, `active=…`, `new=…`) — one
function serves both a positive and a negative step. Code lifetime is a single knob,
`URA_E2E_TTL_SECONDS` (default `3`): it feeds **both** the server's TTL (via
`ACTIVATION_CODE_TTL_SECONDS`) **and** the test's wait helper, so the very same steps exercise
expiry fast in CI or against the real one-minute window (`URA_E2E_TTL_SECONDS=60`). The suite
**skips automatically** when the stack is down, keeping a bare `pytest` green without Docker.

## Development

```bash
make install   # sync dependencies (uv)
make check     # quality + ALL tests, integration included (spins up an ephemeral PostgreSQL via Docker)
make test-unit # unit tests only (fast, no Docker)
```

See [CLAUDE.md](./CLAUDE.md) for the full engineering standard and architecture.

## License

BSD-3-Clause © 2026 Sébastien Chazallet — see [LICENSE](./LICENSE).

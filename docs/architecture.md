# Architecture

This service follows **hexagonal architecture** (ports & adapters). The business core (the
*domain*) is pure Python with no framework or I/O; everything that talks to the outside world
(HTTP, PostgreSQL, the email service, the clock, randomness) is an *adapter* plugged into a
*port* the domain owns.

## The dependency rule

Dependencies point **inward only**. The domain depends on nothing; the application depends on the
domain; the infrastructure depends on the domain (and, only at the *composition root*, on the
application to instantiate it). Nothing in the domain or application imports `fastapi`, `asyncpg`,
or `httpx2` — those names live exclusively in `infrastructure/`.

| Layer | Package | May depend on | Holds |
|---|---|---|---|
| **Domain** | `domain/` | *nothing* | `User`, `ActivationCode`, events, errors; `inputs/` (driving ports) and `outputs/` (driven ports) |
| **Application** | `application/` | domain | use cases (`RegisterUser`, `ActivateAccount`, `ResendActivationCode`) that *implement* input ports and *orchestrate* output ports |
| **Infrastructure** | `infrastructure/` | domain | REST adapter, SQL repositories, HTTP email sender, gateway adapters, settings |
| **Entry point** | `main.py` | all of the above | FastAPI app factory + lifespan that opens shared resources and wires the adapters |

Ports are Python **`Protocol`s** (structural typing): an adapter satisfies a port just by having
the right shape, and `mypy` checks that conformity at the dependency-injection site in
`infrastructure/rest/dependencies.py`.

## Ports & adapters

```mermaid
flowchart LR
    Client(["HTTP client<br/>curl · ura-cli · browser"])

    subgraph REST["Driving adapter · REST (FastAPI)"]
        Routes["routes · schemas<br/>mappers · errors"]
        Deps["dependencies<br/>(composition root)"]
    end

    subgraph APP["Application · use cases"]
        RU["RegisterUser"]
        AA["ActivateAccount"]
        RAC["ResendActivationCode"]
    end

    subgraph DOMAIN["Domain · pure, no dependencies"]
        IN["inputs · driving ports<br/>RegisterUserService<br/>ActivateAccountService<br/>ResendActivationCodeService"]
        MODEL["model<br/>User · ActivationCode<br/>events · errors"]
        OUT["outputs · driven ports<br/>UserRepository · ActivationCodeRepository<br/>UnitOfWork · Clock · IdGenerator<br/>CodeGenerator · PasswordHasher<br/>EmailSender · EventPublisher"]
    end

    subgraph INFRA["Driven adapters · infrastructure"]
        SQL["SqlUserRepository<br/>SqlActivationCodeRepository<br/>SqlUnitOfWork"]
        EMAIL["HttpEmailSender"]
        GW["SystemClock · Uuid7Generator<br/>SecretsCodeGenerator<br/>Argon2PasswordHasher<br/>LoggingEventPublisher"]
    end

    PG[("PostgreSQL")]
    MP[("Mailpit<br/>email-as-HTTP")]

    Client --> Routes
    Routes --> Deps
    Deps -->|builds| RU
    Deps -->|builds| AA
    Deps -->|builds| RAC
    Routes -->|call| IN
    RU -. implements .-> IN
    AA -. implements .-> IN
    RAC -. implements .-> IN
    RU -->|use| OUT
    AA -->|use| OUT
    RAC -->|use| OUT
    SQL -. implements .-> OUT
    EMAIL -. implements .-> OUT
    GW -. implements .-> OUT
    SQL --> PG
    EMAIL --> MP
```

Solid arrows are calls/data flow; dotted *implements* arrows show that the adapters (left and
right) both depend **toward** the domain ports in the centre — the domain itself points nowhere.

## Sequence — register & activate (happy path)

Registration is **atomic**: the user, the activation code, and the outbound email all happen in
one transaction. If the third-party email fails, the transaction rolls back and no user exists.
The domain event is published only **after** a successful commit.

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant R as REST (FastAPI)
    participant UC as Use case
    participant UoW as SqlUnitOfWork (tx)
    participant Repo as SQL repositories
    participant Mail as HttpEmailSender → Mailpit
    participant Ev as EventPublisher

    C->>R: POST /api/v1/users {email, password}
    R->>UC: RegisterUser.register(email, password)
    UC->>UoW: begin transaction
    UC->>Repo: get_by_email(email)
    alt email already registered
        UC-->>R: EmailAlreadyRegisteredError
        R-->>C: 409 Conflict
    else fresh email
        UC->>Repo: add(User), add(ActivationCode)
        UC->>Mail: send_activation_code(email, code)
        alt email delivery fails
            Mail-->>UC: EmailDeliveryError
            UC->>UoW: rollback
            R-->>C: 502 Bad Gateway
        else delivered
            UC->>UoW: commit
            UC->>Ev: publish(UserRegisteredEvent)
            R-->>C: 201 Created (UserResponse)
        end
    end

    Note over C,Mail: client reads the 4-digit code from Mailpit
    C->>R: POST /api/v1/users/activation (Basic Auth, {code})
    R->>UC: ActivateAccount.activate(email, password, code)
    Note over UC: checks in order →<br/>credentials · already-active · code match · expiry
    UC->>UoW: commit (user.activate(now))
    UC->>Ev: publish(UserActivatedEvent)
    R-->>C: 200 OK (status = active)
```

## Sequence — expiry, resend & re-activation

An activation code is valid for `ACTIVATION_CODE_TTL` (one minute by default). Past that it is
rejected with `410`, and the holder can request a fresh code (`202`) before activating.
Re-activating an already-active account is refused with `409` while the account stays active.

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant R as REST (FastAPI)
    participant AA as ActivateAccount
    participant RAC as ResendActivationCode
    participant Mail as HttpEmailSender → Mailpit

    Note over C,Mail: the original code has expired (> ACTIVATION_CODE_TTL)
    C->>R: POST /users/activation (Basic Auth, {expired code})
    R->>AA: activate(...)
    AA-->>R: ActivationCodeExpiredError
    R-->>C: 410 Gone

    C->>R: POST /users/activation-code (Basic Auth)
    R->>RAC: resend(email, password)
    Note over RAC: new code persisted + emailed in one transaction
    RAC->>Mail: send_activation_code(email, new code)
    R-->>C: 202 Accepted

    C->>Mail: read the new code (Mailpit API)
    C->>R: POST /users/activation (Basic Auth, {new code})
    R-->>C: 200 OK (status = active)

    C->>R: POST /users/activation (Basic Auth, {any code}) — again
    R-->>C: 409 Conflict (already active, account stays active)
```

## Deployment (Docker Compose)

The deliverable runs with **nothing installed but Docker**. `compose.yaml` brings up three
services; only the API and the Mailpit UI are published, and the app waits for PostgreSQL to be
healthy before it starts (the schema is then applied at startup by the lifespan).

```mermaid
flowchart TB
    User(["Browser · curl · ura-cli"])

    subgraph Compose["Compose project · user-registration-api"]
        App["app<br/>uvicorn :8000<br/>FastAPI"]
        PG[("postgres:17-alpine<br/>:5432 (internal)")]
        MP["mailpit<br/>:8025 (UI + API)"]
    end

    User -->|port 8000| App
    User -->|port 8025| MP
    App -->|DATABASE_URL| PG
    App -->|EMAIL_API_URL| MP
    App -. depends_on healthy .-> PG
```

See [manual-test.md](./manual-test.md) for a hands-on walkthrough of every flow above.

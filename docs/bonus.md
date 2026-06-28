# Bonus (step 8) — a second inbound transport: ZeroMQ REP

The bonus demonstrates the central promise of hexagonal architecture: **the same
use cases, driven by a different transport, with the domain and application
untouched.** Alongside the REST adapter, a **ZeroMQ `REP`** adapter exposes
`register` / `activate` / `resend` over a request/reply socket instead of HTTP.

> This replaces the originally-planned "SQLAlchemy Core" bonus, which would have
> sat awkwardly with the brief's *"no ORM, including SQLAlchemy"* rule. A second
> *transport* is both a stronger demonstration of ports & adapters and fully
> within the constraints.

## Why this is the better hexagonal demo

A second inbound transport proves the input ports are real seams: the REST and
ZeroMQ adapters both depend **inward** on the same `RegisterUserService`,
`ActivateAccountService`, and `ResendActivationCodeService`. Nothing in
`domain/` or `application/` changes — the new adapter is pure infrastructure.

```mermaid
flowchart LR
    HTTP(["HTTP client"]) --> REST["REST adapter<br/>(FastAPI)"]
    ZC(["ZeroMQ client"]) --> ZMQ["ZeroMQ REP adapter<br/>server + dispatcher"]
    REST --> PORTS["input ports<br/>RegisterUserService · ActivateAccountService<br/>ResendActivationCodeService"]
    ZMQ --> PORTS
    PORTS --> APP["use cases (unchanged)"]
    APP --> DOMAIN["domain (unchanged)"]
```

## What was built

Under `user_registration_api/infrastructure/zmq/`:

- **`protocol.py`** — the wire envelopes (`CommandRequest`, `CommandResponse`,
  `UserResult`, `ErrorBody`), Pydantic models with `extra="forbid"`. The wire
  format is snake_case and self-contained — wire conventions are an adapter
  concern (REST uses camelCase), the domain knows neither.
- **`dispatcher.py`** — `CommandDispatcher`, the transport-neutral core: it parses
  a request envelope, routes the command to the matching input port, and renders
  the reply. This is where domain errors become error envelopes.
- **`server.py`** — `ZmqReplyServer`, a thin `recv → dispatch → send` loop over a
  `zmq.asyncio` `REP` socket (an async context manager + `serve_forever`).

## The wire protocol

`email` / `password` are the credentials (the ZeroMQ equivalent of REST Basic
Auth); `code` is required only by `activate`.

```jsonc
// request
{"command": "register", "email": "alice@example.com", "password": "s3cret"}
{"command": "activate", "email": "alice@example.com", "password": "s3cret", "code": "0042"}
{"command": "resend",   "email": "alice@example.com", "password": "s3cret"}

// reply — success
{"ok": true, "result": {"public_id": "...", "email": "alice@example.com", "status": "active"}}
{"ok": true}                              // resend (no body, the 202-equivalent)

// reply — error
{"ok": false, "error": {"type": "email-already-registered",
                        "detail": "Email address 'alice@example.com' is already registered.",
                        "context": {"email": "alice@example.com"}}}
```

## Error rendering — the same domain errors, a different surface

The dispatcher renders errors from what `DomainError` already carries: its class
name becomes a kebab-case `type`, its formatted message becomes `detail`, and its
`context` dict becomes structured fields. The **same** domain errors that the REST
adapter maps to an HTTP status here become a typed envelope — and this is exactly
the structure that [RFC 9457](./improvements.md#error-responses--rfc-9457-problem-details)
would render as `problem+json`. One domain error model, three renderings.

Malformed envelopes (bad JSON, unknown command, unexpected field, missing
`code`) are reported as `{"type": "invalid-request", ...}` without ever reaching
a use case.

## Why it is *not* wired into the running application

This adapter is deliberately **not** instantiated anywhere in the app: `main.py`
and the REST dependency injection are untouched, and `compose.yaml` does not run
a ZeroMQ service. `pyzmq` is therefore a **dev-only** dependency and is absent
from the runtime Docker image (`uv sync --no-dev`).

The reason is scope discipline: wiring a second transport into production would
mean extracting a **transport-neutral composition root** (today the use cases are
built from `request.app.state` in `infrastructure/rest/dependencies.py`, which is
FastAPI-shaped). That refactor is the natural next step, but it touches the REST
wiring; keeping it out of scope leaves REST exactly as it was. The adapter is a
proven, **test-validated demonstration** rather than a running service.

To run it for real one would: extract `build_register_user(pool, email_client,
…)`-style factories shared by both adapters, add an entry point that opens the
pool + email client (the same work the FastAPI `lifespan` does) and calls
`ZmqReplyServer(dispatcher, "tcp://0.0.0.0:5555").serve_forever()`, and add a
compose service for it.

## `REP` and its limits — the `ROUTER`/`DEALER` variant

`REP` is **strict lock-step**: after a `recv` the socket *must* `send` before the
next `recv`, so only one request is in flight per peer. That mirrors REST's
request/reply shape one-to-one and keeps the demo trivial to reason about — but a
slow handler serializes everyone behind it.

The production-concurrency pattern is **`ROUTER`/`DEALER`**: a `ROUTER` frontend
accepts many in-flight requests (it prepends a client-identity frame), a `DEALER`
backend fans them out to a pool of workers, and replies are routed back by
identity. Our use cases are already `async`, so the workers would be coroutines
awaiting the same dispatcher.

```mermaid
flowchart TB
    subgraph REPG["REP — implemented (lock-step)"]
        C1(["client"]) <--> R1["REP socket<br/>recv → dispatch → send"]
    end
    subgraph RDG["ROUTER / DEALER — documented (concurrent)"]
        C2(["clients"]) <--> RT["ROUTER (frontend)"]
        RT <--> DL["DEALER (backend)"]
        DL <--> W1["worker"]
        DL <--> W2["worker"]
        DL <--> W3["worker"]
    end
```

The dispatcher and protocol would be **unchanged** — only `server.py` swaps the
socket pattern, which is itself a small illustration of the same decoupling.

## Authentication

ZeroMQ has no HTTP Basic Auth, so credentials travel in the envelope
(`email` / `password`), exactly the data the use cases already expect. For
channel confidentiality and peer authentication, ZeroMQ offers **CURVE**
(Curve25519) at the transport layer — orthogonal to the application credentials,
and the natural choice over a public network.

## Testing

No e2e for this adapter — it is covered at two levels:

- **Unit** — `test_zmq_dispatcher.py` drives the dispatcher directly with stubbed
  input ports (success envelopes, domain-error rendering, every malformed-request
  case); `test_zmq_server.py` runs one real request/reply round-trip over a
  socket with a stub, validating the server loop.
- **Integration** — `test_zmq_adapter.py` wires the **real** use cases (real
  asyncpg repositories, a recording email sender — no Mailpit, so it stays
  integration, not e2e) behind the server and drives a real `register → activate`
  journey over a socket, asserting the persisted PostgreSQL state. Skips when no
  database is reachable.

## Alternatives considered

- **gRPC** — schema-first (protobuf), HTTP/2, streaming, mature tooling. Heavier
  to set up; the win is a typed contract, not a different architectural point.
- **Raw asyncio TCP** — no dependency, but you reimplement framing, identities,
  and reconnection that ZeroMQ gives for free.
- **A broker consumer (e.g. RabbitMQ)** — an inbound adapter that consumes
  commands from a queue is the *same idea* as this socket adapter, seen from the
  asynchronous-messaging side; see [improvements.md](./improvements.md#3--publish--subscribe-rabbitmq).

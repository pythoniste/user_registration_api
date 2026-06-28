# Technical notes & possible improvements

This document records the **deliberate trade-offs** made for the exercise and how each would
**evolve toward a production system at scale**. None of it is required to satisfy the brief — the
point is to show where the seams are and which way they bend. The codebase already exposes those
seams (ports, the `EventPublisher`, settings), so most of these evolutions are *adapter swaps*,
not rewrites.

---

## 1. Atomicity, and the transactional outbox

### The choice made today

Registration is **atomic-pessimistic**: inside a single database transaction we persist the user
*and* the activation code *and* call the email service; any failure — including the email — rolls
everything back. The `UserRegisteredEvent` is published only **after** a successful commit.

Why this fits the exercise:

- **Strong consistency, no half-states.** You never end up with a user who has no code, or a code
  that was never emailed. The system is always in a coherent state.
- **One moving part.** Just PostgreSQL — no broker, no worker to run. It honours the
  "nothing installed but Docker" constraint and keeps the e2e suite fully deterministic (the
  rollback-on-email-failure path is actually tested).
- **Simplicity first.** For a registration flow at modest volume, this is perfectly correct.

### What it costs

Two real downsides appear under production load:

- **A network call inside a database transaction.** The transaction stays open for the full
  latency of the third-party email service. Under load this means connection-pool pressure and
  longer-held row locks.
- **A transient email blip fails the whole registration.** Usually *not* what you want — you'd
  rather accept the user and retry the email out of band.

### The evolution: a transactional outbox

Decouple the side-effect from the command by persisting an **event** in the *same* transaction,
then delivering it asynchronously.

1. In the same transaction as `user` + `activation_code`, `INSERT` a row into an `outbox` table
   (the serialized domain event). Commit. **The HTTP call is no longer in the transaction.**
2. A **relay** process reads unpublished outbox rows and publishes them to the broker
   (§3), marking them sent — **at-least-once**.
3. Sending the email becomes a **subscriber** reacting to `UserRegisteredEvent`: it reads the
   latest code for the user and sends it.

```sql
CREATE TABLE outbox (
    id            bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type    text        NOT NULL,
    payload       jsonb       NOT NULL,
    occurred_at   timestamptz NOT NULL,
    published_at  timestamptz              -- NULL = pending
);
```

```mermaid
sequenceDiagram
    autonumber
    participant UC as RegisterUser
    participant Tx as DB transaction
    participant OB as outbox table
    participant Rel as Relay (poll / LISTEN)
    participant MQ as RabbitMQ
    participant Sub as Email subscriber

    UC->>Tx: begin
    UC->>Tx: INSERT user, activation_code
    UC->>OB: INSERT UserRegisteredEvent (same tx)
    UC->>Tx: commit
    Note over UC,OB: no network call inside the transaction
    Rel->>OB: poll unpublished rows
    Rel->>MQ: publish (publisher confirm)
    MQ-->>Rel: ack
    Rel->>OB: mark published
    MQ->>Sub: deliver user.registered
    Sub->>Sub: read latest code, send the email
    Sub-->>MQ: ack (only after the email is sent)
```

**Why an outbox and not just "publish after commit"?** The *dual-write problem*: if we commit the
transaction and then publish separately, a crash between the two loses the event forever — the
email would never be sent. Persisting the event *inside* the transaction makes it impossible to
lose; the relay then guarantees eventual delivery.

**Where it plugs in.** The `EventPublisher` port is exactly this seam — its docstring already calls
itself "*a placeholder for a real message broker or transactional outbox*". The
`LoggingEventPublisher` adapter would be replaced by an `OutboxEventPublisher` that writes to the
table **using the same `UnitOfWork` connection**, so the event joins the transaction. **No
use-case code changes.**

**New trade-offs to accept:** eventual consistency (a brief window where the user exists but the
email is in flight), a relay process to run, **idempotent consumers** (at-least-once means
duplicates), and outbox housekeeping (pruning published rows, poison-message handling).

---

## 2. Domain events and event-driven reactions

### Emitted today

| Event | Carries | Published after |
|---|---|---|
| `UserRegisteredEvent` | `occurred_at`, `user_public_id`, `email` | `register` commit |
| `UserActivatedEvent` | `occurred_at`, `user_public_id` | `activate` commit |

They are immutable (`frozen`) past-tense facts, emitted through the `EventPublisher` port. The
current adapter only logs them.

### The gap

`ResendActivationCode` emits **nothing**. To make the *resend* email a reaction too (and avoid an
asymmetry where resend keeps a hard `EmailSender` dependency while register sheds it), add an
`ActivationCodeIssuedEvent`. Then both commands simply record a code and emit an event; one email
subscriber handles both uniformly.

| Command | Event | Reaction(s) |
|---|---|---|
| Register | `UserRegisteredEvent` | send activation email |
| Resend | `ActivationCodeIssuedEvent` | send activation email |
| Activate | `UserActivatedEvent` | *(future)* welcome email, analytics, downstream provisioning |

### Making email a reaction

`RegisterUser` loses its `EmailSender` dependency: it persists `user` + `code` + event, and a
handler subscribed to `UserRegisteredEvent` / `ActivationCodeIssuedEvent` reads the latest code and
sends the email. This is **choreography** — the command states a fact, policies react to it.

### Event design principles

- **Self-contained but secret-free.** Events carry identifiers (`user_public_id`, `email`) but
  **never the code** — a broadcast fact must not leak a secret. The subscriber re-reads the code
  from the repository by `user_public_id`. *Our current event shape already respects this.*
- **Idempotent consumers.** With at-least-once delivery, handlers must dedup on event id (e.g. a
  `processed_events` table). Emails are not naturally idempotent, so delivery must be tracked.
- **Events are a contract.** Once they cross a broker, treat the schema as a versioned API
  (version field / tolerant readers) so producers and consumers can evolve independently.

---

## 3. Publish / subscribe (RabbitMQ)

This is documented as the intended direction, not implemented. **RabbitMQ** is the chosen broker.

### Topology

The relay publishes outbox events to a **durable topic exchange** (`user.events`) with routing
keys such as `user.registered`, `user.activated`, `activation_code.issued`. Subscribers bind their
own queues to the keys they care about, so adding a consumer never touches the producer.

```mermaid
flowchart LR
    Rel["Relay (reads outbox)"] --> EX{{"topic exchange<br/>user.events"}}
    EX -->|user.registered| Q1["queue: email-sender"]
    EX -->|activation_code.issued| Q1
    EX -->|user.activated| Q2["queue: analytics (future)"]
    EX -->|user.x| Q3["queue: webhooks (future)"]
    Q1 --> C1["Email subscriber"]
    Q2 --> C2["Analytics consumer"]
    Q3 --> C3["Webhook consumer"]
    Q1 -. nack / retry .-> DLX[("dead-letter exchange")]
```

*(Routing key `user.x` above stands for the `user.*` wildcard binding.)*

### Delivery guarantees (end-to-end at-least-once)

- **Publisher confirms** — the relay marks an outbox row `published` only after RabbitMQ acks it.
- **Durability** — durable exchange and queues, persistent messages: survive a broker restart.
- **Manual consumer acks** — the email consumer acks **only after** the email is sent; a crash
  mid-handling redelivers the message.
- **Dead-letter exchange** — poison messages (repeated failures) are routed to a DLX with a
  retry/backoff policy instead of blocking the queue.

### Why RabbitMQ here

- **Topic exchanges** fit the "one event, many reactions" shape naturally.
- **Per-message ack + DLX** match the "reliable side-effect" need precisely.
- Operationally simpler than Kafka at this scale. **Kafka** would win if we needed a *replayable
  log*, event sourcing, or very high throughput — not the case for a registration flow.

### Hexagonal fit

RabbitMQ lives entirely in `infrastructure/`. The publishing side sits behind the `EventPublisher`
port / the relay; **each consumer is a new inbound (driving) adapter** that drives a handler or use
case — the very same pattern as the REST adapter on the inbound side. (This is also why an event
consumer and an alternate transport such as ZeroMQ are the same idea seen from two angles — a topic
for a later iteration.)

For completeness, two simpler options and why they fall short as *the* bus:

- **In-process event bus** — trivial, but neither durable nor cross-process. Fine to demonstrate
  choreography, not reliability.
- **PostgreSQL `LISTEN/NOTIFY`** — useful to *wake the relay* (no polling delay), but **not durable**
  (a notification with no listener is lost) and payload-limited, so not a substitute for the broker.

---

## 4. Cross-cutting concerns

### Observability

| Layer | Today | Proposed |
|---|---|---|
| Logging | stdlib `logging` | **structlog**, JSON output, context-bound (`user_public_id`, command) |
| Correlation | — | **request-ID** middleware: generate/propagate `X-Request-ID`, bind it into the log context, echo it in the response, and forward it to the email HTTP call — one request traceable end to end |
| Metrics | — | Prometheus `/metrics`: latencies, registrations / activations succeeded·failed, email-send failures, expired codes — emitted at the `EventPublisher` seam |
| Tracing | — | **OpenTelemetry** spans across REST → use case → DB → email, auto-instrumenting FastAPI / asyncpg / httpx, exported via OTLP (Jaeger/Tempo) |

### Security

| Risk | Status | Mitigation |
|---|---|---|
| Activation-code brute force | **Open** — 4 digits (10⁴), 1-min TTL, no attempt cap | Count failed attempts and invalidate/lock the code after N; rate-limit per account/IP. (Entropy is fixed at 4 digits by the brief, so the limiter is the real lever.) |
| Abuse / spam | **Open** | Rate-limit `register` (enumeration + spam) and `resend` (email bombing), e.g. a Redis token bucket |
| User enumeration | **Partial** | `409` on duplicate email and the `401`-vs-other distinctions leak whether an account exists; uniform responses harden this (trade-off with UX) |
| Timing attack on the code | **Handled** | `secrets.compare_digest` (constant-time) |
| Password storage | **Handled** | **argon2** hashing |
| Secret leakage | **Handled** | the code never appears in logs or in broadcast events (§2) |

### Error responses — RFC 9457 (Problem Details)

Adopt `application/problem+json` (RFC 9457, the successor to 7807): a machine-readable error body
with `type` (a URI), `title`, `status`, `detail`, `instance`, plus extension members.

The codebase makes this almost free. Each `DomainError` already carries a **message template** and
a set of **allowed context keys**, which map mechanically onto Problem Details:

- `detail` ← the formatted message,
- `type` ← a URI derived from the error class name,
- `status` ← the existing `DomainError` → HTTP-status mapping,
- the `context` dict (`email`, …) ← **extension members**.

So the existing error model lines up exactly with the standard — a small, high-polish upgrade to
the REST error handler.

---

*See [architecture.md](./architecture.md) for the current design these notes evolve from.*

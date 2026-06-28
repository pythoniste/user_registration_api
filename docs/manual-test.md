# Manual test walkthrough

A step-by-step manual test of the running API.

## URLs

| Service | URL |
|---|---|
| API | <http://localhost:8000> |
| Swagger docs | <http://localhost:8000/docs> |
| Health | <http://localhost:8000/health> |
| Mailpit (captured emails) | <http://localhost:8025> |

## 0. Start the stack

```bash
docker compose up --build      # or: make start
```

## 1. Health

```bash
curl -s http://localhost:8000/health
# → {"status":"ok"}
```

## 2. Register a user

```bash
curl -i -X POST http://localhost:8000/api/v1/users \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@example.com", "password": "s3cret-pw"}'
```

→ `201 Created` with `"status":"pending_activation"`.

## 3. Read the activation code from Mailpit

Open <http://localhost:8025>, click the "Your activation code" email, and read the 4-digit code.

Or from the command line:

```bash
ID=$(curl -s http://localhost:8025/api/v1/messages | jq -r '.messages[0].ID')
curl -s http://localhost:8025/api/v1/message/$ID | jq -r '.Text' | grep -oE '[0-9]{4}'
```

## 4. Activate the account (Basic Auth = email:password)

```bash
curl -i -X POST http://localhost:8000/api/v1/users/activation \
  -u "alice@example.com:s3cret-pw" \
  -H "Content-Type: application/json" \
  -d '{"code": "0042"}'
```

→ `200 OK` with `"status":"active"`.

## 5. Resend a code (if the first one expired)

The activation code is valid for only **1 minute**. If it expires before activation,
request a fresh one (Basic Auth, no body) and read it again from Mailpit:

```bash
curl -i -X POST http://localhost:8000/api/v1/users/activation-code \
  -u "alice@example.com:s3cret-pw"
```

→ `202 Accepted`; a new "Your activation code" email arrives in Mailpit. Then go back to
step 4 to activate with the new code. Resending on an already-active account returns `409`.

## Error cases

| Case | How | Expected |
|---|---|---|
| Email already registered | re-POST `/users` with the same email | `409` |
| No Basic Auth | activate without `-u` | `401` |
| Wrong password | activate with a wrong password | `401` |
| Wrong code | activate with a wrong code | `400` |
| Expired code | wait > 1 minute, then activate with the real code | `410` (then resend, step 5) |
| Resend on active account | resend `/users/activation-code` after activating | `409` |

## Alternative: the `ura-cli` client

A small Python client wraps the two calls (the password is fixed):

```bash
uv run ura-cli user alice@example.com           # register
uv run ura-cli code alice@example.com 0042       # activate with the code
uv run ura-cli resend alice@example.com          # email a fresh code (if it expired)
```

Configurable via environment variables:

- `URA_CLI_BASE_URL` — base URL of the API (default `http://localhost:8000`)
- `URA_CLI_PASSWORD` — the fixed password (default `s3cret-pw`)

## Stop

```bash
docker compose down            # or: make stop
```

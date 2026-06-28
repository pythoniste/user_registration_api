-- User registration schema. Applied idempotently at startup and in tests.

CREATE TABLE IF NOT EXISTS users (
    public_id     uuid        PRIMARY KEY,
    email         text        NOT NULL UNIQUE,
    password_hash text        NOT NULL,
    status        text        NOT NULL,
    created_at    timestamptz NOT NULL,
    activated_at  timestamptz
);

CREATE TABLE IF NOT EXISTS activation_codes (
    id             bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_public_id uuid        NOT NULL REFERENCES users (public_id) ON DELETE CASCADE,
    code           text        NOT NULL,
    created_at     timestamptz NOT NULL,
    expires_at     timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_activation_codes_user_latest
    ON activation_codes (user_public_id, created_at DESC);

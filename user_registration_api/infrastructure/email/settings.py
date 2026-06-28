"""Email configuration, read from the environment."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict

__all__ = ["EmailSettings"]


class EmailSettings(BaseSettings):
    """Third-party email service settings (env prefix ``EMAIL_``).

    The default ``api_url`` targets a local Mailpit instance (see
    ``docker/compose.local.yml``); override it for a real provider.
    """

    model_config = SettingsConfigDict(env_prefix="EMAIL_")

    api_url: str = "http://localhost:8025/api/v1/send"
    from_address: str = "noreply@user-registration.local"
    timeout_seconds: float = 5.0

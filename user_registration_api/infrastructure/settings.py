"""Activation-policy configuration, read from the environment."""

from __future__ import annotations

from datetime import timedelta

from pydantic_settings import BaseSettings, SettingsConfigDict

__all__ = ["ActivationSettings"]


class ActivationSettings(BaseSettings):
    """Activation-code policy (env prefix ``ACTIVATION_``).

    ``code_ttl_seconds`` is an activation code's validity window. The énoncé
    fixes it at one minute (the default). It is configurable so the end-to-end
    tests can shrink the window and exercise expiry without sleeping a real
    minute — see ``URA_E2E_TTL_SECONDS`` in the e2e suite.
    """

    model_config = SettingsConfigDict(env_prefix="ACTIVATION_")

    code_ttl_seconds: float = 60.0

    @property
    def code_ttl(self) -> timedelta:
        """The activation-code validity window as a ``timedelta``."""
        return timedelta(seconds=self.code_ttl_seconds)

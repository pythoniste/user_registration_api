"""Database configuration, read from the environment."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict

__all__ = ["DatabaseSettings"]


class DatabaseSettings(BaseSettings):
    """PostgreSQL connection settings (env prefix ``DATABASE_``)."""

    model_config = SettingsConfigDict(env_prefix="DATABASE_")

    url: str = "postgresql://app:app@localhost:5432/user_registration"
    pool_min_size: int = 1
    pool_max_size: int = 10

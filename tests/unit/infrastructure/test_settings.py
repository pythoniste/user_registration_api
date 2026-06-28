"""Unit tests for ActivationSettings (the configurable code TTL)."""

from datetime import timedelta

from user_registration_api.domain import ACTIVATION_CODE_TTL
from user_registration_api.infrastructure.settings import ActivationSettings


def test_default_ttl_matches_the_domain_policy():
    assert ActivationSettings().code_ttl == ACTIVATION_CODE_TTL


def test_ttl_is_configurable_from_the_environment(monkeypatch):
    monkeypatch.setenv("ACTIVATION_CODE_TTL_SECONDS", "5")

    assert ActivationSettings().code_ttl == timedelta(seconds=5)

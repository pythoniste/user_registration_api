"""Smoke test: the package is importable and exposes its version."""

from user_registration_api import __version__


def test_version_is_exposed() -> None:
    assert __version__ == "0.1.0"

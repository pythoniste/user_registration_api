"""E2E smoke test (pytest-bdd + PyHamcrest).

Validates that the behaviour-driven E2E harness is operational. Full
user-journey scenarios (registration -> activation) are added once the REST
API exists.
"""

import pytest
from hamcrest import assert_that, equal_to
from pytest_bdd import given, parsers, scenarios, then, when

from user_registration_api import __version__

pytestmark = pytest.mark.e2e

scenarios("features/smoke.feature")


@given("the user registration API package", target_fixture="version")
def given_package() -> str:
    return __version__


@when("I read its version")
def when_read_version() -> None:
    """No-op: the version is provided by the given step."""


@then(parsers.parse('the version is "{expected}"'))
def then_version_matches(version: str, expected: str) -> None:
    assert_that(version, equal_to(expected))

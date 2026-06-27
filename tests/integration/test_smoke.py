"""Integration smoke test.

Validates that the integration harness is wired: the ``integration`` marker is
registered and PyHamcrest is available. Real adapter-against-infrastructure
tests (PostgreSQL via Docker) are added from the database commit on, with
**one file per adapter**.
"""

import pytest
from hamcrest import assert_that, equal_to

from user_registration_api import __version__

pytestmark = pytest.mark.integration


def test_integration_harness_is_ready() -> None:
    assert_that(__version__, equal_to("0.1.0"))

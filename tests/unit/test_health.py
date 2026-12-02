"""Unit test for the health endpoint.

Uses Starlette's ``TestClient`` without entering its context manager, so the
lifespan (which now opens a real database pool) does not run.
"""

from fastapi.testclient import TestClient

from user_registration_api.main import app


def test_health_returns_ok() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

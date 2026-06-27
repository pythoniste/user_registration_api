"""Unit test for the health endpoint.

Uses Starlette's ``TestClient`` (in-process ASGI, no network) as a context
manager so the application lifespan runs too.
"""

from fastapi.testclient import TestClient

from user_registration_api.main import app


def test_health_returns_ok() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

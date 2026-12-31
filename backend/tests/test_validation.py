from __future__ import annotations

from fastapi.testclient import TestClient


def test_rejects_unknown_fields(client: TestClient) -> None:
    response = client.post(
        "/api/v1/jobs/foundation-ping",
        json={"message": "ok", "idempotency_key": "idem-key-1", "extra": True},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_failed"
    assert body["errors"]


def test_foundation_job_routes_fail_closed_without_session(client: TestClient) -> None:
    from uuid import uuid4

    enqueue = client.post(
        "/api/v1/jobs/foundation-ping",
        json={"message": "ok", "idempotency_key": "integration-key-123"},
    )
    read = client.get(f"/api/v1/jobs/{uuid4()}")
    assert enqueue.status_code == 401
    assert read.status_code == 401


def test_session_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/auth/session")
    assert response.status_code == 200
    assert response.json() == {"authenticated": False, "user_id": None, "organization_id": None}


def test_oidc_login_stays_closed_without_provider_configuration(client: TestClient) -> None:
    response = client.get("/api/v1/auth/oidc/login")
    assert response.status_code == 503
    assert response.json()["code"] == "identity_provider_not_configured"

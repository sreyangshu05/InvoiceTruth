from __future__ import annotations

from fastapi.testclient import TestClient


def test_liveness(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "X-Request-Id" in response.headers


def test_unknown_route_is_problem_json(client: TestClient) -> None:
    response = client.get("/definitely-missing")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == "resource_not_found"
    assert "traceId" in body
    assert "stack" not in body

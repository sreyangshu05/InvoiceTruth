from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from invoicetruth.api.app import create_app
from invoicetruth.core.config import get_settings, reset_settings_cache
from invoicetruth.jobs.worker import process_one


def postgres_available() -> bool:
    url = os.environ.get(
        "INVOICETRUTH_DATABASE_URL",
        "postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
    )
    try:
        engine = create_engine(url)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not postgres_available(), reason="PostgreSQL is not available"
)


def test_foundation_ping_job_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INVOICETRUTH_ENVIRONMENT", "test")
    monkeypatch.setenv("INVOICETRUTH_API_PUBLIC_BASE_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("INVOICETRUTH_WEB_ORIGIN", "http://127.0.0.1:5173")
    monkeypatch.setenv(
        "INVOICETRUTH_DATABASE_URL",
        os.environ.get(
            "INVOICETRUTH_DATABASE_URL",
            "postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
        ),
    )
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_ENDPOINT", "http://127.0.0.1:9000")
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_BUCKET", "invoicetruth-test")
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_ACCESS_KEY", "invoicetruth")
    monkeypatch.setenv(
        "INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY", "invoicetruth_dev_only"
    )
    monkeypatch.setenv(
        "INVOICETRUTH_SESSION_SECRET", "test-session-secret-must-be-at-least-32-chars"
    )
    reset_settings_cache()
    app = create_app()
    settings = get_settings()
    with TestClient(app) as client:
        key = f"idem-{uuid.uuid4()}"
        accepted = client.post(
            "/api/v1/jobs/foundation-ping",
            json={"message": "ok", "idempotency_key": key},
        )
        assert accepted.status_code == 202, accepted.text
        job_id = accepted.json()["id"]
        processed = process_one(settings, worker_id="test-worker")
        assert processed is True
        status = client.get(f"/api/v1/jobs/{job_id}")
        assert status.status_code == 200
        body = status.json()
        assert body["status"] == "completed"
        assert body["result"]["echo"] == "ok"

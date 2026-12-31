from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

from invoicetruth.core.config import get_settings, reset_settings_cache
from invoicetruth.core.ids import new_correlation_id
from invoicetruth.db.session import configure_session, dispose_engine
from invoicetruth.jobs.repository import enqueue_job, get_job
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


pytestmark = pytest.mark.skipif(not postgres_available(), reason="PostgreSQL is not available")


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
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY", "invoicetruth_dev_only")
    monkeypatch.setenv(
        "INVOICETRUTH_SESSION_SECRET", "test-session-secret-must-be-at-least-32-chars"
    )
    reset_settings_cache()
    settings = get_settings()
    try:
        factory = configure_session(settings)
        key = f"idem-{uuid.uuid4()}"
        with factory() as session:
            job = enqueue_job(
                session,
                job_type="foundation.ping",
                payload={"message": "ok"},
                correlation_id=new_correlation_id(),
                idempotency_key=key,
            )
            job_id = job.id
            session.commit()
        processed = process_one(settings, worker_id="test-worker")
        assert processed is True
        with factory() as session:
            job = get_job(session, job_id)
            assert job is not None
            assert job.status == "completed"
            assert job.result == {"echo": "ok"}
    finally:
        dispose_engine()

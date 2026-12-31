from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from invoicetruth.api.app import create_app
from invoicetruth.db.session import get_session
from invoicetruth.notifications.api.routes import notifications as notification_routes


@pytest.fixture(autouse=True)
def reset_provider_registries() -> Iterator[None]:
    from invoicetruth.integrationhub.providers.registry import (
        shutdown_provider_registry as shutdown_integration_registry,
    )
    from invoicetruth.truthocr.providers.registry import (
        shutdown_provider_registry as shutdown_ocr_registry,
    )

    shutdown_integration_registry()
    shutdown_ocr_registry()
    yield
    shutdown_integration_registry()
    shutdown_ocr_registry()


def _notification_payload(notification_id) -> dict[str, object]:
    return {
        "notification_id": notification_id,
        "recipient_id": uuid4(),
        "event_type": "document.uploaded",
        "category": "document",
        "priority": "normal",
        "title": "Document uploaded",
        "body": "invoice.pdf is ready for review.",
        "deep_link": None,
        "deep_link_target": None,
        "deep_link_target_id": None,
        "status": "delivered",
        "channel": "in_app",
        "read_at": None,
        "delivered_at": "2026-12-29T10:00:00+00:00",
        "created_at": "2026-12-29T10:00:00+00:00",
        "expires_at": None,
    }


def _notification_app(monkeypatch, db: Mock, service: Mock, tenant: SimpleNamespace) -> TestClient:
    monkeypatch.setattr(
        notification_routes,
        "notification_tenant_context",
        lambda *_args, **_kwargs: tenant,
    )
    monkeypatch.setattr(
        notification_routes,
        "notification_mutation_context",
        lambda *_args, **_kwargs: tenant,
    )
    monkeypatch.setattr(
        notification_routes,
        "InAppNotificationService",
        lambda _db: service,
    )

    app = create_app()

    def session_override() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_session] = session_override
    return TestClient(app)


def test_notification_feed_returns_the_list_contract_for_active_tenant(monkeypatch) -> None:
    organization_id = uuid4()
    user_id = uuid4()
    notification_id = uuid4()
    tenant = SimpleNamespace(organization_id=organization_id, user_id=user_id)
    service = Mock()
    service.list_notifications.return_value = [_notification_payload(notification_id)]
    db = Mock(spec=Session)
    with _notification_app(monkeypatch, db, service, tenant) as client:
        response = client.get("/api/v1/notifications?limit=10")

    assert response.status_code == 200
    assert [item["notification_id"] for item in response.json()] == [str(notification_id)]
    service.list_notifications.assert_called_once_with(
        user_id=user_id,
        organization_id=organization_id,
        status=None,
        category=None,
        priority=None,
        limit=10,
        offset=0,
    )


def test_read_all_static_route_commits_for_the_active_tenant(monkeypatch) -> None:
    organization_id = uuid4()
    user_id = uuid4()
    tenant = SimpleNamespace(organization_id=organization_id, user_id=user_id)
    service = Mock()
    service.mark_all_as_read.return_value = 3
    db = Mock(spec=Session)
    with _notification_app(monkeypatch, db, service, tenant) as client:
        response = client.post("/api/v1/notifications/read-all")

    assert response.status_code == 200
    assert response.json() == {"marked_count": 3}
    service.mark_all_as_read.assert_called_once_with(
        user_id=user_id,
        organization_id=organization_id,
    )
    db.commit.assert_called_once_with()

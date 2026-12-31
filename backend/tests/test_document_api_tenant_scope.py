from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

import invoicetruth.api.routes.documents as document_routes
from invoicetruth.core.errors import AppError
from invoicetruth.identity.tenant_context import TenantContext


def test_document_detail_lookup_is_scoped_to_active_organization(monkeypatch) -> None:
    organization_id = uuid4()
    user_id = uuid4()
    context = SimpleNamespace(user_id=str(user_id))
    tenant = TenantContext(
        user_id=user_id,
        organization_id=organization_id,
        organization_slug="tenant-a",
        role="viewer",
        membership_id=uuid4(),
    )
    repository = Mock()
    repository.get_by_id.return_value = None
    monkeypatch.setattr(document_routes, "_authorized_context", lambda *_: (context, tenant, None))
    monkeypatch.setattr(document_routes, "DocumentRepository", lambda _db: repository)

    with pytest.raises(AppError) as error:
        document_routes.get_document(uuid4(), Mock(), Mock())

    assert error.value.status == 404
    assert repository.get_by_id.call_args.kwargs == {"organization_id": organization_id}


def test_quarantined_document_cannot_be_downloaded(monkeypatch) -> None:
    from invoicetruth.db.models import Document

    organization_id = uuid4()
    user_id = uuid4()
    context = SimpleNamespace(user_id=str(user_id))
    tenant = TenantContext(
        user_id=user_id,
        organization_id=organization_id,
        organization_slug="tenant-a",
        role="viewer",
        membership_id=uuid4(),
    )
    document = Document(
        id=uuid4(),
        organization_id=organization_id,
        uploader_user_id=user_id,
        original_filename="evidence.pdf",
        storage_key="opaque",
        storage_bucket="private",
        content_type="application/pdf",
        file_size_bytes=100,
        checksum_sha256="a" * 64,
        lifecycle_status="uploaded",
        security_scan_status="quarantined",
    )
    repository = Mock()
    repository.get_by_id.return_value = document
    monkeypatch.setattr(document_routes, "_authorized_context", lambda *_: (context, tenant, None))
    monkeypatch.setattr(document_routes, "DocumentRepository", lambda _db: repository)
    storage = Mock()
    monkeypatch.setattr(document_routes, "_get_storage_adapter", lambda: storage)
    request = SimpleNamespace(state=SimpleNamespace(correlation_id="trace-download-denied"))
    session = Mock()

    with pytest.raises(AppError) as error:
        document_routes.download_document(document.id, request, session)

    assert error.value.code == "document_quarantined"
    storage.get_object.assert_not_called()
    event = session.add.call_args.args[0]
    assert event.event_type == "document.downloaded"
    assert event.outcome == "denied"
    assert event.reason_code == "scan_not_clean"
    session.commit.assert_called_once()


def test_storage_failure_on_download_is_audited_without_returning_bytes(monkeypatch) -> None:
    from invoicetruth.db.models import Document
    from invoicetruth.storage.adapter import StorageError

    organization_id = uuid4()
    user_id = uuid4()
    context = SimpleNamespace(user_id=str(user_id))
    tenant = TenantContext(
        user_id=user_id,
        organization_id=organization_id,
        organization_slug="tenant-a",
        role="viewer",
        membership_id=uuid4(),
    )
    document = Document(
        id=uuid4(),
        organization_id=organization_id,
        uploader_user_id=user_id,
        original_filename="evidence.pdf",
        storage_key="opaque",
        storage_bucket="private",
        content_type="application/pdf",
        file_size_bytes=100,
        checksum_sha256="a" * 64,
        lifecycle_status="ready",
        security_scan_status="clean",
        created_at=datetime.now(UTC),
    )
    repository = Mock()
    repository.get_by_id.return_value = document
    storage = Mock()
    storage.get_object.side_effect = StorageError("private storage unavailable")
    session = Mock()
    request = SimpleNamespace(state=SimpleNamespace(correlation_id="trace-download-failed"))
    monkeypatch.setattr(document_routes, "_authorized_context", lambda *_: (context, tenant, None))
    monkeypatch.setattr(document_routes, "DocumentRepository", lambda _db: repository)
    monkeypatch.setattr(document_routes, "_get_storage_adapter", lambda: storage)

    with pytest.raises(AppError) as error:
        document_routes.download_document(document.id, request, session)

    assert error.value.status == 404
    event = session.add.call_args.args[0]
    assert event.event_type == "document.downloaded"
    assert event.outcome == "failure"
    assert event.reason_code == "storage_unavailable"
    session.commit.assert_called_once()


def test_restore_archived_document_is_tenant_scoped_csrf_protected_and_audited(monkeypatch) -> None:
    from invoicetruth.db.models import Document

    organization_id = uuid4()
    user_id = uuid4()
    context = SimpleNamespace(user_id=str(user_id))
    tenant = TenantContext(
        user_id=user_id,
        organization_id=organization_id,
        organization_slug="tenant-a",
        role="member",
        membership_id=uuid4(),
    )
    document = Document(
        id=uuid4(),
        organization_id=organization_id,
        uploader_user_id=user_id,
        original_filename="evidence.pdf",
        storage_key="opaque",
        storage_bucket="private",
        content_type="application/pdf",
        file_size_bytes=100,
        checksum_sha256="a" * 64,
        lifecycle_status="ready",
        security_scan_status="quarantined",
        created_at=datetime.now(UTC),
    )
    document.lifecycle_status = "archived"
    repository = Mock()
    repository.get_by_id.return_value = document

    def restore(_document_id, *, organization_id):
        assert organization_id == document.organization_id
        document.lifecycle_status = "ready"
        return document

    repository.restore.side_effect = restore
    session = Mock()
    request = SimpleNamespace(state=SimpleNamespace(correlation_id="trace-restore"))
    settings = object()
    monkeypatch.setattr(
        document_routes, "_authorized_context", lambda *_: (context, tenant, settings)
    )
    csrf = Mock()
    monkeypatch.setattr(document_routes, "_verify_csrf", csrf)
    monkeypatch.setattr(document_routes, "DocumentRepository", lambda _db: repository)

    result = document_routes.restore_document(document.id, request, session)

    assert result.lifecycle_status == "ready"
    assert result.security_scan_status == "quarantined"
    repository.get_by_id.assert_called_once_with(document.id, organization_id=organization_id)
    repository.restore.assert_called_once_with(document.id, organization_id=organization_id)
    csrf.assert_called_once_with(request, session, context, settings)
    session.commit.assert_called_once()
    event = session.add.call_args.args[0]
    assert event.event_type == "document.restored"
    assert event.outcome == "success"
    assert event.organization_id == organization_id
    assert event.actor_user_id == user_id

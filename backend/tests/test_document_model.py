"""Document model tests.

P06-003 — Document Metadata Model & Database Schema

Tests cover:

- Model constraints (check constraints, unique constraints)
- Repository CRUD operations
- Repository protected-field enforcement
"""

from __future__ import annotations

import time
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from invoicetruth.core.config import get_settings
from invoicetruth.db.document_repository import DocumentRepository
from invoicetruth.db.models import Document, Organization, User
from invoicetruth.identity.tenant_context import set_database_tenant_context


def create_test_organization(session: Session) -> UUID:
    organization_id = uuid4()
    session.add(
        Organization(id=organization_id, name="Test Organization", slug=f"test-{organization_id}")
    )
    session.flush()
    set_database_tenant_context(session, organization_id)
    return organization_id


def create_test_user(session: Session) -> UUID:
    user_id = uuid4()
    session.add(
        User(id=user_id, email=f"{user_id}@example.test", email_lower=f"{user_id}@example.test")
    )
    session.flush()
    return user_id


@pytest.fixture()
def session() -> Session:
    """Create a SQLAlchemy session for testing.

    Uses the test DATABASE_URL from environment. Skips if database is
    unavailable.
    """
    settings = get_settings()
    engine = create_engine(settings.database_url)
    try:
        engine.connect()
    except Exception:
        pytest.skip("Database not available")
    session_factory = sessionmaker(engine, expire_on_commit=False)
    db_session = session_factory()
    yield db_session
    db_session.close()
    engine.dispose()


# ------------------------------------------------------------------
# Model constraint tests
# ------------------------------------------------------------------


def test_document_lifecycle_status_constraint(session: Session) -> None:
    """Invalid lifecycle status should be rejected."""
    doc = Document(
        organization_id=create_test_organization(session),
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
        lifecycle_status="invalid_status",
    )
    session.add(doc)
    with pytest.raises(IntegrityError):
        session.flush()


def test_document_file_size_non_negative_constraint(session: Session) -> None:
    """Negative file size should be rejected."""
    doc = Document(
        organization_id=create_test_organization(session),
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=-1,
        checksum_sha256="a" * 64,
    )
    session.add(doc)
    with pytest.raises(IntegrityError):
        session.flush()


def test_document_storage_key_unique_within_organization(session: Session) -> None:
    """Duplicate storage key within same organization should be rejected."""
    org_id = create_test_organization(session)
    user_id = create_test_user(session)
    doc1 = Document(
        organization_id=org_id,
        uploader_user_id=user_id,
        original_filename="doc1.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    doc2 = Document(
        organization_id=org_id,
        uploader_user_id=user_id,
        original_filename="doc2.pdf",
        storage_key="org/2026/12/doc1.pdf",  # Same key, same org
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=2048,
        checksum_sha256="b" * 64,
    )
    session.add(doc1)
    session.flush()
    session.add(doc2)
    with pytest.raises(IntegrityError):
        session.flush()


def test_document_storage_key_unique_across_organizations(session: Session) -> None:
    """Same storage key in different organizations should be allowed."""
    org1_id = create_test_organization(session)
    org2_id = create_test_organization(session)
    user_id = create_test_user(session)
    doc1 = Document(
        organization_id=org1_id,
        uploader_user_id=user_id,
        original_filename="doc1.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    set_database_tenant_context(session, org1_id)
    doc2 = Document(
        organization_id=org2_id,
        uploader_user_id=user_id,
        original_filename="doc2.pdf",
        storage_key="org/2026/12/doc1.pdf",  # Same key, different org
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=2048,
        checksum_sha256="b" * 64,
    )
    session.add(doc1)
    session.flush()
    set_database_tenant_context(session, org2_id)
    session.add(doc2)
    session.flush()  # Same key is allowed across organizations, each in its own context.


def test_document_all_statuses_valid(session: Session) -> None:
    """All lifecycle statuses should be accepted."""
    for status in [
        "pending_upload",
        "uploading",
        "uploaded",
        "upload_failed",
        "processing",
        "processing_failed",
        "ready",
        "archived",
        "deleted",
    ]:
        doc = Document(
            organization_id=create_test_organization(session),
            uploader_user_id=create_test_user(session),
            original_filename="test.pdf",
            storage_key=f"org/2026/12/{status}.pdf",
            storage_bucket="invoicetruth-dev",
            content_type="application/pdf",
            file_size_bytes=1024,
            checksum_sha256="a" * 64,
            lifecycle_status=status,
        )
        session.add(doc)
    session.flush()


def test_document_created_at_auto_populated(session: Session) -> None:
    """created_at should be auto-populated on insert."""
    doc = Document(
        organization_id=create_test_organization(session),
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    session.add(doc)
    session.flush()
    assert doc.created_at is not None


def test_document_updated_at_auto_updated(session: Session) -> None:
    """updated_at should auto-update on row mutation."""
    doc = Document(
        organization_id=create_test_organization(session),
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    session.add(doc)
    session.flush()
    first_updated_at = doc.updated_at
    session.commit()
    # Small delay to ensure different timestamp
    time.sleep(0.01)
    set_database_tenant_context(session, doc.organization_id)
    document = session.get(Document, doc.id)
    document.category = "supplier_invoice"
    session.flush()
    assert document.updated_at > first_updated_at


# ------------------------------------------------------------------
# Repository CRUD tests
# ------------------------------------------------------------------


def test_repository_create_document(session: Session) -> None:
    repo = DocumentRepository(session)
    doc = repo.create(
        organization_id=create_test_organization(session),
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    assert doc.id is not None
    assert doc.lifecycle_status == "pending_upload"
    assert doc.category is None


def test_repository_get_by_id(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    created = repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    fetched = repo.get_by_id(created.id, organization_id=org_id)
    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.original_filename == "test.pdf"


def test_repository_get_by_id_returns_none_for_deleted(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    doc = repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    repo.soft_delete(doc.id, organization_id=org_id)
    assert repo.get_by_id(doc.id, organization_id=org_id) is None


def test_repository_get_by_checksum(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    checksum = "a" * 64
    repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256=checksum,
    )
    fetched = repo.get_by_checksum(org_id, checksum)
    assert fetched is not None
    assert fetched.checksum_sha256 == checksum


def test_repository_get_by_checksum_not_found(session: Session) -> None:
    repo = DocumentRepository(session)
    fetched = repo.get_by_checksum(uuid4(), "a" * 64)
    assert fetched is None


def test_repository_get_by_organization(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    other_org_id = create_test_organization(session)
    set_database_tenant_context(session, org_id)
    repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="doc1.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    set_database_tenant_context(session, other_org_id)
    repo.create(
        organization_id=other_org_id,
        uploader_user_id=create_test_user(session),
        original_filename="doc2.pdf",
        storage_key="org/2026/12/doc2.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=2048,
        checksum_sha256="b" * 64,
    )
    set_database_tenant_context(session, org_id)
    docs = repo.get_by_organization(org_id)
    assert len(docs) == 1
    assert docs[0].original_filename == "doc1.pdf"


def test_repository_get_by_organization_filter_by_status(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="doc1.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
        lifecycle_status="ready",
    )
    repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="doc2.pdf",
        storage_key="org/2026/12/doc2.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=2048,
        checksum_sha256="b" * 64,
        lifecycle_status="archived",
    )
    active_docs = repo.get_by_organization(org_id, status="ready")
    assert len(active_docs) == 1
    assert active_docs[0].original_filename == "doc1.pdf"


def test_repository_soft_delete(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    doc = repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
    )
    result = repo.soft_delete(doc.id, organization_id=org_id)
    assert result.is_deleted is True
    assert result.deleted_at is not None
    assert repo.get_by_id(doc.id, organization_id=org_id) is None


def test_repository_archive(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    doc = repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
        lifecycle_status="ready",
    )
    result = repo.archive(doc.id, organization_id=org_id)
    assert result.lifecycle_status == "archived"


def test_repository_restore(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    doc = repo.create(
        organization_id=org_id,
        uploader_user_id=create_test_user(session),
        original_filename="test.pdf",
        storage_key="org/2026/12/doc1.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
        lifecycle_status="ready",
    )
    repo.archive(doc.id, organization_id=org_id)
    result = repo.restore(doc.id, organization_id=org_id)
    assert result.lifecycle_status == "ready"


# ------------------------------------------------------------------
# Repository protected-field enforcement tests
# ------------------------------------------------------------------


def test_reject_protected_fields_allows_public_fields() -> None:
    DocumentRepository.reject_protected_fields({"category": "supplier_invoice"})


def test_reject_protected_fields_rejects_protected_fields() -> None:
    with pytest.raises(ValueError, match="id"):
        DocumentRepository.reject_protected_fields({"id": str(uuid4())})
    with pytest.raises(ValueError, match="organization_id"):
        DocumentRepository.reject_protected_fields({"organization_id": str(uuid4())})
    with pytest.raises(ValueError, match="storage_key"):
        DocumentRepository.reject_protected_fields({"storage_key": "new-key"})
    with pytest.raises(ValueError, match="checksum_sha256"):
        DocumentRepository.reject_protected_fields({"checksum_sha256": "a" * 64})
    with pytest.raises(ValueError, match="created_at"):
        DocumentRepository.reject_protected_fields({"created_at": "2026-01-01"})
    with pytest.raises(ValueError, match="updated_at"):
        DocumentRepository.reject_protected_fields({"updated_at": "2026-01-01"})
    with pytest.raises(ValueError, match="is_deleted"):
        DocumentRepository.reject_protected_fields({"is_deleted": True})
    with pytest.raises(ValueError, match="deleted_at"):
        DocumentRepository.reject_protected_fields({"deleted_at": "2026-01-01"})


def test_reject_protected_fields_rejects_multiple() -> None:
    with pytest.raises(ValueError):
        DocumentRepository.reject_protected_fields(
            {"id": str(uuid4()), "storage_key": "new-key", "is_deleted": True}
        )


# ------------------------------------------------------------------
# Repository integration tests with session fixture
# ------------------------------------------------------------------


def test_repository_create_then_fetch(session: Session) -> None:
    repo = DocumentRepository(session)
    org_id = create_test_organization(session)
    user_id = create_test_user(session)
    doc = repo.create(
        organization_id=org_id,
        uploader_user_id=user_id,
        original_filename="supplier_invoice.pdf",
        storage_key="org/2026/12/supplier_invoice.pdf",
        storage_bucket="invoicetruth-dev",
        content_type="application/pdf",
        file_size_bytes=51200,
        checksum_sha256="a" * 64,
        category="supplier_invoice",
    )
    assert doc.id is not None
    assert doc.lifecycle_status == "pending_upload"
    assert doc.category == "supplier_invoice"

    fetched = repo.get_by_id(doc.id, organization_id=org_id)
    assert fetched is not None
    assert fetched.original_filename == "supplier_invoice.pdf"
    assert fetched.category == "supplier_invoice"

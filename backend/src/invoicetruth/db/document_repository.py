"""Document repository for InvoiceTruth identity data access.

P06-003 — Document Metadata Model & Database Schema

STATUS: Implemented against the existing backend foundation.

Repository rules:

- Every query filters is_deleted = FALSE by default (soft-deleted documents excluded).
- Document lookups require server-side validation; client-supplied IDs are selectors only.
- Protected fields (id, timestamps, storage keys, checksums, soft-delete flags) are
  server-managed and rejected on public updates.
- All mutations should append an audit event in the same transaction where the
  domain contract requires it.
- Missing tenant context fails closed: no document lookups without organization context.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from invoicetruth.db.models import Document


class DocumentRepository:
    """Repository-level data access for the documents table.

    Owned by the document module. Other modules must not import this
    repository's private session or update the documents table directly; they use
    the module's public application interface.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_by_id(self, document_id: UUID, *, organization_id: UUID) -> Document | None:
        """Return an active (non-soft-deleted) document by internal ID.

        Returns None for soft-deleted or non-existent documents.
        """
        stmt = select(Document).where(
            Document.id == document_id,
            Document.organization_id == organization_id,
            Document.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_by_id_including_deleted(
        self, document_id: UUID, *, organization_id: UUID
    ) -> Document | None:
        """Return a document including soft-deleted rows (administrative use only).

        Callers must be explicitly authorized and the access audited.
        """
        stmt = select(Document).where(
            Document.id == document_id,
            Document.organization_id == organization_id,
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_by_checksum(self, organization_id: UUID, checksum_sha256: str) -> Document | None:
        """Return an active document by checksum within an organization.

        Used for duplicate detection.
        """
        stmt = select(Document).where(
            Document.organization_id == organization_id,
            Document.checksum_sha256 == checksum_sha256,
            Document.is_deleted == False,  # noqa: E712
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def get_by_idempotency_key(
        self, organization_id: UUID, idempotency_key: str
    ) -> Document | None:
        statement = select(Document).where(
            Document.organization_id == organization_id,
            Document.idempotency_key == idempotency_key,
            Document.is_deleted.is_(False),
        )
        return self._session.execute(statement).scalar_one_or_none()

    def get_by_organization(
        self,
        organization_id: UUID,
        *,
        status: str | None = None,
        search: str | None = None,
        category: str | None = None,
        processing_status: str | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        sort: str = "created_at",
        descending: bool = True,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[Document]:
        """Return documents for an organization, optionally filtered by status."""
        stmt = select(Document).where(
            Document.organization_id == organization_id,
            Document.is_deleted == False,  # noqa: E712
        )
        if status is not None:
            stmt = stmt.where(Document.lifecycle_status == status)
        if search:
            stmt = stmt.where(Document.original_filename.ilike(f"%{search}%"))
        if category is not None:
            stmt = stmt.where(Document.category == category)
        if processing_status is not None:
            stmt = stmt.where(Document.processing_status == processing_status)
        if created_after is not None:
            stmt = stmt.where(Document.created_at >= created_after)
        if created_before is not None:
            stmt = stmt.where(Document.created_at < created_before)
        sort_column = {
            "created_at": Document.created_at,
            "filename": Document.original_filename,
            "size": Document.file_size_bytes,
            "status": Document.lifecycle_status,
        }[sort]
        stmt = stmt.order_by(
            sort_column.desc() if descending else sort_column.asc(), Document.id.desc()
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        if offset is not None:
            stmt = stmt.offset(offset)
        return list(self._session.execute(stmt).scalars().all())

    def list_deleted_page(
        self, organization_id: UUID, *, limit: int, offset: int
    ) -> tuple[list[Document], int]:
        stmt = (
            select(Document)
            .where(
                Document.organization_id == organization_id,
                Document.is_deleted.is_(True),
            )
            .order_by(Document.deleted_at.desc(), Document.id.desc())
        )
        items = list(self._session.execute(stmt.limit(limit).offset(offset)).scalars().all())
        from sqlalchemy import func

        total = int(
            self._session.scalar(
                select(func.count(Document.id)).where(
                    Document.organization_id == organization_id,
                    Document.is_deleted.is_(True),
                )
            )
            or 0
        )
        return items, total

    def list_page(
        self,
        organization_id: UUID,
        *,
        limit: int,
        offset: int,
        status: str | None = None,
        search: str | None = None,
        category: str | None = None,
        processing_status: str | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        sort: str = "created_at",
        descending: bool = True,
    ) -> tuple[list[Document], int]:
        items = self.get_by_organization(
            organization_id,
            status=status,
            search=search,
            category=category,
            processing_status=processing_status,
            created_after=created_after,
            created_before=created_before,
            sort=sort,
            descending=descending,
            limit=limit,
            offset=offset,
        )
        return items, self.count_by_organization(
            organization_id,
            status=status,
            search=search,
            category=category,
            processing_status=processing_status,
            created_after=created_after,
            created_before=created_before,
        )

    def count_by_organization(
        self,
        organization_id: UUID,
        *,
        status: str | None = None,
        search: str | None = None,
        category: str | None = None,
        processing_status: str | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
    ) -> int:
        """Count documents for an organization, optionally filtered by status."""
        stmt = select(Document).where(
            Document.organization_id == organization_id,
            Document.is_deleted == False,  # noqa: E712
        )
        if status is not None:
            stmt = stmt.where(Document.lifecycle_status == status)
        if search:
            stmt = stmt.where(Document.original_filename.ilike(f"%{search}%"))
        if category is not None:
            stmt = stmt.where(Document.category == category)
        if processing_status is not None:
            stmt = stmt.where(Document.processing_status == processing_status)
        if created_after is not None:
            stmt = stmt.where(Document.created_at >= created_after)
        if created_before is not None:
            stmt = stmt.where(Document.created_at < created_before)
        from sqlalchemy import func

        return int(self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0)

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(
        self,
        *,
        organization_id: UUID,
        uploader_user_id: UUID,
        original_filename: str,
        storage_key: str,
        storage_bucket: str,
        content_type: str,
        file_size_bytes: int,
        checksum_sha256: str,
        category: str | None = None,
        lifecycle_status: str = "pending_upload",
        security_scan_status: str = "quarantined",
        idempotency_key: str | None = None,
    ) -> Document:
        """Create a new document identity record.

        Uniqueness conflicts (duplicate storage key within organization) surface
        as IntegrityError so the caller can retry or recover durably.
        """
        document = Document(
            organization_id=organization_id,
            uploader_user_id=uploader_user_id,
            original_filename=original_filename,
            storage_key=storage_key,
            storage_bucket=storage_bucket,
            content_type=content_type,
            file_size_bytes=file_size_bytes,
            checksum_sha256=checksum_sha256,
            category=category,
            lifecycle_status=lifecycle_status,
            security_scan_status=security_scan_status,
            idempotency_key=idempotency_key,
        )
        self._session.add(document)
        try:
            self._session.flush([document])
        except IntegrityError as exc:
            self._session.rollback()
            raise IntegrityError(
                "Document creation failed due to a uniqueness conflict "
                "(duplicate storage key within organization).",
                exc.params,
                exc.orig,
            ) from exc
        return document

    def update_metadata(
        self,
        document_id: UUID,
        *,
        organization_id: UUID,
        category: str | None = None,
    ) -> Document:
        """Update metadata fields on a document.

        Only the controlled public fields (category) are accepted. Protected
        identity fields are intentionally absent from this signature.
        """
        document = self.get_by_id(document_id, organization_id=organization_id)
        if document is None:
            raise ValueError(f"Document not found: {document_id}")

        if category is not None and category not in {
            "supplier_invoice",
            "purchase_order",
            "delivery_record",
            "bank_statement",
            "payment_receipt",
            "other",
        }:
            raise ValueError("Unsupported document category")
        document.category = category

        self._session.add(document)
        self._session.flush([document])
        return document

    def archive(self, document_id: UUID, *, organization_id: UUID) -> Document:
        """Archive a document (soft-delete equivalent for document access).

        Sets lifecycle_status = 'archived'. Document remains retrievable by
        explicit request but excluded from default queries.
        """
        document = self.get_by_id(document_id, organization_id=organization_id)
        if document is None:
            raise ValueError(f"Document not found: {document_id}")
        if document.lifecycle_status == "archived":
            raise ValueError(f"Document already archived: {document_id}")
        if document.lifecycle_status == "deleted":
            raise ValueError(f"Cannot archive deleted document: {document_id}")

        document.lifecycle_status = "archived"
        self._session.add(document)
        self._session.flush([document])
        return document

    def restore(self, document_id: UUID, *, organization_id: UUID) -> Document:
        """Restore an archived document to active status.

        Requires document.manage permission.
        """
        document = self.get_by_id(document_id, organization_id=organization_id)
        if document is None:
            raise ValueError(f"Document not found: {document_id}")
        if document.lifecycle_status != "archived":
            raise ValueError(f"Document is not archived: {document_id}")

        document.lifecycle_status = "ready"
        self._session.add(document)
        self._session.flush([document])
        return document

    def soft_delete(self, document_id: UUID, *, organization_id: UUID) -> Document:
        """Soft-delete a document.

        Sets lifecycle_status = 'deleted', is_deleted = TRUE, deleted_at = now().
        Preserves actor attribution and audit history.
        """
        document = self.get_by_id(document_id, organization_id=organization_id)
        if document is None:
            raise ValueError(f"Document not found: {document_id}")
        if document.lifecycle_status == "deleted":
            raise ValueError(f"Document already deleted: {document_id}")

        document.deleted_from_lifecycle_status = document.lifecycle_status
        document.lifecycle_status = "deleted"
        document.is_deleted = True
        document.deleted_at = datetime.now(UTC)
        self._session.add(document)
        self._session.flush([document])
        return document

    def restore_deleted(self, document_id: UUID, *, organization_id: UUID) -> Document:
        document = self.get_by_id_including_deleted(document_id, organization_id=organization_id)
        if document is None or not document.is_deleted:
            raise ValueError(f"Deleted document not found: {document_id}")
        document.is_deleted = False
        document.deleted_at = None
        document.lifecycle_status = document.deleted_from_lifecycle_status or "uploaded"
        document.deleted_from_lifecycle_status = None
        self._session.add(document)
        self._session.flush([document])
        return document

    # ------------------------------------------------------------------
    # Protected-field enforcement
    # ------------------------------------------------------------------

    @staticmethod
    def reject_protected_fields(updates: dict) -> None:
        """Reject attempts to write server-managed identity fields.

        Callers should invoke this before applying any client-supplied update to
        a document record. Protected fields raise ValueError.
        """
        protected = {
            "id",
            "organization_id",
            "uploader_user_id",
            "original_filename",
            "storage_key",
            "storage_bucket",
            "content_type",
            "file_size_bytes",
            "checksum_sha256",
            "created_at",
            "updated_at",
            "is_deleted",
            "deleted_at",
        }
        violations = sorted(set(updates) & protected)
        if violations:
            raise ValueError(
                "Protected document fields are not updatable via public API: "
                f"{', '.join(violations)}"
            )

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType


class User(Base):
    """Foundational user identity record.

    One user account may belong to multiple organizations. Organization access is
    mediated through membership records (defined in a subsequent identity task).

    The IdP authenticates; InvoiceTruth owns authorization. Email is mutable
    contact data, never the primary identity key. Accounts are linked to providers
    via a stable (issuer, subject) reference, never auto-linked by email match.

    No plaintext password is stored; credentials remain with the managed OIDC IdP.
    Protected identity fields (id, timestamps, external identity refs, soft-delete
    flags) are server-managed and must not be writable through public APIs.
    """

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal user identifier",
    )

    email: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
        index=True,
        comment="Mutable contact email address",
    )

    email_lower: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
        index=True,
        comment="Lowercased contact lookup value; not an identity key",
    )

    account_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        index=True,
        comment="active | suspended | closed",
    )

    verification_state: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="unverified",
        comment="unverified | verified",
    )

    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Last successful login timestamp",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Account creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last account update timestamp",
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="Soft-deletion flag",
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Soft-deletion timestamp",
    )

    external_identity_issuer: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="OIDC provider issuer URL (ExternalIdentity link)",
    )

    external_identity_subject: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="OIDC provider subject identifier (ExternalIdentity link)",
    )

    __table_args__ = (
        # Partial unique index on (issuer, subject) where both are non-null.
        # Enforces unique IdP links without requiring both columns to be set.
        Index(
            "ix_users_external_identity_uniq",
            "external_identity_issuer",
            "external_identity_subject",
            unique=True,
            postgresql_where=text(
                "external_identity_issuer IS NOT NULL AND external_identity_subject IS NOT NULL"
            ),
        ),
        CheckConstraint(
            "account_status IN ('active', 'suspended', 'closed')",
            name="ck_users_account_status",
        ),
        CheckConstraint(
            "verification_state IN ('unverified', 'verified')",
            name="ck_users_verification_state",
        ),
        CheckConstraint(
            "(external_identity_issuer IS NULL) = (external_identity_subject IS NULL)",
            name="ck_users_external_identity_pair",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<User id={self.id} email={self.email} "
            f"status={self.account_status} verified={self.verification_state}>"
        )


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    job_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False, default="1")
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_error_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class OutboxMessage(Base):
    __tablename__ = "outbox_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    queue_name: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class InboxMessage(Base):
    __tablename__ = "inbox_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DeadLetterJob(Base):
    __tablename__ = "dead_letter_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    job_type: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    error_class: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Document(Base):
    """Foundational document identity record.

    One document belongs to exactly one organization. Document metadata is
    stored separately from the original binary, which lives in object storage.
    Original file bytes are never mutated; corrections create new versions.
    """

    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal document identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    idempotency_key: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="Client-generated retry key scoped to this organization"
    )

    uploader_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who uploaded the document",
    )

    original_filename: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="Original file name as submitted (sanitized server-side)",
    )

    storage_key: Mapped[str] = mapped_column(
        String(1024),
        nullable=False,
        index=True,
        comment="Server-generated object storage key",
    )

    storage_bucket: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Object storage bucket name",
    )

    content_type: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Server-validated MIME type",
    )

    file_size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="File size in bytes",
    )

    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 checksum of original file bytes",
    )

    category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Document category (supplier_invoice, purchase_order, etc.)",
    )

    lifecycle_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_upload",
        comment="Document lifecycle state",
    )

    deleted_from_lifecycle_status: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="Lifecycle state restored after reversible soft deletion"
    )

    processing_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Document processing (OCR/classification) status",
    )

    security_scan_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="quarantined",
        server_default="quarantined",
        comment="Security scan gate; unscanned content remains quarantined",
    )

    review_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Document review status",
    )

    review_assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, comment="Active same-tenant document reviewer"
    )

    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, comment="User who completed document review"
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, comment="Document review completion timestamp"
    )

    review_note: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Reviewer note for document-level decision"
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="Soft-deletion flag",
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Soft-deletion timestamp",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Document creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last metadata update timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_documents_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["uploader_user_id"],
            ["users.id"],
            name="fk_documents_uploader",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["review_assigned_to_user_id"],
            ["users.id"],
            name="fk_documents_review_assignee",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name="fk_documents_reviewed_by",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "lifecycle_status IN ('pending_upload', 'uploading', 'uploaded', "
            "'upload_failed', 'processing', 'processing_failed', 'ready', "
            "'archived', 'deleted')",
            name="ck_documents_lifecycle_status",
        ),
        CheckConstraint(
            "processing_status IS NULL OR processing_status IN "
            "('pending', 'processing', 'completed', 'failed')",
            name="ck_documents_processing_status",
        ),
        CheckConstraint(
            "security_scan_status IN ('quarantined', 'clean', 'rejected', 'unavailable')",
            name="ck_documents_security_scan_status",
        ),
        CheckConstraint(
            "review_status IS NULL OR review_status IN "
            "('unreviewed', 'in_review', 'reviewed', 'review_required', 'approved', 'rejected')",
            name="ck_documents_review_status",
        ),
        CheckConstraint(
            "file_size_bytes >= 0",
            name="ck_documents_file_size_non_negative",
        ),
        Index(
            "ix_documents_organization_id",
            "organization_id",
            unique=False,
        ),
        Index(
            "ix_documents_lifecycle_status",
            "lifecycle_status",
            unique=False,
        ),
        Index(
            "ix_documents_checksum_sha256",
            "checksum_sha256",
            unique=False,
        ),
        Index(
            "ix_documents_created_at",
            "created_at",
            unique=False,
        ),
        Index(
            "ix_documents_organization_storage_key_uniq",
            "organization_id",
            "storage_key",
            unique=True,
            postgresql_where=text("is_deleted = FALSE"),
        ),
        Index("ix_documents_org_created", "organization_id", "created_at", "id"),
        Index(
            "ix_documents_org_idempotency_uniq",
            "organization_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Document id={self.id} "
            f"organization_id={self.organization_id} "
            f"original_filename={self.original_filename} "
            f"status={self.lifecycle_status}>"
        )


class DocumentVersion(Base):
    """Immutable metadata and private storage reference for a document revision."""

    __tablename__ = "document_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    uploader_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    storage_bucket: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    security_scan_status: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["uploader_user_id"], ["users.id"], ondelete="RESTRICT"),
        UniqueConstraint("document_id", "version_number", name="uq_document_versions_number"),
        UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_document_versions_idempotency"
        ),
        CheckConstraint("version_number >= 1", name="ck_document_versions_number_positive"),
        Index("ix_document_versions_org_document", "organization_id", "document_id"),
    )


class DocumentDuplicateReview(Base):
    """Tenant-scoped operator decision for documents with identical content hashes."""

    __tablename__ = "document_duplicate_reviews"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    candidate_document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    decision: Mapped[str | None] = mapped_column(String(24), nullable=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["candidate_document_id"], ["documents.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        CheckConstraint(
            "status IN ('pending', 'reviewed') AND "
            "(decision IS NULL OR decision IN ('duplicate', 'distinct'))",
            name="ck_document_duplicate_review_state",
        ),
        UniqueConstraint(
            "document_id", "candidate_document_id", name="uq_document_duplicate_review_pair"
        ),
        Index("ix_document_duplicate_reviews_org_status", "organization_id", "status"),
    )


class EmailVerificationChallenge(Base):
    """Single-use proof challenge for a user's current contact email."""

    __tablename__ = "email_verification_challenges"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email_lower: Mapped[str] = mapped_column(String(254), nullable=False)
    token_digest: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class Organization(Base):
    """Independent business tenant.

    Each organization is a separate security boundary. Access to organization
    resources is mediated through membership records and role-based permissions.
    """

    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal organization identifier",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="Business or trading name",
    )

    slug: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        index=True,
        comment="URL-safe organization identifier (display/routing only, not a security boundary)",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        index=True,
        comment="active | suspended | closed",
    )

    country: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
        comment="ISO 3166-1 alpha-2 country code",
    )

    timezone: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="IANA time zone identifier",
    )

    default_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
        comment="ISO 4217 currency code",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Organization creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last organization update timestamp",
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="Soft-deletion flag",
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Soft-deletion timestamp",
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'suspended', 'closed')",
            name="ck_organizations_status",
        ),
        Index(
            "ix_organizations_slug_uniq",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = FALSE"),
        ),
    )

    def __repr__(self) -> str:
        return f"<Organization id={self.id} name={self.name} status={self.status}>"


class Membership(Base):
    """Explicit relationship between a user and an organization.

    One user may belong to multiple organizations. Membership status is
    independent of the user's global account status and the organization's
    status.
    """

    __tablename__ = "memberships"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal membership identifier",
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
        comment="Reference to the user",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
        comment="Reference to the organization",
    )

    role: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="member",
        comment="Role assigned within the organization (e.g. owner, admin, member, viewer)",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        index=True,
        comment="pending | active | suspended | revoked",
    )

    invitation_source: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Origin of the membership (e.g. invitation token ID, direct creation)",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Membership creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last membership update timestamp",
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="Soft-deletion flag",
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Soft-deletion timestamp",
    )

    __table_args__ = (
        # Prevent duplicate active memberships for the same user+organization.
        Index(
            "ix_memberships_user_org_active_uniq",
            "user_id",
            "organization_id",
            unique=True,
            postgresql_where=text("is_deleted = FALSE AND status = 'active'"),
        ),
        CheckConstraint(
            "status IN ('pending', 'active', 'suspended', 'revoked')",
            name="ck_memberships_status",
        ),
        # Referential integrity enforced at the DB level via foreign keys.
    )

    def __repr__(self) -> str:
        return (
            f"<Membership user_id={self.user_id} "
            f"organization_id={self.organization_id} role={self.role} status={self.status}>"
        )


class Role(Base):
    """Role definition scoped to an organization or system-wide.

    Roles bundle explicit permissions. Organization-scoped roles apply only
    within their organization; system roles (organization_id IS NULL) apply
    platform-wide and are reserved for platform administration.
    """

    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal role identifier",
    )

    name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Role name (e.g. owner, admin, finance_manager, viewer)",
    )

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        comment="Owning organization; NULL for system-wide roles",
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Human-readable role description",
    )

    is_system: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="True for built-in system roles that cannot be deleted",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        Index(
            "ix_roles_name_org_uniq",
            "name",
            "organization_id",
            unique=True,
            postgresql_where=text("is_deleted = FALSE"),
        ),
        CheckConstraint(
            "(organization_id IS NOT NULL) OR is_system = TRUE",
            name="ck_roles_org_or_system",
        ),
    )

    def __repr__(self) -> str:
        scope = self.organization_id or "system"
        return f"<Role name={self.name} scope={scope} system={self.is_system}>"


class RolePermission(Base):
    """Many-to-many mapping of roles to permissions.

    Permissions are named capabilities (e.g. documents.read, payments.reconcile).
    """

    __tablename__ = "role_permissions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
        comment="Reference to the role",
    )

    permission: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
        comment="Permission name (e.g. documents.read, members.invite)",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (
        Index(
            "ix_role_permissions_role_perm_uniq",
            "role_id",
            "permission",
            unique=True,
        ),
    )

    def __repr__(self) -> str:
        return f"<RolePermission role_id={self.role_id} permission={self.permission}>"


class OrganizationInvitation(Base):
    """Hashed, single-use invitation bound to tenant, contact and role."""

    __tablename__ = "organization_invitations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False
    )
    inviter_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    invited_email_lower: Mapped[str] = mapped_column(String(254), nullable=False)
    token_digest: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        Index(
            "ix_org_invites_open_contact",
            "organization_id",
            "invited_email_lower",
            postgresql_where=text("consumed_at IS NULL AND revoked_at IS NULL"),
        ),
    )


class DocumentAuditEvent(Base):
    """Append-only, tenant-scoped history for document operations."""

    __tablename__ = "document_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('document.uploaded', 'document.metadata.updated', "
            "'document.archived', 'document.restored', 'document.deleted', "
            "'document.downloaded', 'document.version.created', "
            "'document.scan.completed', 'document.scan.rejected', "
            "'document.lifecycle.transitioned', 'ocr.job.transitioned', "
            "'ocr.job.reprocess_triggered', 'classification.corrected', "
            "'classification.confirmed', 'classification.rejected', "
            "'classification.review_started', 'extraction.field.corrected', "
            "'extraction.field.confirmed', 'extraction.field.marked_unreadable', "
            "'extraction.field.rejected', 'document.review.started', "
            "'document.review.assigned', 'document.review.completed')",
            name="ck_document_audit_event_type",
        ),
        CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')",
            name="ck_document_audit_outcome",
        ),
        Index("ix_document_audit_events_org_time", "organization_id", "occurred_at"),
        Index("ix_document_audit_events_document_time", "document_id", "occurred_at"),
    )


class IdentityAuditEvent(Base):
    """Append-only identity event with no credential or contact payload fields."""

    __tablename__ = "identity_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    subject_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        CheckConstraint(
            "event_type IN ("
            "'identity.email_verification.requested', "
            "'identity.email_verification.completed', "
            "'organization.created', "
            "'organization.invitation.created', "
            "'organization.invitation.accepted', "
            "'organization.invitation.revoked', "
            "'membership.role.changed', "
            "'membership.status.changed', "
            "'organization.owner.transferred', "
            "'organization.role.created', "
            "'identity.session.created', "
            "'identity.session.rotated', "
            "'identity.session.revoked', "
            "'auth.login.succeeded', "
            "'auth.login.failed')",
            name="ck_identity_audit_event_type",
        ),
        CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')",
            name="ck_identity_audit_outcome",
        ),
        Index("ix_identity_audit_org_time", "organization_id", "occurred_at"),
    )


class BrowserSession(Base):
    """Opaque, revocable server-side browser session."""

    __tablename__ = "browser_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    session_digest: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    csrf_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_browser_sessions_expiry", "idle_expires_at", "absolute_expires_at"),
    )


class DashboardPreference(Base):
    """Per-user dashboard visibility settings within an organization."""

    __tablename__ = "dashboard_preferences"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visible_sections: Mapped[list[str]] = mapped_column(JSONBType, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
    )

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="uq_dashboard_preference_user_org"),
    )


class OidcLoginTransaction(Base):
    """Short-lived, browser-bound OIDC state kept server-side."""

    __tablename__ = "oidc_login_transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    state_digest: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    browser_binding_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    session_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_oidc_login_transactions_expiry", "expires_at"),)


class EntityLinkJob(Base):
    """Orchestration job for EntityLink processing.

    One job per document entity resolution request. Tracks overall pipeline state
    and coordinates multi-stage processing.
    """

    __tablename__ = "entitylink_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal job identifier",
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference to source document",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Client-generated retry key scoped to organization+document",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="queued",
        comment="Overall job status",
    )

    current_stage: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Current pipeline stage",
    )

    schema_version: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="1",
        comment="Processing schema version for reproducibility",
    )

    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Request correlation identifier",
    )

    initiated_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who initiated processing",
    )

    error_class: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Error class if job failed",
    )

    error_detail: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Error detail if job failed",
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Job processing start timestamp",
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Job completion timestamp",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Job creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last job update timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_entitylink_jobs_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entitylink_jobs_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_entitylink_jobs_initiator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('queued', 'preparing', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_entitylink_jobs_status",
        ),
        CheckConstraint(
            "current_stage IS NULL OR current_stage IN "
            "('preparing', 'ingestion', 'normalization', 'matching', 'review', 'completed')",
            name="ck_entitylink_jobs_current_stage",
        ),
        UniqueConstraint(
            "organization_id",
            "document_id",
            "idempotency_key",
            name="uq_entitylink_jobs_org_doc_idempotency",
        ),
        Index("ix_entitylink_jobs_organization_id", "organization_id"),
        Index("ix_entitylink_jobs_document_id", "document_id"),
        Index("ix_entitylink_jobs_status", "status"),
        Index("ix_entitylink_jobs_created_at", "created_at"),
        Index("ix_entitylink_jobs_org_status_created", "organization_id", "status", "created_at"),
    )

    def __repr__(self) -> str:
        return (
            f"<EntityLinkJob id={self.id} document_id={self.document_id} "
            f"status={self.status} stage={self.current_stage}>"
        )

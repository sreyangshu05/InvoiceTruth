"""EvidenceVault domain models.

P14-002 through P14-003 — Evidence Domain Model & Database Schema

STATUS: Implementation in progress.

Defines the complete evidence management and traceability domain:
- Evidence Records & References (central registry)
- Evidence Versions & Derivatives (versioning & derivatives)
- Evidence Relationships (provenance graph)
- Collections & Bundles (evidence grouping)
- Verification & Integrity (checksums, verification)
- Access Events (access monitoring)
- Audit Trail (append-only, tamper-evident)
- Audit Chain (cryptographic hash chain)
- Integrity Checkpoints (verification points)
- Retention Policies & Legal Holds (governance)
- Evidence Exports (export packages)

Key design principles:
1. DocumentHub owns original binary storage; EvidenceVault registers references
2. Original evidence never mutated; derivatives track parent
3. Full provenance: Source Module → EvidenceRecord → Version → Derivative → Relationship
4. Cryptographic integrity: SHA-256 for content, HMAC-SHA256 for audit chain
5. Append-only audit with cryptographic hash chain
6. Legal hold blocks deletion; retention evaluated at access
7. All exports include verifiable manifests
8. Tenant isolation via organization_id with RLS
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType

# =============================================================================
# ENUMS / CONSTANTS (as CheckConstraint values)
# =============================================================================

# EvidenceRecord.status: registered | available | processing | verified | restricted |
# under_legal_hold | archived | expired | quarantined | unavailable
# EvidenceRecord.evidence_type: document | extraction | transaction | communication | system_record
# | other
# EvidenceRecord.category: financial_document | procurement_record | delivery_evidence |
# payment_evidence | banking_record | identity_evidence | approval_record | investigation_record |
# communication_record | system_generated_record | other
# EvidenceRecord.source_module: documenthub | truthocr | entitylink | purchaseverify | deliveryproof
# | paymatch | discrepancyiq | workflowflow | external
# EvidenceVersion.version_type: original | revised | ocr_derivative | normalized_file | preview |
# redacted_copy | exported_copy | corrected_metadata
# EvidenceDerivative.derivative_type: ocr_text | normalized_json | preview_image | redacted_pdf |
# export_package | corrected_metadata | translation | summary
# EvidenceRelationship.relationship_type: supports | contradicts | references | derived_from |
# supersedes | corrects | related_to | approved_by | allocated_to | settles | partially_settles |
# contradicts
# EvidenceVerification.verification_type: integrity | source_identity | source_authorization |
# digital_signature | metadata_consistency | cross_document_consistency | independent_corroboration
# | human_verification
# EvidenceVerification.status: passed | failed | pending | requires_review
# EvidenceAccessEvent.access_type: view_metadata | view_document | download_document | add_evidence
# | create_relationship | review_evidence | verify_integrity | export_evidence | manage_retention |
# apply_legal_hold
# EvidenceAccessEvent.outcome: success | denied | failure
# AuditEvent.action: evidence_registered | evidence_updated | evidence_deleted | version_created |
# derivative_created | relationship_created | relationship_deleted | verification_performed |
# access_granted | access_denied | export_created | export_downloaded | legal_hold_applied |
# legal_hold_released | retention_policy_created | retention_policy_updated | disposal_authorized |
# checksum_calculated | checksum_mismatch | audit_chain_verified | checkpoint_created
# AuditEvent.outcome: success | denied | failure
# AuditEvent.actor_type: human_user | system_service | background_worker | external_integration |
# automated_engine
# AuditChain.chain_type: evidence_audit | access_audit | verification_audit | export_audit |
# governance_audit
# IntegrityCheckpoint.checkpoint_type: periodic | export | legal_hold | manual | external_anchor
# RetentionPolicy.evidence_category: financial_document | procurement_record | delivery_evidence |
# payment_evidence | banking_record | identity_evidence | approval_record | investigation_record |
# communication_record | system_generated_record | other
# LegalHold.status: active | released | expired | pending_approval
# EvidenceExport.status: pending | generating | completed | failed | expired
# EvidenceExport.export_type: zip_archive | pdf_report | csv_index | json_manifest |
# source_documents


# =============================================================================
# CORE EVIDENCE REGISTRY
# =============================================================================


class EvidenceRecord(Base):
    """Central evidence registry.

    Single source of truth for all evidence in the system.
    References original documents in DocumentHub but owns provenance, versions,
    derivatives, relationships, audit, and governance.
    """

    __tablename__ = "evidence_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal evidence identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    # Source identification
    source_module: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "documenthub | truthocr | entitylink | "
            "purchaseverify | deliveryproof | paymatch | "
            "discrepancyiq | workflowflow | external"
        ),
    )

    source_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "Type of source entity (e.g., document, extraction, transaction, payment_obligation)"
        ),
    )

    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="ID of the source entity in its module",
    )

    # DocumentHub reference (original binary storage)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Reference to original document in DocumentHub",
    )

    # Evidence classification
    evidence_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="document",
        comment="document | extraction | transaction | communication | system_record | other",
    )

    category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "financial_document | procurement_record | "
            "delivery_evidence | payment_evidence | "
            "banking_record | identity_evidence | "
            "approval_record | investigation_record | "
            "communication_record | "
            "system_generated_record | other"
        ),
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="registered",
        comment=(
            "registered | available | processing | "
            "verified | restricted | under_legal_hold | "
            "archived | expired | quarantined | "
            "unavailable"
        ),
    )

    # Metadata
    title: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Financial context
    financial_period: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="e.g., 2024-Q1, 2024-01",
    )

    related_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Related financial transaction (payment, invoice, etc.)",
    )

    related_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Related entity type (invoice, payment_obligation, shipment, etc.)",
    )

    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Registration
    registered_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    # Version tracking
    current_version_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
        comment="Current version number",
    )

    # Soft delete
    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_evidence_records_document",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["registered_by_user_id"],
            ["users.id"],
            name="fk_evidence_records_registrar",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "status IN "
                "('registered','available','processing','veri"
                "fied','restricted','under_legal_hold','archi"
                "ved','expired','quarantined','unavailable')"
            ),
            name="ck_evidence_records_status",
        ),
        CheckConstraint(
            (
                "source_module IN "
                "('documenthub','truthocr','entitylink','purc"
                "haseverify','deliveryproof','paymatch','disc"
                "repancyiq','workflowflow','external')"
            ),
            name="ck_evidence_records_source_module",
        ),
        CheckConstraint(
            (
                "evidence_type IN "
                "('document','extraction','transaction','comm"
                "unication','system_record','other')"
            ),
            name="ck_evidence_records_evidence_type",
        ),
        CheckConstraint(
            (
                "category IN "
                "('financial_document','procurement_record','"
                "delivery_evidence','payment_evidence','banki"
                "ng_record','identity_evidence','approval_rec"
                "ord','investigation_record','communication_r"
                "ecord','system_generated_record','other')"
            ),
            name="ck_evidence_records_category",
        ),
        CheckConstraint(
            "current_version_number >= 1",
            name="ck_evidence_records_version_positive",
        ),
        Index("ix_evidence_records_org_id", "organization_id"),
        Index(
            "ix_evidence_records_source", "source_module", "source_entity_type", "source_entity_id"
        ),
        Index("ix_evidence_records_document_id", "document_id"),
        Index("ix_evidence_records_status", "status"),
        Index("ix_evidence_records_category", "category"),
        Index("ix_evidence_records_financial_period", "financial_period"),
        Index("ix_evidence_records_related_entity", "related_entity_type", "related_entity_id"),
        Index("ix_evidence_records_registered_at", "registered_at"),
        Index("ix_evidence_records_org_status", "organization_id", "status"),
        {"comment": "Central evidence registry - single source of truth for all evidence"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceRecord id={self.id} source="
            f"{self.source_module} type={self.evidence_type}"
            f" status={self.status}>"
        )


class EvidenceReference(Base):
    """Additional references to source modules.

    Allows multiple modules to reference the same evidence record.
    """

    __tablename__ = "evidencevault_references"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    source_module: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Module that created this reference",
    )

    source_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reference_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Module-specific reference key",
    )

    reference_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Module-specific metadata",
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidencevault_references_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_evidencevault_references_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "evidence_record_id",
            "source_module",
            "source_entity_type",
            "source_entity_id",
            name="uq_evidencevault_references_record_module_entity",
        ),
        Index("ix_evidencevault_references_record_id", "evidence_record_id"),
        Index(
            "ix_evidencevault_references_source",
            "source_module",
            "source_entity_type",
            "source_entity_id",
        ),
        {"comment": "Additional references to evidence from source modules"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceReference record_id="
            f"{self.evidence_record_id} module="
            f"{self.source_module} entity="
            f"{self.source_entity_type}:"
            f"{self.source_entity_id}>"
        )


# =============================================================================
# EVIDENCE VERSIONING & DERIVATIVES
# =============================================================================


class EvidenceVersion(Base):
    """Version history for evidence records.

    Original evidence never modified; new versions track changes.
    """

    __tablename__ = "evidence_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    version_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        comment="Sequential version number (1 = original)",
    )

    version_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="original",
        comment=(
            "original | revised | ocr_derivative | "
            "normalized_file | preview | redacted_copy | "
            "exported_copy | corrected_metadata"
        ),
    )

    # DocumentHub reference for this version's binary
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="DocumentHub document for this version",
    )

    # Parent version (for derivative chain)
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Parent version this was derived from",
    )

    # Content integrity
    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 checksum of this version's content",
    )

    # Change metadata
    change_summary: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Human-readable description of changes",
    )

    change_reason: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="Reason for creating this version",
    )

    # Metadata
    file_size_bytes: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    mime_type: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    registered_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidence_versions_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_evidence_versions_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["parent_version_id"],
            ["evidence_versions.id"],
            name="fk_evidence_versions_parent",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["registered_by_user_id"],
            ["users.id"],
            name="fk_evidence_versions_registrar",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "version_type IN "
                "('original','revised','ocr_derivative','norm"
                "alized_file','preview','redacted_copy','expo"
                "rted_copy','corrected_metadata')"
            ),
            name="ck_evidence_versions_version_type",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_evidence_versions_version_positive",
        ),
        UniqueConstraint(
            "evidence_record_id",
            "version_number",
            name="uq_evidence_versions_record_number",
        ),
        Index("ix_evidence_versions_record_id", "evidence_record_id"),
        Index("ix_evidence_versions_document_id", "document_id"),
        Index("ix_evidence_versions_parent_id", "parent_version_id"),
        Index("ix_evidence_versions_type", "version_type"),
        Index("ix_evidence_versions_checksum", "checksum_sha256"),
        {"comment": "Evidence version history - originals and derivatives"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceVersion id={self.id} record_id="
            f"{self.evidence_record_id} v="
            f"{self.version_number} type={self.version_type}"
            f">"
        )


class EvidenceDerivative(Base):
    """Derivative tracking for evidence.

    Explicitly tracks transformations from parent versions.
    """

    __tablename__ = "evidence_derivatives"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    parent_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Parent version this was derived from",
    )

    derivative_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "ocr_text | normalized_json | preview_image | "
            "redacted_pdf | export_package | "
            "corrected_metadata | translation | summary"
        ),
    )

    # DocumentHub reference for derivative binary
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Transformation metadata
    transformation_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Transformation parameters, tool versions, parameters",
    )

    # Content integrity
    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidence_derivatives_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["parent_version_id"],
            ["evidence_versions.id"],
            name="fk_evidence_derivatives_parent",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_evidence_derivatives_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_evidence_derivatives_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "derivative_type IN "
                "('ocr_text','normalized_json','preview_image"
                "','redacted_pdf','export_package','corrected"
                "_metadata','translation','summary')"
            ),
            name="ck_evidence_derivatives_derivative_type",
        ),
        Index("ix_evidence_derivatives_record_id", "evidence_record_id"),
        Index("ix_evidence_derivatives_parent_version_id", "parent_version_id"),
        Index("ix_evidence_derivatives_type", "derivative_type"),
        {"comment": "Evidence derivatives - explicit transformation tracking"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceDerivative id={self.id} record_id="
            f"{self.evidence_record_id} type="
            f"{self.derivative_type}>"
        )


# =============================================================================
# EVIDENCE RELATIONSHIPS (PROVENANCE GRAPH)
# =============================================================================


class EvidenceRelationship(Base):
    """Relationships between evidence records.

    Builds the provenance graph connecting evidence across modules.
    """

    __tablename__ = "evidence_relationships"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    source_evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source evidence in the relationship",
    )

    target_evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Target evidence in the relationship",
    )

    relationship_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "supports | contradicts | references | "
            "derived_from | supersedes | corrects | "
            "related_to | approved_by | allocated_to | "
            "settles | partially_settles"
        ),
    )

    # Relationship metadata
    relationship_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Relationship-specific metadata (e.g., confidence, amount, date)",
    )

    confidence: Mapped[float | None] = mapped_column(
        sa.Float(),
        nullable=True,
        comment="Confidence score 0.0-1.0",
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_relationships_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["source_evidence_id"],
            ["evidence_records.id"],
            name="fk_evidence_relationships_source",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["target_evidence_id"],
            ["evidence_records.id"],
            name="fk_evidence_relationships_target",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_evidence_relationships_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "relationship_type IN "
                "('supports','contradicts','references','deri"
                "ved_from','supersedes','corrects','related_t"
                "o','approved_by','allocated_to','settles','p"
                "artially_settles')"
            ),
            name="ck_evidence_relationships_type",
        ),
        CheckConstraint(
            "source_evidence_id != target_evidence_id",
            name="ck_evidence_relationships_no_self",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_evidence_relationships_confidence_range",
        ),
        UniqueConstraint(
            "source_evidence_id",
            "target_evidence_id",
            "relationship_type",
            name="uq_evidence_relationships_source_target_type",
        ),
        Index("ix_evidence_relationships_org_id", "organization_id"),
        Index("ix_evidence_relationships_source", "source_evidence_id"),
        Index("ix_evidence_relationships_target", "target_evidence_id"),
        Index("ix_evidence_relationships_type", "relationship_type"),
        {"comment": "Evidence relationships - provenance graph"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceRelationship "
            f"{self.source_evidence_id} -> "
            f"{self.target_evidence_id} ("
            f"{self.relationship_type})>"
        )


# =============================================================================
# COLLECTIONS & BUNDLES
# =============================================================================


class EvidenceCollection(Base):
    """User-created evidence collections.

    Allows grouping evidence for investigations, disputes, audits.
    """

    __tablename__ = "evidence_collections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Collection type
    collection_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="manual",
        comment="manual | investigation | dispute | audit | export | legal_hold",
    )

    # Metadata
    collection_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_collections_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_evidence_collections_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "collection_type IN ('manual','investigation','dispute','audit','export','legal_hold')",
            name="ck_evidence_collections_type",
        ),
        Index("ix_evidence_collections_org_id", "organization_id"),
        Index("ix_evidence_collections_type", "collection_type"),
        Index("ix_evidence_collections_created_at", "created_at"),
        {"comment": "Evidence collections - user-defined evidence groupings"},
    )

    def __repr__(self) -> str:
        return f"<EvidenceCollection id={self.id} name={self.name} type={self.collection_type}>"


class EvidenceCollectionItem(Base):
    """Evidence items in a collection.

    References evidence records without duplicating them.
    """

    __tablename__ = "evidence_collection_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    collection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Optional specific version
    evidence_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # User annotation
    annotation: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Display order
    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    added_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_id"],
            ["evidence_collections.id"],
            name="fk_evidence_collection_items_collection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidence_collection_items_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_version_id"],
            ["evidence_versions.id"],
            name="fk_evidence_collection_items_version",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["added_by_user_id"],
            ["users.id"],
            name="fk_evidence_collection_items_adder",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "collection_id",
            "evidence_record_id",
            name="uq_evidence_collection_items_collection_record",
        ),
        Index("ix_evidence_collection_items_collection_id", "collection_id"),
        Index("ix_evidence_collection_items_record_id", "evidence_record_id"),
        {"comment": "Evidence items in collections - references not copies"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceCollectionItem collection_id="
            f"{self.collection_id} record_id="
            f"{self.evidence_record_id}>"
        )


class EvidenceBundle(Base):
    """Evidence bundles for investigations, disputes, exports.

    Immutable snapshots of evidence for a specific purpose.
    """

    __tablename__ = "evidence_bundles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    bundle_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="investigation",
        comment="investigation | dispute | audit | export | legal_hold | compliance_review",
    )

    # Bundle metadata
    bundle_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Export reference if created from export
    export_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_bundles_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["export_id"],
            ["evidence_exports.id"],
            name="fk_evidence_bundles_export",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_evidence_bundles_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "bundle_type IN "
                "('investigation','dispute','audit','export',"
                "'legal_hold','compliance_review')"
            ),
            name="ck_evidence_bundles_type",
        ),
        Index("ix_evidence_bundles_org_id", "organization_id"),
        Index("ix_evidence_bundles_type", "bundle_type"),
        Index("ix_evidence_bundles_created_at", "created_at"),
        {"comment": "Evidence bundles - immutable snapshots for specific purposes"},
    )

    def __repr__(self) -> str:
        return f"<EvidenceBundle id={self.id} name={self.name} type={self.bundle_type}>"


class EvidenceBundleItem(Base):
    """Items in an evidence bundle.

    References specific versions at bundle creation time.
    """

    __tablename__ = "evidence_bundle_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    bundle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Specific version at time of bundle creation
    evidence_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Role in bundle
    role: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="evidence",
        comment="evidence | supporting | contradictory | reference | decision",
    )

    annotation: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    added_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["bundle_id"],
            ["evidence_bundles.id"],
            name="fk_evidence_bundle_items_bundle",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidence_bundle_items_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_version_id"],
            ["evidence_versions.id"],
            name="fk_evidence_bundle_items_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["added_by_user_id"],
            ["users.id"],
            name="fk_evidence_bundle_items_adder",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "role IN ('evidence','supporting','contradictory','reference','decision')",
            name="ck_evidence_bundle_items_role",
        ),
        UniqueConstraint(
            "bundle_id",
            "evidence_record_id",
            "evidence_version_id",
            name="uq_evidence_bundle_items_bundle_record_version",
        ),
        Index("ix_evidence_bundle_items_bundle_id", "bundle_id"),
        Index("ix_evidence_bundle_items_record_id", "evidence_record_id"),
        {"comment": "Evidence bundle items - versioned references at bundle creation"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceBundleItem bundle_id={self.bundle_id}"
            f" record_id={self.evidence_record_id} role="
            f"{self.role}>"
        )


# =============================================================================
# VERIFICATION & INTEGRITY
# =============================================================================


class EvidenceVerification(Base):
    """Integrity verification records.

    Records all integrity checks performed on evidence.
    """

    __tablename__ = "evidence_verifications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    verification_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "integrity | source_identity | "
            "source_authorization | digital_signature | "
            "metadata_consistency | "
            "cross_document_consistency | "
            "independent_corroboration | "
            "human_verification"
        ),
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="passed | failed | pending | requires_review",
    )

    # Verification details
    checksum_sha256: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Calculated checksum for integrity verification",
    )

    expected_checksum_sha256: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Expected checksum from source",
    )

    # Verification details
    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Verification-specific details (e.g., signature validation results)",
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="NULL for automated verifications",
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_verifications_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidence_verifications_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_version_id"],
            ["evidence_versions.id"],
            name="fk_evidence_verifications_version",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_evidence_verifications_verifier",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "verification_type IN "
                "('integrity','source_identity','source_autho"
                "rization','digital_signature','metadata_cons"
                "istency','cross_document_consistency','indep"
                "endent_corroboration','human_verification')"
            ),
            name="ck_evidence_verifications_type",
        ),
        CheckConstraint(
            "status IN ('passed','failed','pending','requires_review')",
            name="ck_evidence_verifications_status",
        ),
        Index("ix_evidence_verifications_org_id", "organization_id"),
        Index("ix_evidence_verifications_record_id", "evidence_record_id"),
        Index("ix_evidence_verifications_version_id", "evidence_version_id"),
        Index("ix_evidence_verifications_type", "verification_type"),
        Index("ix_evidence_verifications_status", "status"),
        Index("ix_evidence_verifications_verified_at", "verified_at"),
        {"comment": "Evidence integrity verification records"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceVerification id={self.id} record_id="
            f"{self.evidence_record_id} type="
            f"{self.verification_type} status={self.status}>"
        )


class EvidenceAccessEvent(Base):
    """Evidence access monitoring.

    Records all access attempts to evidence for security monitoring.
    """

    __tablename__ = "evidence_access_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    access_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "view_metadata | view_document | "
            "download_document | add_evidence | "
            "create_relationship | review_evidence | "
            "verify_integrity | export_evidence | "
            "manage_retention | apply_legal_hold"
        ),
    )

    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
    )

    # Context
    correlation_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True,
    )

    user_agent: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    # Error details for failures
    error_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_access_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidence_access_events_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_evidence_access_events_actor",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "access_type IN "
                "('view_metadata','view_document','download_d"
                "ocument','add_evidence','create_relationship"
                "','review_evidence','verify_integrity','expo"
                "rt_evidence','manage_retention','apply_legal"
                "_hold')"
            ),
            name="ck_evidence_access_events_type",
        ),
        CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_evidence_access_outcome",
        ),
        Index("ix_evidence_access_org_id", "organization_id"),
        Index("ix_evidence_access_record_id", "evidence_record_id"),
        Index("ix_evidence_access_actor_id", "actor_user_id"),
        Index("ix_evidence_access_type", "access_type"),
        Index("ix_evidence_access_outcome", "outcome"),
        Index("ix_evidence_access_occurred_at", "occurred_at"),
        {"comment": "Evidence access monitoring - security and compliance"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceAccessEvent id={self.id} record_id="
            f"{self.evidence_record_id} type="
            f"{self.access_type} outcome={self.outcome}>"
        )


# =============================================================================
# AUDIT TRAIL & TAMPER EVIDENCE
# =============================================================================


class AuditEvent(Base):
    """Centralized audit event for critical operations.

    Append-only events from all modules for tamper-evident history.
    """

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Actor
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    actor_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="human_user",
        comment=(
            "human_user | system_service | "
            "background_worker | external_integration | "
            "automated_engine"
        ),
    )

    # Action
    action: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment=(
            "evidence_registered | evidence_updated | "
            "evidence_deleted | version_created | "
            "derivative_created | relationship_created | "
            "relationship_deleted | "
            "verification_performed | access_granted | "
            "access_denied | export_created | "
            "export_downloaded | legal_hold_applied | "
            "legal_hold_released | "
            "retention_policy_created | "
            "retention_policy_updated | "
            "disposal_authorized | checksum_calculated | "
            "checksum_mismatch | audit_chain_verified | "
            "checkpoint_created"
        ),
    )

    # Resource
    resource_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "evidence_record | evidence_version | "
            "evidence_derivative | evidence_relationship "
            "| evidence_collection | evidence_bundle | "
            "evidence_verification | evidence_export | "
            "legal_hold | retention_policy | audit_chain "
            "| integrity_checkpoint"
        ),
    )

    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Outcome
    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
    )

    # Context
    correlation_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    source_module: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="evidencevault",
        comment=(
            "evidencevault | documenthub | truthocr | "
            "entitylink | purchaseverify | deliveryproof "
            "| paymatch | discrepancyiq | workflowflow | "
            "external"
        ),
    )

    # Before/after state
    previous_values: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    new_values: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Reason code (safe, structured)
    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Timestamp
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_audit_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_audit_events_actor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_audit_events_outcome",
        ),
        CheckConstraint(
            (
                "actor_type IN "
                "('human_user','system_service','background_w"
                "orker','external_integration','automated_eng"
                "ine')"
            ),
            name="ck_audit_events_actor_type",
        ),
        Index("ix_audit_events_org_id", "organization_id"),
        Index("ix_audit_events_resource", "resource_type", "resource_id"),
        Index("ix_audit_events_actor_id", "actor_user_id"),
        Index("ix_audit_events_action", "action"),
        Index("ix_audit_events_correlation_id", "correlation_id"),
        Index("ix_audit_events_source_module", "source_module"),
        Index("ix_audit_events_occurred_at", "occurred_at"),
        {"comment": "Centralized audit events - append-only tamper-evident trail"},
    )

    def __repr__(self) -> str:
        return (
            f"<AuditEvent id={self.id} action={self.action} "
            f"resource={self.resource_type}:"
            f"{self.resource_id} outcome={self.outcome}>"
        )


class AuditChain(Base):
    """Cryptographic hash chain for audit events.

    Each event links to previous via hash for tamper evidence.
    """

    __tablename__ = "audit_chain"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Chain identification
    chain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Identifies the audit chain",
    )

    # Event reference
    audit_event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        unique=True,
        comment="Reference to the audit event",
    )

    # Sequence in chain
    sequence_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        comment="Sequence number in chain",
    )

    # Hash chain
    previous_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="SHA-256 hash of previous event in chain",
    )

    current_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hash of this event (canonical serialization + previous_hash)",
    )

    # Chain metadata
    chain_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="evidence_audit",
        comment=(
            "evidence_audit | access_audit | verification_audit | export_audit | governance_audit"
        ),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_audit_chain_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["audit_event_id"],
            ["audit_events.id"],
            name="fk_audit_chain_event",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "chain_type IN "
                "('evidence_audit','access_audit','verificati"
                "on_audit','export_audit','governance_audit')"
            ),
            name="ck_audit_chain_type",
        ),
        CheckConstraint(
            "sequence_number >= 1",
            name="ck_audit_chain_sequence_positive",
        ),
        UniqueConstraint(
            "chain_id",
            "sequence_number",
            name="uq_audit_chain_chain_sequence",
        ),
        Index("ix_audit_chain_org_id", "organization_id"),
        Index("ix_audit_chain_chain_id", "chain_id"),
        Index("ix_audit_chain_event_id", "audit_event_id"),
        Index("ix_audit_chain_hash", "current_hash"),
        {"comment": "Cryptographic audit hash chain - tamper-evident audit trail"},
    )

    def __repr__(self) -> str:
        return f"<AuditChain id={self.id} chain_id={self.chain_id} seq={self.sequence_number}>"


class IntegrityCheckpoint(Base):
    """Periodic integrity checkpoints for audit chain.

    Allows independent verification of audit chain integrity.
    """

    __tablename__ = "integrity_checkpoints"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    chain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Checkpoint details
    checkpoint_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hash of audit chain up to this point",
    )

    # Reference to last event in checkpoint
    last_event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    last_sequence_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    # Checkpoint metadata
    checkpoint_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="periodic",
        comment="periodic | export | legal_hold | manual | external_anchor",
    )

    # External anchoring (optional)
    external_reference: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="External anchor reference (e.g., blockchain txid, timestamp authority)",
    )

    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_integrity_checkpoints_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["chain_id", "last_sequence_number"],
            ["audit_chain.chain_id", "audit_chain.sequence_number"],
            name="fk_integrity_checkpoints_chain",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_integrity_checkpoints_verifier",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "checkpoint_type IN ('periodic','export','legal_hold','manual','external_anchor')",
            name="ck_integrity_checkpoints_type",
        ),
        Index("ix_integrity_checkpoints_org_id", "organization_id"),
        Index("ix_integrity_checkpoints_chain_id", "chain_id"),
        Index("ix_integrity_checkpoints_created_at", "created_at"),
        {"comment": "Integrity checkpoints - periodic audit chain verification points"},
    )

    def __repr__(self) -> str:
        return (
            f"<IntegrityCheckpoint id={self.id} chain_id="
            f"{self.chain_id} type={self.checkpoint_type}>"
        )


# =============================================================================
# GOVERNANCE: RETENTION & LEGAL HOLD
# =============================================================================


class RetentionPolicy(Base):
    """Configurable evidence retention policies.

    Organization-level policies per evidence category.
    """

    __tablename__ = "retention_policies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Policy scope
    evidence_category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "financial_document | procurement_record | "
            "delivery_evidence | payment_evidence | "
            "banking_record | identity_evidence | "
            "approval_record | investigation_record | "
            "communication_record | "
            "system_generated_record | other"
        ),
    )

    # Retention period in days
    retention_days: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        comment="Retention period in days",
    )

    # Legal hold exemption
    legal_hold_exempt: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Legacy compatibility flag; active legal holds always take precedence",
    )

    # Policy metadata
    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Applicability
    applies_to_all_sources: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
        comment="Whether policy applies to all source modules",
    )

    source_modules: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Specific modules if not all",
    )

    # Versioning
    version_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    previous_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_retention_policies_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["previous_version_id"],
            ["retention_policies.id"],
            name="fk_retention_policies_previous",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_retention_policies_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "evidence_category IN "
                "('financial_document','procurement_record','"
                "delivery_evidence','payment_evidence','banki"
                "ng_record','identity_evidence','approval_rec"
                "ord','investigation_record','communication_r"
                "ecord','system_generated_record','other')"
            ),
            name="ck_retention_policies_category",
        ),
        CheckConstraint(
            "retention_days >= 1",
            name="ck_retention_policies_days_positive",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_retention_policies_version_positive",
        ),
        UniqueConstraint(
            "organization_id",
            "evidence_category",
            "version_number",
            name="uq_retention_policies_org_category_version",
        ),
        Index("ix_retention_policies_org_id", "organization_id"),
        Index("ix_retention_policies_category", "evidence_category"),
        Index("ix_retention_policies_active", "is_active"),
        {"comment": "Evidence retention policies - configurable per category"},
    )

    def __repr__(self) -> str:
        return (
            f"<RetentionPolicy id={self.id} category="
            f"{self.evidence_category} days="
            f"{self.retention_days}>"
        )


class LegalHold(Base):
    """Legal hold / preservation orders.

    Prevents deletion/alteration of evidence during disputes.
    """

    __tablename__ = "legal_holds"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Legal reason for hold",
    )

    # Scope definition (JSON for flexibility)
    scope_definition: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Scope: evidence_ids, categories, date_ranges, entities, modules",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_approval",
        comment="pending_approval | active | released | expired | rejected",
    )

    # Authorization
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Time bounds
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Approval timestamp
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Release
    released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    released_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Metadata
    hold_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_legal_holds_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_legal_holds_requester",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_legal_holds_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["released_by_user_id"],
            ["users.id"],
            name="fk_legal_holds_releaser",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('pending_approval','active','released','expired','rejected')",
            name="ck_legal_holds_status",
        ),
        CheckConstraint(
            "starts_at <= ends_at OR ends_at IS NULL",
            name="ck_legal_holds_time_bounds",
        ),
        Index("ix_legal_holds_org_id", "organization_id"),
        Index("ix_legal_holds_status", "status"),
        Index("ix_legal_holds_requested_by", "requested_by_user_id"),
        Index("ix_legal_holds_time_range", "starts_at", "ends_at"),
        {"comment": "Legal holds - evidence preservation orders"},
    )

    def __repr__(self) -> str:
        return f"<LegalHold id={self.id} name={self.name} status={self.status}>"


# =============================================================================
# EXPORTS
# =============================================================================


class EvidenceExport(Base):
    """Evidence export packages.

    Secure exports with verifiable manifests.
    """

    __tablename__ = "evidence_exports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    export_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="zip_archive",
        comment="zip_archive | pdf_report | csv_index | json_manifest | source_documents",
    )

    # Scope definition (what to export)
    scope_definition: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Scope: evidence_ids, bundles, collections, date_ranges, categories",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="pending | generating | completed | failed | expired",
    )

    # Output
    manifest_checksum: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="SHA-256 of export manifest",
    )

    storage_key: Mapped[str | None] = mapped_column(
        String(1024),
        nullable=True,
        comment="Object storage key for export package",
    )

    storage_bucket: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    file_size_bytes: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Timing
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    generated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Error details
    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_exports_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_evidence_exports_requester",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "export_type IN "
                "('zip_archive','pdf_report','csv_index','jso"
                "n_manifest','source_documents')"
            ),
            name="ck_evidence_exports_type",
        ),
        CheckConstraint(
            "status IN ('pending','generating','completed','failed','expired')",
            name="ck_evidence_exports_status",
        ),
        Index("ix_evidence_exports_org_id", "organization_id"),
        Index("ix_evidence_exports_status", "status"),
        Index("ix_evidence_exports_requested_by", "requested_by_user_id"),
        Index("ix_evidence_exports_created_at", "created_at"),
        {"comment": "Evidence export packages - secure, verifiable exports"},
    )

    def __repr__(self) -> str:
        return f"<EvidenceExport id={self.id} type={self.export_type} status={self.status}>"


class EvidenceExportItem(Base):
    """Individual items in an evidence export.

    Each item references specific evidence version with checksum.
    """

    __tablename__ = "evidence_export_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    export_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Manifest position
    manifest_sequence: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    # Integrity
    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 of this item in export",
    )

    # Export metadata
    manifest_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Item-specific export metadata",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["export_id"],
            ["evidence_exports.id"],
            name="fk_evidence_export_items_export",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_record_id"],
            ["evidence_records.id"],
            name="fk_evidence_export_items_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["evidence_version_id"],
            ["evidence_versions.id"],
            name="fk_evidence_export_items_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "manifest_sequence >= 1",
            name="ck_evidence_export_items_sequence_positive",
        ),
        UniqueConstraint(
            "export_id",
            "evidence_record_id",
            "evidence_version_id",
            name="uq_evidence_export_items_export_record_version",
        ),
        Index("ix_evidence_export_items_export_id", "export_id"),
        Index("ix_evidence_export_items_record_id", "evidence_record_id"),
        Index("ix_evidence_export_items_sequence", "manifest_sequence"),
        {"comment": "Evidence export items - individual items with checksums"},
    )

    def __repr__(self) -> str:
        return (
            f"<EvidenceExportItem export_id={self.export_id}"
            f" record_id={self.evidence_record_id} seq="
            f"{self.manifest_sequence}>"
        )

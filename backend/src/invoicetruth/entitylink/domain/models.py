"""EntityLink domain models.

P08-002 through P08-005 — Entity Domain Model, Database Schema & Lifecycle

STATUS: Implemented against the existing InvoiceTruth foundation.

Defines the complete entity resolution domain:
- Entity (master business entity record)
- EntityRole (supplier, customer, both roles)
- EntityAlias (trading names, former names, brand names)
- EntityIdentifier (tax IDs, registration numbers, external refs)
- EntityAddress (billing, shipping, registered, branch addresses)
- EntityContact (phone, email, contact persons)
- EntityRelationship (supplier/customer, parent/subsidiary, branch)
- IdentityCandidate (extracted from TruthOCR)
- MatchCandidate (proposed entity matches)
- MatchDecision (confirmed, rejected, uncertain)
- MergeHistory / SplitHistory (auditable merge/split operations)
- EntityAuditEvent (immutable audit trail)
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType


class Entity(Base):
    """Master business entity record.

    Represents a single real-world business entity that may act as a supplier,
    customer, or both. Does NOT assume that similar names or shared addresses
    indicate the same entity — matches require explicit confirmation.
    """

    __tablename__ = "entities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal entity identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    # Core identity
    legal_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Legal registered name of the entity",
    )

    normalized_legal_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Normalized legal name for matching (uppercase, no punctuation)",
    )

    # Entity status and lifecycle
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="draft",
        comment=(
            "draft | active | inactive | "
            "pending_verification | under_review | "
            "restricted | archived"
        ),
    )

    verification_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="unverified",
        comment="unverified | partially_verified | verified | disputed",
    )

    # Metadata
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who created this entity",
    )

    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="User who verified this entity",
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Verification timestamp",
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
        comment="Entity creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last entity update timestamp",
    )

    # Quality metrics
    data_quality_score: Mapped[float | None] = mapped_column(
        nullable=True,
        comment="Data completeness/quality score (0.0-1.0)",
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Internal notes about this entity",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entities_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_entities_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_entities_verifier",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "status IN ('draft', 'active', 'inactive', "
                "'pending_verification', 'under_review', "
                "'restricted', 'archived')"
            ),
            name="ck_entities_status",
        ),
        CheckConstraint(
            "verification_status IN ('unverified', 'partially_verified', 'verified', 'disputed')",
            name="ck_entities_verification_status",
        ),
        Index("ix_entities_organization_id", "organization_id"),
        Index("ix_entities_normalized_legal_name", "organization_id", "normalized_legal_name"),
        Index("ix_entities_status", "status"),
        Index("ix_entities_verification_status", "verification_status"),
    )

    def __repr__(self) -> str:
        return f"<Entity id={self.id} name={self.legal_name} status={self.status}>"


class EntityRole(Base):
    """Business role assignment for an entity within the organization.

    An entity can be a supplier, customer, or both. Roles are explicit
    assignments, not inferred from document direction.
    """

    __tablename__ = "entity_roles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal role assignment identifier",
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference to the entity",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Tenant organization",
    )

    role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="supplier | customer | both",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | inactive | suspended",
    )

    # Role-specific metadata
    supplier_since: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the entity became a supplier",
    )

    customer_since: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the entity became a customer",
    )

    # Financial limits/terms (optional)
    credit_limit: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Credit limit as decimal string",
    )

    payment_terms: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Default payment terms (e.g., Net 30)",
    )

    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who assigned this role",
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_roles_entity",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_roles_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_entity_roles_assigner",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "role IN ('supplier', 'customer', 'both')",
            name="ck_entity_roles_role",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'suspended')",
            name="ck_entity_roles_status",
        ),
        Index(
            "uq_entity_roles_entity_org_role",
            "entity_id",
            "organization_id",
            "role",
            unique=True,
            postgresql_where=text("is_deleted = FALSE"),
        ),
        Index("ix_entity_roles_entity_id", "entity_id"),
        Index("ix_entity_roles_organization_id", "organization_id"),
        Index("ix_entity_roles_role", "role"),
    )

    def __repr__(self) -> str:
        return f"<EntityRole entity_id={self.entity_id} role={self.role}>"


class EntityAlias(Base):
    """Trading names, former names, brand names, and common abbreviations.

    Each alias has a source and confirmation status. Unverified OCR variations
    are NOT automatically promoted to permanent aliases.
    """

    __tablename__ = "entity_aliases"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference to the entity",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    alias: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Alternative name (trading name, former name, brand, abbreviation)",
    )

    normalized_alias: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Normalized alias for matching",
    )

    alias_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="trading_name",
        comment=(
            "trading_name | former_name | brand_name | "
            "abbreviation | transliteration | "
            "ocr_variation | user_confirmed"
        ),
    )

    source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "Source of this alias (manual, truthocr_extraction, external_import, user_confirmed)"
        ),
    )

    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Document that provided this alias (if from TruthOCR)",
    )

    source_extraction_revision: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Extraction revision when this alias was captured",
    )

    confirmation_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="unconfirmed",
        comment="unconfirmed | confirmed | rejected",
    )

    confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_aliases_entity",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_aliases_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_entity_aliases_confirmer",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "alias_type IN ('trading_name', "
                "'former_name', 'brand_name', 'abbreviation', "
                "'transliteration', 'ocr_variation', "
                "'user_confirmed')"
            ),
            name="ck_entity_aliases_alias_type",
        ),
        CheckConstraint(
            "confirmation_status IN ('unconfirmed', 'confirmed', 'rejected')",
            name="ck_entity_aliases_confirmation_status",
        ),
        Index("ix_entity_aliases_entity_id", "entity_id"),
        Index("ix_entity_aliases_normalized_alias", "organization_id", "normalized_alias"),
        Index("ix_entity_aliases_alias_type", "alias_type"),
        Index("ix_entity_aliases_confirmation_status", "confirmation_status"),
    )

    def __repr__(self) -> str:
        return f"<EntityAlias entity_id={self.entity_id} alias={self.alias} type={self.alias_type}>"


class EntityIdentifier(Base):
    """Business identifiers: tax IDs, registration numbers, external system IDs.

    Supports configurable identifier types with format validation per jurisdiction.
    Format validation and authoritative verification are SEPARATE concepts.
    """

    __tablename__ = "entity_identifiers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    identifier_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "gstin | pan | cin | vat | "
            "company_registration | ein | siren | kvk | "
            "bizfile | external_system_id | custom"
        ),
    )

    identifier_value: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Raw identifier value as provided",
    )

    normalized_value: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Normalized identifier (uppercase, no separators)",
    )

    jurisdiction: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
        comment="ISO 3166-1 alpha-2 country code",
    )

    # Verification status (SEPARATE from format validity)
    format_valid: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="Format validation passed (structure only)",
    )

    verification_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="unverified",
        comment="unverified | format_valid | verified | invalid | expired",
    )

    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    verification_source: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Source of verification (manual, government_registry, external_service)",
    )

    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="Primary identifier for this type/jurisdiction",
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Expiry date if applicable",
    )

    source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="manual | truthocr_extraction | external_import | user_confirmed",
    )

    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    source_extraction_revision: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_identifiers_entity",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_identifiers_organization",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "verification_status IN ('unverified', "
                "'format_valid', 'verified', 'invalid', "
                "'expired')"
            ),
            name="ck_entity_identifiers_verification_status",
        ),
        Index(
            "uq_entity_identifiers_entity_type_jurisdiction_value",
            "entity_id",
            "identifier_type",
            "jurisdiction",
            "normalized_value",
            unique=True,
            postgresql_where=text("is_deleted = FALSE"),
        ),
        Index("ix_entity_identifiers_entity_id", "entity_id"),
        Index("ix_entity_identifiers_normalized_value", "organization_id", "normalized_value"),
        Index("ix_entity_identifiers_identifier_type", "identifier_type"),
        Index("ix_entity_identifiers_verification_status", "verification_status"),
    )

    def __repr__(self) -> str:
        return (
            f"<EntityIdentifier entity_id={self.entity_id} "
            f"type={self.identifier_type} value="
            f"{self.identifier_value}>"
        )


class EntityAddress(Base):
    """Business addresses: billing, shipping, registered, branch locations.

    Shared addresses are treated as supporting signals, NOT conclusive identity evidence.
    """

    __tablename__ = "entity_addresses"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    address_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="billing | shipping | registered | branch | operational | other",
    )

    # Structured address components
    line1: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    line2: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    city: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    state_province: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    postal_code: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    country: Mapped[str] = mapped_column(
        String(2),
        nullable=False,
        comment="ISO 3166-1 alpha-2",
    )

    # Normalized for matching
    normalized_full: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="Normalized full address for matching",
    )

    # Metadata
    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="manual | truthocr_extraction | external_import | user_confirmed",
    )

    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    source_extraction_revision: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_addresses_entity",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_addresses_organization",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "address_type IN ('billing', 'shipping', "
                "'registered', 'branch', 'operational', "
                "'other')"
            ),
            name="ck_entity_addresses_address_type",
        ),
        Index("ix_entity_addresses_entity_id", "entity_id"),
        Index("ix_entity_addresses_normalized_full", "organization_id", "normalized_full"),
        Index("ix_entity_addresses_postal_code", "postal_code"),
        Index("ix_entity_addresses_city_country", "city", "country"),
    )

    def __repr__(self) -> str:
        return (
            f"<EntityAddress entity_id={self.entity_id} type={self.address_type} city={self.city}>"
        )


class EntityContact(Base):
    """Contact details: phone, email, contact persons.

    Multiple contacts per entity supported with role distinction.
    """

    __tablename__ = "entity_contacts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    contact_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="email | phone | fax | website | contact_person",
    )

    value: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Contact value (email, phone number, URL, person name)",
    )

    normalized_value: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Normalized for matching (lowercase email, digits-only phone)",
    )

    contact_role: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment=(
            "billing | shipping | accounts_payable | accounts_receivable | general | authorized_rep"
        ),
    )

    person_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    person_title: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="manual | truthocr_extraction | external_import | user_confirmed",
    )

    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    source_extraction_revision: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_contacts_entity",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_contacts_organization",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "contact_type IN ('email', 'phone', 'fax', 'website', 'contact_person')",
            name="ck_entity_contacts_contact_type",
        ),
        Index(
            "uq_entity_contacts_entity_type_value",
            "entity_id",
            "contact_type",
            "normalized_value",
            unique=True,
            postgresql_where=text("is_deleted = FALSE"),
        ),
        Index("ix_entity_contacts_entity_id", "entity_id"),
        Index("ix_entity_contacts_normalized_value", "organization_id", "normalized_value"),
        Index("ix_entity_contacts_contact_type", "contact_type"),
    )

    def __repr__(self) -> str:
        return (
            f"<EntityContact entity_id={self.entity_id} "
            f"type={self.contact_type} value={self.value}>"
        )


class EntityRelationship(Base):
    """Explicit business relationships between entities.

    Does NOT automatically merge entities based on relationships.
    """

    __tablename__ = "entity_relationships"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Directional relationship
    from_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source entity",
    )

    to_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Target entity",
    )

    relationship_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "supplier_customer | parent_subsidiary | "
            "branch | trading_name | authorized_rep | "
            "external_system"
        ),
    )

    # Relationship direction context
    direction_context: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="from_supplier_to_customer | from_parent_to_subsidiary | etc",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | inactive | suspended | ended",
    )

    # Metadata
    effective_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    effective_to: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="manual | inferred_from_documents | external_system",
    )

    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_relationships_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["from_entity_id"],
            ["entities.id"],
            name="fk_entity_relationships_from_entity",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["to_entity_id"],
            ["entities.id"],
            name="fk_entity_relationships_to_entity",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_entity_relationships_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "relationship_type IN ('supplier_customer', "
                "'parent_subsidiary', 'branch', "
                "'trading_name', 'authorized_rep', "
                "'external_system')"
            ),
            name="ck_entity_relationships_relationship_type",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'suspended', 'ended')",
            name="ck_entity_relationships_status",
        ),
        CheckConstraint(
            "from_entity_id != to_entity_id",
            name="ck_entity_relationships_no_self_ref",
        ),
        Index(
            "uq_entity_relationships_from_to_type",
            "from_entity_id",
            "to_entity_id",
            "relationship_type",
            unique=True,
            postgresql_where=text("is_deleted = FALSE"),
        ),
        Index("ix_entity_relationships_from_entity", "from_entity_id"),
        Index("ix_entity_relationships_to_entity", "to_entity_id"),
        Index("ix_entity_relationships_type", "relationship_type"),
    )

    def __repr__(self) -> str:
        return (
            f"<EntityRelationship from={self.from_entity_id}"
            f" to={self.to_entity_id} type="
            f"{self.relationship_type}>"
        )


class IdentityCandidate(Base):
    """Extracted identity candidate from TruthOCR processing.

    Preserves source evidence and extraction revision. Does NOT create
    entity records automatically — candidates require review.
    """

    __tablename__ = "identity_candidates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source document",
    )

    structured_extraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source structured extraction",
    )

    extraction_revision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Extraction revision when this candidate was generated",
    )

    # Candidate role in the document
    candidate_role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "supplier | customer | sender | receiver | payer | payee | party_a | party_b | other"
        ),
    )

    # Extracted identity fields (raw + normalized)
    raw_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    normalized_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    raw_address: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    normalized_address: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    # Identifiers
    raw_tax_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    normalized_tax_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    raw_registration_number: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # Contact
    raw_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    raw_phone: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Bank reference (where authorized)
    bank_reference: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    # Provenance
    source_page: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    source_bbox: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
    )

    source_snippet: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    extraction_confidence: Mapped[float | None] = mapped_column(
        nullable=True,
        comment="Field-level confidence from extraction (0.0-1.0)",
    )

    # Match status
    match_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="pending",
        comment="pending | matched | no_match | conflict | resolved",
    )

    matched_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_identity_candidates_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_identity_candidates_document",
            ondelete="RESTRICT",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["structured_extraction_id"],
            ["structured_extractions.id"],
            name="fk_identity_candidates_extraction",
            ondelete="RESTRICT",
            use_alter=True,
        ),
        CheckConstraint(
            (
                "candidate_role IN ('supplier', 'customer', "
                "'sender', 'receiver', 'payer', 'payee', "
                "'party_a', 'party_b', 'other')"
            ),
            name="ck_identity_candidates_candidate_role",
        ),
        CheckConstraint(
            "match_status IN ('pending', 'matched', 'no_match', 'conflict', 'resolved')",
            name="ck_identity_candidates_match_status",
        ),
        Index("ix_identity_candidates_organization_id", "organization_id"),
        Index("ix_identity_candidates_document_id", "document_id"),
        Index("ix_identity_candidates_normalized_name", "organization_id", "normalized_name"),
        Index("ix_identity_candidates_normalized_tax_id", "organization_id", "normalized_tax_id"),
        Index("ix_identity_candidates_match_status", "match_status"),
    )

    def __repr__(self) -> str:
        return f"<IdentityCandidate id={self.id} role={self.candidate_role} name={self.raw_name}>"


class MatchCandidate(Base):
    """Proposed match between an identity candidate and an existing entity.

    Includes explainable evidence: which signals matched, which conflicted.
    """

    __tablename__ = "match_candidates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    identity_candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    proposed_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Match confidence and categorization
    match_category: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        comment="high_confidence | medium_confidence | low_confidence | conflicting | no_match",
    )

    composite_score: Mapped[float | None] = mapped_column(
        nullable=True,
        comment="Composite match score (0.0-1.0) - NOT a probability",
    )

    # Signal breakdown
    name_match_score: Mapped[float | None] = mapped_column(nullable=True)
    name_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact | strong | partial | weak | none",
    )

    identifier_match_score: Mapped[float | None] = mapped_column(nullable=True)
    identifier_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact_validated | exact_unvalidated | partial | none | conflict",
    )

    address_match_score: Mapped[float | None] = mapped_column(nullable=True)
    address_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact | strong | partial | shared_building | none",
    )

    contact_match_score: Mapped[float | None] = mapped_column(nullable=True)
    contact_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact_email | exact_phone | domain_match | none",
    )

    # Negative evidence
    conflicting_identifiers: Mapped[list[str] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="List of identifier conflicts",
    )

    conflicting_fields: Mapped[list[str] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="List of fields with conflicting values",
    )

    # Explainable evidence
    matched_fields: Mapped[list[str] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Fields that contributed to the match",
    )

    matching_rules_triggered: Mapped[list[str] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Matching rules that fired",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="proposed",
        comment="proposed | confirmed | rejected | uncertain | superseded",
    )

    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    decision_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    superseded_by_match_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_match_candidates_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["identity_candidate_id"],
            ["identity_candidates.id"],
            name="fk_match_candidates_candidate",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["proposed_entity_id"],
            ["entities.id"],
            name="fk_match_candidates_entity",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "match_category IN ('high_confidence', "
                "'medium_confidence', 'low_confidence', "
                "'conflicting', 'no_match')"
            ),
            name="ck_match_candidates_match_category",
        ),
        CheckConstraint(
            "status IN ('proposed', 'confirmed', 'rejected', 'uncertain', 'superseded')",
            name="ck_match_candidates_status",
        ),
        Index("ix_match_candidates_organization_id", "organization_id"),
        Index("ix_match_candidates_candidate_id", "identity_candidate_id"),
        Index("ix_match_candidates_proposed_entity_id", "proposed_entity_id"),
        Index("ix_match_candidates_status", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"<MatchCandidate candidate="
            f"{self.identity_candidate_id} entity="
            f"{self.proposed_entity_id} category="
            f"{self.match_category}>"
        )


class MatchDecision(Base):
    """Human review decision on a match candidate.

    Immutable audit record preserving original system suggestion.
    """

    __tablename__ = "match_decisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    match_candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        comment="confirm | reject | mark_uncertain | link_existing | create_new",
    )

    # For link_existing: target entity
    target_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # For create_new: new entity details (stored as JSON for flexibility)
    new_entity_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
    )

    previous_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="System suggestion before this decision",
    )

    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_match_decisions_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["match_candidate_id"],
            ["match_candidates.id"],
            name="fk_match_decisions_candidate",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["target_entity_id"],
            ["entities.id"],
            name="fk_match_decisions_target_entity",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_match_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "action IN ('confirm', 'reject', 'mark_uncertain', 'link_existing', 'create_new')",
            name="ck_match_decisions_action",
        ),
        Index("ix_match_decisions_organization_id", "organization_id"),
        Index("ix_match_decisions_candidate_id", "match_candidate_id"),
        Index("ix_match_decisions_reviewer", "reviewer_user_id"),
        Index("ix_match_decisions_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<MatchDecision candidate={self.match_candidate_id} action={self.action}>"


class MergeHistory(Base):
    """Auditable record of entity merges.

    Does NOT physically delete the source entity. Preserves all history.
    """

    __tablename__ = "merge_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Entity being merged (retained but marked)",
    )

    surviving_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Entity that survives the merge",
    )

    # Preview of affected records (JSON snapshot)
    affected_records: Mapped[dict[str, Any]] = mapped_column(
        JSONBType,
        nullable=False,
        comment="Snapshot of affected records before merge",
    )

    # Conflicts detected
    conflicts: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Conflicts detected during merge preview",
    )

    merged_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Second approval if required by policy",
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Reversal tracking
    reversed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reversed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    reversal_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_merge_history_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["source_entity_id"],
            ["entities.id"],
            name="fk_merge_history_source",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["surviving_entity_id"],
            ["entities.id"],
            name="fk_merge_history_surviving",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["merged_by_user_id"],
            ["users.id"],
            name="fk_merge_history_merger",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_merge_history_confirmer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["reversed_by_user_id"],
            ["users.id"],
            name="fk_merge_history_reverser",
            ondelete="SET NULL",
        ),
        Index("ix_merge_history_organization_id", "organization_id"),
        Index("ix_merge_history_source_entity", "source_entity_id"),
        Index("ix_merge_history_surviving_entity", "surviving_entity_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<MergeHistory source={self.source_entity_id} -> surviving={self.surviving_entity_id}>"
        )


class SplitHistory(Base):
    """Record of entity splits (recovery from incorrect merges)."""

    __tablename__ = "split_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    original_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Entity that was incorrectly merged",
    )

    split_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="New entity created from the split",
    )

    merge_history_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference to the merge being reversed",
    )

    # What was moved to the split entity
    moved_records: Mapped[dict[str, Any]] = mapped_column(
        JSONBType,
        nullable=False,
        comment="Records reassigned to the split entity",
    )

    split_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_split_history_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["original_entity_id"],
            ["entities.id"],
            name="fk_split_history_original",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["split_entity_id"],
            ["entities.id"],
            name="fk_split_history_split",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["merge_history_id"],
            ["merge_history.id"],
            name="fk_split_history_merge",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["split_by_user_id"],
            ["users.id"],
            name="fk_split_history_splitter",
            ondelete="RESTRICT",
        ),
        Index("ix_split_history_organization_id", "organization_id"),
        Index("ix_split_history_original_entity", "original_entity_id"),
    )

    def __repr__(self) -> str:
        return f"<SplitHistory original={self.original_entity_id} split={self.split_entity_id}>"


class EntityAuditEvent(Base):
    """Immutable audit trail for all consequential entity operations."""

    __tablename__ = "entity_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )

    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    # Previous and new values (JSON for flexibility)
    previous_values: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
    )

    new_values: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
    )

    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_audit_events_entity",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_audit_events_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_entity_audit_events_actor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')",
            name="ck_entity_audit_outcome",
        ),
        Index("ix_entity_audit_org_time", "organization_id", "occurred_at"),
        Index("ix_entity_audit_entity_time", "entity_id", "occurred_at"),
    )

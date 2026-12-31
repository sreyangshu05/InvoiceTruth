"""Create EntityLink tables.

Revision ID: 0018_entitylink
Revises: 0017_document_truthocr_row_level_security
Create Date: 2026-12-08

P08-003 — Entity Database Schema & Migration Implementation

Creates EntityLink tables:
- entities: Master business entity records
- entity_roles: Supplier/customer role assignments
- entity_aliases: Trading names, former names, brand names
- entity_identifiers: Tax IDs, registration numbers, external refs
- entity_addresses: Billing, shipping, registered, branch addresses
- entity_contacts: Phone, email, fax, website, contact persons
- entity_relationships: Supplier/customer, parent/subsidiary relationships
- identity_candidates: Extracted identity candidates from TruthOCR
- match_candidates: Proposed entity matches
- match_decisions: Human review decisions
- entity_relationships: Explicit business relationships
- merge_history: Auditable entity merges
- split_history: Entity split recovery
- entity_audit_events: Immutable audit trail
- entitylink_jobs: Orchestration jobs for EntityLink processing

All tables are tenant-scoped via organization_id FK to organizations.id.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Index
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0018_entitylink"
down_revision: str | None = "0017_tenant_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- entities ---
    op.create_table(
        "entities",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal entity identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "legal_name",
            sa.String(255),
            nullable=False,
            comment="Legal registered name of the entity",
        ),
        sa.Column(
            "normalized_legal_name",
            sa.String(255),
            nullable=False,
            comment="Normalized legal name for matching (uppercase, no punctuation)",
        ),
        sa.Column(
            "status",
            sa.String(24),
            nullable=False,
            default="draft",
            comment="draft | active | inactive | pending_verification | under_review | restricted | archived",
        ),
        sa.Column(
            "verification_status",
            sa.String(24),
            nullable=False,
            default="unverified",
            comment="unverified | partially_verified | verified | disputed",
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who created this entity",
        ),
        sa.Column(
            "verified_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="User who verified this entity",
        ),
        sa.Column(
            "verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Verification timestamp",
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean,
            nullable=False,
            default=False,
            index=True,
            comment="Soft-deletion flag",
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Soft-deletion timestamp",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Entity creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
            comment="Last entity update timestamp",
        ),
        sa.Column(
            "data_quality_score",
            sa.Float,
            nullable=True,
            comment="Data completeness/quality score (0.0-1.0)",
        ),
        sa.Column(
            "notes",
            sa.Text,
            nullable=True,
            comment="Internal notes about this entity",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entities"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entities_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_entities_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_entities_verifier",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'inactive', 'pending_verification', 'under_review', 'restricted', 'archived')",
            name="ck_entities_status",
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'partially_verified', 'verified', 'disputed')",
            name="ck_entities_verification_status",
        ),
        Index("ix_entities_organization_id", "organization_id"),
        Index("ix_entities_normalized_legal_name", "organization_id", "normalized_legal_name"),
        Index("ix_entities_status", "status"),
        Index("ix_entities_verification_status", "verification_status"),
        comment="Master business entity record",
    )

    # --- entity_roles ---
    op.create_table(
        "entity_roles",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal role assignment identifier",
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to the entity",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Tenant organization",
        ),
        sa.Column(
            "role",
            sa.String(32),
            nullable=False,
            comment="supplier | customer | both",
        ),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            default="active",
            comment="active | inactive | suspended",
        ),
        sa.Column(
            "supplier_since",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the entity became a supplier",
        ),
        sa.Column(
            "customer_since",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the entity became a customer",
        ),
        sa.Column(
            "credit_limit",
            sa.String(32),
            nullable=True,
            comment="Credit limit as decimal string",
        ),
        sa.Column(
            "payment_terms",
            sa.String(64),
            nullable=True,
            comment="Default payment terms (e.g., Net 30)",
        ),
        sa.Column(
            "assigned_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who assigned this role",
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean,
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entity_roles"),
        sa.ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_roles_entity",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_roles_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_entity_roles_assigner",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "role IN ('supplier', 'customer', 'both')",
            name="ck_entity_roles_role",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'suspended')",
            name="ck_entity_roles_status",
        ),
        Index(
            "uq_organization_id_role_uq_er_ent_org_role",
            "entity_id",
            "organization_id",
            "role",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_entity_roles_entity_id", "entity_id"),
        Index("ix_entity_roles_organization_id", "organization_id"),
        Index("ix_entity_roles_role", "role"),
    )

    # --- entity_aliases ---
    op.create_table(
        "entity_aliases",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to the entity",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "alias",
            sa.String(255),
            nullable=False,
            comment="Alternative name (trading name, former name, brand, abbreviation)",
        ),
        sa.Column(
            "normalized_alias",
            sa.String(255),
            nullable=False,
            comment="Normalized alias for matching",
        ),
        sa.Column(
            "alias_type",
            sa.String(32),
            nullable=False,
            default="trading_name",
            comment="trading_name | former_name | brand_name | abbreviation | transliteration | ocr_variation | user_confirmed",
        ),
        sa.Column(
            "source",
            sa.String(64),
            nullable=False,
            comment="Source of this alias (manual, truthocr_extraction, external_import, user_confirmed)",
        ),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Document that provided this alias (if from TruthOCR)",
        ),
        sa.Column(
            "source_extraction_revision",
            sa.Integer,
            nullable=True,
            comment="Extraction revision when this alias was captured",
        ),
        sa.Column(
            "confirmation_status",
            sa.String(24),
            nullable=False,
            default="unconfirmed",
            comment="unconfirmed | confirmed | rejected",
        ),
        sa.Column(
            "confirmed_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean,
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entity_aliases"),
        sa.ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_aliases_entity",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_aliases_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_entity_aliases_confirmer",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "alias_type IN ('trading_name', 'former_name', 'brand_name', 'abbreviation', 'transliteration', 'ocr_variation', 'user_confirmed')",
            name="ck_entity_aliases_alias_type",
        ),
        sa.CheckConstraint(
            "confirmation_status IN ('unconfirmed', 'confirmed', 'rejected')",
            name="ck_entity_aliases_confirmation_status",
        ),
        Index("ix_entity_aliases_entity_id", "entity_id"),
        Index("ix_entity_aliases_normalized_alias", "organization_id", "normalized_alias"),
        Index("ix_entity_aliases_alias_type", "alias_type"),
        Index("ix_entity_aliases_confirmation_status", "confirmation_status"),
    )

    # --- entity_identifiers ---
    op.create_table(
        "entity_identifiers",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "identifier_type",
            sa.String(64),
            nullable=False,
            comment="gstin | pan | cin | vat | company_registration | ein | siren | kvk | bizfile | external_system_id | custom",
        ),
        sa.Column(
            "identifier_value",
            sa.String(128),
            nullable=False,
            comment="Raw identifier value as provided",
        ),
        sa.Column(
            "normalized_value",
            sa.String(128),
            nullable=False,
            comment="Normalized identifier (uppercase, no separators)",
        ),
        sa.Column(
            "jurisdiction",
            sa.String(2),
            nullable=True,
            comment="ISO 3166-1 alpha-2 country code",
        ),
        sa.Column(
            "format_valid",
            sa.Boolean,
            nullable=False,
            default=False,
            comment="Format validation passed (structure only)",
        ),
        sa.Column(
            "verification_status",
            sa.String(24),
            nullable=False,
            default="unverified",
            comment="unverified | format_valid | verified | invalid | expired",
        ),
        sa.Column(
            "verified_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "verification_source",
            sa.String(64),
            nullable=True,
            comment="Source of verification (manual, government_registry, external_service)",
        ),
        sa.Column(
            "is_primary",
            sa.Boolean,
            nullable=False,
            default=False,
            comment="Primary identifier for this type/jurisdiction",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Expiry date if applicable",
        ),
        sa.Column(
            "source",
            sa.String(64),
            nullable=False,
            comment="manual | truthocr_extraction | external_import | user_confirmed",
        ),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "source_extraction_revision",
            sa.Integer,
            nullable=True,
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean,
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entity_identifiers"),
        sa.ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_identifiers_entity",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_identifiers_organization",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified', 'format_valid', 'verified', 'invalid', 'expired')",
            name="ck_entity_identifiers_verification_status",
        ),
        Index(
            "uq_entity_id_identifier_type_jurisdiction_normalized_value",
            "entity_id",
            "identifier_type",
            "jurisdiction",
            "normalized_value",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_entity_identifiers_entity_id", "entity_id"),
        Index("ix_entity_identifiers_normalized_value", "organization_id", "normalized_value"),
        Index("ix_entity_identifiers_identifier_type", "identifier_type"),
        Index("ix_entity_identifiers_verification_status", "verification_status"),
    )

    # --- entity_addresses ---
    op.create_table(
        "entity_addresses",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "address_type",
            sa.String(32),
            nullable=False,
            comment="billing | shipping | registered | branch | operational | other",
        ),
        sa.Column(
            "line1",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "line2",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "city",
            sa.String(128),
            nullable=False,
        ),
        sa.Column(
            "state_province",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "postal_code",
            sa.String(32),
            nullable=True,
        ),
        sa.Column(
            "country",
            sa.String(2),
            nullable=False,
            comment="ISO 3166-1 alpha-2",
        ),
        sa.Column(
            "normalized_full",
            sa.String(512),
            nullable=False,
            comment="Normalized full address for matching",
        ),
        sa.Column(
            "is_primary",
            sa.Boolean,
            nullable=False,
            default=False,
        ),
        sa.Column(
            "source",
            sa.String(64),
            nullable=False,
            comment="manual | truthocr_extraction | external_import | user_confirmed",
        ),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "source_extraction_revision",
            sa.Integer,
            nullable=True,
        ),
        sa.Column(
            "verified",
            sa.Boolean,
            nullable=False,
            default=False,
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean,
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entity_addresses"),
        sa.ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_addresses_entity",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_addresses_organization",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "address_type IN ('billing', 'shipping', 'registered', 'branch', 'operational', 'other')",
            name="ck_entity_addresses_address_type",
        ),
        Index("ix_entity_addresses_entity_id", "entity_id"),
        Index("ix_entity_addresses_normalized_full", "organization_id", "normalized_full"),
        Index("ix_entity_addresses_postal_code", "postal_code"),
        Index("ix_entity_addresses_city_country", "city", "country"),
    )

    # --- entity_contacts ---
    op.create_table(
        "entity_contacts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "contact_type",
            sa.String(32),
            nullable=False,
            comment="email | phone | fax | website | contact_person",
        ),
        sa.Column(
            "value",
            sa.String(255),
            nullable=False,
            comment="Contact value (email, phone number, URL, person name)",
        ),
        sa.Column(
            "normalized_value",
            sa.String(255),
            nullable=False,
            comment="Normalized for matching (lowercase email, digits-only phone)",
        ),
        sa.Column(
            "contact_role",
            sa.String(64),
            nullable=True,
            comment="billing | shipping | accounts_payable | accounts_receivable | general | authorized_rep",
        ),
        sa.Column(
            "person_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "person_title",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "is_primary",
            sa.Boolean,
            nullable=False,
            default=False,
        ),
        sa.Column(
            "source",
            sa.String(64),
            nullable=False,
            comment="manual | truthocr_extraction | external_import | user_confirmed",
        ),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "source_extraction_revision",
            sa.Integer,
            nullable=True,
        ),
        sa.Column(
            "verified",
            sa.Boolean,
            nullable=False,
            default=False,
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean,
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entity_contacts"),
        sa.ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_contacts_entity",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_contacts_organization",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "contact_type IN ('email', 'phone', 'fax', 'website', 'contact_person')",
            name="ck_entity_contacts_contact_type",
        ),
        Index(
            "uq_contact_type_normalized_value_uq_ec_ent_type_val",
            "entity_id",
            "contact_type",
            "normalized_value",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_entity_contacts_entity_id", "entity_id"),
        Index("ix_entity_contacts_normalized_value", "organization_id", "normalized_value"),
        Index("ix_entity_contacts_contact_type", "contact_type"),
    )

    # --- entity_relationships ---
    op.create_table(
        "entity_relationships",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "from_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Source entity",
        ),
        sa.Column(
            "to_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Target entity",
        ),
        sa.Column(
            "relationship_type",
            sa.String(32),
            nullable=False,
            comment="supplier_customer | parent_subsidiary | branch | trading_name | authorized_rep | external_system",
        ),
        sa.Column(
            "direction_context",
            sa.String(64),
            nullable=True,
            comment="from_supplier_to_customer | from_parent_to_subsidiary | etc",
        ),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            default="active",
            comment="active | inactive | suspended | ended",
        ),
        sa.Column(
            "effective_from",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "effective_to",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "source",
            sa.String(64),
            nullable=False,
            comment="manual | inferred_from_documents | external_system",
        ),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean,
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entity_relationships"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_relationships_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["from_entity_id"],
            ["entities.id"],
            name="fk_entity_relationships_from_entity",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["to_entity_id"],
            ["entities.id"],
            name="fk_entity_relationships_to_entity",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_entity_relationships_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "relationship_type IN ('supplier_customer', 'parent_subsidiary', 'branch', 'trading_name', 'authorized_rep', 'external_system')",
            name="ck_entity_relationships_relationship_type",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'suspended', 'ended')",
            name="ck_entity_relationships_status",
        ),
        sa.CheckConstraint(
            "from_entity_id != to_entity_id",
            name="ck_entity_relationships_no_self_ref",
        ),
        Index(
            "uq_entrel_from_to_type",
            "from_entity_id",
            "to_entity_id",
            "relationship_type",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_entity_relationships_from_entity", "from_entity_id"),
        Index("ix_entity_relationships_to_entity", "to_entity_id"),
        Index("ix_entity_relationships_type", "relationship_type"),
    )

    # --- identity_candidates ---
    op.create_table(
        "identity_candidates",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Source document",
        ),
        sa.Column(
            "structured_extraction_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Source structured extraction",
        ),
        sa.Column(
            "extraction_revision",
            sa.Integer,
            nullable=False,
            comment="Extraction revision when this candidate was generated",
        ),
        sa.Column(
            "candidate_role",
            sa.String(32),
            nullable=False,
            comment="supplier | customer | sender | receiver | payer | payee | party_a | party_b | other",
        ),
        sa.Column(
            "raw_name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "normalized_name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "raw_address",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "normalized_address",
            sa.String(512),
            nullable=True,
        ),
        sa.Column(
            "raw_tax_id",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "normalized_tax_id",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "raw_registration_number",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "raw_email",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "raw_phone",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "bank_reference",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "source_page",
            sa.Integer,
            nullable=True,
        ),
        sa.Column(
            "source_bbox",
            postgresql.JSONB,
            nullable=True,
        ),
        sa.Column(
            "source_snippet",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "extraction_confidence",
            sa.Float,
            nullable=True,
            comment="Field-level confidence from extraction (0.0-1.0)",
        ),
        sa.Column(
            "match_status",
            sa.String(24),
            nullable=False,
            default="pending",
            comment="pending | matched | no_match | conflict | resolved",
        ),
        sa.Column(
            "matched_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_identity_candidates"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_identity_candidates_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_identity_candidates_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["structured_extraction_id"],
            ["structured_extractions.id"],
            name="fk_identity_candidates_extraction",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "candidate_role IN ('supplier', 'customer', 'sender', 'receiver', 'payer', 'payee', 'party_a', 'party_b', 'other')",
            name="ck_identity_candidates_candidate_role",
        ),
        sa.CheckConstraint(
            "match_status IN ('pending', 'matched', 'no_match', 'conflict', 'resolved')",
            name="ck_identity_candidates_match_status",
        ),
        Index("ix_identity_candidates_organization_id", "organization_id"),
        Index("ix_identity_candidates_document_id", "document_id"),
        Index("ix_identity_candidates_normalized_name", "organization_id", "normalized_name"),
        Index("ix_identity_candidates_normalized_tax_id", "organization_id", "normalized_tax_id"),
        Index("ix_identity_candidates_match_status", "match_status"),
    )

    # --- match_candidates ---
    op.create_table(
        "match_candidates",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "identity_candidate_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "proposed_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "match_category",
            sa.String(24),
            nullable=False,
            comment="high_confidence | medium_confidence | low_confidence | conflicting | no_match",
        ),
        sa.Column(
            "composite_score",
            sa.Float,
            nullable=True,
            comment="Composite match score (0.0-1.0) - NOT a probability",
        ),
        sa.Column(
            "name_match_score",
            sa.Float,
            nullable=True,
        ),
        sa.Column(
            "name_match_type",
            sa.String(24),
            nullable=True,
            comment="exact | strong | partial | weak | none",
        ),
        sa.Column(
            "identifier_match_score",
            sa.Float,
            nullable=True,
        ),
        sa.Column(
            "identifier_match_type",
            sa.String(24),
            nullable=True,
            comment="exact_validated | exact_unvalidated | partial | none | conflict",
        ),
        sa.Column(
            "address_match_score",
            sa.Float,
            nullable=True,
        ),
        sa.Column(
            "address_match_type",
            sa.String(24),
            nullable=True,
            comment="exact | strong | partial | shared_building | none",
        ),
        sa.Column(
            "contact_match_score",
            sa.Float,
            nullable=True,
        ),
        sa.Column(
            "contact_match_type",
            sa.String(24),
            nullable=True,
            comment="exact | domain | partial | none",
        ),
        sa.Column(
            "conflicting_identifiers",
            postgresql.JSONB,
            nullable=True,
            comment="List of identifier conflicts",
        ),
        sa.Column(
            "conflicting_fields",
            postgresql.JSONB,
            nullable=True,
            comment="List of fields with conflicting values",
        ),
        sa.Column(
            "matched_fields",
            postgresql.JSONB,
            nullable=True,
            comment="Fields that contributed to the match",
        ),
        sa.Column(
            "matching_rules_triggered",
            postgresql.JSONB,
            nullable=True,
            comment="Matching rules that fired",
        ),
        sa.Column(
            "status",
            sa.String(24),
            nullable=False,
            default="proposed",
            comment="proposed | confirmed | rejected | uncertain | superseded",
        ),
        sa.Column(
            "decided_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "decision_note",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "superseded_by_match_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_match_candidates"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_match_candidates_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["identity_candidate_id"],
            ["identity_candidates.id"],
            name="fk_match_candidates_candidate",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["proposed_entity_id"],
            ["entities.id"],
            name="fk_match_candidates_entity",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "match_category IN ('high_confidence', 'medium_confidence', 'low_confidence', 'conflicting', 'no_match')",
            name="ck_match_candidates_match_category",
        ),
        sa.CheckConstraint(
            "status IN ('proposed', 'confirmed', 'rejected', 'uncertain', 'superseded')",
            name="ck_match_candidates_status",
        ),
        Index("ix_match_candidates_organization_id", "organization_id"),
        Index("ix_match_candidates_candidate_id", "identity_candidate_id"),
        Index("ix_match_candidates_proposed_entity_id", "proposed_entity_id"),
        Index("ix_match_candidates_status", "status"),
    )

    # --- match_decisions ---
    op.create_table(
        "match_decisions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "match_candidate_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "action",
            sa.String(24),
            nullable=False,
            comment="confirm | reject | mark_uncertain | link_existing | create_new",
        ),
        sa.Column(
            "target_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "new_entity_data",
            postgresql.JSONB,
            nullable=True,
        ),
        sa.Column(
            "previous_value",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "reviewer_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "note",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "correlation_id",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_match_decisions"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_match_decisions_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["match_candidate_id"],
            ["match_candidates.id"],
            name="fk_match_decisions_candidate",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["target_entity_id"],
            ["entities.id"],
            name="fk_match_decisions_target_entity",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_match_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "action IN ('confirm', 'reject', 'mark_uncertain', 'link_existing', 'create_new')",
            name="ck_match_decisions_action",
        ),
        Index("ix_match_decisions_organization_id", "organization_id"),
        Index("ix_match_decisions_candidate_id", "match_candidate_id"),
        Index("ix_match_decisions_reviewer", "reviewer_user_id"),
        Index("ix_match_decisions_created_at", "created_at"),
    )

    # --- merge_history ---
    op.create_table(
        "merge_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "source_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Entity being merged (retained but marked)",
        ),
        sa.Column(
            "surviving_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Entity that survives the merge",
        ),
        sa.Column(
            "affected_records",
            postgresql.JSONB,
            nullable=False,
            comment="Snapshot of affected records before merge",
        ),
        sa.Column(
            "conflicts",
            postgresql.JSONB,
            nullable=True,
            comment="Conflicts detected during merge preview",
        ),
        sa.Column(
            "merged_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text,
            nullable=False,
        ),
        sa.Column(
            "confirmed_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Second approval if required by policy",
        ),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "reversed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "reversed_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "reversal_reason",
            sa.Text,
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_merge_history"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_merge_history_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_entity_id"],
            ["entities.id"],
            name="fk_merge_history_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["surviving_entity_id"],
            ["entities.id"],
            name="fk_merge_history_surviving",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["merged_by_user_id"],
            ["users.id"],
            name="fk_merge_history_merger",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_merge_history_confirmer",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reversed_by_user_id"],
            ["users.id"],
            name="fk_merge_history_reverser",
            ondelete="SET NULL",
        ),
        Index("ix_merge_history_organization_id", "organization_id"),
        Index("ix_merge_history_source_entity", "source_entity_id"),
        Index("ix_merge_history_surviving_entity", "surviving_entity_id"),
    )

    # --- split_history ---
    op.create_table(
        "split_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "original_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Entity that was incorrectly merged",
        ),
        sa.Column(
            "split_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="New entity created from the split",
        ),
        sa.Column(
            "merge_history_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to the merge being reversed",
        ),
        sa.Column(
            "moved_records",
            postgresql.JSONB,
            nullable=False,
            comment="Records reassigned to the split entity",
        ),
        sa.Column(
            "split_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text,
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_split_history"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_split_history_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_entity_id"],
            ["entities.id"],
            name="fk_split_history_original",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["split_entity_id"],
            ["entities.id"],
            name="fk_split_history_split",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["merge_history_id"],
            ["merge_history.id"],
            name="fk_split_history_merge",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["split_by_user_id"],
            ["users.id"],
            name="fk_split_history_splitter",
            ondelete="RESTRICT",
        ),
        Index("ix_split_history_organization_id", "organization_id"),
        Index("ix_split_history_original_entity", "original_entity_id"),
    )

    # --- entity_audit_events ---
    op.create_table(
        "entity_audit_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "event_type",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "outcome",
            sa.String(16),
            nullable=False,
        ),
        sa.Column(
            "correlation_id",
            sa.String(64),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "previous_values",
            postgresql.JSONB,
            nullable=True,
        ),
        sa.Column(
            "new_values",
            postgresql.JSONB,
            nullable=True,
        ),
        sa.Column(
            "reason_code",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entity_audit_events"),
        sa.ForeignKeyConstraint(
            ["entity_id"],
            ["entities.id"],
            name="fk_entity_audit_events_entity",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entity_audit_events_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_entity_audit_events_actor",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')",
            name="ck_entity_audit_outcome",
        ),
        Index("ix_entity_audit_org_time", "organization_id", "occurred_at"),
        Index("ix_entity_audit_entity_time", "entity_id", "occurred_at"),
    )

    # --- entitylink_jobs ---
    op.create_table(
        "entitylink_jobs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal job identifier",
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to source document",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "idempotency_key",
            sa.String(128),
            nullable=False,
            comment="Client-generated retry key scoped to organization+document",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            default="queued",
            comment="Overall job status",
        ),
        sa.Column(
            "current_stage",
            sa.String(32),
            nullable=True,
            comment="Current pipeline stage",
        ),
        sa.Column(
            "schema_version",
            sa.String(16),
            nullable=False,
            default="1",
            comment="Processing schema version for reproducibility",
        ),
        sa.Column(
            "correlation_id",
            sa.String(64),
            nullable=False,
            index=True,
            comment="Request correlation identifier",
        ),
        sa.Column(
            "initiated_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who initiated processing",
        ),
        sa.Column(
            "error_class",
            sa.String(64),
            nullable=True,
            comment="Error class if job failed",
        ),
        sa.Column(
            "error_detail",
            sa.Text,
            nullable=True,
            comment="Error detail if job failed",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Job processing start timestamp",
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Job completion timestamp",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Job creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
            comment="Last job update timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_entitylink_jobs"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_entitylink_jobs_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entitylink_jobs_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_entitylink_jobs_initiator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'preparing', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_entitylink_jobs_status",
        ),
        sa.CheckConstraint(
            "current_stage IS NULL OR current_stage IN "
            "('preparing', 'ingestion', 'normalization', 'matching', 'review', 'completed')",
            name="ck_entitylink_jobs_current_stage",
        ),
        sa.UniqueConstraint(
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
        comment="Orchestration job for EntityLink processing",
    )


def downgrade() -> None:
    # Drop in reverse order of creation
    op.drop_table("entitylink_jobs")
    op.drop_table("entity_audit_events")
    op.drop_table("split_history")
    op.drop_table("merge_history")
    op.drop_table("match_decisions")
    op.drop_table("match_candidates")
    op.drop_table("identity_candidates")
    op.drop_table("entity_relationships")
    op.drop_table("entity_contacts")
    op.drop_table("entity_addresses")
    op.drop_table("entity_identifiers")
    op.drop_table("entity_aliases")
    op.drop_table("entity_roles")
    op.drop_table("entities")
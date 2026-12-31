"""Add EvidenceVault tables for evidence management, audit trails, and financial traceability.

Revision ID: 0023_evidencevault
Revises: 0022_paymatch_rls
Create Date: 2024-12-15
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0023_evidencevault"
down_revision = "0022_paymatch_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # STEP 1: Core evidence tables
    # =========================================================================

    op.create_table(
        "evidence_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_module", sa.String(64), nullable=False),
        sa.Column("source_entity_type", sa.String(64), nullable=False),
        sa.Column("source_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("evidence_type", sa.String(64), nullable=False, server_default="document"),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("status", sa.String(64), nullable=False, server_default="registered"),
        sa.Column("title", sa.String(512), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("financial_period", sa.String(32), nullable=True),
        sa.Column("related_transaction_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("related_entity_type", sa.String(64), nullable=True),
        sa.Column("related_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("current_version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("registered_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_evidence_records_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], name="fk_evidence_records_document", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["registered_by_user_id"], ["users.id"], name="fk_evidence_records_registrar", ondelete="RESTRICT"),
        sa.CheckConstraint("status IN ('registered','available','processing','verified','restricted','under_legal_hold','archived','expired','quarantined','unavailable')", name="ck_evidence_records_status"),
        sa.CheckConstraint("source_module IN ('documenthub','truthocr','entitylink','purchaseverify','deliveryproof','paymatch','discrepancyiq','workflowflow','external')", name="ck_evidence_records_source_module"),
        sa.CheckConstraint("evidence_type IN ('document','extraction','transaction','communication','system_record','other')", name="ck_evidence_records_evidence_type"),
        sa.CheckConstraint("category IN ('financial_document','procurement_record','delivery_evidence','payment_evidence','banking_record','identity_evidence','approval_record','investigation_record','communication_record','system_generated_record','other')", name="ck_evidence_records_category"),
        sa.CheckConstraint("current_version_number >= 1", name="ck_evidence_records_version_positive"),
    )
    op.create_index("ix_evidence_records_org_id", "evidence_records", ["organization_id"])
    op.create_index("ix_evidence_records_source", "evidence_records", ["source_module", "source_entity_type", "source_entity_id"])
    op.create_index("ix_evidence_records_document_id", "evidence_records", ["document_id"])
    op.create_index("ix_evidence_records_status", "evidence_records", ["status"])
    op.create_index("ix_evidence_records_category", "evidence_records", ["category"])
    op.create_index("ix_evidence_records_financial_period", "evidence_records", ["financial_period"])
    op.create_index("ix_evidence_records_related_entity", "evidence_records", ["related_entity_type", "related_entity_id"])
    op.create_index("ix_evidence_records_registered_at", "evidence_records", ["registered_at"])
    op.create_index("ix_evidence_records_org_status", "evidence_records", ["organization_id", "status"])
    op.create_index("uq_evidence_records_org_code", "evidence_records", ["organization_id", "source_entity_id"], unique=True, postgresql_where=sa.text("is_deleted = FALSE AND source_module IS NOT NULL"))

    op.create_table(
        "evidencevault_references",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_module", sa.String(64), nullable=False),
        sa.Column("source_entity_type", sa.String(64), nullable=False),
        sa.Column("source_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reference_key", sa.String(128), nullable=False),
        sa.Column("reference_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidencevault_references_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_evidencevault_references_creator", ondelete="RESTRICT"),
        sa.UniqueConstraint("evidence_record_id", "source_module", "source_entity_type", "source_entity_id", name="uq_evidencevault_references_record_module_entity"),
        sa.Index("ix_evidencevault_references_record_id", "evidence_record_id"),
        sa.Index("ix_evidencevault_references_source", "source_module", "source_entity_type", "source_entity_id"),
    )

    op.create_table(
        "evidence_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("parent_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("version_type", sa.String(64), nullable=False, server_default="original"),
        sa.Column("definition_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("change_reason", sa.String(256), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("mime_type", sa.String(128), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("registered_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidence_versions_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_version_id"], ["evidence_versions.id"], name="fk_evidence_versions_parent", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["registered_by_user_id"], ["users.id"], name="fk_evidence_versions_registrar", ondelete="RESTRICT"),
        sa.CheckConstraint("version_type IN ('original','revised','ocr_derivative','normalized_file','preview','redacted_copy','exported_copy','corrected_metadata')", name="ck_evidence_versions_version_type"),
        sa.CheckConstraint("version_number >= 1", name="ck_evidence_versions_version_positive"),
        sa.UniqueConstraint("evidence_record_id", "version_number", name="uq_evidence_versions_record_number"),
    )
    op.create_index("ix_evidence_versions_record_id", "evidence_versions", ["evidence_record_id"])
    op.create_index("ix_evidence_versions_parent_id", "evidence_versions", ["parent_version_id"])
    op.create_index("ix_evidence_versions_type", "evidence_versions", ["version_type"])
    op.create_index("ix_evidence_versions_checksum", "evidence_versions", ["checksum_sha256"])

    op.create_table(
        "evidence_derivatives",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("parent_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("derivative_type", sa.String(64), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("transformation_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidence_derivatives_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_version_id"], ["evidence_versions.id"], name="fk_evidence_derivatives_parent", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], name="fk_evidence_derivatives_document", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_evidence_derivatives_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("derivative_type IN ('ocr_text','normalized_json','preview_image','redacted_pdf','export_package','corrected_metadata','translation','summary')", name="ck_evidence_derivatives_derivative_type"),
        sa.Index("ix_evidence_derivatives_record_id", "evidence_record_id"),
        sa.Index("ix_evidence_derivatives_parent_version_id", "parent_version_id"),
        sa.Index("ix_evidence_derivatives_type", "derivative_type"),
    )

    op.create_table(
        "evidence_relationships",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_evidence_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_evidence_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relationship_type", sa.String(64), nullable=False),
        sa.Column("relationship_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_evidence_relationships_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_evidence_id"], ["evidence_records.id"], name="fk_evidence_relationships_source", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_evidence_id"], ["evidence_records.id"], name="fk_evidence_relationships_target", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_evidence_relationships_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("relationship_type IN ('supports','contradicts','references','derived_from','supersedes','corrects','related_to','approved_by','allocated_to','settles','partially_settles')", name="ck_evidence_relationships_type"),
        sa.CheckConstraint("source_evidence_id != target_evidence_id", name="ck_evidence_relationships_no_self"),
        sa.CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="ck_evidence_relationships_confidence_range"),
        sa.UniqueConstraint("source_evidence_id", "target_evidence_id", "relationship_type", name="uq_evidence_relationships_source_target_type"),
        sa.Index("ix_evidence_relationships_org_id", "organization_id"),
        sa.Index("ix_evidence_relationships_source", "source_evidence_id"),
        sa.Index("ix_evidence_relationships_target", "target_evidence_id"),
        sa.Index("ix_evidence_relationships_type", "relationship_type"),
    )

    # =========================================================================
    # STEP 2: Collections & Bundles
    # =========================================================================

    op.create_table(
        "evidence_collections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("collection_type", sa.String(64), nullable=False, server_default="manual"),
        sa.Column("collection_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_evidence_collections_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_evidence_collections_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("collection_type IN ('manual','investigation','dispute','audit','export','legal_hold')", name="ck_evidence_collections_type"),
        sa.Index("ix_evidence_collections_org_id", "organization_id"),
        sa.Index("ix_evidence_collections_type", "collection_type"),
        sa.Index("ix_evidence_collections_created_at", "created_at"),
    )

    op.create_table(
        "evidence_collection_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("collection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("annotation", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("added_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["collection_id"], ["evidence_collections.id"], name="fk_evidence_collection_items_collection", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidence_collection_items_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_version_id"], ["evidence_versions.id"], name="fk_evidence_collection_items_version", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["added_by_user_id"], ["users.id"], name="fk_evidence_collection_items_adder", ondelete="RESTRICT"),
        sa.UniqueConstraint("collection_id", "evidence_record_id", name="uq_evidence_collection_items_collection_record"),
        sa.Index("ix_evidence_collection_items_collection_id", "collection_id"),
        sa.Index("ix_evidence_collection_items_record_id", "evidence_record_id"),
    )

    op.create_table(
        "evidence_bundles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("bundle_type", sa.String(64), nullable=False, server_default="investigation"),
        sa.Column("bundle_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("export_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_evidence_bundles_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_evidence_bundles_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("bundle_type IN ('investigation','dispute','audit','export','legal_hold','compliance_review')", name="ck_evidence_bundles_type"),
        sa.Index("ix_evidence_bundles_org_id", "organization_id"),
        sa.Index("ix_evidence_bundles_type", "bundle_type"),
        sa.Index("ix_evidence_bundles_created_at", "created_at"),
    )

    op.create_table(
        "evidence_bundle_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("bundle_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(64), nullable=False, server_default="evidence"),
        sa.Column("annotation", sa.Text(), nullable=True),
        sa.Column("added_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["bundle_id"], ["evidence_bundles.id"], name="fk_evidence_bundle_items_bundle", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidence_bundle_items_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_version_id"], ["evidence_versions.id"], name="fk_evidence_bundle_items_version", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["added_by_user_id"], ["users.id"], name="fk_evidence_bundle_items_adder", ondelete="RESTRICT"),
        sa.CheckConstraint("role IN ('evidence','supporting','contradictory','reference','decision')", name="ck_evidence_bundle_items_role"),
        sa.UniqueConstraint("bundle_id", "evidence_record_id", "evidence_version_id", name="uq_evidence_bundle_items_bundle_record_version"),
        sa.Index("ix_evidence_bundle_items_bundle_id", "bundle_id"),
        sa.Index("ix_evidence_bundle_items_record_id", "evidence_record_id"),
    )

    # =========================================================================
    # STEP 3: Verification & Integrity
    # =========================================================================

    op.create_table(
        "evidence_verifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verification_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("expected_checksum_sha256", sa.String(64), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("verified_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_evidence_verifications_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidence_verifications_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_version_id"], ["evidence_versions.id"], name="fk_evidence_verifications_version", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], name="fk_evidence_verifications_verifier", ondelete="SET NULL"),
        sa.CheckConstraint("verification_type IN ('integrity','source_identity','source_authorization','digital_signature','metadata_consistency','cross_document_consistency','independent_corroboration','human_verification')", name="ck_evidence_verifications_type"),
        sa.CheckConstraint("status IN ('passed','failed','pending','requires_review')", name="ck_evidence_verifications_status"),
        sa.Index("ix_evidence_verifications_org_id", "organization_id"),
        sa.Index("ix_evidence_verifications_record_id", "evidence_record_id"),
        sa.Index("ix_evidence_verifications_version_id", "evidence_version_id"),
        sa.Index("ix_evidence_verifications_type", "verification_type"),
        sa.Index("ix_evidence_verifications_status", "status"),
        sa.Index("ix_evidence_verifications_verified_at", "verified_at"),
    )

    op.create_table(
        "evidence_access_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("access_type", sa.String(64), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_evidence_access_events_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidence_access_events_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_evidence_access_events_actor", ondelete="RESTRICT"),
        sa.CheckConstraint("access_type IN ('view_metadata','view_document','download_document','add_evidence','create_relationship','review_evidence','verify_integrity','export_evidence','manage_retention','apply_legal_hold')", name="ck_evidence_access_events_type"),
        sa.CheckConstraint("outcome IN ('success','denied','failure')", name="ck_evidence_access_outcome"),
        sa.Index("ix_evidence_access_org_id", "organization_id"),
        sa.Index("ix_evidence_access_record_id", "evidence_record_id"),
        sa.Index("ix_evidence_access_actor_id", "actor_user_id"),
        sa.Index("ix_evidence_access_type", "access_type"),
        sa.Index("ix_evidence_access_outcome", "outcome"),
        sa.Index("ix_evidence_access_occurred_at", "occurred_at"),
    )

    # =========================================================================
    # STEP 4: Audit Trail & Tamper Evidence
    # =========================================================================

    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", sa.String(32), nullable=False, server_default="human_user"),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.Column("source_module", sa.String(64), nullable=False, server_default="evidencevault"),
        sa.Column("previous_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("reason_code", sa.String(64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_audit_events_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_audit_events_actor", ondelete="SET NULL"),
        sa.CheckConstraint("outcome IN ('success','denied','failure')", name="ck_audit_events_outcome"),
        sa.CheckConstraint("actor_type IN ('human_user','system_service','background_worker','external_integration','automated_engine')", name="ck_audit_events_actor_type"),
        sa.Index("ix_audit_events_org_id", "organization_id"),
        sa.Index("ix_audit_events_resource", "resource_type", "resource_id"),
        sa.Index("ix_audit_events_actor_id", "actor_user_id"),
        sa.Index("ix_audit_events_action", "action"),
        sa.Index("ix_audit_events_correlation_id", "correlation_id"),
        sa.Index("ix_audit_events_source_module", "source_module"),
        sa.Index("ix_audit_events_occurred_at", "occurred_at"),
    )

    op.create_table(
        "audit_chain",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chain_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("audit_event_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("previous_hash", sa.String(64), nullable=True),
        sa.Column("current_hash", sa.String(64), nullable=False),
        sa.Column("chain_type", sa.String(64), nullable=False, server_default="evidence_audit"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_audit_chain_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["audit_event_id"], ["audit_events.id"], name="fk_audit_chain_event", ondelete="RESTRICT"),
        sa.CheckConstraint("chain_type IN ('evidence_audit','access_audit','verification_audit','export_audit','governance_audit')", name="ck_audit_chain_type"),
        sa.CheckConstraint("sequence_number >= 1", name="ck_audit_chain_sequence_positive"),
        sa.UniqueConstraint("chain_id", "sequence_number", name="uq_audit_chain_chain_sequence"),
        sa.Index("ix_audit_chain_org_id", "organization_id"),
        sa.Index("ix_audit_chain_chain_id", "chain_id"),
        sa.Index("ix_audit_chain_event_id", "audit_event_id"),
        sa.Index("ix_audit_chain_hash", "current_hash"),
    )

    op.create_table(
        "integrity_checkpoints",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chain_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("checkpoint_hash", sa.String(64), nullable=False),
        sa.Column("last_event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("last_sequence_number", sa.Integer(), nullable=False),
        sa.Column("checkpoint_type", sa.String(64), nullable=False, server_default="periodic"),
        sa.Column("external_reference", sa.String(256), nullable=True),
        sa.Column("verified_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_integrity_checkpoints_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["chain_id", "last_sequence_number"], ["audit_chain.chain_id", "audit_chain.sequence_number"], name="fk_integrity_checkpoints_chain", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], name="fk_integrity_checkpoints_verifier", ondelete="SET NULL"),
        sa.CheckConstraint("checkpoint_type IN ('periodic','export','legal_hold','manual','external_anchor')", name="ck_integrity_checkpoints_type"),
        sa.Index("ix_integrity_checkpoints_org_id", "organization_id"),
        sa.Index("ix_integrity_checkpoints_chain_id", "chain_id"),
        sa.Index("ix_integrity_checkpoints_created_at", "created_at"),
    )

    # =========================================================================
    # STEP 5: Governance - Retention & Legal Hold
    # =========================================================================

    op.create_table(
        "retention_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_category", sa.String(64), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("legal_hold_exempt", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("applies_to_all_sources", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("source_modules", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("previous_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_retention_policies_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["previous_version_id"], ["retention_policies.id"], name="fk_retention_policies_previous", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_retention_policies_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("evidence_category IN ('financial_document','procurement_record','delivery_evidence','payment_evidence','banking_record','identity_evidence','approval_record','investigation_record','communication_record','system_generated_record','other')", name="ck_retention_policies_category"),
        sa.CheckConstraint("retention_days >= 1", name="ck_retention_policies_days_positive"),
        sa.CheckConstraint("version_number >= 1", name="ck_retention_policies_version_positive"),
        sa.UniqueConstraint("organization_id", "evidence_category", "version_number", name="uq_retention_policies_org_category_version"),
        sa.Index("ix_retention_policies_org_id", "organization_id"),
        sa.Index("ix_retention_policies_category", "evidence_category"),
        sa.Index("ix_retention_policies_active", "is_active"),
    )

    op.create_table(
        "legal_holds",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("scope_definition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending_approval"),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("approved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hold_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_legal_holds_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], name="fk_legal_holds_requester", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], name="fk_legal_holds_approver", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], name="fk_legal_holds_revoker", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_legal_holds_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("status IN ('pending_approval','active','released','expired','rejected')", name="ck_legal_holds_status"),
        sa.CheckConstraint("starts_at <= ends_at OR ends_at IS NULL", name="ck_legal_holds_time_bounds"),
        sa.Index("ix_legal_holds_org_id", "organization_id"),
        sa.Index("ix_legal_holds_status", "status"),
        sa.Index("ix_legal_holds_requested_by", "requested_by_user_id"),
        sa.Index("ix_legal_holds_time_range", "starts_at", "ends_at"),
    )

    # =========================================================================
    # STEP 6: Exports
    # =========================================================================

    op.create_table(
        "evidence_exports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("export_type", sa.String(64), nullable=False, server_default="zip_archive"),
        sa.Column("scope_definition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("manifest_checksum", sa.String(64), nullable=True),
        sa.Column("storage_key", sa.String(1024), nullable=True),
        sa.Column("storage_bucket", sa.String(255), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("requested_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_evidence_exports_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], name="fk_evidence_exports_requester", ondelete="RESTRICT"),
        sa.CheckConstraint("export_type IN ('zip_archive','pdf_report','csv_index','json_manifest','source_documents')", name="ck_evidence_exports_type"),
        sa.CheckConstraint("status IN ('pending','generating','completed','failed','expired')", name="ck_evidence_exports_status"),
        sa.Index("ix_evidence_exports_org_id", "organization_id"),
        sa.Index("ix_evidence_exports_status", "status"),
        sa.Index("ix_evidence_exports_requested_by", "requested_by_user_id"),
        sa.Index("ix_evidence_exports_created_at", "created_at"),
    )

    # Bundles may refer to an export, so add this circular-order dependency now.
    op.create_foreign_key(
        "fk_evidence_bundles_export",
        "evidence_bundles",
        "evidence_exports",
        ["export_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "evidence_export_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("export_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("manifest_sequence", sa.Integer(), nullable=False),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("manifest_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["export_id"], ["evidence_exports.id"], name="fk_evidence_export_items_export", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_record_id"], ["evidence_records.id"], name="fk_evidence_export_items_record", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_version_id"], ["evidence_versions.id"], name="fk_evidence_export_items_version", ondelete="RESTRICT"),
        sa.CheckConstraint("manifest_sequence >= 1", name="ck_evidence_export_items_sequence_positive"),
        sa.UniqueConstraint("export_id", "evidence_record_id", "evidence_version_id", name="uq_evidence_export_items_export_record_version"),
        sa.Index("ix_evidence_export_items_export_id", "export_id"),
        sa.Index("ix_evidence_export_items_record_id", "evidence_record_id"),
        sa.Index("ix_evidence_export_items_sequence", "manifest_sequence"),
    )

    # =========================================================================
    # STEP 7: RLS Policies
    # =========================================================================

    tables_with_org_id = [
        "evidence_records", "evidence_relationships", "evidence_collections", "evidence_bundles",
        "evidence_verifications", "evidence_access_events", "audit_events", "audit_chain",
        "integrity_checkpoints", "retention_policies", "legal_holds", "evidence_exports",
    ]
    tenant_id = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
    for table in tables_with_org_id:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING (organization_id = {tenant_id});")
        op.execute(f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT WITH CHECK (organization_id = {tenant_id});")
        op.execute(f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE USING (organization_id = {tenant_id}) WITH CHECK (organization_id = {tenant_id});")
        op.execute(f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING (organization_id = {tenant_id});")

    inherited_tenant_predicates = {
        "evidencevault_references": f"EXISTS (SELECT 1 FROM evidence_records r WHERE r.id = evidencevault_references.evidence_record_id AND r.organization_id = {tenant_id})",
        "evidence_versions": f"EXISTS (SELECT 1 FROM evidence_records r WHERE r.id = evidence_versions.evidence_record_id AND r.organization_id = {tenant_id})",
        "evidence_derivatives": f"EXISTS (SELECT 1 FROM evidence_records r WHERE r.id = evidence_derivatives.evidence_record_id AND r.organization_id = {tenant_id})",
        "evidence_collection_items": f"EXISTS (SELECT 1 FROM evidence_collections c WHERE c.id = evidence_collection_items.collection_id AND c.organization_id = {tenant_id})",
        "evidence_bundle_items": f"EXISTS (SELECT 1 FROM evidence_bundles b WHERE b.id = evidence_bundle_items.bundle_id AND b.organization_id = {tenant_id})",
        "evidence_export_items": f"EXISTS (SELECT 1 FROM evidence_exports e WHERE e.id = evidence_export_items.export_id AND e.organization_id = {tenant_id})",
    }
    for table, predicate in inherited_tenant_predicates.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING ({predicate});")
        op.execute(f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT WITH CHECK ({predicate});")
        op.execute(f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE USING ({predicate}) WITH CHECK ({predicate});")
        op.execute(f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING ({predicate});")


def downgrade() -> None:
    # Drop RLS policies
    tables = [
        "evidence_records", "evidence_relationships", "evidence_collections", "evidence_bundles",
        "evidence_verifications", "evidence_access_events", "audit_events", "audit_chain",
        "integrity_checkpoints", "retention_policies", "legal_holds", "evidence_exports",
        "evidencevault_references", "evidence_versions", "evidence_derivatives",
        "evidence_collection_items", "evidence_bundle_items", "evidence_export_items",
    ]
    for table in tables:
        for action in ("select", "insert", "update", "delete"):
            op.execute(f"DROP POLICY IF EXISTS {table}_{action}_policy ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

    # Drop tables in reverse dependency order
    op.drop_table("evidence_export_items")
    op.drop_table("evidence_exports")
    op.drop_table("legal_holds")
    op.drop_table("retention_policies")
    op.drop_table("integrity_checkpoints")
    op.drop_table("audit_chain")
    op.drop_table("audit_events")
    op.drop_table("evidence_access_events")
    op.drop_table("evidence_verifications")
    op.drop_table("evidence_bundle_items")
    op.drop_table("evidence_bundles")
    op.drop_table("evidence_collection_items")
    op.drop_table("evidence_collections")
    op.drop_table("evidence_relationships")
    op.drop_table("evidence_derivatives")
    op.drop_table("evidence_versions")
    op.drop_table("evidencevault_references")
    op.drop_table("evidence_records")

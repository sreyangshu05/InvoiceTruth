"""AdminControl tables.

P17-003 — AdminControl Database Schema & Migration Implementation.

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-17
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # PLATFORM RBAC
    # =========================================================================

    op.create_table(
        "platform_roles",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("role_type", sa.String(32), nullable=False),
        sa.Column("permissions", JSONB, nullable=False, server_default="[]"),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.CheckConstraint(
            "role_type IN ('super_admin','platform_admin','security_admin','operations_admin','support_operator','billing_admin','read_only_auditor')",
            name="ck_platform_roles_type",
        ),
        sa.CheckConstraint(
            "name NOT IN ('owner','admin','member','viewer')",
            name="ck_platform_roles_reserved_names",
        ),
        sa.Index("ix_platform_roles_type", "role_type"),
        sa.Index("ix_platform_roles_active", "is_active"),
        comment="Platform-level administrative roles with permission grants",
    )

    op.create_table(
        "platform_permissions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.String(128), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="low"),
        sa.Column("requires_mfa", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("requires_dual_approval", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.CheckConstraint(
            "category IN ('platform_config','tenant_management','user_management','security','billing','support','audit','feature_flags','maintenance')",
            name="ck_platform_permissions_category",
        ),
        sa.CheckConstraint(
            "risk_level IN ('low','medium','high','critical')",
            name="ck_platform_permissions_risk",
        ),
        sa.Index("ix_platform_permissions_category", "category"),
        sa.Index("ix_platform_permissions_active", "is_active"),
        comment="Granular platform permissions for fine-grained access control",
    )

    op.create_table(
        "platform_user_assignments",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("assigned_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_platform_user_assignments_user", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["platform_roles.id"], name="fk_platform_user_assignments_role", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"], name="fk_platform_user_assignments_assigner", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], name="fk_platform_user_assignments_revoker", ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('active','suspended','revoked')", name="ck_platform_user_assignments_status"),
        sa.UniqueConstraint("user_id", "role_id", name="uq_platform_user_assignments_user_role"),
        sa.Index("ix_platform_user_assignments_user", "user_id"),
        sa.Index("ix_platform_user_assignments_role", "role_id"),
        sa.Index("ix_platform_user_assignments_status", "status"),
        comment="Platform role assignments for users",
    )

    # =========================================================================
    # ADMINISTRATIVE SESSIONS & ACTIONS
    # =========================================================================

    op.create_table(
        "administrative_sessions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("session_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_digest", sa.String(64), nullable=False),
        sa.Column("elevated_role_ids", JSONB, nullable=False, server_default="[]"),
        sa.Column("mfa_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("mfa_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mfa_method", sa.String(32), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("idle_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_administrative_sessions_user", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], name="fk_administrative_sessions_revoker", ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('active','expired','revoked','mfa_required')", name="ck_administrative_sessions_status"),
        sa.Index("ix_administrative_sessions_user", "user_id"),
        sa.Index("ix_administrative_sessions_status", "status"),
        sa.Index("ix_administrative_sessions_expires", "idle_expires_at", "absolute_expires_at"),
        comment="Elevated administrative sessions with MFA tracking",
    )

    op.create_table(
        "administrative_actions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("actor_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", sa.String(20), nullable=False, server_default="platform_admin"),
        sa.Column("admin_session_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("action_type", sa.String(32), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("before_state", JSONB, nullable=True),
        sa.Column("after_state", JSONB, nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=False, index=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_administrative_actions_actor", ondelete="SET NULL"),
        sa.CheckConstraint("action_type IN ('create','update','delete','suspend','reactivate','transfer','revoke','approve','deny','escalate','rollback','configure')", name="ck_administrative_actions_type"),
        sa.CheckConstraint("actor_type IN ('platform_admin','security_admin','operations_admin','support_operator','billing_admin','auditor','system','automation')", name="ck_administrative_actions_actor_type"),
        sa.CheckConstraint("status IN ('pending','completed','failed','rolled_back')", name="ck_administrative_actions_status"),
        sa.Index("ix_administrative_actions_actor", "actor_user_id"),
        sa.Index("ix_administrative_actions_resource", "resource_type", "resource_id"),
        sa.Index("ix_administrative_actions_correlation", "correlation_id"),
        sa.Index("ix_administrative_actions_started", "started_at"),
        comment="Audit log of all administrative actions with before/after state",
    )

    # =========================================================================
    # ORGANIZATION ADMINISTRATION
    # =========================================================================

    op.create_table(
        "organization_administration_records",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("actor_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("previous_status", sa.String(20), nullable=True),
        sa.Column("new_status", sa.String(20), nullable=True),
        sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("approved_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("execution_result", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_org_admin_records_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_org_admin_records_actor", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], name="fk_org_admin_records_approver", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["executed_by_user_id"], ["users.id"], name="fk_org_admin_records_executor", ondelete="SET NULL"),
        sa.CheckConstraint("action IN ('create','suspend','restrict','reactivate','close','archive','metadata_update','ownership_transfer')", name="ck_org_admin_records_action"),
        sa.Index("ix_org_admin_records_org", "organization_id"),
        sa.Index("ix_org_admin_records_actor", "actor_user_id"),
        sa.Index("ix_org_admin_records_executed", "executed_at"),
        comment="Platform-level organization management action records",
    )

    # =========================================================================
    # SUPPORT ACCESS
    # =========================================================================

    op.create_table(
        "support_access_requests",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("requested_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("requested_permissions", JSONB, nullable=False, server_default="[]"),
        sa.Column("requested_resources", JSONB, nullable=True),
        sa.Column("customer_consent_required", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("customer_consent_given_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("customer_consent_given_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("approved_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approval_notes", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_support_access_requests_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], name="fk_support_access_requests_requester", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_consent_given_by_user_id"], ["users.id"], name="fk_support_access_requests_consentor", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], name="fk_support_access_requests_approver", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], name="fk_support_access_requests_revoker", ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('pending','approved','denied','expired','revoked')", name="ck_support_access_requests_status"),
        sa.Index("ix_support_access_requests_org", "organization_id"),
        sa.Index("ix_support_access_requests_status", "status"),
        sa.Index("ix_support_access_requests_requester", "requested_by_user_id"),
        sa.Index("ix_support_access_requests_expires", "expires_at"),
        comment="Customer consent-based support access requests with approval workflow",
    )

    op.create_table(
        "support_access_sessions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("operator_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("granted_permissions", JSONB, nullable=False, server_default="[]"),
        sa.Column("granted_resources", JSONB, nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("ended_reason", sa.Text(), nullable=True),
        sa.Column("actions_performed", JSONB, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["request_id"], ["support_access_requests.id"], name="fk_support_sessions_request", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_support_sessions_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["operator_user_id"], ["users.id"], name="fk_support_sessions_operator", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["ended_by_user_id"], ["users.id"], name="fk_support_sessions_ender", ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('active','expired','revoked','completed')", name="ck_support_sessions_status"),
        sa.Index("ix_support_sessions_org", "organization_id"),
        sa.Index("ix_support_sessions_operator", "operator_user_id"),
        sa.Index("ix_support_sessions_status", "status"),
        sa.Index("ix_support_sessions_expires", "expires_at"),
        comment="Time-limited, scoped support access sessions with audit trail",
    )

    # =========================================================================
    # PLATFORM CONFIGURATION & FEATURE FLAGS
    # =========================================================================

    op.create_table(
        "platform_configurations",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(128), nullable=False, unique=True),
        sa.Column("value", JSONB, nullable=True),
        sa.Column("value_type", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("is_sensitive", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_readonly", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("validation_schema", JSONB, nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("previous_version", sa.Integer(), nullable=True),
        sa.Column("changed_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=True),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["changed_by_user_id"], ["users.id"], name="fk_platform_config_changer", ondelete="RESTRICT"),
        sa.UniqueConstraint("key", name="uq_platform_configurations_key"),
        sa.Index("ix_platform_configurations_category", "category"),
        sa.Index("ix_platform_configurations_active", "is_active"),
        comment="Versioned platform configuration with audit trail",
    )

    op.create_table(
        "feature_flags",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(128), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("rollout_strategy", sa.String(32), nullable=False, server_default="global"),
        sa.Column("target_tenant_ids", JSONB, nullable=True),
        sa.Column("target_role_ids", JSONB, nullable=True),
        sa.Column("rollout_percentage", sa.Integer(), nullable=True),
        sa.Column("scheduled_activation_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_deactivation_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="inactive"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_feature_flags_creator", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], name="fk_feature_flags_updater", ondelete="SET NULL"),
        sa.CheckConstraint("rollout_strategy IN ('global','tenant','role','percentage','scheduled')", name="ck_feature_flags_rollout"),
        sa.CheckConstraint("status IN ('inactive','active','archived')", name="ck_feature_flags_status"),
        sa.Index("ix_feature_flags_status", "status"),
        sa.Index("ix_feature_flags_strategy", "rollout_strategy"),
        comment="Feature flags with controlled rollout strategies",
    )

    op.create_table(
        "feature_flag_assignments",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("flag_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("role_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("override_type", sa.String(16), nullable=False, server_default="inherit"),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("assigned_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["flag_id"], ["feature_flags.id"], name="fk_ffa_flag", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_ffa_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_ffa_role", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"], name="fk_ffa_assigner", ondelete="RESTRICT"),
        sa.CheckConstraint("override_type IN ('force_on','force_off','inherit')", name="ck_ffa_override_type"),
        sa.UniqueConstraint("flag_id", "organization_id", "role_id", name="uq_ffa_flag_org_role"),
        sa.Index("ix_ffa_flag", "flag_id"),
        sa.Index("ix_ffa_org", "organization_id"),
        sa.Index("ix_ffa_active", "is_active"),
        comment="Tenant/role-specific feature flag overrides",
    )

    # =========================================================================
    # SECURITY & INCIDENTS
    # =========================================================================

    op.create_table(
        "security_policies",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("policy_type", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("rules", JSONB, nullable=False, server_default="{}"),
        sa.Column("enforcement_mode", sa.String(16), nullable=False, server_default="enforce"),
        sa.Column("applies_to_all_tenants", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("target_tenant_ids", JSONB, nullable=True),
        sa.Column("excluded_tenant_ids", JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_security_policies_creator", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], name="fk_security_policies_updater", ondelete="SET NULL"),
        sa.CheckConstraint("policy_type IN ('mfa','session','password','api_access','tenant_isolation','data_retention','export_control','privileged_access','support_access','export_authorization')", name="ck_security_policies_type"),
        sa.CheckConstraint("enforcement_mode IN ('monitor','warn','enforce','block')", name="ck_security_policies_enforcement"),
        sa.Index("ix_security_policies_type", "policy_type"),
        sa.Index("ix_security_policies_active", "is_active"),
        comment="Platform-wide security policies with enforcement modes",
    )

    op.create_table(
        "incident_records",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("incident_number", sa.String(32), nullable=False, unique=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="open"),
        sa.Column("affected_tenant_ids", JSONB, nullable=False, server_default="[]"),
        sa.Column("affected_resources", JSONB, nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("contained_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("owner_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_to_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("evidence_vault_references", JSONB, nullable=True),
        sa.Column("evidence_summary", sa.Text(), nullable=True),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("remediation_steps", JSONB, nullable=True),
        sa.Column("lessons_learned", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("closed_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], name="fk_incident_owner", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], name="fk_incident_assignee", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["closed_by_user_id"], ["users.id"], name="fk_incident_closer", ondelete="SET NULL"),
        sa.CheckConstraint("severity IN ('info','low','medium','high','critical')", name="ck_incident_severity"),
        sa.CheckConstraint("category IN ('authentication','authorization','data_exposure','infrastructure','provider','data_integrity','compliance')", name="ck_incident_category"),
        sa.CheckConstraint("status IN ('open','investigating','contained','recovered','resolved','closed')", name="ck_incident_status"),
        sa.Index("ix_incident_records_status", "status"),
        sa.Index("ix_incident_records_severity", "severity"),
        sa.Index("ix_incident_records_detected", "detected_at"),
        sa.Index("ix_incident_records_tenant", "affected_tenant_ids"),
        comment="Security incident tracking with EvidenceVault integration",
    )

    op.create_table(
        "maintenance_windows",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("maintenance_type", sa.String(16), nullable=False, server_default="scheduled"),
        sa.Column("status", sa.String(16), nullable=False, server_default="scheduled"),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("affected_services", JSONB, nullable=False, server_default="[]"),
        sa.Column("affected_tenants", JSONB, nullable=True),
        sa.Column("notification_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notification_channels", JSONB, nullable=True),
        sa.Column("executed_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("execution_notes", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["executed_by_user_id"], ["users.id"], name="fk_mw_executor", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_mw_creator", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["cancelled_by_user_id"], ["users.id"], name="fk_mw_canceller", ondelete="SET NULL"),
        sa.CheckConstraint("maintenance_type IN ('scheduled','emergency','planned','rolling')", name="ck_mw_type"),
        sa.CheckConstraint("status IN ('scheduled','in_progress','completed','cancelled','failed')", name="ck_mw_status"),
        sa.Index("ix_mw_scheduled", "scheduled_start"),
        sa.Index("ix_mw_status", "status"),
        sa.Index("ix_mw_type", "maintenance_type"),
        comment="Scheduled and emergency maintenance windows",
    )

    # =========================================================================
    # MONITORING
    # =========================================================================

    op.create_table(
        "system_health_snapshots",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("component", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("error_rate", sa.Float(), nullable=True),
        sa.Column("throughput_rps", sa.Float(), nullable=True),
        sa.Column("queue_depth", sa.Integer(), nullable=True),
        sa.Column("metrics", JSONB, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("component IN ('api','database','queue','storage','ocr','webhook','integration','worker')", name="ck_health_component"),
        sa.CheckConstraint("status IN ('healthy','degraded','unhealthy','unknown')", name="ck_health_status"),
        sa.Index("ix_health_snapshots_component_time", "component", "recorded_at"),
        sa.Index("ix_health_snapshots_status", "status"),
        comment="Point-in-time system health snapshots for trend analysis",
    )

    # =========================================================================
    # AUDIT
    # =========================================================================

    op.create_table(
        "administrative_audit_events",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("actor_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", sa.String(20), nullable=False, server_default="platform_admin"),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=False, index=True),
        sa.Column("reason_code", sa.String(64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_admin_audit_events_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_admin_audit_events_actor", ondelete="SET NULL"),
        sa.CheckConstraint("outcome IN ('success','denied','failure')", name="ck_admin_audit_outcome"),
        sa.CheckConstraint("actor_type IN ('platform_admin','security_admin','operations_admin','support_operator','billing_admin','auditor','system','scheduler','automation')", name="ck_admin_audit_actor_type"),
        sa.Index("ix_admin_audit_events_org_time", "organization_id", "occurred_at"),
        sa.Index("ix_admin_audit_events_connection_time", "resource_id", "occurred_at"),
        sa.Index("ix_admin_audit_events_correlation", "correlation_id"),
        sa.Index("ix_admin_audit_events_type", "event_type"),
        comment="Append-only audit trail for administrative operations",
    )

    # =========================================================================
def downgrade() -> None:
    # Drop tables in reverse dependency order.
    op.drop_table("feature_flag_assignments")
    op.drop_table("feature_flags")
    op.drop_table("platform_configurations")
    op.drop_table("support_access_sessions")
    op.drop_table("support_access_requests")
    op.drop_table("administrative_audit_events")
    op.drop_table("system_health_snapshots")
    op.drop_table("maintenance_windows")
    op.drop_table("incident_records")
    op.drop_table("security_policies")
    op.drop_table("administrative_actions")
    op.drop_table("administrative_sessions")
    op.drop_table("organization_administration_records")
    op.drop_table("platform_user_assignments")
    op.drop_table("platform_permissions")
    op.drop_table("platform_roles")

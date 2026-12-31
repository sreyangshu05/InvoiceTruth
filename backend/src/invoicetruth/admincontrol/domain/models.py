"""AdminControl Domain Models.

P17-002 through P17-003 — Administrative Domain Model & Database Schema.

Defines the complete administrative control plane domain:

PLATFORM RBAC:
- PlatformRole: Platform-level roles (super_admin, platform_admin, security_admin, etc.)
- PlatformPermission: Granular permissions for platform operations
- PlatformUserAssignment: User-role assignments at platform level

ADMINISTRATIVE OPERATIONS:
- AdministrativeSession: Elevated admin sessions with MFA tracking
- AdministrativeAction: Audit log of all administrative actions

ORGANIZATION ADMINISTRATION:
- OrganizationAdministrationRecord: Platform-level org management actions

SUPPORT ACCESS:
- SupportAccessRequest: Customer consent-based support access requests
- SupportAccessSession: Time-limited, scoped support sessions

PLATFORM CONFIGURATION:
- PlatformConfiguration: Versioned platform settings
- FeatureFlag: Feature toggles with rollout strategies
- FeatureFlagAssignment: Tenant/role-specific flag overrides

SECURITY & INCIDENTS:
- SecurityPolicy: Platform-wide security policies
- IncidentRecord: Security incident tracking with EvidenceVault integration
- MaintenanceWindow: Scheduled maintenance tracking

MONITORING:
- SystemHealthSnapshot: Platform health snapshots
- MaintenanceWindow: Scheduled maintenance tracking

AUDIT:
- AdministrativeAuditEvent: Complete administrative audit trail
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
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base

# =============================================================================
# ENUMS / CONSTANTS (as CheckConstraint values)
# =============================================================================

# PlatformRole.role_type: super_admin | platform_admin | security_admin | operations_admin |
# support_operator | billing_admin | read_only_auditor
# PlatformPermission.category: platform_config | tenant_management | user_management | security |
# billing | support | audit | feature_flags | maintenance
# PlatformPermission.risk_level: low | medium | high | critical
# PlatformUserAssignment.status: active | suspended | revoked
# AdministrativeSession.status: active | expired | revoked | mfa_required
# AdministrativeAction.action_type: create | update | delete | suspend | reactivate | transfer |
# revoke | approve | deny | escalate | rollback | configure
# AdministrativeAction.status: pending | completed | failed | rolled_back
# OrganizationAdministrationRecord.action: create | suspend | restrict | reactivate | close |
# archive | metadata_update | ownership_transfer
# SupportAccessRequest.status: pending | approved | denied | expired | revoked
# SupportAccessSession.status: active | expired | revoked | completed
# FeatureFlag.status: active | inactive | archived
# FeatureFlag.rollout_strategy: global | tenant | role | percentage | scheduled
# FeatureFlagAssignment.override_type: force_on | force_off | inherit
# SecurityPolicy.policy_type: mfa | session | password | api_access | tenant_isolation |
# data_retention | export_control | privileged_access | support_access | export_authorization
# SecurityPolicy.enforcement_mode: monitor | warn | enforce | block
# IncidentRecord.severity: info | low | medium | high | critical
# IncidentRecord.status: open | investigating | contained | recovered | resolved | closed
# IncidentRecord.category: authentication | authorization | data_exposure | infrastructure |
# provider | data_integrity | compliance
# MaintenanceWindow.status: scheduled | in_progress | completed | cancelled | failed
# SystemHealthSnapshot.component: api | database | queue | storage | ocr | webhook | integration |
# worker
# SystemHealthSnapshot.status: healthy | degraded | unhealthy | unknown
# MaintenanceWindow.maintenance_type: scheduled | emergency | planned | rolling
# AdministrativeAction.status: pending | completed | failed | rolled_back
# AdministrativeAuditEvent.actor_type: platform_admin | security_admin | operations_admin |
# support_operator | billing_admin | auditor | system | automation


# =============================================================================
# PLATFORM RBAC
# =============================================================================


class PlatformRole(Base):
    """Platform-level roles for administrative access control.

    Platform roles are distinct from tenant/organization roles and grant
    platform-wide administrative capabilities.
    """

    __tablename__ = "platform_roles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal role identifier",
    )

    name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        comment="Role name (e.g., super_admin, platform_admin, security_admin)",
    )

    display_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Human-readable display name",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Detailed description of role responsibilities",
    )

    role_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "Role category: super_admin | platform_admin "
            "| security_admin | operations_admin | "
            "support_operator | billing_admin | "
            "read_only_auditor"
        ),
    )

    # Permission grants
    permissions: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="List of permission codes granted by this role",
    )

    # Constraints
    is_system: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
        comment="System roles cannot be deleted",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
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
        CheckConstraint(
            (
                "role_type IN "
                "('super_admin','platform_admin','security_ad"
                "min','operations_admin','support_operator','"
                "billing_admin','read_only_auditor')"
            ),
            name="ck_platform_roles_type",
        ),
        CheckConstraint(
            "name NOT IN ('owner','admin','member','viewer')",
            name="ck_platform_roles_reserved_names",
        ),
        Index("ix_platform_roles_type", "role_type"),
        Index("ix_platform_roles_active", "is_active"),
        {"comment": "Platform-level administrative roles with permission grants"},
    )

    def __repr__(self) -> str:
        return f"<PlatformRole name={self.name} type={self.role_type} active={self.is_active}>"


class PlatformPermission(Base):
    """Granular platform permissions for fine-grained access control."""

    __tablename__ = "platform_permissions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    code: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        comment="Permission code (e.g., platform.tenant.suspend, platform.user.impersonate)",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "Category: platform_config | "
            "tenant_management | user_management | "
            "security | billing | support | audit | "
            "feature_flags | maintenance"
        ),
    )

    risk_level: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="low",
        comment="Risk level: low | medium | high | critical",
    )

    requires_mfa: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether MFA is required to exercise this permission",
    )

    requires_dual_approval: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether dual admin approval is required",
    )

    # Audit
    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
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
        CheckConstraint(
            (
                "category IN "
                "('platform_config','tenant_management','user"
                "_management','security','billing','support',"
                "'audit','feature_flags','maintenance')"
            ),
            name="ck_platform_permissions_category",
        ),
        CheckConstraint(
            "risk_level IN ('low','medium','high','critical')",
            name="ck_platform_permissions_risk",
        ),
        Index("ix_platform_permissions_category", "category"),
        Index("ix_platform_permissions_active", "is_active"),
        {"comment": "Granular platform permissions for fine-grained access control"},
    )

    def __repr__(self) -> str:
        return (
            f"<PlatformPermission code={self.code} category={self.category} risk={self.risk_level}>"
        )


class PlatformUserAssignment(Base):
    """Assignment of platform roles to users."""

    __tablename__ = "platform_user_assignments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference to the user",
    )

    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference to the platform role",
    )

    # Assignment metadata
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="active",
        comment="active | suspended | revoked",
    )

    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Admin who made this assignment",
    )

    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Optional expiration for temporary assignments",
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    revocation_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_platform_user_assignments_user",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["role_id"],
            ["platform_roles.id"],
            name="fk_platform_user_assignments_role",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_platform_user_assignments_assigner",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_platform_user_assignments_revoker",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('active','suspended','revoked')",
            name="ck_platform_user_assignments_status",
        ),
        UniqueConstraint("user_id", "role_id", name="uq_platform_user_assignments_user_role"),
        Index("ix_platform_user_assignments_user", "user_id"),
        Index("ix_platform_user_assignments_role", "role_id"),
        Index("ix_platform_user_assignments_status", "status"),
        {"comment": "Platform role assignments for users"},
    )

    def __repr__(self) -> str:
        return (
            f"<PlatformUserAssignment user_id={self.user_id}"
            f" role_id={self.role_id} status={self.status}>"
        )


class PlatformStaffIdentity(Base):
    """Pre-provisioned staff identity from the independent platform OIDC client."""

    __tablename__ = "platform_staff_identities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, unique=True)
    issuer: Mapped[str] = mapped_column(String(512), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_platform_staff_identity_user", ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_platform_staff_identity_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("issuer", "subject", name="uq_platform_staff_identity_issuer_subject"),
        CheckConstraint(
            "status IN ('active','suspended','revoked')", name="ck_platform_staff_identity_status"
        ),
        Index("ix_platform_staff_identity_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<PlatformStaffIdentity issuer={self.issuer!r} status={self.status}>"


# =============================================================================
# ADMINISTRATIVE SESSIONS & ACTIONS
# =============================================================================


class AdministrativeSession(Base):
    """Elevated administrative sessions with MFA tracking and elevated privileges."""

    __tablename__ = "administrative_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Admin user who owns this session",
    )

    # Session identification
    session_digest: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        comment="Hash of session token",
    )

    csrf_digest: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # Elevated context
    elevated_role_ids: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="Platform role IDs granted in this elevated session",
    )

    # MFA tracking
    mfa_verified: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    mfa_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    mfa_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="totp | webauthn | recovery_code",
    )

    # Session lifecycle
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="active",
        comment="active | expired | revoked | mfa_required",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    idle_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    absolute_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    revocation_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Device/context
    user_agent: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True,
    )

    # Audit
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
            ["user_id"],
            ["users.id"],
            name="fk_administrative_sessions_user",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_administrative_sessions_revoker",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('active','expired','revoked','mfa_required')",
            name="ck_administrative_sessions_status",
        ),
        Index("ix_administrative_sessions_user", "user_id"),
        Index("ix_administrative_sessions_status", "status"),
        Index("ix_administrative_sessions_expires", "idle_expires_at", "absolute_expires_at"),
        {"comment": "Elevated administrative sessions with MFA tracking"},
    )

    def __repr__(self) -> str:
        return f"<AdministrativeSession user_id={self.user_id} status={self.status}>"


class AdministrativeAction(Base):
    """Audit log of all administrative actions with before/after state."""

    __tablename__ = "administrative_actions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    # Actor
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Admin user who performed the action",
    )

    actor_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="platform_admin",
        comment=(
            "platform_admin | security_admin | "
            "operations_admin | support_operator | "
            "billing_admin | auditor | system | "
            "automation"
        ),
    )

    # Administrative session context
    admin_session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Action details
    action_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "create | update | delete | suspend | "
            "reactivate | transfer | revoke | approve | "
            "deny | escalate | rollback | configure"
        ),
    )

    resource_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Resource type affected (e.g., platform_role, tenant, user, feature_flag)",
    )

    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # State changes
    before_state: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Resource state before action",
    )

    after_state: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Resource state after action",
    )

    # Context
    reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Business justification for action",
    )

    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    # Outcome
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
        comment="pending | completed | failed | rolled_back",
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    duration_ms: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_administrative_actions_actor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "action_type IN "
                "('create','update','delete','suspend','react"
                "ivate','transfer','revoke','approve','deny',"
                "'escalate','rollback','configure')"
            ),
            name="ck_administrative_actions_type",
        ),
        CheckConstraint(
            (
                "actor_type IN "
                "('platform_admin','security_admin','operatio"
                "ns_admin','support_operator','billing_admin'"
                ",'auditor','system','automation')"
            ),
            name="ck_administrative_actions_actor_type",
        ),
        CheckConstraint(
            "status IN ('pending','completed','failed','rolled_back')",
            name="ck_administrative_actions_status",
        ),
        Index("ix_administrative_actions_actor", "actor_user_id"),
        Index("ix_administrative_actions_resource", "resource_type", "resource_id"),
        Index("ix_administrative_actions_correlation", "correlation_id"),
        Index("ix_administrative_actions_started", "started_at"),
        {"comment": "Audit log of all administrative actions with before/after state"},
    )

    def __repr__(self) -> str:
        return (
            f"<AdministrativeAction type={self.action_type} "
            f"resource={self.resource_type}:"
            f"{self.resource_id} status={self.status}>"
        )


# =============================================================================
# ORGANIZATION ADMINISTRATION
# =============================================================================


class OrganizationAdministrationRecord(Base):
    """Platform-level organization management actions."""

    __tablename__ = "organization_administration_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "create | suspend | restrict | reactivate | "
            "close | archive | metadata_update | "
            "ownership_transfer"
        ),
    )

    # Actor
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Details
    reason: Mapped[str | None] = mapped_column(Text(), nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # State changes
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Approval workflow
    requires_approval: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=False)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Execution
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    execution_result: Mapped[str | None] = mapped_column(Text(), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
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
            name="fk_org_admin_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_org_admin_records_actor",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_org_admin_records_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["executed_by_user_id"],
            ["users.id"],
            name="fk_org_admin_records_executor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "action IN "
                "('create','suspend','restrict','reactivate',"
                "'close','archive','metadata_update','ownersh"
                "ip_transfer')"
            ),
            name="ck_org_admin_records_action",
        ),
        Index("ix_org_admin_records_org", "organization_id"),
        Index("ix_org_admin_records_actor", "actor_user_id"),
        Index("ix_org_admin_records_executed", "executed_at"),
        {"comment": "Platform-level organization management action records"},
    )

    def __repr__(self) -> str:
        return f"<OrganizationAdministrationRecord org={self.organization_id} action={self.action}>"


# =============================================================================
# SUPPORT ACCESS
# =============================================================================


class SupportAccessRequest(Base):
    """Customer consent-based support access requests with approval workflow."""

    __tablename__ = "support_access_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    # Requestor
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Support operator requesting access",
    )

    # Target
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Request details
    reason: Mapped[str] = mapped_column(Text(), nullable=False)
    requested_permissions: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="Specific permissions requested (e.g., ['documents.read', 'invoices.read'])",
    )

    requested_resources: Mapped[list[str] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Specific resource IDs or types requested",
    )

    # Customer consent
    customer_consent_required: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    customer_consent_given_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    customer_consent_given_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Approval workflow
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
        comment="pending | approved | denied | expired | revoked",
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    approval_notes: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Expiration
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="When this request expires if not acted upon",
    )

    approved_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the approved access expires",
    )

    # Revocation
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(Text(), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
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
            name="fk_support_access_requests_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_support_access_requests_requester",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["customer_consent_given_by_user_id"],
            ["users.id"],
            name="fk_support_access_requests_consentor",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_support_access_requests_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_support_access_requests_revoker",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('pending','approved','denied','expired','revoked')",
            name="ck_support_access_requests_status",
        ),
        Index("ix_support_access_requests_org", "organization_id"),
        Index("ix_support_access_requests_status", "status"),
        Index("ix_support_access_requests_requester", "requested_by_user_id"),
        Index("ix_support_access_requests_expires", "expires_at"),
        {"comment": "Customer consent-based support access requests with approval workflow"},
    )

    def __repr__(self) -> str:
        return (
            f"<SupportAccessRequest id={self.id} org={self.organization_id} status={self.status}>"
        )


class SupportAccessSession(Base):
    """Time-limited, scoped support access sessions with audit trail."""

    __tablename__ = "support_access_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    operator_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Session bounds
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Scope
    granted_permissions: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    granted_resources: Mapped[list[str] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="active",
        comment="active | expired | revoked | completed",
    )

    # Activity tracking
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Termination
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    ended_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    ended_reason: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Activity log
    actions_performed: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="Log of actions performed during this session",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["request_id"],
            ["support_access_requests.id"],
            name="fk_support_sessions_request",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_support_sessions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["operator_user_id"],
            ["users.id"],
            name="fk_support_sessions_operator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["ended_by_user_id"],
            ["users.id"],
            name="fk_support_sessions_ender",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('active','expired','revoked','completed')",
            name="ck_support_sessions_status",
        ),
        Index("ix_support_sessions_org", "organization_id"),
        Index("ix_support_sessions_operator", "operator_user_id"),
        Index("ix_support_sessions_status", "status"),
        Index("ix_support_sessions_expires", "expires_at"),
        {"comment": "Time-limited, scoped support access sessions with audit trail"},
    )

    def __repr__(self) -> str:
        return (
            f"<SupportAccessSession id={self.id} org="
            f"{self.organization_id} operator="
            f"{self.operator_user_id} status={self.status}>"
        )


# =============================================================================
# PLATFORM CONFIGURATION & FEATURE FLAGS
# =============================================================================


class PlatformConfiguration(Base):
    """Versioned platform configuration with audit trail."""

    __tablename__ = "platform_configurations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        comment="Configuration key (e.g., platform.max_upload_size_mb)",
    )

    value: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Configuration value (type varies by key)",
    )

    value_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="string | integer | float | boolean | json | duration",
    )

    description: Mapped[str | None] = mapped_column(Text(), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)

    # Validation
    is_sensitive: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=False)
    is_readonly: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=False)
    validation_schema: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # Versioning
    version: Mapped[int] = mapped_column(Integer(), nullable=False, default=1)
    previous_version: Mapped[int | None] = mapped_column(Integer(), nullable=True)

    # Change tracking
    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    change_reason: Mapped[str | None] = mapped_column(Text(), nullable=True)
    change_summary: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=True)
    effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_platform_config_changer",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("key", name="uq_platform_configurations_key"),
        Index("ix_platform_configurations_category", "category"),
        Index("ix_platform_configurations_active", "is_active"),
        {"comment": "Versioned platform configuration with audit trail"},
    )

    def __repr__(self) -> str:
        return (
            f"<PlatformConfiguration key={self.key} version={self.version} active={self.is_active}>"
        )


class FeatureFlag(Base):
    """Feature flags with controlled rollout strategies."""

    __tablename__ = "feature_flags"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        comment="Flag key (e.g., new_dashboard_ui, advanced_reporting)",
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Rollout configuration
    rollout_strategy: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="global",
        comment="global | tenant | role | percentage | scheduled",
    )

    # Targeting
    target_tenant_ids: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    target_role_ids: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    rollout_percentage: Mapped[int | None] = mapped_column(Integer(), nullable=True)

    # Scheduling
    scheduled_activation_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    scheduled_deactivation_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="inactive",
        comment="inactive | active | archived",
    )

    is_active: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=False)

    # Metadata
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_feature_flags_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_feature_flags_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "rollout_strategy IN ('global','tenant','role','percentage','scheduled')",
            name="ck_feature_flags_rollout",
        ),
        CheckConstraint(
            "status IN ('inactive','active','archived')", name="ck_feature_flags_status"
        ),
        Index("ix_feature_flags_status", "status"),
        Index("ix_feature_flags_strategy", "rollout_strategy"),
        {"comment": "Feature flags with controlled rollout strategies"},
    )

    def __repr__(self) -> str:
        return f"<FeatureFlag key={self.key} status={self.status} strategy={self.rollout_strategy}>"


class FeatureFlagAssignment(Base):
    """Tenant/role-specific feature flag overrides."""

    __tablename__ = "feature_flag_assignments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    flag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Target
    organization_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    role_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Override
    override_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="inherit",
        comment="force_on | force_off | inherit",
    )

    override_reason: Mapped[str | None] = mapped_column(Text(), nullable=True)

    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["flag_id"], ["feature_flags.id"], name="fk_ffa_flag", ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_ffa_org", ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_ffa_role", ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["assigned_by_user_id"], ["users.id"], name="fk_ffa_assigner", ondelete="RESTRICT"
        ),
        CheckConstraint(
            "override_type IN ('force_on','force_off','inherit')", name="ck_ffa_override_type"
        ),
        UniqueConstraint("flag_id", "organization_id", "role_id", name="uq_ffa_flag_org_role"),
        Index("ix_ffa_flag", "flag_id"),
        Index("ix_ffa_org", "organization_id"),
        Index("ix_ffa_active", "is_active"),
        {"comment": "Tenant/role-specific feature flag overrides"},
    )

    def __repr__(self) -> str:
        return (
            f"<FeatureFlagAssignment flag_id={self.flag_id} "
            f"org={self.organization_id} override="
            f"{self.override_type}>"
        )


# =============================================================================
# SECURITY & INCIDENTS
# =============================================================================


class SecurityPolicy(Base):
    """Platform-wide security policies with enforcement modes."""

    __tablename__ = "security_policies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    policy_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "mfa | session | password | api_access | "
            "tenant_isolation | data_retention | "
            "export_control | privileged_access | "
            "support_access | export_authorization"
        ),
    )

    description: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Policy definition
    rules: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        comment="Policy rules as structured JSON",
    )

    # Enforcement
    enforcement_mode: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="enforce",
        comment="monitor | warn | enforce | block",
    )

    # Scope
    applies_to_all_tenants: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=True)
    target_tenant_ids: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    excluded_tenant_ids: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=True)

    # Audit
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_security_policies_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_security_policies_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "policy_type IN "
                "('mfa','session','password','api_access','te"
                "nant_isolation','data_retention','export_con"
                "trol','privileged_access','support_access','"
                "export_authorization')"
            ),
            name="ck_security_policies_type",
        ),
        CheckConstraint(
            "enforcement_mode IN ('monitor','warn','enforce','block')",
            name="ck_security_policies_enforcement",
        ),
        Index("ix_security_policies_type", "policy_type"),
        Index("ix_security_policies_active", "is_active"),
        {"comment": "Platform-wide security policies with enforcement modes"},
    )

    def __repr__(self) -> str:
        return (
            f"<SecurityPolicy name={self.name} type="
            f"{self.policy_type} mode="
            f"{self.enforcement_mode}>"
        )


class IncidentRecord(Base):
    """Security incident tracking with EvidenceVault integration."""

    __tablename__ = "incident_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    # Identification
    incident_number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False)

    # Classification
    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="info | low | medium | high | critical",
    )
    category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "authentication | authorization | "
            "data_exposure | infrastructure | provider | "
            "data_integrity | compliance"
        ),
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="open",
        comment="open | investigating | contained | recovered | resolved | closed",
    )

    # Affected scope
    affected_tenant_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    affected_resources: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)

    # Timeline
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    contained_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Ownership
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Evidence
    evidence_vault_references: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, nullable=True
    )
    evidence_summary: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Resolution
    resolution_summary: Mapped[str | None] = mapped_column(Text(), nullable=True)
    root_cause: Mapped[str | None] = mapped_column(Text(), nullable=True)
    remediation_steps: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    lessons_learned: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Audit
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )
    closed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"], name="fk_incident_owner", ondelete="SET NULL"
        ),
        ForeignKeyConstraint(
            ["assigned_to_user_id"], ["users.id"], name="fk_incident_assignee", ondelete="SET NULL"
        ),
        ForeignKeyConstraint(
            ["closed_by_user_id"], ["users.id"], name="fk_incident_closer", ondelete="SET NULL"
        ),
        CheckConstraint(
            "severity IN ('info','low','medium','high','critical')", name="ck_incident_severity"
        ),
        CheckConstraint(
            (
                "category IN "
                "('authentication','authorization','data_expo"
                "sure','infrastructure','provider','data_inte"
                "grity','compliance')"
            ),
            name="ck_incident_category",
        ),
        CheckConstraint(
            "status IN ('open','investigating','contained','recovered','resolved','closed')",
            name="ck_incident_status",
        ),
        Index("ix_incident_records_status", "status"),
        Index("ix_incident_records_severity", "severity"),
        Index("ix_incident_records_detected", "detected_at"),
        Index("ix_incident_records_tenant", "affected_tenant_ids"),
        {"comment": "Security incident tracking with EvidenceVault integration"},
    )

    def __repr__(self) -> str:
        return (
            f"<IncidentRecord number={self.incident_number} "
            f"severity={self.severity} status={self.status}>"
        )


class MaintenanceWindow(Base):
    """Scheduled and emergency maintenance windows."""

    __tablename__ = "maintenance_windows"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text(), nullable=True)

    maintenance_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="scheduled",
        comment="scheduled | emergency | planned | rolling",
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="scheduled",
        comment="scheduled | in_progress | completed | cancelled | failed",
    )

    # Timing
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actual_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Scope
    affected_services: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    affected_tenants: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)

    # Communication
    notification_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notification_channels: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)

    # Execution
    executed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    execution_notes: Mapped[str | None] = mapped_column(Text(), nullable=True)

    # Audit
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text(), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["executed_by_user_id"], ["users.id"], name="fk_mw_executor", ondelete="SET NULL"
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], name="fk_mw_creator", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["cancelled_by_user_id"], ["users.id"], name="fk_mw_canceller", ondelete="SET NULL"
        ),
        CheckConstraint(
            "maintenance_type IN ('scheduled','emergency','planned','rolling')", name="ck_mw_type"
        ),
        CheckConstraint(
            "status IN ('scheduled','in_progress','completed','cancelled','failed')",
            name="ck_mw_status",
        ),
        Index("ix_mw_scheduled", "scheduled_start"),
        Index("ix_mw_status", "status"),
        Index("ix_mw_type", "maintenance_type"),
        {"comment": "Scheduled and emergency maintenance windows"},
    )

    def __repr__(self) -> str:
        return (
            f"<MaintenanceWindow name={self.name} type="
            f"{self.maintenance_type} status={self.status}>"
        )


# =============================================================================
# MONITORING
# =============================================================================


class SystemHealthSnapshot(Base):
    """Point-in-time system health snapshot for trend analysis."""

    __tablename__ = "system_health_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    component: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="api | database | queue | storage | ocr | webhook | integration | worker",
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="healthy | degraded | unhealthy | unknown",
    )

    # Metrics
    latency_ms: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    error_rate: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    throughput_rps: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    queue_depth: Mapped[int | None] = mapped_column(Integer(), nullable=True)

    # Additional metrics
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )

    __table_args__ = (
        CheckConstraint(
            (
                "component IN "
                "('api','database','queue','storage','ocr','w"
                "ebhook','integration','worker')"
            ),
            name="ck_health_component",
        ),
        CheckConstraint(
            "status IN ('healthy','degraded','unhealthy','unknown')", name="ck_health_status"
        ),
        Index("ix_health_snapshots_component_time", "component", "recorded_at"),
        Index("ix_health_snapshots_status", "status"),
        {"comment": "Point-in-time system health snapshots for trend analysis"},
    )

    def __repr__(self) -> str:
        return (
            f"<SystemHealthSnapshot component="
            f"{self.component} status={self.status} at="
            f"{self.recorded_at}>"
        )


# =============================================================================
# AUDIT
# =============================================================================


class AdministrativeAuditEvent(Base):
    """Append-only audit trail for all administrative operations.

    Immutable record of connection lifecycle, synchronization, webhook processing,
    credential management, and configuration changes.
    """

    __tablename__ = "administrative_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Event identification
    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="platform_role.created | platform_role.assigned | platform_role.revoked | "
        "connection.created | connection.authorized | "
        "connection.updated | connection.disconnected "
        "| "
        "account.mapped | account.unmapped | sync.started | sync.completed | sync.failed | "
        "webhook.received | webhook.processed | webhook.failed | credential.rotated | "
        "credential.revoked | permission.changed | mapping.updated | "
        "error.retry | error.resolved | provider.health_changed | "
        "organization.suspended | organization.reactivated | organization.closed | "
        "user.suspended | user.reactivated | membership.revoked | "
        "support_access.requested | support_access.approved | support_access.revoked | "
        "feature_flag.enabled | feature_flag.disabled | feature_flag.override | "
        "security_policy.created | security_policy.updated | security_policy.enforced | "
        "incident.created | incident.acknowledged | incident.contained | incident.resolved | "
        "maintenance.scheduled | maintenance.started | maintenance.completed | "
        "feature_flag.rollout | feature_flag.override | configuration.changed | "
        "administrative_session.created | administrative_session.revoked | "
        "administrative_action.completed | administrative_action.failed",
    )

    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
    )

    # Actor
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    actor_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="platform_admin",
        comment=(
            "platform_admin | security_admin | "
            "operations_admin | support_operator | "
            "billing_admin | auditor | system | scheduler "
            "| automation"
        ),
    )

    # Context
    resource_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Details
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # Correlation
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_admin_audit_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"], name="fk_admin_audit_events_actor", ondelete="SET NULL"
        ),
        CheckConstraint("outcome IN ('success','denied','failure')", name="ck_admin_audit_outcome"),
        CheckConstraint(
            (
                "actor_type IN "
                "('platform_admin','security_admin','operatio"
                "ns_admin','support_operator','billing_admin'"
                ",'auditor','system','scheduler','automation'"
                ")"
            ),
            name="ck_admin_audit_actor_type",
        ),
        Index("ix_admin_audit_events_org_time", "organization_id", "occurred_at"),
        Index("ix_admin_audit_events_connection_time", "resource_id", "occurred_at"),
        Index("ix_admin_audit_events_correlation", "correlation_id"),
        Index("ix_admin_audit_events_type", "event_type"),
        {"comment": "Append-only audit trail for administrative operations"},
    )

    def __repr__(self) -> str:
        return (
            f"<AdministrativeAuditEvent type="
            f"{self.event_type} outcome={self.outcome} org="
            f"{self.organization_id}>"
        )

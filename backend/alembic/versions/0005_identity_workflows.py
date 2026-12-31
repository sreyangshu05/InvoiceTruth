"""Add verification, tenant invitation, and identity audit records.

Revision ID: 0005_identity_workflows
Revises: 0004_non_unique_contact_email
Create Date: 2026-12-02

Challenge/invitation secrets are stored only as SHA-256 digests. Audit rows
contain identifiers and safe event metadata, never tokens or contact payloads.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_identity_workflows"
down_revision: str | None = "0004_non_unique_contact_email"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "email_verification_challenges",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email_lower", sa.String(254), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_email_verification_challenges"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_email_challenges_user", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("token_digest", name="uq_email_challenges_digest"),
    )
    op.create_index(
        "ix_email_verification_challenges_user_id", "email_verification_challenges", ["user_id"]
    )

    op.create_table(
        "organization_invitations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("inviter_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invited_email_lower", sa.String(254), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_organization_invitations"),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name="fk_org_invites_org", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name="fk_org_invites_role", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["inviter_user_id"], ["users.id"], name="fk_org_invites_inviter", ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("token_digest", name="uq_org_invites_digest"),
    )
    op.create_index(
        "ix_organization_invitations_organization_id",
        "organization_invitations",
        ["organization_id"],
    )
    op.create_index(
        "ix_org_invites_open_contact",
        "organization_invitations",
        ["organization_id", "invited_email_lower"],
        postgresql_where=sa.text("consumed_at IS NULL AND revoked_at IS NULL"),
    )

    op.create_table(
        "identity_audit_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("subject_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_identity_audit_events"),
        sa.CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')", name="ck_identity_audit_outcome"
        ),
        sa.CheckConstraint(
            """event_type IN (
                'identity.email_verification.requested',
                'identity.email_verification.completed',
                'organization.invitation.created',
                'organization.invitation.accepted',
                'organization.invitation.revoked',
                'membership.role.changed',
                'organization.owner.transferred',
                'identity.session.created',
                'identity.session.rotated',
                'identity.session.revoked',
                'auth.login.succeeded',
                'auth.login.failed'
            )""",
            name="ck_identity_audit_event_type",
        ),
    )
    op.create_index(
        "ix_identity_audit_events_correlation_id", "identity_audit_events", ["correlation_id"]
    )
    op.create_index(
        "ix_identity_audit_org_time", "identity_audit_events", ["organization_id", "occurred_at"]
    )
    op.execute(
        """
        CREATE FUNCTION invoicetruth_reject_identity_audit_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'identity audit events are append-only';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_identity_audit_append_only
        BEFORE UPDATE OR DELETE ON identity_audit_events
        FOR EACH ROW EXECUTE FUNCTION invoicetruth_reject_identity_audit_mutation()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_identity_audit_append_only ON identity_audit_events")
    op.execute("DROP FUNCTION IF EXISTS invoicetruth_reject_identity_audit_mutation()")
    op.drop_index("ix_identity_audit_org_time", table_name="identity_audit_events")
    op.drop_index("ix_identity_audit_events_correlation_id", table_name="identity_audit_events")
    op.drop_table("identity_audit_events")
    op.drop_index("ix_org_invites_open_contact", table_name="organization_invitations")
    op.drop_index(
        "ix_organization_invitations_organization_id", table_name="organization_invitations"
    )
    op.drop_table("organization_invitations")
    op.drop_index(
        "ix_email_verification_challenges_user_id", table_name="email_verification_challenges"
    )
    op.drop_table("email_verification_challenges")

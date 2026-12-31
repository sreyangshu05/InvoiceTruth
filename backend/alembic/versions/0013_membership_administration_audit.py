"""Allow audited membership lifecycle administration.

Revision ID: 0013_membership_admin_audit
Revises: 0012_document_review_state
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0013_membership_admin_audit"
down_revision: str | None = "0012_document_review_state"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EVENTS = (
    "'identity.email_verification.requested', "
    "'identity.email_verification.completed', "
    "'organization.created', "
    "'organization.invitation.created', "
    "'organization.invitation.accepted', "
    "'organization.invitation.revoked', "
    "'membership.role.changed', "
    "'membership.status.changed', "
    "'organization.owner.transferred', "
    "'identity.session.created', "
    "'identity.session.rotated', "
    "'identity.session.revoked', "
    "'auth.login.succeeded', "
    "'auth.login.failed'"
)


def upgrade() -> None:
    op.drop_constraint("ck_identity_audit_event_type", "identity_audit_events", type_="check")
    op.create_check_constraint(
        "ck_identity_audit_event_type",
        "identity_audit_events",
        f"event_type IN ({_EVENTS})",
    )


def downgrade() -> None:
    op.drop_constraint("ck_identity_audit_event_type", "identity_audit_events", type_="check")
    op.create_check_constraint(
        "ck_identity_audit_event_type",
        "identity_audit_events",
        "event_type IN ("
        "'identity.email_verification.requested', "
        "'identity.email_verification.completed', "
        "'organization.created', "
        "'organization.invitation.created', "
        "'organization.invitation.accepted', "
        "'organization.invitation.revoked', "
        "'membership.role.changed', "
        "'organization.owner.transferred', "
        "'identity.session.created', "
        "'identity.session.rotated', "
        "'identity.session.revoked', "
        "'auth.login.succeeded', "
        "'auth.login.failed')",
    )

"""Treat email as contact data rather than a globally unique identity.

Revision ID: 0004_non_unique_contact_email
Revises: 0003_org_memberships_roles
Create Date: 2026-12-02

Contact uniqueness is not approved. Stable identity remains the validated
provider issuer/subject pair; shared contact addresses must not merge accounts.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_non_unique_contact_email"
down_revision: str | None = "0003_org_memberships_roles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_users_email_lower", "users", type_="unique")


def downgrade() -> None:
    """Restore uniqueness; this fails safely if duplicate contacts now exist."""
    op.create_unique_constraint("uq_users_email_lower", "users", ["email_lower"])

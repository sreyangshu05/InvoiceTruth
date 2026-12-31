"""Apply tenant RLS to all tenant-owned domain tables at the current head.

Revision ID: 0048
Revises: 0047
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None

_STATE_TABLE = "phase04_tenant_rls_migration_state"
_EXCLUDED_TABLES = {
    # These are identity/session or platform-control records, not business data.
    # They have separate ownership and access workflows and are reviewed under
    # IAM-005/IAM-007 rather than being scoped by a tenant data-plane GUC.
    "administrative_audit_events",
    "browser_sessions",
    "identity_audit_events",
    "memberships",
    "organization_invitations",
    "roles",
    "role_permissions",
    "support_access_requests",
    "support_access_sessions",
}


def _ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def upgrade() -> None:
    bind = op.get_bind()
    op.create_table(
        _STATE_TABLE,
        sa.Column("table_name", sa.Text(), primary_key=True),
        sa.Column("had_rls", sa.Boolean(), nullable=False),
        sa.Column("was_forced", sa.Boolean(), nullable=False),
    )

    rows = bind.execute(
        sa.text(
            """
            SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                   bool_or(a.attname = 'organization_id') AS has_organization_id
            FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            JOIN pg_attribute AS a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
            WHERE n.nspname = current_schema()
              AND c.relkind IN ('r', 'p')
              AND a.attname IN ('organization_id', 'tenant_id')
            GROUP BY c.relname, c.relrowsecurity, c.relforcerowsecurity
            ORDER BY c.relname
            """
        )
    ).all()

    for table_name, had_rls, was_forced, has_organization_id in rows:
        if table_name in _EXCLUDED_TABLES:
            continue
        tenant_column = "organization_id" if has_organization_id else "tenant_id"
        table = _ident(table_name)
        policy = _ident(f"it_tenant_scope_0048_{table_name}")
        predicate = (
            f"{_ident(tenant_column)} = NULLIF(current_setting('app.tenant_id', true), '')::uuid"
        )
        bind.execute(
            sa.text(
                f"INSERT INTO {_ident(_STATE_TABLE)} (table_name, had_rls, was_forced) "
                "VALUES (:table_name, :had_rls, :was_forced)"
            ),
            {"table_name": table_name, "had_rls": had_rls, "was_forced": was_forced},
        )
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        policy_mode = " AS RESTRICTIVE" if had_rls else ""
        op.execute(
            f"CREATE POLICY {policy} ON {table}{policy_mode} "
            f"FOR ALL USING ({predicate}) WITH CHECK ({predicate})"
        )


def downgrade() -> None:
    bind = op.get_bind()
    state_table = _ident(_STATE_TABLE)
    rows = bind.execute(sa.text(f"SELECT table_name, had_rls, was_forced FROM {state_table}")).all()
    for table_name, had_rls, was_forced in rows:
        table = _ident(table_name)
        policy = _ident(f"it_tenant_scope_0048_{table_name}")
        op.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
        if not had_rls:
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
        elif was_forced:
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        else:
            op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    op.drop_table(_STATE_TABLE)

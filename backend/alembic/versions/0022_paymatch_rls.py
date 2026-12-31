"""Add RLS policies for PayMatch tables.

P11-037 — Security, Privacy & Financial Data Protection

Enables Row Level Security on all PayMatch tables with tenant isolation
via organization_id session variable.

Tables without direct organization_id use JOIN-based policies via FK relationships.
"""

from alembic import op
import sqlalchemy as sa

revision = "0022_paymatch_rls"
down_revision = "0021_paymatch"
branch_labels = None
depends_on = None

# Tables with direct organization_id column
TABLES_WITH_ORG_ID = [
    "financial_accounts",
    "transaction_categories",
    "categorization_rules",
    "payment_obligations",
    "payment_obligation_adjustments",
    "payment_records",
    "payment_allocations",
    "payment_allocation_history",
    "bank_statements",
    "bank_transactions",
    "payment_evidence",
    "paymatch_evidence_mappings",
    "reconciliation_sessions",
    "reconciliation_matches",
    "reconciliation_exceptions",
    "reconciliation_decisions",
    "settlement_records",
    "refund_records",
    "reversal_records",
    "chargeback_records",
    "payment_audit_events",
    "payment_status_history",
]

# Tables without organization_id - use JOIN-based policies
# Format: (table_name, fk_column, referenced_table)
TABLES_WITHOUT_ORG_ID = [
    ("financial_account_balance_history", "financial_account_id", "financial_accounts"),
    ("payment_record_evidence", "payment_record_id", "payment_records"),
    ("evidence_provenance", "payment_evidence_id", "payment_evidence"),
    ("bank_statement_imports", "bank_statement_id", "bank_statements"),
]


def upgrade() -> None:
    # Enable RLS on all tables
    for table in TABLES_WITH_ORG_ID:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
    for table, _, _ in TABLES_WITHOUT_ORG_ID:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")

    # Create RLS policies for tables with direct organization_id
    for table in TABLES_WITH_ORG_ID:
        _create_rls_policies(table, "organization_id")

    # Create JOIN-based RLS policies for tables without organization_id
    for table, fk_col, ref_table in TABLES_WITHOUT_ORG_ID:
        _create_join_rls_policies(table, fk_col, ref_table)


def _create_rls_policies(table: str, org_col: str) -> None:
    """Create standard RLS policies using direct organization_id column."""
    # SELECT policy
    op.execute(f"""
        CREATE POLICY {table}_select_policy ON {table}
        FOR SELECT
        USING ({org_col} = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
    """)

    # INSERT policy
    op.execute(f"""
        CREATE POLICY {table}_insert_policy ON {table}
        FOR INSERT
        WITH CHECK ({org_col} = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
    """)

    # UPDATE policy
    op.execute(f"""
        CREATE POLICY {table}_update_policy ON {table}
        FOR UPDATE
        USING ({org_col} = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
        WITH CHECK ({org_col} = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
    """)

    # DELETE policy
    op.execute(f"""
        CREATE POLICY {table}_delete_policy ON {table}
        FOR DELETE
        USING ({org_col} = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
    """)


def _create_join_rls_policies(table: str, fk_col: str, ref_table: str) -> None:
    """Create RLS policies using JOIN to referenced table with organization_id."""
    # SELECT policy
    op.execute(f"""
        CREATE POLICY {table}_select_policy ON {table}
        FOR SELECT
        USING (
            EXISTS (
                SELECT 1 FROM {ref_table} r
                WHERE r.id = {table}.{fk_col}
                AND r.organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
            )
        );
    """)

    # INSERT policy
    op.execute(f"""
        CREATE POLICY {table}_insert_policy ON {table}
        FOR INSERT
        WITH CHECK (
            EXISTS (
                SELECT 1 FROM {ref_table} r
                WHERE r.id = {table}.{fk_col}
                AND r.organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
            )
        );
    """)

    # UPDATE policy
    op.execute(f"""
        CREATE POLICY {table}_update_policy ON {table}
        FOR UPDATE
        USING (
            EXISTS (
                SELECT 1 FROM {ref_table} r
                WHERE r.id = {table}.{fk_col}
                AND r.organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
            )
        )
        WITH CHECK (
            EXISTS (
                SELECT 1 FROM {ref_table} r
                WHERE r.id = {table}.{fk_col}
                AND r.organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
            )
        );
    """)

    # DELETE policy
    op.execute(f"""
        CREATE POLICY {table}_delete_policy ON {table}
        FOR DELETE
        USING (
            EXISTS (
                SELECT 1 FROM {ref_table} r
                WHERE r.id = {table}.{fk_col}
                AND r.organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
            )
        );
    """)


def downgrade() -> None:
    # Drop all RLS policies
    for table in TABLES_WITH_ORG_ID:
        op.execute(f"DROP POLICY IF EXISTS {table}_select_policy ON {table};")
        op.execute(f"DROP POLICY IF EXISTS {table}_insert_policy ON {table};")
        op.execute(f"DROP POLICY IF EXISTS {table}_update_policy ON {table};")
        op.execute(f"DROP POLICY IF EXISTS {table}_delete_policy ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

    for table, _, _ in TABLES_WITHOUT_ORG_ID:
        op.execute(f"DROP POLICY IF EXISTS {table}_select_policy ON {table};")
        op.execute(f"DROP POLICY IF EXISTS {table}_insert_policy ON {table};")
        op.execute(f"DROP POLICY IF EXISTS {table}_update_policy ON {table};")
        op.execute(f"DROP POLICY IF EXISTS {table}_delete_policy ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

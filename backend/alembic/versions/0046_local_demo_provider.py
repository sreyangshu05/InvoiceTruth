"""Seed the free offline IntegrationHub demo connector.

Revision ID: 0046
Revises: 0045
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("""
        INSERT INTO integration_providers (
            name, display_name, description, category, auth_method,
            supported_countries, supported_currencies, supported_resources,
            webhook_support, historical_data_access, sandbox_available,
            known_restrictions, compliance_notes, status, version
        ) VALUES (
            'invoicetruth_demo', 'InvoiceTruth Local Demo',
            'Offline connector with synthetic records for exercising IntegrationHub.',
            'business_app', 'custom', '[]'::jsonb, '["USD"]'::jsonb,
            '["customer","supplier","invoice","bill","payment","transaction"]'::jsonb,
            false, true, true,
            'Synthetic data only. Does not connect to an external provider.',
            'No real customer or financial data is used.', 'active', '1'
        )
        ON CONFLICT (name) DO UPDATE SET
            display_name = EXCLUDED.display_name,
            description = EXCLUDED.description,
            supported_resources = EXCLUDED.supported_resources,
            known_restrictions = EXCLUDED.known_restrictions,
            compliance_notes = EXCLUDED.compliance_notes,
            status = 'active'
    """))
    op.execute(sa.text("""
        INSERT INTO integration_definitions (
            provider_id, code, name, description, connection_type, sync_direction,
            default_sync_interval_minutes, supported_sync_strategies, required_scopes,
            optional_scopes, supports_incremental_sync, supports_full_sync,
            supports_real_time, version, is_active
        )
        SELECT id, 'offline_demo', 'Offline synthetic data',
            'Pull generated sample invoices, customers, suppliers, bills, payments and transactions.',
            'api_key', 'pull', 60,
            '["incremental","full"]'::jsonb, '[]'::jsonb, '[]'::jsonb,
            true, true, false, '1', true
        FROM integration_providers WHERE name = 'invoicetruth_demo'
        ON CONFLICT (provider_id, code) DO UPDATE SET
            name = EXCLUDED.name,
            description = EXCLUDED.description,
            is_active = true
    """))


def downgrade() -> None:
    op.execute(sa.text("""
        DELETE FROM integration_definitions
        WHERE code = 'offline_demo'
          AND provider_id = (SELECT id FROM integration_providers WHERE name = 'invoicetruth_demo')
    """))
    op.execute(sa.text("DELETE FROM integration_providers WHERE name = 'invoicetruth_demo'"))


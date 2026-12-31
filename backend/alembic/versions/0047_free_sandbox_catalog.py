"""Add free external provider sandbox catalog entries.

Revision ID: 0047
Revises: 0046
"""
from __future__ import annotations

import json
from alembic import op
import sqlalchemy as sa

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None

PROVIDERS = (
    ("plaid", "Plaid Sandbox", "Free Plaid sandbox for synthetic banking data.", "banking", "custom", "https://plaid.com/docs/sandbox/", ["US", "CA", "GB", "FR", "ES", "IE", "NL"], ["USD", "CAD", "GBP", "EUR"], ["bank_account", "transaction", "account_balance", "identity", "investment_holding", "liability"], True),
    ("quickbooks", "QuickBooks Online Sandbox", "QuickBooks developer sandbox company with sample data.", "accounting", "oauth2", "https://developer.intuit.com/app/developer/qbo/docs/develop/sandboxes/manage-your-sandboxes.html", ["US", "CA", "GB", "AU", "FR", "IN", "MX"], ["USD", "CAD", "GBP", "EUR", "AUD", "INR", "MXN"], ["accounting_organization", "chart_of_accounts", "supplier", "customer", "invoice", "bill", "credit_note", "payment", "journal_entry"], True),
    ("xero", "Xero Demo Company", "Xero developer demo company for API integration development.", "accounting", "oauth2", "https://developer.xero.com/documentation/development-accounts/", ["AU", "NZ", "GB", "US", "CA", "SG", "ZA", "HK", "IE", "FI", "NO", "SE", "DK"], ["AUD", "NZD", "GBP", "USD", "CAD", "SGD", "ZAR", "HKD", "EUR"], ["accounting_organization", "chart_of_accounts", "supplier", "customer", "invoice", "bill", "credit_note", "payment", "bank_transaction"], True),
    ("stripe", "Stripe Sandbox / Test Mode", "Isolated test data and test API keys; no real payment transactions.", "payment_gateway", "api_key", "https://docs.stripe.com/sandboxes", ["US", "CA", "GB", "AU", "IN"], ["USD", "CAD", "GBP", "AUD", "INR"], ["payment_gateway_account", "transaction", "refund", "dispute", "payout", "customer"], True),
    ("razorpay", "Razorpay Test Mode", "Test API keys and simulated payment activity; no real money moves.", "payment_gateway", "api_key", "https://razorpay.com/docs/x/dashboard/test-mode/", ["IN"], ["INR"], ["payment_gateway_account", "transaction", "refund", "settlement", "customer"], True),
)


def upgrade() -> None:
    bind = op.get_bind()
    for name, display, description, category, auth_method, docs, countries, currencies, resources, sandbox in PROVIDERS:
        bind.execute(sa.text("""
            INSERT INTO integration_providers (
                name, display_name, description, category, auth_method, documentation_url,
                supported_countries, supported_currencies, supported_resources,
                webhook_support, historical_data_access, sandbox_available,
                known_restrictions, status, version
            ) VALUES (
                :name, :display, :description, :category, :auth_method, :docs,
                CAST(:countries AS jsonb), CAST(:currencies AS jsonb), CAST(:resources AS jsonb),
                false, true, :sandbox, 'Test/sandbox credentials only for local development.', 'active', '1'
            ) ON CONFLICT (name) DO UPDATE SET
                display_name=EXCLUDED.display_name, description=EXCLUDED.description,
                documentation_url=EXCLUDED.documentation_url, supported_resources=EXCLUDED.supported_resources,
                sandbox_available=EXCLUDED.sandbox_available, known_restrictions=EXCLUDED.known_restrictions,
                status='active'
        """), {"name": name, "display": display, "description": description,
                "category": category, "auth_method": auth_method, "docs": docs,
                "countries": json.dumps(countries), "currencies": json.dumps(currencies),
                "resources": json.dumps(resources), "sandbox": sandbox})
        provider_id = bind.scalar(sa.text("SELECT id FROM integration_providers WHERE name=:name"), {"name": name})
        definition_type = "hybrid" if name == "plaid" else auth_method
        bind.execute(sa.text("""
            INSERT INTO integration_definitions (
                provider_id, code, name, description, connection_type, sync_direction,
                default_sync_interval_minutes, supported_sync_strategies, required_scopes,
                optional_scopes, supports_incremental_sync, supports_full_sync,
                supports_real_time, version, is_active
            ) VALUES (
                :provider_id, :code, :name, :description, :connection_type, 'pull', 60,
                '["incremental","full"]'::jsonb, '[]'::jsonb, '[]'::jsonb, true, true, false, '1', true
            ) ON CONFLICT (provider_id, code) DO UPDATE SET
                name=EXCLUDED.name, description=EXCLUDED.description, is_active=true
        """), {"provider_id": provider_id, "code": name + "_sandbox",
                "name": display, "description": description,
                "connection_type": definition_type})


def downgrade() -> None:
    bind = op.get_bind()
    for name, *_ in PROVIDERS:
        bind.execute(sa.text("DELETE FROM integration_definitions WHERE provider_id=(SELECT id FROM integration_providers WHERE name=:name)"), {"name": name})
        bind.execute(sa.text("DELETE FROM integration_providers WHERE name=:name"), {"name": name})


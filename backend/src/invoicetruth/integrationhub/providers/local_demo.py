"""Offline synthetic provider for exercising IntegrationHub without credentials.

This adapter never makes network requests and must not be used as a real source
of financial or business records.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from invoicetruth.integrationhub.sdk.base import (
    AuthResult,
    ConnectionValidationResult,
    ProviderAdapter,
    ProviderCapability,
    RetrievalResult,
)


class LocalDemoProvider(ProviderAdapter):
    @property
    def provider_name(self) -> str:
        return "invoicetruth_demo"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name=self.provider_name,
            category="business_app",
            auth_methods=frozenset({"custom"}),
            supported_countries=frozenset(),
            supported_currencies=frozenset({"USD"}),
            supported_resources=frozenset(
                {"customer", "supplier", "invoice", "bill", "payment", "transaction"}
            ),
            supports_webhooks=False,
            supported_webhook_events=None,
            supports_historical_sync=True,
            max_historical_days=None,
            rate_limit_rpm=None,
            rate_limit_rpd=None,
            sandbox_available=True,
            estimated_cost_per_sync="0",
            cost_currency="USD",
        )

    @property
    def supported_capabilities(self) -> list[str]:
        return ["resource.list", "sync.incremental", "sync.full"]

    async def initiate_oauth(
        self,
        connection_id: UUID,
        redirect_uri: str,
        scopes: list[str],
        state: str,
        pkce_challenge: str | None = None,
        pkce_challenge_method: str | None = None,
    ) -> str:
        raise NotImplementedError("The offline demo connector does not use OAuth.")

    async def exchange_authorization_code(
        self, connection_id: UUID, code: str, redirect_uri: str, pkce_verifier: str | None = None
    ) -> AuthResult:
        return AuthResult(success=False, error="The offline demo connector does not use OAuth.")

    async def refresh_tokens(self, connection_id: UUID, refresh_token: str) -> AuthResult:
        return AuthResult(success=False, error="The offline demo connector does not use tokens.")

    async def revoke_tokens(self, connection_id: UUID, token: str) -> bool:
        return True

    async def validate_api_key(
        self, connection_id: UUID, api_key: str
    ) -> ConnectionValidationResult:
        return ConnectionValidationResult(
            valid=False, error="The offline demo connector does not use API keys."
        )

    async def validate_connection(self, connection_id: UUID) -> ConnectionValidationResult:
        return ConnectionValidationResult(valid=True, provider_org_id="local-demo")

    async def get_granted_scopes(self, connection_id: UUID) -> list[str]:
        return []

    async def check_permission(self, connection_id: UUID, capability: str) -> bool:
        return capability in self.supported_capabilities

    def _sample_resources(self, connection_id: UUID, resource_type: str) -> list[dict[str, object]]:
        seed = str(connection_id)[:8]
        examples = {
            "customer": [
                {
                    "id": f"demo-customer-{seed}-001",
                    "name": "Northwind Repair",
                    "email": "ap@example.test",
                    "status": "active",
                },
                {
                    "id": f"demo-customer-{seed}-002",
                    "name": "Bluebird Workshop",
                    "email": "billing@example.test",
                    "status": "active",
                },
            ],
            "supplier": [
                {"id": f"demo-supplier-{seed}-001", "name": "Sample Parts Co.", "status": "active"},
            ],
            "invoice": [
                {
                    "id": f"demo-invoice-{seed}-001",
                    "invoice_number": "DEMO-1001",
                    "customer": "Northwind Repair",
                    "amount": 125.5,
                    "currency": "USD",
                    "status": "open",
                },
                {
                    "id": f"demo-invoice-{seed}-002",
                    "invoice_number": "DEMO-1002",
                    "customer": "Bluebird Workshop",
                    "amount": 89.0,
                    "currency": "USD",
                    "status": "paid",
                },
            ],
            "bill": [
                {
                    "id": f"demo-bill-{seed}-001",
                    "bill_number": "DEMO-B-201",
                    "supplier": "Sample Parts Co.",
                    "amount": 42.75,
                    "currency": "USD",
                    "status": "open",
                },
            ],
            "payment": [
                {
                    "id": f"demo-payment-{seed}-001",
                    "invoice_number": "DEMO-1002",
                    "amount": 89.0,
                    "currency": "USD",
                    "status": "succeeded",
                },
            ],
            "transaction": [
                {
                    "id": f"demo-transaction-{seed}-001",
                    "description": "Sample card payment",
                    "amount": 89.0,
                    "currency": "USD",
                    "status": "posted",
                },
            ],
        }
        return examples.get(resource_type, [])

    async def list_resources(
        self,
        connection_id: UUID,
        resource_type: str,
        *,
        cursor: str | None = None,
        limit: int = 100,
        filters: dict | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> RetrievalResult:
        if resource_type not in self.capability.supported_resources:
            return RetrievalResult(resources=[])
        resources = self._sample_resources(connection_id, resource_type)
        start = int(cursor or 0)
        page = resources[start : start + limit]
        next_index = start + len(page)
        return RetrievalResult(
            resources=page,
            next_cursor=str(next_index) if next_index < len(resources) else None,
            has_more=next_index < len(resources),
            total_count=len(resources),
        )

    async def get_resource(
        self, connection_id: UUID, resource_type: str, external_id: str
    ) -> dict | None:
        return next(
            (
                item
                for item in self._sample_resources(connection_id, resource_type)
                if item["id"] == external_id
            ),
            None,
        )

    async def get_resource_count(
        self, connection_id: UUID, resource_type: str, filters: dict | None = None
    ) -> int:
        return len(self._sample_resources(connection_id, resource_type))

    async def validate_checkpoint(
        self, connection_id: UUID, resource_type: str, checkpoint: str
    ) -> bool:
        return True

    async def get_sync_checkpoint(self, connection_id: UUID, resource_type: str) -> str | None:
        return datetime.now(UTC).isoformat()

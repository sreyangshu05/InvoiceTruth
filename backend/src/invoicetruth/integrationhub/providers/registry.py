"""IntegrationHub Provider Registry Initialization.

P16-005 — Integration Capability Registry & Provider Discovery.

Auto-registers free-tier supported providers:
- Banking: Plaid (sandbox)
- Accounting: QuickBooks Online (sandbox), Xero (demo)
- Payment Gateway: Stripe (test mode), Razorpay (test mode)
"""

from __future__ import annotations

import logging

from invoicetruth.core.config import get_settings
from invoicetruth.integrationhub.providers.accounting.quickbooks import (
    QuickBooksConfig,
    QuickBooksProvider,
)
from invoicetruth.integrationhub.providers.accounting.xero import XeroConfig, XeroProvider
from invoicetruth.integrationhub.providers.banking.plaid import PlaidConfig, PlaidProvider
from invoicetruth.integrationhub.providers.local_demo import LocalDemoProvider
from invoicetruth.integrationhub.providers.payment.razorpay import RazorpayConfig, RazorpayProvider
from invoicetruth.integrationhub.providers.payment.stripe import StripeConfig, StripeProvider
from invoicetruth.integrationhub.sdk.registry import provider_registry

_logger = logging.getLogger(__name__)

_initialized = False


def initialize_provider_registry() -> None:
    """Initialize the global provider registry with free-tier supported providers.

    Called on application startup. Only explicitly configured adapters are registered.
    """
    global _initialized
    if _initialized:
        _logger.warning("Provider registry already initialized")
        return

    settings = get_settings()

    # Always available offline connector for local, synthetic end-to-end use.
    provider_registry.register_adapter(LocalDemoProvider())

    # Register Plaid (Banking) - Free Sandbox
    if (
        settings.integration_plaid_enabled
        and settings.plaid_client_id
        and settings.plaid_secret
        and settings.plaid_environment == "sandbox"
    ):
        _register_plaid(settings)
    elif settings.integration_plaid_enabled:
        _logger.warning("Plaid adapter needs sandbox client ID, secret, and sandbox environment")

    # Register QuickBooks Online (Accounting) - Free Sandbox
    if (
        settings.integration_quickbooks_enabled
        and settings.quickbooks_client_id
        and settings.quickbooks_client_secret
        and settings.quickbooks_environment == "sandbox"
    ):
        _register_quickbooks(settings)
    elif settings.integration_quickbooks_enabled:
        _logger.warning("QuickBooks adapter needs development credentials and sandbox environment")

    # Register Xero (Accounting) - Free Demo Company
    if (
        settings.integration_xero_enabled
        and settings.xero_client_id
        and settings.xero_client_secret
    ):
        _register_xero(settings)
    elif settings.integration_xero_enabled:
        _logger.warning("Xero adapter needs developer app client ID and client secret")

    # Register payment adapters when explicitly enabled. Per-connection test
    # credentials are collected and encrypted by the IntegrationHub UI.
    if settings.integration_stripe_enabled:
        _register_stripe(settings)

    # Register Razorpay (Payment Gateway) - Free Test Mode
    if settings.integration_razorpay_enabled and settings.razorpay_environment == "test":
        _register_razorpay(settings)

    _initialized = True
    _logger.info(
        "IntegrationHub provider registry initialized",
        extra={"stages": _list_registered_providers()},
    )


def _register_plaid(settings) -> None:
    """Register Plaid banking provider."""
    try:
        plaid_config = PlaidConfig(
            client_id=settings.plaid_client_id,
            secret=settings.plaid_secret,
            environment=settings.plaid_environment,
            webhook_url=settings.plaid_webhook_url or None,
            products=settings.plaid_products.split(",")
            if settings.plaid_products
            else ["transactions"],
            country_codes=settings.plaid_country_codes.split(",")
            if settings.plaid_country_codes
            else ["US"],
            redirect_uri=settings.plaid_redirect_uri or None,
        )
        provider = PlaidProvider(plaid_config)
        provider_registry.register_adapter(provider)
        _logger.info("Registered Plaid banking provider (sandbox)")
    except Exception as e:
        _logger.warning("Failed to register Plaid provider", extra={"error": str(e)})


def _register_quickbooks(settings) -> None:
    """Register QuickBooks Online accounting provider."""
    try:
        qb_config = QuickBooksConfig(
            client_id=settings.quickbooks_client_id,
            client_secret=settings.quickbooks_client_secret,
            environment=settings.quickbooks_environment,
            redirect_uri=settings.quickbooks_redirect_uri or None,
            webhook_url=settings.quickbooks_webhook_url or None,
            realm_id=settings.quickbooks_realm_id or None,
        )
        provider = QuickBooksProvider(qb_config)
        provider_registry.register_adapter(provider)
        _logger.info("Registered QuickBooks Online accounting provider (sandbox)")
    except Exception as e:
        _logger.warning("Failed to register QuickBooks provider", extra={"error": str(e)})


def _register_xero(settings) -> None:
    """Register Xero accounting provider."""
    try:
        xero_config = XeroConfig(
            client_id=settings.xero_client_id,
            client_secret=settings.xero_client_secret,
            redirect_uri=settings.xero_redirect_uri or None,
            webhook_url=settings.xero_webhook_url or None,
            tenant_id=settings.xero_tenant_id or None,
        )
        provider = XeroProvider(xero_config)
        provider_registry.register_adapter(provider)
        _logger.info("Registered Xero accounting provider (demo company)")
    except Exception as e:
        _logger.warning("Failed to register Xero provider", extra={"error": str(e)})


def _register_stripe(settings) -> None:
    """Register Stripe payment gateway provider."""
    try:
        stripe_config = StripeConfig(
            secret_key=settings.stripe_secret_key or "",
            publishable_key=settings.stripe_publishable_key or None,
            webhook_secret=settings.stripe_webhook_secret or None,
            api_version=settings.stripe_api_version,
        )
        provider = StripeProvider(stripe_config)
        provider_registry.register_adapter(provider)
        _logger.info("Registered Stripe payment gateway provider (test mode)")
    except Exception as e:
        _logger.warning("Failed to register Stripe provider", extra={"error": str(e)})


def _register_razorpay(settings) -> None:
    """Register Razorpay payment gateway provider."""
    try:
        rzp_config = RazorpayConfig(
            key_id=settings.razorpay_key_id or "",
            key_secret=settings.razorpay_key_secret or "",
            webhook_secret=settings.razorpay_webhook_secret or None,
            environment=settings.razorpay_environment,
        )
        provider = RazorpayProvider(rzp_config)
        provider_registry.register_adapter(provider)
        _logger.info("Registered Razorpay payment gateway provider (test mode)")
    except Exception as e:
        _logger.warning("Failed to register Razorpay provider", extra={"error": str(e)})


def _list_registered_providers() -> dict[str, list[str]]:
    """List registered providers per stage for logging."""
    return {
        "banking": [
            a.provider_name
            for a in provider_registry._adapters.values()
            if a.capability.category == "banking"
        ],
        "accounting": [
            a.provider_name
            for a in provider_registry._adapters.values()
            if a.capability.category == "accounting"
        ],
        "payment_gateway": [
            a.provider_name
            for a in provider_registry._adapters.values()
            if a.capability.category == "payment_gateway"
        ],
    }


def shutdown_provider_registry() -> None:
    """Shutdown the provider registry (cleanup connections, etc.)."""
    global _initialized
    if _initialized:
        _logger.info("Shutting down IntegrationHub provider registry")
        _initialized = False

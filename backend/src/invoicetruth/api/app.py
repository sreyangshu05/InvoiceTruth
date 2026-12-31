from __future__ import annotations

from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI, status
from fastapi.responses import JSONResponse

from invoicetruth.admincontrol.api.dependencies import require_platform_staff_session
from invoicetruth.admincontrol.api.platform_auth import router as platform_auth_router
from invoicetruth.admincontrol.api.routes import (
    audit as admin_audit,
)
from invoicetruth.admincontrol.api.routes import (
    billing as admin_billing,
)
from invoicetruth.admincontrol.api.routes import (
    config as admin_config,
)
from invoicetruth.admincontrol.api.routes import (
    dashboard as admin_dashboard,
)
from invoicetruth.admincontrol.api.routes import (
    incidents as admin_incidents,
)
from invoicetruth.admincontrol.api.routes import (
    monitoring as admin_monitoring,
)
from invoicetruth.admincontrol.api.routes import (
    rbac as admin_rbac,
)
from invoicetruth.admincontrol.api.routes import (
    security as admin_security,
)
from invoicetruth.admincontrol.api.routes import (
    support as admin_support,
)
from invoicetruth.admincontrol.api.routes import (
    tenants as admin_tenants,
)
from invoicetruth.admincontrol.api.routes import (
    users as admin_users,
)
from invoicetruth.api.middleware import CorrelationIdMiddleware
from invoicetruth.api.routes import (
    auth,
    dashboard,
    documents,
    health,
    jobs,
    organizations,
    payments,
    users,
    workspace_search,
)
from invoicetruth.api.security import apply_security
from invoicetruth.billing.api.routes.addons import router as addons_router
from invoicetruth.billing.api.routes.admin import router as admin_router
from invoicetruth.billing.api.routes.analytics import router as analytics_router
from invoicetruth.billing.api.routes.coupons import router as coupons_router
from invoicetruth.billing.api.routes.discounts import router as discounts_router
from invoicetruth.billing.api.routes.invoices import router as invoices_router
from invoicetruth.billing.api.routes.payments import router as billing_payments_router
from invoicetruth.billing.api.routes.prices import router as prices_router
from invoicetruth.billing.api.routes.products import router as products_router
from invoicetruth.billing.api.routes.subscriptions import router as subscriptions_router
from invoicetruth.billing.api.routes.tax import router as tax_router
from invoicetruth.billing.api.routes.usage import router as usage_router
from invoicetruth.billing.api.routes.webhooks import router as billing_webhooks_router
from invoicetruth.businesspulse.api.routes import (
    ai_insights as businesspulse_ai_insights,
)
from invoicetruth.businesspulse.api.routes import (
    dashboards as businesspulse_dashboards,
)
from invoicetruth.businesspulse.api.routes import (
    delivery as businesspulse_delivery,
)
from invoicetruth.businesspulse.api.routes import (
    discrepancy as businesspulse_discrepancy,
)
from invoicetruth.businesspulse.api.routes import (
    financial as businesspulse_financial,
)
from invoicetruth.businesspulse.api.routes import (
    forecasting as businesspulse_forecasting,
)
from invoicetruth.businesspulse.api.routes import (
    forecasting_engines as businesspulse_forecasting_engines,
)
from invoicetruth.businesspulse.api.routes import (
    payment as businesspulse_payment,
)
from invoicetruth.businesspulse.api.routes import (
    procurement as businesspulse_procurement,
)
from invoicetruth.businesspulse.api.routes import (
    reporting as businesspulse_reporting,
)
from invoicetruth.core.config import ConfigurationError, get_settings, reset_settings_cache
from invoicetruth.core.errors import register_exception_handlers
from invoicetruth.core.logging import configure_logging, get_logger
from invoicetruth.db.session import configure_session, dispose_engine
from invoicetruth.deliveryproof.api.routes import router as deliveryproof_router
from invoicetruth.discrepancyiq.api import discrepancyiq_router
from invoicetruth.entitylink.api.routes import router as entitylink_router
from invoicetruth.evidencevault.api import evidencevault_router
from invoicetruth.integrationhub.api.routes import (
    accounts as integration_accounts,
)
from invoicetruth.integrationhub.api.routes import (
    connections as integration_connections,
)
from invoicetruth.integrationhub.api.routes import (
    credentials as integration_credentials,
)
from invoicetruth.integrationhub.api.routes import (
    mappings as integration_mappings,
)
from invoicetruth.integrationhub.api.routes import (
    oauth as integration_oauth,
)
from invoicetruth.integrationhub.api.routes import (
    providers as integration_providers,
)
from invoicetruth.integrationhub.api.routes import (
    sync as integration_sync,
)
from invoicetruth.integrationhub.api.routes import (
    webhooks as integration_webhooks,
)
from invoicetruth.integrationhub.providers.registry import (
    initialize_provider_registry as initialize_integrationhub_provider_registry,
)
from invoicetruth.jobs.handlers import register_truthocr_handlers
from invoicetruth.notifications.api.routes.notifications import router as notifications_router
from invoicetruth.notifications.api.routes.preferences import (
    router as notification_preferences_router,
)
from invoicetruth.purchaseverify.api.routes import router as purchaseverify_router
from invoicetruth.truthocr.api import truthocr_router
from invoicetruth.truthocr.providers.registry import (
    initialize_provider_registry as initialize_truthocr_provider_registry,
)
from invoicetruth.truthocr.providers.registry import (
    shutdown_provider_registry as shutdown_truthocr_provider_registry,
)
from invoicetruth.workflowflow.api import workflowflow_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(
        settings.service_name,
        settings.service_version,
        settings.environment.value,
        settings.log_level,
    )
    configure_session(settings)
    register_truthocr_handlers()
    initialize_truthocr_provider_registry()
    initialize_integrationhub_provider_registry()
    app.state.settings = settings
    get_logger().info("api_started")
    try:
        yield
    finally:
        shutdown_truthocr_provider_registry()
        dispose_engine()
        get_logger().info("api_stopped")


def create_app() -> FastAPI:
    try:
        settings = get_settings()
    except ConfigurationError as exc:
        failed = FastAPI(title="InvoiceTruth API", docs_url=None, redoc_url=None)

        @failed.get("/healthz")
        def config_failed() -> JSONResponse:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "configuration_invalid"},
            )

        failed.state.startup_error = str(exc)
        return failed

    app = FastAPI(
        title="InvoiceTruth API",
        version=settings.service_version,
        lifespan=lifespan,
        docs_url="/api/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.docs_enabled else None,
    )
    app.add_middleware(CorrelationIdMiddleware)
    apply_security(app, settings)
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(jobs.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(organizations.router)
    app.include_router(platform_auth_router)
    app.include_router(documents.router)
    app.include_router(workspace_search.router)
    app.include_router(dashboard.router)
    app.include_router(payments.router)
    app.include_router(products_router)
    app.include_router(prices_router)
    app.include_router(subscriptions_router)
    app.include_router(usage_router)
    app.include_router(invoices_router)
    app.include_router(billing_payments_router)
    app.include_router(billing_webhooks_router)
    app.include_router(admin_router)
    for admincontrol_router in (
        admin_dashboard.router,
        admin_tenants.router,
        admin_users.router,
        admin_support.router,
        admin_config.router,
        admin_security.router,
        admin_incidents.router,
        admin_monitoring.router,
        admin_audit.router,
        admin_billing.router,
        admin_rbac.router,
    ):
        app.include_router(
            admincontrol_router,
            dependencies=[Depends(require_platform_staff_session)],
        )
    app.include_router(analytics_router)
    app.include_router(coupons_router)
    app.include_router(discounts_router)
    app.include_router(addons_router)
    app.include_router(tax_router)
    app.include_router(truthocr_router)
    app.include_router(entitylink_router)
    app.include_router(purchaseverify_router)
    app.include_router(deliveryproof_router)
    app.include_router(discrepancyiq_router)
    app.include_router(workflowflow_router)
    app.include_router(evidencevault_router)
    for businesspulse_router in (
        businesspulse_dashboards.router,
        businesspulse_financial.router,
        businesspulse_procurement.router,
        businesspulse_delivery.router,
        businesspulse_payment.router,
        businesspulse_discrepancy.router,
        businesspulse_forecasting.router,
        businesspulse_forecasting_engines.router,
        businesspulse_ai_insights.router,
        businesspulse_reporting.router,
    ):
        app.include_router(businesspulse_router)
    for integrationhub_router in (
        integration_providers.router,
        integration_connections.router,
        integration_accounts.router,
        integration_sync.router,
        integration_mappings.router,
        integration_credentials.router,
        integration_oauth.router,
        integration_webhooks.router,
    ):
        app.include_router(integrationhub_router)
    app.include_router(notification_preferences_router)
    app.include_router(notifications_router)
    return app


app = create_app()


def run() -> None:
    reset_settings_cache()
    settings = get_settings()
    uvicorn.run(
        "invoicetruth.api.app:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.environment.value == "development",
    )

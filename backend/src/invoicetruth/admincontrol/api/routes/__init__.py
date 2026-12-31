"""AdminControl API Routes Package."""

from invoicetruth.admincontrol.api.routes import (
    audit,
    billing,
    config,
    dashboard,
    incidents,
    monitoring,
    rbac,
    security,
    support,
    tenants,
    users,
)

__all__ = [
    "rbac",
    "tenants",
    "users",
    "support",
    "config",
    "security",
    "incidents",
    "monitoring",
    "audit",
    "billing",
    "dashboard",
]

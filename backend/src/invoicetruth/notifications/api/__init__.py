"""Notification API Package."""

from invoicetruth.notifications.api.routes import (
    admin,
    notifications,
    preferences,
    providers,
    templates,
    webhooks,
)

__all__ = [
    "notifications",
    "preferences",
    "templates",
    "providers",
    "admin",
    "webhooks",
]

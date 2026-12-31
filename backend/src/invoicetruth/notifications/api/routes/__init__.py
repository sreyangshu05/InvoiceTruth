"""Notification API Routes Package."""

from invoicetruth.notifications.api.routes import (
    admin,
    notifications,
    preferences,
    providers,
    push,
    realtime,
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
    "realtime",
    "push",
]

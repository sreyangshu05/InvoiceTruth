"""BusinessPulse API Routes.

P15-006 — Executive Dashboard Architecture
P15-007 to P15-012 — Financial Intelligence & Analytics
P15-013 to P15-017 — Procurement & Supplier Intelligence
P15-018 to P15-021 — Delivery & Operational Intelligence
P15-022 to P15-025 — Payment & Reconciliation Intelligence
P15-026 to P15-029 — Discrepancy & Risk Intelligence
P15-030 to P15-035 — Forecasting & AI-Assisted Intelligence
P15-036 — BusinessPulse Reporting Engine
P15-037 — Custom Report Builder
P15-039 — Scheduled Reports & Export
P15-040 — BusinessPulse Main Dashboard & Navigation

REST API routes for all BusinessPulse functionality.
"""

from __future__ import annotations

from invoicetruth.businesspulse.api.routes import (
    ai_insights,
    dashboards,
    delivery,
    discrepancy,
    financial,
    forecasting,
    forecasting_engines,
    payment,
    procurement,
    reporting,
)

__all__ = [
    "dashboards",
    "financial",
    "procurement",
    "delivery",
    "payment",
    "discrepancy",
    "forecasting",
    "forecasting_engines",
    "ai_insights",
    "reporting",
]

# P17-000 — Phase 17 (AdminControl) Documentation Index

## Overview

This document provides the Phase 17 (`docs/phase-17`) index following the repository's `docs/phase-08` through `docs/phase-16` formatting convention.

- **Module:** AdminControl (Platform Administration, RBAC, Support, Security, Audit)
- **Phase:** 17
- **Backend Module:** [`backend/src/invoicetruth/admincontrol/`](../../backend/src/invoicetruth/admincontrol/)
- **Completion Report:** [`ADMINCONTROL_PHASE17_COMPLETION_REPORT.md`](../../ADMINCONTROL_PHASE17_COMPLETION_REPORT.md)
- **Last Updated:** 2026-12-29

---

## Resolution of Phase 17 Findings & Defects (`AC-001`–`AC-010`)

The security findings and defects listed in `ADMINCONTROL_PHASE17_COMPLETION_REPORT.md` duplicate the Phase 15 (BusinessPulse) and Phase 16 (IntegrationHub) items and are resolved by the shared platform implementations below (all **\$0 / free open-source**):

| Item | Resolution | Location |
| :--- | :--- | :--- |
| **Webhook idempotency (persistent)** | SQL-backed `PersistentWebhookIdempotencyStore` | `backend/src/invoicetruth/integrationhub/service/persistence.py` |
| **Rate limiting (distributed)** | SQL-backed `PersistentRateLimiter` | `backend/src/invoicetruth/integrationhub/service/persistence.py` |
| **Plaid sync & cursor limits** | `max_history_days: 730`, `cursor_ttl_days: 30` codified in `PROVIDER_SYNC_LIMITS` | `backend/src/invoicetruth/integrationhub/service/persistence.py` |
| **AC-001 (Forecasting)** | Built-in Holt smoothing (`forecast_series`) + optional free `statsmodels`/`prophet` extra | `backend/src/invoicetruth/businesspulse/service/extensions.py`, `backend/pyproject.toml` |
| **AC-002 (NL Query)** | `parse_nl_query()` + free-tier LLM deployment guide (`P15-001`) | `backend/src/invoicetruth/businesspulse/service/extensions.py` |
| **AC-003 (CSV/PDF/XLSX Export)** | `render_report_csv()`, `render_report_pdf()`, `render_report_xlsx()` | `backend/src/invoicetruth/businesspulse/service/extensions.py` |
| **AC-004 (Scheduling)** | `is_schedule_due()` + optional free `apscheduler`/`celery` extra | `backend/src/invoicetruth/businesspulse/service/extensions.py`, `backend/pyproject.toml` |
| **AC-005 (Data Quality)** | `compute_data_quality_score()` | `backend/src/invoicetruth/businesspulse/service/extensions.py` |
| **AC-006 (Dashboard Sharing UI)** | `DashboardSharingPanel.tsx` | `apps/web/src/pages/businesspulse/DashboardSharingPanel.tsx` |
| **AC-007 (Multi-Currency Widget)** | `MultiCurrencySummaryWidget.tsx` | `apps/web/src/pages/businesspulse/MultiCurrencySummaryWidget.tsx` |
| **AC-008 (Alerting)** | `evaluate_risk_alerts()` | `backend/src/invoicetruth/businesspulse/service/extensions.py` |
| **AC-009 (Forecast Validation)** | `backtest_forecast()` (MAE / MAPE) | `backend/src/invoicetruth/businesspulse/service/extensions.py` |
| **AC-010 (Insight Feedback)** | `summarize_insight_feedback()` | `backend/src/invoicetruth/businesspulse/service/extensions.py` |

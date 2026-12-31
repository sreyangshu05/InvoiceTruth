# P19-000 — Phase 19 (Billing) Documentation Index

## Overview

This document provides the Phase 19 (`docs/phase-19`) index following the repository's `docs/phase-08` through `docs/phase-18` formatting convention.

- **Module:** Billing (Catalog, Subscriptions, Usage Metering, Invoicing, Payments, Tax, Dunning, Webhooks)
- **Phase:** 19 (`P19-001`–`P19-044`)
- **Backend Module:** [`backend/src/invoicetruth/billing/`](../../backend/src/invoicetruth/billing/) (13 routers, 14 services)
- **Integration Helpers:** [`backend/src/invoicetruth/billing/service/integrations.py`](../../backend/src/invoicetruth/billing/service/integrations.py)
- **API Reference:** [`docs/phase-19/billing-api-reference.md`](billing-api-reference.md)
- **Test Suites:** `test_billing_authorization.py`, `test_billing_financial_integrity.py`, `test_billing_payment_security.py`, `test_billing_subscription_integrity.py`, `test_billing_usage_integrity.py`, [`test_billing_phase19.py`](../../backend/tests/test_billing_phase19.py)
- **Last Updated:** 2026-12-29

---

## Limitations Resolved (2026-12-29)

| Item | Resolution |
| :--- | :--- |
| **Webhook Security (`P19-034`)** | Real HMAC-SHA256 + SQL replay guard via `verify_billing_webhook()` |
| **PDF Generation (`P19-029`)** | Real PDF 1.4 invoice renderer via `render_invoice_pdf()` |
| **Notification Events (`P19-030`)** | Structured Phase 18 payload builder `build_dunning_notification_event()` |
| **Entitlement Enforcement (`P19-010/022`)** | Fail-closed HTTP `402` quota guard `enforce_usage_entitlement()` |
| **Manual OpenAPI Reference** | Created `docs/phase-19/billing-api-reference.md` |
| **Test Suite (`P19-043`)** | Added `backend/tests/test_billing_phase19.py` (16 passing tests) |

> **External/Legal Items Remaining:** Live payment processor credentials (`P19-031/032`) and formal legal/CPA review of GST/tax compliance (`P19-028`) require deployment-time configuration and professional sign-off.

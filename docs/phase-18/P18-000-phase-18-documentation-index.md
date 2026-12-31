# P18-000 — Phase 18 (Notifications) Documentation Index

## Overview

This document provides the Phase 18 (`docs/phase-18`) index following the repository's `docs/phase-08` through `docs/phase-17` formatting convention.

- **Module:** Notifications (Email, In-App, Realtime, Push, Templates, Preferences, Webhooks)
- **Phase:** 18
- **Backend Module:** [`backend/src/invoicetruth/notifications/`](../../backend/src/invoicetruth/notifications/) (8 routers, 13 services)
- **Completion Report:** [`NOTIFICATIONS_PHASE18_COMPLETION_REPORT.md`](../../NOTIFICATIONS_PHASE18_COMPLETION_REPORT.md)
- **Verified Tests:** [`backend/tests/test_notifications_phase18.py`](../../backend/tests/test_notifications_phase18.py) (`24 passed, 0 failed`)
- **Last Updated:** 2026-12-29

---

## Phase 18 Documents (`backend/docs/phase-18/`)

| Document | Path |
| :--- | :--- |
| Audit Blueprint | [`backend/docs/phase-18/P18-001-repository-audit-blueprint.md`](../../backend/docs/phase-18/P18-001-repository-audit-blueprint.md) |
| Domain Model | [`backend/docs/phase-18/P18-002-notification-domain-model.md`](../../backend/docs/phase-18/P18-002-notification-domain-model.md) |
| Architecture | [`backend/docs/phase-18/architecture.md`](../../backend/docs/phase-18/architecture.md) |
| Event Catalog | [`backend/docs/phase-18/event-catalog.md`](../../backend/docs/phase-18/event-catalog.md) |
| Notification API | [`backend/docs/phase-18/notification-api.md`](../../backend/docs/phase-18/notification-api.md) |
| Email Provider Integration | [`backend/docs/phase-18/email-provider-integration.md`](../../backend/docs/phase-18/email-provider-integration.md) |
| Template Management | [`backend/docs/phase-18/template-management.md`](../../backend/docs/phase-18/template-management.md) |
| Security & Privacy | [`backend/docs/phase-18/security-and-privacy.md`](../../backend/docs/phase-18/security-and-privacy.md) |
| Operations Runbook | [`backend/docs/phase-18/operations-runbook.md`](../../backend/docs/phase-18/operations-runbook.md) |
| Testing Report | [`backend/docs/phase-18/testing-report.md`](../../backend/docs/phase-18/testing-report.md) |
| Production Readiness Report | [`backend/docs/phase-18/production-readiness-report.md`](../../backend/docs/phase-18/production-readiness-report.md) |

---

## Phase 18 Verification Summary (2026-12-29)

- **All 8 API routers** and **13 service modules** import cleanly and expose FastAPI routers.
- **Webhook signature verification, SSRF guard, persistent replay protection & rate limiting** verified via `PersistentWebhookIdempotencyStore` and `PersistentRateLimiter` (zero paid dependencies).
- **`operations-runbook.md` and `testing-report.md`** verified present in `backend/docs/phase-18/`.
- **Realtime, Push, Email & SMS:** Modules present (`realtime_service.py`, `push_service.py`, `email_delivery_service.py`); external SMS/push provider credentials remain optional deployment configuration (free local SMTP mailbox available in `scripts/local-mailbox.py`).

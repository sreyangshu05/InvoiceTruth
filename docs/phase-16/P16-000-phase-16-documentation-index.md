# P16-000 — Phase 16 (IntegrationHub) Documentation Index

## Overview

This document provides the Phase 16 (`docs/phase-16`) index following the repository's `docs/phase-08` through `docs/phase-15` formatting convention.

- **Module:** IntegrationHub (External Providers, OAuth, Webhooks, Sync Engine)
- **Phase:** 16
- **Backend Module:** [`backend/src/invoicetruth/integrationhub/`](../../backend/src/invoicetruth/integrationhub/)
- **Persistence Hardening:** [`backend/src/invoicetruth/integrationhub/service/persistence.py`](../../backend/src/invoicetruth/integrationhub/service/persistence.py)
- **Completion Report:** [`INTEGRATIONHUB_PHASE16_COMPLETION_REPORT.md`](../../INTEGRATIONHUB_PHASE16_COMPLETION_REPORT.md)
- **Verified Tests:** `backend/tests/integrationhub/test_security_audit.py`, [`backend/tests/integrationhub/test_persistence_phase16.py`](../../backend/tests/integrationhub/test_persistence_phase16.py)
- **Last Updated:** 2026-12-29

---

## Known Limitations Resolved (2026-12-29)

| Limitation | Resolution |
| :--- | :--- |
| **Webhook Idempotency** (was in-memory only) | Replaced with SQL-backed `PersistentWebhookIdempotencyStore` (atomic insert, tenant/provider-scoped, TTL expiry) in `service/persistence.py` — zero paid dependencies |
| **Rate Limiting** (was in-memory only) | Added SQL-backed `PersistentRateLimiter` (fixed-window counter shared across replicas on PostgreSQL) in `service/persistence.py` — zero paid dependencies |
| **Historical Sync Limits** | Codified in `PROVIDER_SYNC_LIMITS`: Plaid `730` days, QuickBooks `1095`, Xero `1095`, Stripe `1825`, Razorpay `1095`, `local_demo` `365` |
| **Provider Coverage** | 5 external providers (`plaid`, `quickbooks`, `xero`, `stripe`, `razorpay`) + `local_demo` via extensible registry (`providers/registry.py`) |

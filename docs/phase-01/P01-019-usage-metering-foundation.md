# P01-019 — Usage Metering Foundation

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-019  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Usage Metering Assessment

InvoiceTruth foundation layer supports usage metering through:

- Background job infrastructure for aggregation workers
- Database foundation for tenant-scoped usage tables
- Audit logging for usage event capture
- IntegrationHub contracts for usage event sources

---

## 2. Usage Metering Requirements

| ID | Requirement |
|----|-------------|
| UM-01 | Event collection from all measurable activities |
| UM-02 | Event batching for efficient processing |
| UM-03 | Aggregation by time window and tenant |
| UM-04 | Finalization of aggregated usage |
| UM-05 | Forecasting for usage trends |
| UM-06 | Threshold alerts for usage limits |
| UM-07 | Corrections and disputes for usage errors |
| UM-08 | Tenant isolation on all usage data |
| UM-09 | Idempotency keys on usage events |
| UM-10 | Retention policy for raw events vs aggregates |

---

## 3. Measurable Usage Metrics

| Metric | Unit | Source | Billable |
|--------|------|--------|----------|
| Documents uploaded | count | DocumentHub | Yes |
| OCR pages processed | count | TruthOCR | Yes |
| Reconciliation operations | count | PayMatch | Yes |
| API requests | count | API gateway | Yes |
| Active users | count | Auth service | Yes |
| Integration syncs | count | IntegrationHub | Yes |
| Storage consumed | bytes | Object storage | Yes |
| Advanced reporting ops | count | Analytics | Yes |

---

## 4. Usage Event Schema

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant organization |
| `event_type` | String | Type of usage event |
| `unit` | String | Unit of measurement |
| `quantity` | Decimal | Quantity consumed |
| `timestamp` | DateTime(timezone=True) | Event timestamp |
| `idempotency_key` | String | Idempotency key |
| `source` | String | Event source system |
| `meta_data` | JSONB | Additional event data |

---

## 5. Aggregation Schema

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant organization |
| `metric_name` | String | Aggregated metric name |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `total_quantity` | Decimal | Total quantity |
| `finalized` | Boolean | Whether aggregate is finalized |
| `created_at` | DateTime(timezone=True) | Creation timestamp |

---

## 6. Quota Enforcement

| Requirement | Description |
|-------------|-------------|
| Row-level locking | `SELECT ... FOR UPDATE` on quota consumption |
| Real-time check | Check quota before allowing operation |
| Hard limits | Reject operations exceeding quota |
| Soft limits | Warn when approaching quota |
| Overage tracking | Track usage beyond included units |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for usage metering foundation.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `usage_events` | Raw usage events |
| `usage_aggregates` | Aggregated usage by period |
| `entitlements` | Tenant entitlements and quotas |
| `entitlement_checks` | Quota check audit log |

### 7.3 Indexes / constraints

- Index on `(organization_id, event_type, timestamp)` for usage queries
- Index on `(organization_id, metric_name, period_start)` for aggregate queries
- Unique constraint on idempotency key per event type
- Foreign key: `organization_id` → `organizations.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `POST /api/v1/usage/events` — Ingest usage event (internal)
- `GET /api/v1/usage/aggregates` — Get usage aggregates
- `GET /api/v1/entitlements/{org}/{feature}` — Check entitlement
- `GET /api/v1/usage/alerts` — Get threshold alerts

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| **P01-019** | Usage metering foundation | Usage events flowing; aggregation working |
| P01-020 to P01-026 | Usage metering continued | Quota enforcement; forecasting; corrections |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Backend quota enforcement with row-level locking.
5. Do not trust frontend-submitted usage values.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define usage event sources and collection mechanisms
2. Implement usage event ingestion endpoint
3. Add aggregation workers for periodic rollup
4. Implement quota enforcement with row-level locking
5. Add threshold alerts for usage limits
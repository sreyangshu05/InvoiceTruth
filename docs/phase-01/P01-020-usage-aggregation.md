# P01-020 — Usage Aggregation & Forecasting

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-020  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Usage Aggregation Assessment

InvoiceTruth foundation layer supports usage aggregation through:

- Background job infrastructure for aggregation workers
- Database foundation for tenant-scoped usage tables
- Audit logging for usage event capture

---

## 2. Usage Aggregation Requirements

| ID | Requirement |
|----|-------------|
| AG-01 | Aggregate usage events by time window (hourly, daily, monthly) |
| AG-02 | Aggregate by tenant (organization_id) and metric type |
| AG-03 | Finalize aggregates at period end |
| AG-04 | Recalculate aggregates on corrections |
| AG-05 | Store aggregation metadata (event count, last processed) |
| AG-06 | Idempotent aggregation (re-runs produce same result) |
| AG-07 | Handle late-arriving events |
| AG-08 | Tenant isolation on all aggregate queries |

---

## 3. Aggregation Intervals

| Interval | Description | Use Case |
|----------|-------------|----------|
| Hourly | Aggregate events per hour | Real-time monitoring |
| Daily | Aggregate events per day | Daily usage reports |
| Monthly | Aggregate events per month | Billing cycle alignment |
| Custom | Aggregate per custom window | Enterprise contracts |

---

## 4. Forecasting Requirements

| ID | Requirement |
|----|-------------|
| FO-01 | Forecast usage based on historical trends |
| FO-02 | Predict quota exhaustion dates |
| FO-03 | Seasonal adjustment for usage patterns |
| FO-04 | Confidence intervals for forecasts |
| FO-05 | Alert on forecasted quota breach |

---

## 5. Aggregation Process Flow

```
1. Collect raw usage events from event sources
2. Batch events by organization and metric type
3. Aggregate quantities by time window
4. Store aggregated results in usage_aggregates table
5. Mark aggregates as finalized at period end
6. Recalculate aggregates if corrections received
7. Generate forecasts based on historical data
```

---

## 6. Correction Handling

| Scenario | Handling |
|----------|----------|
| Duplicate event | Idempotency key prevents double counting |
| Late event | Recalculate affected aggregate |
| Disputed event | Create compensating record (never delete) |
| Overcounted event | Negative adjustment record |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for usage aggregation.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `usage_aggregates` | Aggregated usage by period |
| `entitlement_usage_snapshots` | Periodic usage snapshots for forecasting |
| `usage_forecasts` | Forecasted usage values |

### 7.3 Indexes / constraints

- Index on `(organization_id, metric_name, period_start)` for aggregate queries
- Index on `finalized` for identifying unfinalized aggregates
- Foreign key: `organization_id` → `organizations.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/usage/aggregates` — Get usage aggregates
- `GET /api/v1/usage/forecasts` — Get usage forecasts
- `POST /api/v1/usage/recalculate` — Recalculate aggregates (admin)
- `GET /api/v1/usage/snapshots` — Get usage snapshots

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 | Usage metering foundation | Usage events flowing; aggregation working |
| **P01-020** | Usage aggregation & forecasting | Aggregation workers running; forecasts generated |
| P01-021 to P01-026 | Usage metering continued | Quota enforcement; corrections; alerts |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Idempotent aggregation — re-runs produce same result.
5. Corrections via compensating records (never delete history).
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Implement aggregation workers for hourly/daily/monthly rollup
2. Add forecasting engine based on historical trends
3. Implement correction handling with compensating records
4. Add forecast-based quota breach alerts
5. Add integration tests for aggregation accuracy
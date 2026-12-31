# P01-023 — Usage Alerting & Thresholds

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-023  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Usage Alerting Assessment

InvoiceTruth foundation layer supports usage alerting through:

- Background job infrastructure for alert workers
- Database foundation for tenant-scoped usage tables
- Audit logging for alert notifications

---

## 2. Usage Alerting Requirements

| ID | Requirement |
|----|-------------|
| AL-01 | Threshold alerts at configurable percentages (50%, 80%, 90%, 100%) |
| AL-02 | Alert delivery via email, in-app, or webhook |
| AL-03 | Alert deduplication (no spam) |
| AL-04 | Alert acknowledgment and snooze |
| AL-05 | Tenant isolation on all alert data |
| AL-06 | Alert history and audit trail |
| AL-07 | Forecast-based alerts (predicted quota breach) |
| AL-08 | Escalation for unacknowledged critical alerts |

---

## 3. Alert Thresholds

| Threshold | Severity | Action |
|-----------|----------|--------|
| 50% of quota | Info | Notify admin |
| 80% of quota | Warning | Notify admin + billing manager |
| 90% of quota | Critical | Notify admin + billing manager + owner |
| 100% of quota | Critical | Block operations, notify all |
| Forecasted breach | Warning | Notify admin before breach |

---

## 4. Alert Schema

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant organization |
| `feature` | String | Feature triggering alert |
| `threshold_pct` | Integer | Threshold percentage |
| `current_usage` | Decimal | Current usage amount |
| `quota_limit` | Decimal | Quota limit |
| `status` | String | pending, acknowledged, snoozed, resolved |
| `created_at` | DateTime(timezone=True) | Alert creation time |
| `acknowledged_at` | DateTime(timezone=True) | Acknowledgment time |
| `acknowledged_by` | UUID | User who acknowledged |
| `meta_data` | JSONB | Additional alert data |

---

## 5. Alert Delivery Channels

| Channel | Description | Configuration |
|---------|-------------|---------------|
| Email | Email to org admins | Configurable recipients |
| In-app | Dashboard notification | Always available |
| Webhook | HTTP callback to external system | Configurable URL |
| SMS | SMS to admin phone | Optional, provider-dependent |

---

## 6. Alert Deduplication

| Rule | Description |
|------|-------------|
| Same threshold, same feature, same day | Only one alert per day |
| Escalating thresholds | Alert at each new threshold crossed |
| Acknowledged alerts | No re-alert until quota resets |
| Snoozed alerts | No re-alert until snooze expires |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for usage alerting.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `usage_alerts` | Usage threshold alerts |
| `alert_acknowledgments` | Alert acknowledgment records |
| `alert_configs` | Per-org alert configuration |

### 7.3 Indexes / constraints

- Index on `(organization_id, status)` for alert queries
- Index on `created_at` for alert history
- Index on `feature` for feature-specific alerts
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `acknowledged_by` → `users.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/usage/alerts` — List alerts for organization
- `POST /api/v1/usage/alerts/{id}/acknowledge` — Acknowledge alert
- `POST /api/v1/usage/alerts/{id}/snooze` — Snooze alert
- `GET /api/v1/usage/alert-configs` — Get alert configuration
- `PUT /api/v1/usage/alert-configs` — Update alert configuration

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 | Usage metering foundation | Usage events flowing; aggregation working |
| P01-020 | Usage aggregation & forecasting | Aggregation workers running; forecasts generated |
| P01-021 | Quota enforcement | Real-time quota checks enforced |
| P01-022 | Usage corrections & disputes | Corrections via compensating records |
| **P01-023** | Usage alerting & thresholds | Alerts firing at configured thresholds |
| P01-024 to P01-026 | Usage metering continued | Finalization; monitoring; dashboards |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Alert deduplication — no spam.
5. Tenant isolation on all alert data.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define alert thresholds and severity levels
2. Implement alert generation in aggregation workers
3. Add alert delivery channels (email, in-app, webhook)
4. Create alert acknowledgment and snooze workflow
5. Add integration tests for alert delivery
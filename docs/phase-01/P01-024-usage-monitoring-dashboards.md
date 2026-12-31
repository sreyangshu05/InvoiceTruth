# P01-024 — Usage Monitoring & Dashboards

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-024  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Usage Monitoring Assessment

InvoiceTruth foundation layer supports usage monitoring through:

- Background job infrastructure for metrics collection
- Database foundation for tenant-scoped usage tables
- Audit logging for monitoring events

---

## 2. Usage Monitoring Requirements

| ID | Requirement |
|----|-------------|
| MD-01 | Real-time usage dashboard per organization |
| MD-02 | Usage trend visualization over time |
| MD-03 | Quota consumption progress bars |
| MD-04 | Feature-level usage breakdown |
| MD-05 | Cross-org comparison (admin view) |
| MD-06 | Export usage data (CSV, PDF) |
| MD-07 | Tenant isolation on all dashboard data |
| MD-08 | Role-based dashboard access |

---

## 3. Dashboard Views

| View | Audience | Metrics |
|------|----------|---------|
| Organization Usage | Org admins, billing managers | Documents, OCR pages, API calls, storage |
| Feature Usage | Feature owners | Per-feature consumption |
| Quota Status | Org admins | Quota vs consumed, days remaining |
| Trends | Analysts | Usage over time, growth rate |
| Alerts | All users | Active alerts, acknowledgments |

---

## 4. Monitoring Data Schema

| Field | Type | Description |
|-------|------|-------------|
| `organization_id` | UUID | Tenant organization |
| `metric_name` | String | Monitored metric |
| `value` | Decimal | Current value |
| `unit` | String | Unit of measurement |
| `timestamp` | DateTime(timezone=True) | Data point timestamp |
| `meta_data` | JSONB | Additional monitoring data |

---

## 5. Export Capabilities

| Format | Use Case | Frequency |
|--------|----------|-----------|
| CSV | Spreadsheet analysis | On-demand |
| PDF | Formal reports | On-demand |
| JSON | API integration | On-demand |
| Webhook | External system push | Scheduled |

---

## 6. Database Implementation Plan

### 6.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for usage monitoring.

### 6.2 New tables needed

| Table | Purpose |
|-------|---------|
| `monitoring_snapshots` | Periodic monitoring data snapshots |
| `dashboard_configs` | Per-org dashboard configuration |
| `export_jobs` | Data export job tracking |

### 6.3 Indexes / constraints

- Index on `(organization_id, metric_name, timestamp)` for monitoring queries
- Foreign key: `organization_id` → `organizations.id`

---

## 7. API Implementation Plan

### 7.1 Endpoint groups

- `GET /api/v1/usage/dashboard` — Get organization usage dashboard
- `GET /api/v1/usage/trends` — Get usage trend data
- `GET /api/v1/usage/quota-status` — Get quota consumption status
- `GET /api/v1/usage/export` — Export usage data
- `GET /api/v1/usage/config` — Get dashboard configuration
- `PUT /api/v1/usage/config` — Update dashboard configuration

---

## 8. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 | Usage metering foundation | Usage events flowing; aggregation working |
| P01-020 | Usage aggregation & forecasting | Aggregation workers running; forecasts generated |
| P01-021 | Quota enforcement | Real-time quota checks enforced |
| P01-022 | Usage corrections & disputes | Corrections via compensating records |
| P01-023 | Usage alerting & thresholds | Alerts firing at configured thresholds |
| **P01-024** | Usage monitoring & dashboards | Dashboards rendering; exports working |
| P01-025 to P01-026 | Usage metering continued | Finalization; monitoring completeness |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Tenant isolation on all dashboard data.
5. Role-based dashboard access.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define dashboard views and required metrics
2. Implement dashboard data aggregation endpoints
3. Add export functionality (CSV, PDF)
4. Create dashboard configuration per organization
5. Add role-based access control for dashboard views
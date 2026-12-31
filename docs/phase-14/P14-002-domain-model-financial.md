# P14-002 — Financial Intelligence Domain Model

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-002  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Domain Model Assessment

InvoiceTruth foundation layer supports:

- Organization model (tenant entity)
- Auth/authorization for financial capabilities
- Billing models (invoices, payments, subscriptions) from Phase 01
- Reconciliation models from Phase 12
- Dispute models from Phase 13
- Audit logging for all changes

**Gap:** No financial intelligence domain models exist. Phase 14-002 must define them.

---

## 2. Financial Metric Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `metric_name` | String(100) | Not nullable |
| `metric_category` | String(50) | revenue, cash_flow, churn, etc. |
| `metric_value` | Numeric(19,4) | Not nullable |
| `currency` | String(3) | ISO 4217 |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `calculated_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 3. Dashboard Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `dashboard_name` | String(255) | Not nullable |
| `description` | Text | Dashboard description |
| `layout` | JSONB | Dashboard layout configuration |
| `is_default` | Boolean | Default false |
| `is_public` | Boolean | Default false |
| `created_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Widget Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `dashboard_id` | UUID | FK to financial_dashboards.id |
| `widget_type` | String(50) | stat_card, chart, table, gauge |
| `widget_title` | String(255) | Widget title |
| `data_source` | String(100) | Data source query |
| `configuration` | JSONB | Widget configuration |
| `position_x` | Integer | Grid position X |
| `position_y` | Integer | Grid position Y |
| `width` | Integer | Widget width in grid units |
| `height` | Integer | Widget height in grid units |
| `refresh_interval` | Integer | Refresh interval in seconds |
| `is_visible` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. Report Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `report_name` | String(255) | Not nullable |
| `report_type` | String(50) | revenue, aging, tax, compliance, custom |
| `query_definition` | JSONB | Report query definition |
| `format` | String(20) | pdf, csv, excel |
| `schedule` | JSONB | Schedule definition |
| `recipients` | JSONB | Report recipients |
| `is_active` | Boolean | Default true |
| `created_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 6. Report Execution Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `report_id` | UUID | FK to financial_reports.id |
| `execution_id` | String(100) | Unique execution ID |
| `status` | String(20) | pending, running, completed, failed |
| `started_at` | DateTime(timezone=True) | Default now |
| `completed_at` | DateTime(timezone=True) | — |
| `file_url` | String(500) | Object storage URL |
| `file_size` | Integer | File size in bytes |
| `record_count` | Integer | Number of records |
| `error_message` | Text | Error message if failed |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 7. Data Export Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `export_type` | String(50) | invoices, payments, customers, vendors, custom |
| `format` | String(20) | csv, excel, pdf |
| `status` | String(20) | pending, processing, completed, failed |
| `record_count` | Integer | Number of records exported |
| `file_url` | String(500) | Object storage URL |
| `file_size` | Integer | File size in bytes |
| `expires_at` | DateTime(timezone=True) | Download expiration |
| `requested_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 8. Financial Forecast Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `forecast_type` | String(50) | revenue, cash_flow, churn |
| `forecast_period` | String(20) | monthly, quarterly, yearly |
| `period_start` | DateTime(timezone=True) | Forecast start |
| `period_end` | DateTime(timezone=True) | Forecast end |
| `predicted_value` | Numeric(19,4) | Predicted value |
| `confidence_interval_low` | Numeric(19,4) | Low confidence bound |
| `confidence_interval_high` | Numeric(19,4) | High confidence bound |
| `currency` | String(3) | ISO 4217 |
| `model_name` | String(100) | Forecast model used |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_metrics` | Financial metric snapshots |
| `financial_dashboards` | Dashboard configurations |
| `financial_widgets` | Dashboard widget definitions |
| `financial_reports` | Report definitions |
| `financial_report_executions` | Report execution history |
| `financial_report_schedules` | Scheduled report definitions |
| `financial_exports` | Data export records |
| `financial_forecasts` | Financial forecasts |

### 9.2 Indexes / Constraints

- Index on `(organization_id, metric_name, period_start)` for metric queries
- Index on `organization_id` for dashboard queries
- Index on `dashboard_id` for widget queries
- Index on `(organization_id, report_type)` for report queries
- Index on `report_id` for execution queries
- Index on `(organization_id, export_type)` for export queries
- Index on `(organization_id, forecast_type)` for forecast queries
- Foreign keys with RESTRICT/CASCADE
- Check constraints on metric types, report formats, export formats

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/financial/metrics` — Financial metric CRUD
- `GET /api/v1/financial/metrics/kpi` — KPI metrics
- `GET/POST /api/v1/financial/dashboards` — Dashboard CRUD
- `GET/PUT/DELETE /api/v1/financial/dashboards/{id}` — Dashboard detail
- `GET/POST /api/v1/financial/widgets` — Widget CRUD
- `GET/PUT/DELETE /api/v1/financial/widgets/{id}` — Widget detail
- `GET/POST /api/v1/financial/reports` — Report CRUD
- `GET/PUT/DELETE /api/v1/financial/reports/{id}` — Report detail
- `POST /api/v1/financial/reports/{id}/run` — Run report
- `GET/POST /api/v1/financial/reports/schedules` — Report schedule CRUD
- `POST /api/v1/financial/reports/{id}/export` — Export report
- `GET/POST /api/v1/financial/exports` — Data export CRUD
- `GET/POST /api/v1/financial/forecasts` — Financial forecast CRUD

### 10.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`financial.read`, `financial.report`, `financial.export`, `financial.configure`).

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| **P14-002** | Domain model | Domain models defined; schema planned |
| P14-003 | Revenue analytics | Revenue analytics implemented |
| P14-004 | Cash flow visibility | Cash flow implemented |
| P14-005 | KPI dashboards | KPI dashboards implemented |
| P14-006 | Custom report builder | Report builder implemented |
| P14-007 | Scheduled reports | Scheduled reports implemented |
| P14-008 | Data export | Export implemented |
| P14-009 | Vendor/customer analytics | Analytics implemented |
| P14-010 | Tax reporting | Tax reports implemented |
| P14-011 | Compliance reporting | Compliance reports implemented |
| P14-012 | Multi-currency reporting | Multi-currency implemented |
| P14-013 | Real-time vs batch | Real-time + batch implemented |
| P14-014 | Data retention | Retention implemented |
| P14-015 | Financial security | Security hardened |
| P14-016 | Financial testing | Full test suite |
| P14-017 | Financial API | APIs documented |
| P14-018 | Financial schema | Schema migrated |
| P14-019 | Multi-tenant | Tenant isolation verified |
| P14-020 | Performance | Performance optimized |
| P14-021 | Integration | Integration with BusinessPulse verified |
| P14-022 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All currency codes must be ISO 4217 (String(3))
3. Tenant isolation on all financial tables (`organization_id` FK)
4. Reconciliation and PayMatch financial data must never be conflated
5. All monetary fields use `Numeric(19,4)`
6. Timestamps are `DateTime(timezone=True)`
7. `metadata` renamed to `meta_data` (SQLAlchemy reserve)

---

## 9. Immediate Next Steps

1. Review domain model definitions with stakeholders
2. Implement database migrations for new tables
3. Create ORM models for financial entities
4. Add metric calculation engine
5. Implement basic CRUD APIs for all entities
6. Obtain design sign-off on domain model
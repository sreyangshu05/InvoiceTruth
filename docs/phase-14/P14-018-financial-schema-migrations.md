# P14-018 — Financial Schema & Migrations

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-018  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Migration Assessment

InvoiceTruth foundation layer supports:

- Alembic migrations through `0034` (from Phase 19 billing)
- Decimal-safe monetary fields (`Numeric(19,4)`)
- Timezone-aware timestamps (`DateTime(timezone=True)`)
- ISO 4217 currency codes (`String(3)`)
- Tenant isolation (`organization_id` FK on all tables)
- `metadata` renamed to `meta_data` (SQLAlchemy reserve)

**Gap:** No financial migration files exist. Phase 14-018 must define all database schema changes for financial intelligence and reporting.

---

## 2. Migration Plan Overview

| Migration | Tables Created/Modified | Description |
|-----------|------------------------|-------------|
| `0066_financial_metrics.py` | financial_metrics | Financial metric snapshots |
| `0067_financial_dashboards.py` | financial_dashboards, financial_widgets | Dashboard configurations |
| `0068_financial_reports.py` | financial_reports, financial_report_executions, financial_report_schedules | Report definitions |
| `0069_financial_exports.py` | financial_exports | Data export records |
| `0070_financial_tax.py` | financial_tax_reports | Tax report definitions |
| `0071_financial_compliance.py` | financial_compliance_reports | Compliance report definitions |
| `0072_financial_currencies.py` | financial_currencies, financial_exchange_rates | Currency tables |
| `0073_financial_retention.py` | financial_retention_policies, financial_retention_actions | Retention policy tables |
| `0074_financial_analytics.py` | financial_vendor_analytics, financial_customer_analytics | Analytics tables |
| `0075_financial_security.py` | financial_security_events | Security event tables |
| `0076_financial_performance.py` | financial_performance_metrics | Performance metric tables |

---

## 3. Core Entity Schemas

### 3.1 Financial Metrics

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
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

### 3.2 Financial Dashboards

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `dashboard_name` | String(255) | Not nullable |
| `description` | Text | Dashboard description |
| `layout` | JSONB | Dashboard layout configuration |
| `refresh_interval` | Integer | Auto-refresh in seconds |
| `currency` | String(3) | ISO 4217 |
| `timezone` | String(50) | Display timezone |
| `is_default` | Boolean | Default false |
| `is_public` | Boolean | Default false |
| `created_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 3.3 Financial Widgets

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
| `width` | Integer | Grid width units |
| `height` | Integer | Grid height units |
| `refresh_interval` | Integer | Refresh interval in seconds |
| `is_visible` | Boolean | Default true |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 3.4 Financial Reports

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

## 4. Indexes / Constraints

| Table | Index | Description |
|-------|-------|-------------|
| `financial_metrics` | `(organization_id, metric_name, period_start)` | Metric queries |
| `financial_dashboards` | `(organization_id, is_default)` | Dashboard queries |
| `financial_widgets` | `dashboard_id` | Widget lookups |
| `financial_reports` | `(organization_id, report_type)` | Report queries |
| `financial_exports` | `(organization_id, status)` | Export queries |
| `financial_tax_reports` | `(organization_id, report_type, period_start)` | Tax report queries |
| `financial_compliance_reports` | `(organization_id, report_type, period_start)` | Compliance report queries |
| `financial_currencies` | `code` | Currency lookups |
| `financial_exchange_rates` | `(from_currency, to_currency, effective_date)` | Rate lookups |
| All tenant tables | `organization_id` | Tenant isolation |

All tables: Foreign key `organization_id` → `organizations.id`

---

## 5. Downgrade Paths

Each migration includes a `downgrade()` function that drops indexes and tables in reverse dependency order.

**Rule:** All migrations must have tested downgrade paths.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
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
| **P14-018** | Database schema & migrations | All migrations created; parse cleanly; apply without errors |
| P14-019 | Multi-tenant | Tenant isolation verified |
| P14-020 | Performance | Performance optimized |
| P14-021 | Integration | Integration with BusinessPulse verified |
| P14-022 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All currency codes must be ISO 4217 (`String(3)` with check constraint)
3. All timestamps must be `DateTime(timezone=True)`
4. `metadata` renamed to `meta_data` (SQLAlchemy reserve)
5. Tenant isolation on all financial tables (`organization_id` FK)
6. All migrations must parse cleanly
7. All migrations must have downgrade paths
8. Reconciliation and PayMatch financial data must never be conflated

---

## 9. Immediate Next Steps

1. Review migration plan with database team
2. Create migration files in correct order
3. Test `alembic upgrade head` applies cleanly
4. Test `alembic downgrade base` works
5. Add migration tests to CI/CD
6. Obtain sign-off on schema design
# P14-005 — KPI Dashboards

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-005  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current KPI Dashboard Assessment

InvoiceTruth foundation layer supports:

- Dashboard infrastructure from Phase 02
- Widget library from Phase 02
- Financial metrics models from P14-002
- Revenue analytics from P14-003
- Cash flow visibility from P14-004

**Gap:** No KPI dashboard configuration system exists. Phase 14-005 must define dashboard configuration and widget management.

---

## 2. KPI Dashboard Overview

KPI dashboards provide visual representations of key financial metrics, enabling users to monitor financial health at a glance.

---

## 3. Dashboard Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| KPI cards | Top row | Full width | MRR, ARR, cash position, churn |
| Revenue chart | Middle-left | 50% width | Revenue trend over time |
| Cash flow chart | Middle-right | 50% width | Cash flow over time |
| Aging summary | Bottom-left | 50% width | AR/AP aging buckets |
| Top vendors/customers | Bottom-right | 50% width | Top 5 by amount |

---

## 4. KPI Card Definitions

| Card | Metric | Format | Example |
|------|--------|--------|---------|
| Monthly Recurring Revenue | Currency | $15,000.00 | ₹15,00,000 |
| Annual Recurring Revenue | Currency | $180,000.00 | ₹1,80,00,000 |
| Churn Rate | Percentage | 3.2% | 3.2% |
| Net Revenue Retention | Percentage | 108% | 108% |
| Cash Position | Currency | ₹6,50,000 | ₹6,50,000 |
| Average Collection Period | Days | 35 days | 35 days |
| Active Customers | Count | 45 | 45 |
| Overdue Amount | Currency | ₹2,00,000 | ₹2,00,000 |

---

## 5. Dashboard Configuration

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| Dashboard name | String(255) | "Default Dashboard" | Display name |
| Layout | JSONB | Grid layout | Widget positions |
| Refresh interval | Integer | 300 seconds | Auto-refresh interval |
| Is default | Boolean | false | Default dashboard for org |
| Is public | Boolean | false | Visible to all org members |
| Currency | String(3) | "INR" | Display currency |
| Time zone | String(50) | "Asia/Kolkata" | Display timezone |

---

## 6. Widget Types

| Type | Description | Data Source |
|------|-------------|-------------|
| Stat card | Single metric with trend | Financial metrics |
| Line chart | Time series data | Revenue, cash flow |
| Bar chart | Categorical data | Revenue by plan, aging |
| Pie chart | Proportional data | Customer segments |
| Gauge | Progress toward goal | Collection rate |
| Table | Tabular data | Top customers, aging details |
| Heatmap | Intensity data | Payment heatmap by day |

---

## 7. Widget Configuration

| Field | Type | Description |
|-------|------|-------------|
| Widget type | String(50) | stat_card, chart, table, gauge |
| Title | String(255) | Widget display title |
| Data source | String(100) | Query or metric reference |
| Configuration | JSONB | Widget-specific settings |
| Position X | Integer | Grid position X |
| Position Y | Integer | Grid position Y |
| Width | Integer | Grid width units |
| Height | Integer | Grid height units |
| Refresh interval | Integer | Refresh in seconds |
| Is visible | Boolean | Widget visibility |

---

## 8. Dashboard Sharing

| Share Level | Description |
|-------------|-------------|
| Private | Only owner can view |
| Organization | All org members can view |
| Public | Anyone with link can view (no auth) |

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_dashboards` | Dashboard configurations |
| `financial_widgets` | Dashboard widget definitions |

### 9.2 Dashboard Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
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

### 9.3 Widget Schema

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

### 9.4 Indexes / Constraints

- Index on `(organization_id, is_default)` for dashboard queries
- Index on `dashboard_id` for widget queries
- Index on `widget_type` for type-based queries
- Index on `currency` for currency-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `dashboard_id` → `financial_dashboards.id`
- Foreign key: `created_by` → `users.id`
- Check constraint on currency format (^[A-Z]{3}$)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/dashboards` | Dashboard CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/dashboards/{id}` | Dashboard detail | financial.read / financial.configure |
| POST | `/api/v1/financial/dashboards/{id}/duplicate` | Duplicate dashboard | financial.configure |
| GET/POST | `/api/v1/financial/widgets` | Widget CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/widgets/{id}` | Widget detail | financial.read / financial.configure |
| POST | `/api/v1/financial/widgets/{id}/refresh` | Refresh widget data | financial.read |
| GET | `/api/v1/financial/dashboards/{id}/widgets` | Widgets by dashboard | financial.read |
| GET | `/api/v1/financial/dashboards/default` | Get default dashboard | financial.read |

### 10.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.configure` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
| P14-003 | Revenue analytics | Revenue analytics implemented |
| P14-004 | Cash flow visibility | Cash flow implemented |
| **P14-005** | KPI dashboards | Dashboards implemented; widgets working |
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
3. All dashboard data scoped to current organization
4. All dashboard access respects RBAC capabilities
5. Reconciliation and PayMatch dashboard data must never be conflated
6. All dashboard configurations must be auditable
7. Tenant isolation on all dashboard queries

---

## 9. Immediate Next Steps

1. Review dashboard layout with stakeholders
2. Implement dashboard CRUD
3. Create widget management system
4. Add widget data fetching
5. Implement dashboard sharing
6. Create default dashboard per organization
7. Obtain sign-off on dashboard design
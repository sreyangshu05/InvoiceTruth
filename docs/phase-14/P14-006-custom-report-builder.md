# P14-006 — Custom Report Builder

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-006  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Custom Report Assessment

InvoiceTruth foundation layer supports:

- Reporting infrastructure from Phase 02
- Report models from P14-002
- Financial metrics from P14-003
- Cash flow visibility from P14-004

**Gap:** No custom report builder exists. Phase 14-006 must define report creation, customization, and scheduling.

---

## 2. Custom Report Builder Overview

Custom report builder allows users to create custom financial reports by selecting data sources, columns, filters, groupings, and visualizations.

---

## 3. Report Types

| Type | Description | Use Case |
|------|-------------|----------|
| Financial statement | Balance sheet, P&L, cash flow | Formal financial reporting |
| Aging report | AR/AP aging by customer/vendor | Collections and payments |
| Tax report | GST, VAT, sales tax | Tax compliance |
| Customer analysis | Top customers, payment behavior | Customer management |
| Vendor analysis | Top vendors, payment history | Vendor management |
| Subscription analysis | MRR, churn, upgrades | Subscription management |
| Custom query | User-defined SQL-like query | Ad-hoc analysis |

---

## 4. Report Builder Components

| Component | Description |
|-----------|-------------|
| Data source selector | Choose data source (invoices, payments, etc.) |
| Column selector | Choose columns to include |
| Filter builder | Add filter conditions |
| Group by | Group data by fields |
| Aggregate functions | Sum, count, avg, min, max |
| Sort | Sort by fields |
| Limit | Limit number of rows |
| Visualization | Chart type selection |
| Export format | CSV, Excel, PDF |

---

## 5. Report Definition Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `report_name` | String(255) | Not nullable |
| `report_type` | String(50) | Not nullable |
| `query_definition` | JSONB | Not nullable |
| `format` | String(20) | pdf, csv, excel |
| `schedule` | JSONB | Schedule definition |
| `recipients` | JSONB | Report recipients |
| `is_active` | Boolean | Default true |
| `created_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 5.1 Query Definition Example

```json
{
  "data_source": "invoices",
  "columns": [
    {"name": "invoice_number", "alias": "Invoice #"},
    {"name": "total_amount", "alias": "Amount", "aggregate": "sum"},
    {"name": "status", "alias": "Status"}
  ],
  "filters": [
    {"field": "status", "operator": "eq", "value": "paid"},
    {"field": "issued_at", "operator": "gte", "value": "2026-01-01"}
  ],
  "group_by": ["status"],
  "order_by": [{"field": "total_amount", "direction": "desc"}],
  "limit": 100
}
```

### 5.2 Schedule Definition Example

```json
{
  "frequency": "monthly",
  "day_of_month": 1,
  "time": "09:00",
  "timezone": "Asia/Kolkata",
  "recipients": [
    {"email": "finance@acme.com", "format": "pdf"},
    {"email": "owner@acme.com", "format": "excel"}
  ]
}
```

---

## 6. Report Formats

| Format | Description | Use Case |
|--------|-------------|----------|
| PDF | Formatted document | Formal reports, board meetings |
| CSV | Comma-separated values | Data analysis, import |
| Excel | Spreadsheet with formatting | Business analysis, sharing |

---

## 7. Report Scheduling

| Frequency | Description |
|-----------|-------------|
| Daily | Run every day |
| Weekly | Run every week |
| Monthly | Run every month |
| Quarterly | Run every quarter |
| Yearly | Run every year |
| Custom | Custom cron expression |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_reports` | Report definitions |
| `financial_report_schedules` | Scheduled report definitions |
| `financial_report_executions` | Report execution history |

### 9.2 Report Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `report_name` | String(255) | Not nullable |
| `report_type` | String(50) | Not nullable |
| `query_definition` | JSONB | Not nullable |
| `format` | String(20) | pdf, csv, excel |
| `schedule` | JSONB | Schedule definition |
| `recipients` | JSONB | Report recipients |
| `is_active` | Boolean | Default true |
| `created_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 9.3 Report Execution Schema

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

### 9.4 Indexes / Constraints

- Index on `(organization_id, report_type)` for report queries
- Index on `report_id` for execution queries
- Index on `status` for status-based queries
- Index on `created_at` for time-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `report_id` → `financial_reports.id`
- Foreign key: `created_by` → `users.id`
- Check constraint on format enum
- Check constraint on status enum

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/reports` | Report CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/reports/{id}` | Report detail | financial.read / financial.configure |
| POST | `/api/v1/financial/reports/{id}/run` | Run report | financial.read |
| GET/POST | `/api/v1/financial/reports/schedules` | Report schedule CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/reports/schedules/{id}` | Schedule detail | financial.read / financial.configure |
| POST | `/api/v1/financial/reports/schedules/{id}/run` | Run scheduled report | financial.read |
| GET | `/api/v1/financial/reports/{id}/executions` | Report executions | financial.read |
| GET | `/api/v1/financial/reports/{id}/executions/{exec_id}` | Execution detail | financial.read |
| GET | `/api/v1/financial/reports/{id}/export` | Export report | financial.read |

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
| P14-005 | KPI dashboards | KPI dashboards implemented |
| **P14-006** | Custom report builder | Report builder implemented; reports working |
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
2. All report data scoped to current organization
3. All report access respects RBAC capabilities
4. Report data must be computed server-side
5. Reconciliation and PayMatch report data must never be conflated
6. All report generation must be auditable
7. Export functionality must preserve data accuracy

---

## 9. Immediate Next Steps

1. Review report builder with stakeholders
2. Implement report definition CRUD
3. Add query builder interface
4. Create report execution engine
5. Implement report scheduling
6. Add export functionality (CSV, Excel, PDF)
7. Obtain sign-off on report builder design
# P14-007 — Scheduled Reports

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-007  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Scheduled Reports Assessment

InvoiceTruth foundation layer supports:

- Background job infrastructure from Phase 01
- Report models from P14-002
- Report builder from P14-006
- Notification infrastructure from Phase 18

**Gap:** No scheduled reports system exists. Phase 14-007 must define report scheduling and automated delivery.

---

## 2. Scheduled Reports Overview

Scheduled reports automatically generate and deliver reports on a recurring schedule, eliminating manual report generation.

---

## 3. Schedule Configuration

| Field | Type | Description |
|-------|------|-------------|
| Frequency | String(20) | daily, weekly, monthly, quarterly, yearly, custom |
| Day of week | Integer | 0-6 (Sunday=0) |
| Day of month | Integer | 1-31 |
| Time | String(5) | HH:MM format |
| Timezone | String(50) | IANA timezone |
| Recipients | JSONB | List of email addresses |
| Format | String(20) | pdf, csv, excel |
| Is active | Boolean | Schedule active status |

---

## 4. Schedule Frequencies

| Frequency | Description | Example |
|-----------|-------------|---------|
| Daily | Run every day | Daily sales report |
| Weekly | Run every week | Weekly sales summary |
| Monthly | Run every month | Monthly financial statement |
| Quarterly | Run every quarter | Quarterly tax report |
| Yearly | Run every year | Annual tax summary |
| Custom | Custom cron expression | Custom schedule |

---

## 5. Scheduled Report Flow

```
1. Scheduler triggers report at scheduled time
2. System retrieves report definition
3. System executes report query
4. System generates report in requested format
5. System stores report in object storage
6. System sends report to recipients via email
7. System logs execution in audit trail
8. System updates report execution record
```

---

## 5. Report Delivery Methods

| Method | Description | Configuration |
|--------|-------------|---------------|
| Email | Send report as attachment | Email addresses in schedule |
| Object storage | Store report for download | Object storage URL |
| Webhook | Notify external system | Webhook URL |
| In-app notification | Notify in application | In-app notification |

---

## 6. Report Execution Tracking

| Field | Type | Description |
|-------|------|-------------|
| Execution ID | String(100) | Unique execution identifier |
| Status | String(20) | pending, running, completed, failed |
| Started at | DateTime | Execution start time |
| Completed at | DateTime | Execution completion time |
| File URL | String(500) | Object storage URL |
| File size | Integer | File size in bytes |
| Record count | Integer | Number of records exported |
| Error message | Text | Error message if failed |

---

## 7. Schedule Management

| Action | Description |
|--------|-------------|
| Create schedule | Define new scheduled report |
| Enable schedule | Activate a schedule |
| Disable schedule | Deactivate a schedule |
| Edit schedule | Modify schedule settings |
| Delete schedule | Remove a schedule |
| Run now | Manually trigger schedule |
| View history | View past executions |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_report_schedules` | Scheduled report definitions |
| `financial_report_executions` | Report execution history |

### 8.2 Report Schedule Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `report_id` | UUID | FK to financial_reports.id |
| `frequency` | String(20) | daily, weekly, monthly, quarterly, yearly, custom |
| `day_of_week` | Integer | 0-6 (Sunday=0) |
| `day_of_month` | Integer | 1-31 |
| `time` | String(5) | HH:MM format |
| `timezone` | String(50) | IANA timezone |
| `recipients` | JSONB | List of email addresses |
| `format` | String(20) | pdf, csv, excel |
| `is_active` | Boolean | Default true |
| `last_run_at` | DateTime(timezone=True) | Last run timestamp |
| `next_run_at` | DateTime(timezone=True) | Next run timestamp |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 8.3 Indexes / Constraints

- Index on `report_id` for report lookups
- Index on `frequency` for frequency-based queries
- Index on `is_active` for active schedule queries
- Index on `next_run_at` for scheduler queries
- Foreign key: `report_id` → `financial_reports.id`
- Check constraint on frequency enum
- Check constraint on format enum

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/reports/schedules` | Schedule CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/reports/schedules/{id}` | Schedule detail | financial.read / financial.configure |
| POST | `/api/v1/financial/reports/schedules/{id}/run` | Run scheduled report | financial.read |
| POST | `/api/v1/financial/reports/schedules/{id}/enable` | Enable schedule | financial.configure |
| POST | `/api/v1/financial/reports/schedules/{id}/disable` | Disable schedule | financial.configure |
| GET | `/api/v1/financial/reports/schedules/{id}/executions` | Execution history | financial.read |
| GET | `/api/v1/financial/reports/schedules/next-runs` | Upcoming scheduled runs | financial.read |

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
| P14-006 | Custom report builder | Report builder implemented |
| **P14-007** | Scheduled reports | Scheduled reports implemented; delivery working |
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

1. Never use floating-point for authoritative financial calculations
2. All report data scoped to current organization
3. All scheduled report access respects RBAC capabilities
4. Report data must be computed server-side
5. Reconciliation and PayMatch report data must never be conflated
6. All scheduled report generation must be auditable
7. Export functionality must preserve data accuracy
8. Schedule times respect organization timezone

---

## 9. Immediate Next Steps

1. Review scheduled report requirements with stakeholders
2. Implement schedule CRUD
3. Add scheduler background job
4. Create report generation engine
5. Implement email delivery
6. Add execution tracking
7. Create schedule management dashboard
8. Obtain sign-off on scheduled reports design
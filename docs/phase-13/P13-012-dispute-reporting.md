# P13-012 — Dispute Reporting & Analytics

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-012  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Dispute Reporting Assessment

InvoiceTruth foundation layer supports:

- Revenue analytics (from P01-036)
- Reporting infrastructure (from Phase 02)
- Dispute case management (from P13-004)
- Audit logging (from Phase 01)

**Gap:** No dispute-specific reporting exists. Phase 13-012 must define dispute KPIs, dashboards, and reports.

---

## 2. Dispute Reporting Overview

Dispute reporting provides visibility into dispute volumes, resolution rates, SLA compliance, vendor performance, and financial impact of disputes.

---

## 3. Key Dispute Metrics

| Metric | Definition | Calculation |
|--------|------------|-------------|
| Dispute volume | Total disputes created | Count of dispute cases |
| Resolution rate | % disputes resolved | Resolved ÷ Total |
| Average resolution time | Avg time to resolve | Avg(resolved_at - created_at) |
| SLA compliance rate | % resolved within SLA | Resolved within SLA ÷ Total resolved |
| Escalation rate | % disputes escalated | Escalated ÷ Total |
| Reopen rate | % disputes reopened | Reopened ÷ Total resolved |
| Disputed amount | Total amount in dispute | Sum(disputed_amount) |
| Resolved amount | Total amount resolved | Sum(resolved_amount) |
| Write-off amount | Total amount written off | Sum(write-off) |
| Repeat dispute rate | % repeat disputes | Repeat ÷ Total |

---

## 4. Dispute Dashboard Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| KPI cards | Top row | Full width | Dispute volume, resolution rate, SLA compliance |
| Dispute trend chart | Middle-left | 50% width | Disputes over time |
| Resolution breakdown | Middle-right | 50% width | Resolutions by type |
| SLA compliance | Bottom-left | 50% width | SLA compliance by priority |
| Top dispute types | Bottom-right | 50% width | Most common dispute types |

---

## 5. KPI Card Definitions

| Card | Format | Example |
|------|--------|---------|
| Open disputes | Count | 23 |
| Resolved this month | Count | 45 |
| Resolution rate | Percentage | 87.5% |
| SLA compliance | Percentage | 92.0% |
| Avg. resolution time | Days | 5.2 days |
| Disputed amount | Currency | ₹2,50,000.00 |
| Resolved amount | Currency | ₹1,80,000.00 |
| Escalation rate | Percentage | 12.0% |

---

## 6. Dispute Trend Report

| Period | Opened | Resolved | Escalated | Avg. Time |
|--------|--------|----------|-----------|-----------|
| Week 1 | 12 | 10 | 2 | 4.5 days |
| Week 2 | 15 | 14 | 3 | 5.1 days |
| Week 3 | 8 | 9 | 1 | 3.8 days |
| Week 4 | 14 | 12 | 4 | 6.2 days |

---

## 7. Resolution Type Report

| Type | Count | Amount | % of Total | Avg. Time |
|------|-------|--------|------------|-----------|
| Credit | 25 | ₹75,000 | 45% | 4 days |
| Refund | 15 | ₹60,000 | 27% | 3 days |
| Adjustment | 10 | ₹30,000 | 18% | 2 days |
| Explanation | 12 | ₹0 | 7% | 1 day |
| Rejection | 8 | ₹0 | 3% | 1 day |

---

## 8. Vendor Dispute Report

| Vendor | Disputes | Resolved | Amount | Resolution Rate |
|--------|----------|----------|--------|-----------------|
| Acme Corp | 15 | 12 | ₹1,00,000 | 80% |
| Beta Suppliers | 8 | 7 | ₹50,000 | 87.5% |
| Gamma Traders | 5 | 5 | ₹25,000 | 100% |
| Delta Corp | 3 | 2 | ₹15,000 | 66.7% |

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_report_snapshots` | Periodic report snapshots |
| `dispute_report_schedules` | Scheduled report definitions |

### 9.2 Report Snapshot Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `report_type` | String(50) | kpi, trend, resolution, vendor, sla |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `report_data` | JSONB | Computed report data |
| `generated_at` | DateTime(timezone=True) | Default now |
| `generated_by` | UUID | FK to users.id |
| `meta_data` | JSONB | Extensible metadata |

### 9.3 Indexes / Constraints

- Index on `(organization_id, report_type, period_start)` for report queries
- Index on `generated_at` for time-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `generated_by` → `users.id`

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET /api/v1/disputes/reports/kpi` — Get KPI metrics
- `GET /api/v1/disputes/reports/trend` — Get dispute trend
- `GET /api/v1/disputes/reports/resolution-types` — Get resolution type breakdown
- `GET /api/v1/disputes/reports/vendor-performance` — Get vendor performance
- `GET /api/v1/disputes/reports/sla-compliance` — Get SLA compliance
- `GET /api/v1/disputes/reports/export` — Export report (CSV/PDF)
- `GET/POST /api/v1/disputes/reports/schedules` — Report schedule CRUD
- `POST /api/v1/disputes/reports/schedules/{id}/run` — Run scheduled report

### 10.2 Authorization

All endpoints require authenticated session + organization context + `dispute.read` or `audit.read` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| P13-003 | Exception detection | Exception detection implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| P13-008 | SLA tracking | SLA tracking implemented |
| P13-009 | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| **P13-012** | Dispute reporting | Reports generated; dashboards working |
| P13-013 | Dispute security | Security hardened |
| P13-014 | Dispute testing | Full test suite |
| P13-015 | Dispute API | APIs documented |
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All dispute data scoped to current organization
3. All reporting respects RBAC capabilities
4. Report data must be computed server-side
5. Reconciliation and PayMatch dispute records must never be conflated
6. All report generation must be auditable
7. Export functionality must preserve data accuracy

---

## 9. Immediate Next Steps

1. Review dispute metrics with stakeholders
2. Implement KPI calculation service
3. Create dispute dashboard components
4. Add resolution type report
5. Implement vendor dispute report
6. Add report export functionality
7. Obtain sign-off on reporting design
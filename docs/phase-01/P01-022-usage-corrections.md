# P01-022 — Usage Corrections & Disputes

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-022  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Usage Corrections Assessment

InvoiceTruth foundation layer supports usage corrections through:

- Background job infrastructure for recalculation workers
- Audit logging for correction audit trail
- Database foundation for tenant-scoped usage tables

---

## 2. Usage Correction Requirements

| ID | Requirement |
|----|-------------|
| UC-01 | Corrections via compensating records (never delete history) |
| UC-02 | Correction reason categorization |
| UC-03 | Approval workflow for corrections |
| UC-04 | Recalculation of affected aggregates |
| UC-05 | Correction audit trail with actor and timestamp |
| UC-06 | Tenant isolation on all correction data |
| UC-07 | Dispute resolution workflow |
| UC-08 | Correction expiry and reversibility |

---

## 3. Correction Types

| Type | Description | Approval Required |
|------|-------------|-------------------|
| Duplicate removal | Remove duplicate event counting | Yes |
| Missed event | Add missing event count | Yes |
| Wrong quantity | Adjust event quantity | Yes |
| Wrong attribution | Move event to correct org | Yes (admin) |
| System error | Correct system-generated errors | Yes (admin) |
| Customer dispute | Resolve customer-initiated dispute | Yes (billing manager) |

---

## 4. Correction Record Schema

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant organization |
| `original_event_id` | UUID | Reference to original event |
| `correction_type` | String | Type of correction |
| `adjustment` | Decimal | Adjustment amount (positive/negative) |
| `reason` | String | Correction reason |
| `approved_by` | UUID | User who approved |
| `approved_at` | DateTime(timezone=True) | Approval timestamp |
| `created_at` | DateTime(timezone=True) | Creation timestamp |
| `meta_data` | JSONB | Additional correction data |

---

## 5. Dispute Resolution Workflow

```
1. Customer submits dispute with reason and evidence
2. Dispute enters "pending" state
3. Billing manager reviews dispute
4. If valid: create correction record, recalculate aggregates
5. If invalid: reject dispute with explanation
6. Notify customer of resolution
7. Log all steps in audit trail
```

---

## 6. Recalculation Process

```
1. Identify affected aggregates (by org, metric, period)
2. Re-aggregate from raw events + corrections
3. Update aggregate totals
4. Mark aggregates as finalized
5. Notify affected systems (billing, entitlements)
6. Log recalculation in audit trail
```

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for usage corrections.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `usage_corrections` | Correction records with approval tracking |
| `usage_disputes` | Customer dispute records |
| `dispute_resolutions` | Dispute resolution outcomes |

### 7.3 Indexes / constraints

- Index on `(organization_id, created_at)` for correction history
- Index on `correction_type` for categorization queries
- Index on `approved_by` for approver queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `approved_by` → `users.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `POST /api/v1/usage/corrections` — Submit correction request
- `GET /api/v1/usage/corrections` — List corrections
- `POST /api/v1/usage/corrections/{id}/approve` — Approve correction
- `POST /api/v1/usage/corrections/{id}/reject` — Reject correction
- `POST /api/v1/usage/disputes` — Submit dispute
- `GET /api/v1/usage/disputes` — List disputes

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 | Usage metering foundation | Usage events flowing; aggregation working |
| P01-020 | Usage aggregation & forecasting | Aggregation workers running; forecasts generated |
| P01-021 | Quota enforcement | Real-time quota checks enforced |
| **P01-022** | Usage corrections & disputes | Corrections via compensating records |
| P01-023 to P01-026 | Usage metering continued | Finalization; alerts; monitoring |
| P01-027 to P01-036 | Billing, invoicing, tax | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Corrections via compensating records (never delete history).
5. Approval required for all corrections.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define correction types and approval workflow
2. Implement correction submission endpoint
3. Add approval/rejection workflow
4. Implement recalculation engine for affected aggregates
5. Add dispute resolution tracking
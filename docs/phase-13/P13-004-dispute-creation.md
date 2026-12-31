# P13-004 — Dispute Creation & Management

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-004  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Dispute Creation Assessment

InvoiceTruth foundation layer supports:

- Exception detection (from P13-003)
- Reconciliation matching engine (from Phase 12)
- Auth/authorization for dispute capabilities
- Notification infrastructure (from Phase 18)

**Gap:** No dispute creation system exists. Phase 13-004 must define dispute creation from exceptions and customer complaints.

---

## 2. Dispute Creation Overview

Dispute cases are created when exceptions require formal resolution or when customers dispute charges, payments, or invoices.

---

## 3. Dispute Creation Sources

| Source | Description | Auto-create |
|--------|-------------|-------------|
| Exception escalation | Exception escalated to dispute | Yes (if threshold met) |
| Customer complaint | Customer disputes charge | Manual |
| Vendor dispute | Vendor disputes payment | Manual |
| Internal audit | Audit finds discrepancy | Manual |
| System alert | System detects anomaly | Yes (if critical) |

---

## 4. Dispute Case Creation Flow

```
1. Exception detected OR customer complaint received
2. Evaluate if dispute case should be created
3. If yes:
   a. Generate case number (org-specific sequence)
   b. Create dispute case record
   c. Assign initial status (open)
   d. Assign priority based on exception severity
   e. Calculate SLA due date
   f. Notify assigned investigator
   g. Create audit entry
4. If no:
   a. Log exception for monitoring
   b. No dispute case created
```

---

## 5. Dispute Case Numbering

| Format | Example | Description |
|--------|---------|-------------|
| `DIS-{org_code}-{YYYY}-{seq}` | `DIS-ACME-2026-001` | Organization code, year, sequence |

**Rule:** Case numbers are unique per organization and year.

---

## 6. Dispute Priority Assignment

| Source Severity | Dispute Priority | SLA Hours |
|-----------------|------------------|-----------|
| Critical | Critical | 4 hours |
| High | High | 24 hours |
| Medium | Medium | 72 hours |
| Low | Low | 168 hours (1 week) |

**Rule:** SLA hours are configurable per organization — never hardcoded.

---

## 7. Dispute Assignment

| Assignment Method | Description |
|-------------------|-------------|
| Auto-assign | Assign to default dispute handler |
| Round-robin | Distribute evenly among handlers |
| Skill-based | Assign based on dispute type expertise |
| Manual | Manager assigns manually |
| Load-based | Assign to handler with fewest open cases |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_cases` | Dispute case records |

### 8.2 Dispute Case Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `case_number` | String(100) | Unique per organization |
| `title` | String(255) | Not nullable |
| `description` | Text | Not nullable |
| `dispute_type` | String(50) | Not nullable |
| `status` | String(20) | Default open |
| `priority` | String(20) | Not nullable |
| `severity` | String(20) | Not nullable |
| `customer_id` | UUID | FK to users.id |
| `related_match_id` | UUID | FK to reconciliation_matches.id |
| `related_invoice_id` | UUID | FK to invoices.id |
| `related_payment_id` | UUID | FK to payment_attempts.id |
| `disputed_amount` | Numeric(19,4) | >= 0 |
| `currency` | String(3) | ISO 4217 |
| `resolved_amount` | Numeric(19,4) | >= 0 |
| `resolution_type` | String(50) | — |
| `resolution_reason` | String(500) | — |
| `resolved_by` | UUID | FK to users.id |
| `resolved_at` | DateTime(timezone=True) | — |
| `due_date` | DateTime(timezone=True) | SLA due date |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 8.3 Indexes / Constraints

- Unique constraint on `case_number` per organization
- Index on `(organization_id, status)` for case queries
- Index on `priority` for priority-based queries
- Index on `severity` for severity-based queries
- Index on `due_date` for SLA queries
- Index on `dispute_type` for type-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `customer_id` → `users.id`
- Foreign key: `related_match_id` → `reconciliation_matches.id`
- Foreign key: `related_invoice_id` → `invoices.id`
- Foreign key: `related_payment_id` → `payment_attempts.id`
- Foreign key: `resolved_by` → `users.id`
- Check constraints on priority, severity, status enums
- Check constraint on disputed_amount (>= 0)
- Check constraint on resolved_amount (>= 0)
- Check constraint on currency format (^[A-Z]{3}$)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/cases` — Dispute case CRUD
- `GET/PUT/DELETE /api/v1/disputes/cases/{id}` — Dispute case detail
- `POST /api/v1/disputes/cases/{id}/assign` — Assign dispute to investigator
- `POST /api/v1/disputes/cases/{id}/investigate` — Start investigation
- `POST /api/v1/disputes/cases/{id}/resolve` — Resolve dispute
- `POST /api/v1/disputes/cases/{id}/reject` — Reject dispute
- `POST /api/v1/disputes/cases/{id}/close` — Close dispute
- `GET /api/v1/disputes/cases/by-status/{status}` — Cases by status
- `GET /api/v1/disputes/cases/by-priority/{priority}` — Cases by priority
- `GET /api/v1/disputes/cases/overdue` — Overdue disputes

### 10.2 Authorization

All endpoints require authenticated session + organization context + relevant capability (`dispute.read`, `dispute.manage`, `dispute.adjust`, `dispute.approve`).

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| P13-003 | Exception detection | Exception detection implemented |
| **P13-004** | Dispute creation & management | Dispute creation implemented; case management working |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| P13-008 | SLA tracking | SLA tracking implemented |
| P13-009 | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| P13-012 | Dispute reporting | Reports generated |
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
2. All currency codes must be ISO 4217 (String(3))
3. Dispute case numbers must be unique per organization
4. Dispute creation is server-side only
5. Reconciliation and PayMatch dispute records must never be conflated
6. All dispute actions must be auditable with actor, timestamp, reason
7. Tenant isolation on all dispute queries
8. SLA due dates must be calculated from configurable SLA hours

---

## 9. Immediate Next Steps

1. Review dispute creation workflow with stakeholders
2. Implement dispute case CRUD
3. Add case number generation
4. Create dispute assignment logic
5. Implement SLA due date calculation
6. Create dispute notification system
7. Obtain sign-off on dispute creation design
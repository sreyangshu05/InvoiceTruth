# P12-009 — Match Override & Correction

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-009  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Match Override Assessment

InvoiceTruth foundation layer supports:

- Reconciliation matching engine (from P12-003)
- Manual review interface (from P12-008)
- Audit logging for all changes
- Role-based access control (from Phase 01)

**Gap:** No match override and correction system exists. Phase 12-009 must define how users can manually adjust matches when the system gets it wrong.

---

## 2. Match Override Overview

Match override allows users to manually adjust a reconciliation match when the system's automatic matching is incorrect. This includes adjusting quantities, prices, amounts, and re-matching documents.

---

## 3. Override Types

| Override Type | Description | Capability Required |
|---------------|-------------|---------------------|
| Quantity override | Adjust matched quantity | reconciliation.adjust |
| Price override | Adjust matched unit price | reconciliation.adjust |
| Amount override | Adjust matched total amount | reconciliation.adjust |
| Document re-match | Re-assign documents to a match | reconciliation.manage |
| Status override | Change match status manually | reconciliation.manage |
| Reason override | Provide override reason | reconciliation.adjust |

---

## 4. Override Workflow

```
1. User identifies incorrect match in review queue
2. User clicks "Override" on match detail view
3. Override modal opens with current values
4. User selects fields to override (quantity, price, amount, etc.)
5. User enters corrected values
6. User selects override reason from dropdown
7. User optionally adds explanation
8. User submits override
9. System validates override (permissions, business rules)
10. System applies override and creates audit record
11. System notifies relevant parties if needed
```

---

## 5. Override Modal Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| Override type | Dropdown | Yes | What is being overridden |
| Current value | Display | No | Current system value |
| New value | Input | Yes | User-provided value |
| Override reason | Dropdown | Yes | Why the override is needed |
| Explanation | Text area | No | Additional context |
| Attach evidence | File upload | No | Supporting documentation |

---

## 6. Override Reason Categories

| Category | Reasons |
|----------|---------|
| Data entry error | Wrong quantity entered, wrong price on invoice |
| System error | OCR misread, parsing error, matching algorithm error |
| Business exception | Partial delivery, price correction, discount applied |
| Missing document | One document missing, matching with available info |
| Vendor dispute | Vendor disagrees with billed amount |
| Other | Free text explanation |

---

## 7. Override Approval Workflow

| Override Amount | Approval Required | Approver Role |
|-----------------|-------------------|---------------|
| Up to ₹5,000 | No | — |
| ₹5,001–₹50,000 | Yes | Billing Manager |
| ₹50,001–₹5,00,000 | Yes | Admin |
| Above ₹5,00,000 | Yes | Owner |

**Rule:** Approval thresholds are configurable per organization — never hardcoded.

---

## 8. Override States

| State | Description | Transition |
|-------|-------------|------------|
| `pending` | Override submitted, awaiting review | → `approved` or `rejected` |
| `approved` | Override approved and applied | Terminal |
| `rejected` | Override rejected, original match stands | Terminal |
| `escalated` | Override escalated to higher authority | → `approved` or `rejected` |

---

## 9. Audit Trail for Overrides

| Field | Type | Description |
|-------|------|-------------|
| `override_id` | UUID | Unique override identifier |
| `match_id` | UUID | Reference to match being overridden |
| `organization_id` | UUID | Tenant organization |
| `user_id` | UUID | User who initiated override |
| `override_type` | String(50) | Type of override |
| `field_name` | String(100) | Field being overridden |
| `old_value` | JSONB | Previous value |
| `new_value` | JSONB | New value |
| `reason` | String(255) | Override reason |
| `explanation` | Text | User explanation |
| `status` | String(20) | pending, approved, rejected, escalated |
| `approved_by` | UUID | User who approved (if approved) |
| `approved_at` | DateTime(timezone=True) | Approval timestamp |
| `created_at` | DateTime(timezone=True) | Override creation timestamp |
| `meta_data` | JSONB | Extensible metadata |

---

## 10. Database Implementation Plan

### 10.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_overrides` | Override records with approval tracking |

### 10.2 Indexes / Constraints

- Index on `(organization_id, status)` for override queries
- Index on `match_id` for match lookups
- Index on `user_id` for user queries
- Index on `created_at` for time-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `match_id` → `reconciliation_matches.id`
- Foreign key: `user_id` → `users.id`
- Foreign key: `approved_by` → `users.id`
- Check constraint on status enum

---

## 11. API Implementation Plan

### 11.1 Endpoint Groups

- `POST /api/v1/reconciliation/matches/{id}/override` — Submit override
- `GET /api/v1/reconciliation/overrides` — List overrides
- `GET /api/v1/reconciliation/overrides/{id}` — Override detail
- `POST /api/v1/reconciliation/overrides/{id}/approve` — Approve override
- `POST /api/v1/reconciliation/overrides/{id}/reject` — Reject override
- `POST /api/v1/reconciliation/overrides/{id}/escalate` — Escalate override
- `GET /api/v1/reconciliation/overrides/pending` — Pending overrides for approval

### 11.2 Authorization

- Submit override: `reconciliation.adjust` capability
- Approve/reject override: `reconciliation.manage` capability (plus amount-based approval)
- View overrides: `reconciliation.read` capability

---

## 12. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| P12-008 | Manual review | Review UI implemented |
| **P12-009** | Match override & correction | Override workflow implemented; approval working |
| P12-010 | State machine | State machine tested |
| P12-011 | Audit trail | Audit logging |
| P12-012 | Multi-entity | Cross-org support |
| P12-013 | Cross-currency | Multi-currency support |
| P12-014 | Partial payments | Partial payments |
| P12-015 | Installments | Installment support |
| P12-016 | Credit notes | Credit notes |
| P12-017 | Refunds | Refunds |
| P12-018 | Reporting | Reports generated |
| P12-019 | Performance | Performance optimized |
| P12-020 | Security | Security hardened |
| P12-021 | Testing | Full test suite |
| P12-022 | PayMatch integration | Integration verified |
| P12-023 | API design | APIs documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All override actions must be auditable with actor, timestamp, old/new values, reason
3. Override approval workflow must be enforced server-side
4. Reconciliation and PayMatch records must never be conflated
5. Tenant isolation on all override queries
6. All override thresholds (approval amounts) are configurable — never hardcoded
7. Override reasons must be from predefined categories (with "Other" option)

---

## 9. Immediate Next Steps

1. Review override workflow with stakeholders
2. Implement override submission API
3. Create override approval workflow
4. Add override audit logging
5. Implement override amount-based approval rules
6. Create override dashboard for approvers
7. Obtain sign-off on override design
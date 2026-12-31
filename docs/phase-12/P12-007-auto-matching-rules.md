# P12-007 — Auto-Matching Rules Engine

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-007  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Auto-Matching Assessment

InvoiceTruth foundation layer supports:

- Reconciliation matching engine (from P12-003)
- Confidence scoring system (from P12-006)
- Background job infrastructure for rule execution
- Audit logging for all rule executions

**Gap:** No configurable auto-matching rules engine exists. Phase 12-007 must define rule definition, execution, and management.

---

## 2. Auto-Matching Rules Overview

Auto-matching rules define conditions under which documents are automatically matched without human review. Rules are configurable per organization and evaluated in priority order.

---

## 3. Rule Definition Schema

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | UUID | Primary key | Rule identifier |
| `organization_id` | UUID | FK to organizations.id | Tenant organization |
| `rule_name` | String(255) | Not nullable | Human-readable name |
| `rule_type` | String(50) | Not nullable | match_type (3way, bank, duplicate) |
| `priority` | Integer | Not nullable, default 100 | Execution order (lower = first) |
| `conditions` | JSONB | Not nullable | Rule condition definitions |
| `actions` | JSONB | Not nullable | Actions to take when matched |
| `min_confidence` | Numeric(5,2) | Default 95 | Minimum confidence for auto-match |
| `is_active` | Boolean | Default true | Rule active status |
| `applies_to` | String(100) | Default all | Document types rule applies to |
| `created_at` | DateTime(timezone=True) | Default now | Creation timestamp |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now | Last update |
| `created_by` | UUID | FK to users.id | Rule creator |
| `meta_data` | JSONB | — | Extensible metadata |

---

## 4. Condition Types

| Condition Type | Fields | Description |
|---------------|--------|-------------|
| vendor_match | vendor_name | Vendor names must match |
| po_reference | po_number | PO number must be referenced |
| amount_tolerance | percentage | Amount must be within X% |
| date_tolerance | days | Dates must be within X days |
| reference_match | field_name | Reference fields must match |
| min_confidence | score | Confidence must be ≥ score |
| document_complete | — | All required documents present |
| currency_match | currency_code | Currencies must match |
| vendor_blacklist | vendor_names | Exclude specific vendors |
| amount_threshold | min/max | Amount must be within range |

---

## 5. Action Types

| Action Type | Parameters | Description |
|------------|------------|-------------|
| auto_match | — | Automatically confirm the match |
| flag_for_review | priority | Flag for human review with priority |
| reject | reason | Reject the match with reason |
| create_exception | type | Create an exception record |
| notify | recipients | Send notification to recipients |
| apply_tolerance | percentage | Apply custom tolerance for this match |
| skip_validation | — | Skip standard validation checks |

---

## 6. Rule Execution Order

Rules are evaluated in priority order (ascending). The first matching rule determines the action.

| Priority | Rule Name | Conditions | Action |
|----------|-----------|------------|--------|
| 10 | Exact match, high confidence | vendor_match, amount_tolerance=0%, min_confidence=98 | auto_match |
| 20 | High confidence match | min_confidence=95, document_complete | auto_match |
| 30 | Medium confidence review | min_confidence=80, min_confidence=94 | flag_for_review |
| 40 | Low confidence | min_confidence=50, min_confidence=79 | flag_for_review |
| 50 | Very low confidence | min_confidence=0, min_confidence=49 | reject |
| 100 | Default fallback | — | flag_for_review |

---

## 7. Rule Execution Engine

### 7.1 Execution Flow

```
1. Load all active rules for organization, ordered by priority
2. For each reconciliation candidate:
   a. Evaluate rule conditions against candidate data
   b. If conditions met, execute rule action
   c. If action is terminal (auto_match, reject), stop processing
   d. If action is non-terminal (flag_for_review), continue to next rule
3. If no rule matches, apply default fallback rule
4. Record rule execution in audit log
```

### 7.2 Rule Execution Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `rule_id` | UUID | FK to reconciliation_match_rules.id |
| `match_id` | UUID | FK to reconciliation_matches.id |
| `rule_name` | String(255) | Rule name at execution time |
| `rule_priority` | Integer | Rule priority at execution time |
| `conditions_met` | JSONB | Which conditions were met |
| `action_taken` | String(50) | Action executed |
| `confidence_score` | Numeric(5,2) | Confidence at execution time |
| `executed_at` | DateTime(timezone=True) | Execution timestamp |
| `meta_data` | JSONB | Extensible metadata |

---

## 8. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_match_rules` | Auto-matching rule definitions |
| `reconciliation_rule_executions` | Rule execution history |

### 7.2 Indexes / Constraints

- Index on `(organization_id, is_active, priority)` for rule queries
- Index on `rule_type` for type-based queries
- Index on `rule_id` for execution lookups
- Foreign keys with RESTRICT/CASCADE
- Check constraint on priority (1–1000)
- Check constraint on min_confidence (0–100)

---

## 8. API Implementation Plan

### 8.1 Endpoint Groups

- `GET/POST /api/v1/reconciliation/rules` — Rule CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/rules/{id}` — Rule detail
- `POST /api/v1/reconciliation/rules/{id}/execute` — Execute rule manually
- `POST /api/v1/reconciliation/rules/{id}/toggle` — Enable/disable rule
- `POST /api/v1/reconciliation/rules/reorder` — Change rule priorities
- `GET /api/v1/reconciliation/rules/executions` — List executions
- `GET /api/v1/reconciliation/rules/executions/{id}` — Execution detail

### 8.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.read` or `reconciliation.manage` capability.

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| **P12-007** | Auto-matching rules | Rules engine implemented; rule execution working |
| P12-008 | Manual review | Review UI implemented |
| P12-009 | Match override | Override functionality |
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
2. All confidence thresholds use `Numeric(5,2)` (0–100)
3. All rule priorities are integers (1–1000)
4. Auto-matching is server-side only — frontend cannot bypass rules
5. Reconciliation and PayMatch records must never be conflated
6. All rule executions must be auditable with actor, timestamp, action
7. Tenant isolation on all rule queries
8. Rules must be configurable per organization — never hardcoded

---

## 9. Immediate Next Steps

1. Review rule types and conditions with stakeholders
2. Implement rules engine service
3. Create rule condition evaluator
4. Add rule execution logging
5. Implement rule priority management
6. Create default rule set for new organizations
7. Obtain sign-off on auto-matching rules design
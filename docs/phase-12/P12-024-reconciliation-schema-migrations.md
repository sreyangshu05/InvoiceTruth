# P12-024 — Reconciliation Schema & Migrations

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-024  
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

**Gap:** No reconciliation migration files exist. Phase 12-024 must define all database schema changes for the reconciliation engine.

---

## 2. Migration Plan Overview

| Migration | Tables Created/Modified | Description |
|-----------|------------------------|-------------|
| `0035_reconciliation_core.py` | purchase_orders, supplier_invoices, delivery_challans, bank_transactions, vendors | Core matching entities |
| `0036_reconciliation_matching.py` | reconciliation_matches, reconciliation_match_lines, reconciliation_match_rules | Matching engine tables |
| `0037_reconciliation_rules_executions.py` | reconciliation_rule_executions, reconciliation_confidence_scores | Rule execution and scoring |
| `0038_reconciliation_review.py` | reconciliation_review_sessions, reconciliation_review_actions | Review workflow tables |
| `0039_reconciliation_overrides.py` | reconciliation_overrides | Override tracking |
| `0040_reconciliation_state_transitions.py` | reconciliation_state_transitions | State transition history |
| `0041_reconciliation_audit.py` | reconciliation_audit_log | Audit trail |
| `0042_reconciliation_entities.py` | reconciliation_entities, reconciliation_entity_memberships, reconciliation_entity_hierarchy | Multi-entity tables |
| `0043_reconciliation_currencies.py` | reconciliation_currencies, reconciliation_exchange_rates, reconciliation_currency_conversions | Currency tables |
| `0044_reconciliation_payments.py` | reconciliation_payment_allocations, reconciliation_invoice_balances | Payment allocation tables |
| `0045_reconciliation_installments.py` | reconciliation_installment_plans, reconciliation_installment_records | Installment tables |
| `0046_reconciliation_credit_notes.py` | reconciliation_credit_notes, reconciliation_credit_applications | Credit note tables |
| `0047_reconciliation_refunds.py` | reconciliation_refunds, reconciliation_refund_allocations | Refund tables |
| `0048_reconciliation_reporting.py` | reconciliation_report_snapshots, reconciliation_report_schedules | Reporting tables |
| `0049_reconciliation_performance.py` | reconciliation_performance_metrics, reconciliation_job_stats | Performance tables |
| `0050_reconciliation_security.py` | reconciliation_security_events | Security event tables |
| `0051_reconciliation_paymatch.py` | reconciliation_paymatch_sync, reconciliation_paymatch_events | PayMatch integration tables |
| `0052_reconciliation_webhooks.py` | reconciliation_webhook_events | Webhook event tables |

---

## 3. Core Entity Schemas

### 3.1 Purchase Orders

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `po_number` | String(100) | Unique per organization |
| `vendor_id` | UUID | FK to vendors.id |
| `vendor_name` | String(255) | Not nullable |
| `order_date` | DateTime(timezone=True) | Not nullable |
| `expected_delivery_date` | DateTime(timezone=True) | — |
| `total_amount` | Numeric(19,4) | Not nullable, >= 0 |
| `currency` | String(3) | ISO 4217, check constraint ^[A-Z]{3}$ |
| `status` | String(20) | draft, sent, acknowledged, cancelled |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.2 Supplier Invoices

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `invoice_number` | String(100) | Unique per organization |
| `vendor_id` | UUID | FK to vendors.id |
| `vendor_name` | String(255) | Not nullable |
| `invoice_date` | DateTime(timezone=True) | Not nullable |
| `due_date` | DateTime(timezone=True) | — |
| `subtotal` | Numeric(19,4) | Not nullable, >= 0 |
| `tax_amount` | Numeric(19,4) | Not nullable, >= 0 |
| `total_amount` | Numeric(19,4) | Not nullable, >= 0 |
| `currency` | String(3) | ISO 4217, check constraint |
| `status` | String(20) | draft, sent, paid, overdue, void |
| `po_reference` | String(100) | Reference to PO number |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.3 Delivery Challans

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `challan_number` | String(100) | Unique per organization |
| `vendor_id` | UUID | FK to vendors.id |
| `delivery_date` | DateTime(timezone=True) | Not nullable |
| `po_reference` | String(100) | Reference to PO number |
| `invoice_reference` | String(100) | Reference to invoice number |
| `total_amount` | Numeric(19,4) | Not nullable, >= 0 |
| `currency` | String(3) | ISO 4217, check constraint |
| `status` | String(20) | pending, delivered, partial, rejected |
| `delivery_proof_url` | String(500) | Object storage URL |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.4 Bank Transactions

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `transaction_id` | String(255) | Bank transaction ID |
| `transaction_date` | DateTime(timezone=True) | Not nullable |
| `counterparty_name` | String(255) | Counterparty name |
| `counterparty_account` | String(100) | Counterparty account |
| `amount` | Numeric(19,4) | Not nullable |
| `currency` | String(3) | ISO 4217, check constraint |
| `transaction_type` | String(20) | credit, debit |
| `description` | String(500) | Bank description |
| `reference` | String(255) | Bank reference |
| `status` | String(20) | pending, cleared, reversed |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 3.5 Vendors

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `vendor_name` | String(255) | Not nullable |
| `vendor_code` | String(50) | Internal vendor code |
| `tax_id` | String(100) | GSTIN/VAT/etc. |
| `email` | String(255) | Contact email |
| `phone` | String(50) | Contact phone |
| `address` | JSONB | Address details |
| `payment_terms` | String(100) | Payment terms |
| `is_active` | Boolean | Default true |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 4. Matching Engine Schemas

### 4.1 Reconciliation Matches

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `po_id` | UUID | FK to purchase_orders.id |
| `invoice_id` | UUID | FK to supplier_invoices.id |
| `delivery_id` | UUID | FK to delivery_challans.id |
| `bank_transaction_id` | UUID | FK to bank_transactions.id |
| `confidence_score` | Numeric(5,2) | 0–100, check constraint |
| `match_status` | String(20) | pending, matched, partial, exception, rejected, duplicate |
| `tolerance_used` | JSONB | Tolerance values applied |
| `match_reason` | String(500) | Reason for match decision |
| `matched_at` | DateTime(timezone=True) | Match timestamp |
| `matched_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 4.2 Match Rules

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, not nullable |
| `rule_name` | String(255) | Not nullable |
| `rule_type` | String(50) | Not nullable |
| `priority` | Integer | Not nullable, default 100, check 1–1000 |
| `conditions` | JSONB | Not nullable |
| `actions` | JSONB | Not nullable |
| `min_confidence` | Numeric(5,2) | Default 95, check 0–100 |
| `is_active` | Boolean | Default true |
| `applies_to` | String(100) | Default all |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `created_by` | UUID | FK to users.id |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. Indexes / Constraints

| Table | Index | Description |
|-------|-------|-------------|
| `purchase_orders` | `(organization_id, po_number)` | Unique PO per org |
| `supplier_invoices` | `(organization_id, invoice_number)` | Unique invoice per org |
| `delivery_challans` | `(organization_id, challan_number)` | Unique challan per org |
| `bank_transactions` | `(organization_id, transaction_id)` | Unique transaction per org |
| `vendors` | `(organization_id, vendor_code)` | Unique vendor code per org |
| `reconciliation_matches` | `(organization_id, match_status)` | Status queries |
| `reconciliation_matches` | `confidence_score` | Score queries |
| `reconciliation_match_rules` | `(organization_id, is_active, priority)` | Rule queries |
| All tenant tables | `organization_id` | Tenant isolation |

---

## 6. Downgrade Paths

Each migration includes a `downgrade()` function that:
1. Drops indexes
2. Drops tables in reverse dependency order
3. Removes foreign key constraints first

**Rule:** All migrations must have tested downgrade paths.

---

## 7. Production-Readiness Roadmap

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
| **P12-024** | Database schema & migrations | All migrations created; parse cleanly; apply without errors |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All currency codes must be ISO 4217 (`String(3)` with check constraint)
3. All timestamps must be `DateTime(timezone=True)`
4. `metadata` renamed to `meta_data` (SQLAlchemy reserve)
5. Tenant isolation on all reconciliation tables (`organization_id` FK)
6. All migrations must parse cleanly
7. All migrations must have downgrade paths
8. Reconciliation and PayMatch records must never be conflated

---

## 9. Immediate Next Steps

1. Review migration plan with database team
2. Create migration files in correct order
3. Test `alembic upgrade head` applies cleanly
4. Test `alembic downgrade base` works
5. Add migration tests to CI/CD
6. Obtain sign-off on schema design
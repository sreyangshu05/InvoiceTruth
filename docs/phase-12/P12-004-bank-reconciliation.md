# P12-004 — Bank Statement Reconciliation

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-004  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Bank Reconciliation Assessment

InvoiceTruth foundation layer supports:

- Bank transaction model (from P12-002)
- Payment collection framework (from Phase 01)
- Background job infrastructure for reconciliation workers
- Audit logging for reconciliation events

**Gap:** No bank reconciliation engine exists. Phase 12-004 must define bank-to-invoice matching logic.

---

## 2. Bank Reconciliation Overview

Bank reconciliation matches bank transactions to invoices and payments to ensure all financial movements are accounted for.

| Document Pair | Match Basis | Tolerance |
|---------------|-------------|-----------|
| Bank credit → Invoice payment | Amount, date, reference | ±2%, ±5 days |
| Bank debit → Supplier payment | Amount, date, reference | ±2%, ±5 days |
| Bank credit → Customer payment | Amount, date, invoice number | ±2%, ±5 days |

---

## 3. Matching Logic

### 3.1 Bank-to-Invoice Matching

| Bank Field | Invoice Field | Match Rule | Tolerance |
|------------|---------------|------------|-----------|
| Amount | total_amount | Exact or within tolerance | ±2% |
| Transaction date | due_date / paid_at | Within window | ±5 days |
| Reference / Description | invoice_number | Contains or fuzzy match | String similarity |
| Counterparty name | vendor_name | Exact or fuzzy match | String similarity |

### 3.2 Bank-to-Payment Matching

| Bank Field | Payment Field | Match Rule | Tolerance |
|------------|---------------|------------|-----------|
| Amount | amount | Exact or within tolerance | ±2% |
| Transaction date | paid_at | Within window | ±5 days |
| Reference | payment_reference | Exact match | String match |
| Counterparty | vendor_name | Exact or fuzzy match | String similarity |

---

## 4. Bank Statement Ingestion

### 4.1 Supported Formats

| Format | Description | Parser |
|--------|-------------|--------|
| CSV | Comma-separated values | Built-in CSV parser |
| OFX | Open Financial Exchange | OFX parser |
| QBO | QuickBooks Online | QBO parser |
| MT940 | SWIFT statement format | MT940 parser |
| Excel | .xlsx files | Excel parser |

### 4.2 Ingestion Flow

```
1. Upload bank statement file
2. Validate file format and size
3. Parse transactions from file
4. Validate transaction data (amounts, dates)
5. Create bank_transaction records
6. Run reconciliation engine against new transactions
7. Report matched/unmatched transactions
```

---

## 5. Unmatched Transaction Handling

| Scenario | Action | User Notification |
|----------|--------|-------------------|
| Bank credit, no matching invoice | Create exception | Alert finance team |
| Bank debit, no matching payment | Create exception | Alert finance team |
| Invoice paid, no bank record | Flag as unpaid | Send payment reminder |
| Duplicate bank transaction | Flag as potential duplicate | Review and deduplicate |

---

## 6. Auto-Reconciliation Rules

| Rule Type | Description | Configuration |
|-----------|-------------|---------------|
| Exact amount match | Match when amounts are exactly equal | Enabled by default |
| Amount + date match | Match when amount and date within tolerance | Enabled by default |
| Reference match | Match when bank reference contains invoice number | Configurable |
| Vendor name match | Match when counterparty matches vendor | Configurable |
| Fuzzy match | Match using similarity scoring | Configurable, lower confidence |

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `bank_statements` | Uploaded statement metadata |
| `bank_reconciliation_rules` | Auto-reconciliation rules per org |
| `bank_match_attempts` | Attempted matches (successful/failed) |

### 7.2 Bank Statement Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `statement_file` | String(500) | Object storage URL |
| `statement_period_start` | Date | Period start |
| `statement_period_end` | Date | Period end |
| `opening_balance` | Numeric(19,4) | Opening balance |
| `closing_balance` | Numeric(19,4) | Closing balance |
| `transaction_count` | Integer | Number of transactions |
| `status` | String(20) | uploaded, processed, reconciled |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 7.3 Indexes / Constraints

- Index on `(organization_id, status)` for statement queries
- Index on `statement_period_start` for period queries
- Foreign key: `organization_id` → `organizations.id`
- Check constraint on balances (numeric)

---

## 8. API Implementation Plan

### 8.1 Endpoint Groups

- `POST /api/v1/reconciliation/bank-statements/upload` — Upload statement
- `GET /api/v1/reconciliation/bank-statements` — List statements
- `GET /api/v1/reconciliation/bank-statements/{id}` — Statement detail
- `POST /api/v1/reconciliation/bank-statements/{id}/reconcile` — Run reconciliation
- `GET /api/v1/reconciliation/bank-transactions` — List bank transactions
- `GET /api/v1/reconciliation/bank-transactions/{id}` — Bank transaction detail
- `POST /api/v1/reconciliation/bank-transactions/{id}/match` — Manual match
- `GET /api/v1/reconciliation/bank-rules` — List auto-rules
- `POST /api/v1/reconciliation/bank-rules` — Create auto-rule

### 8.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.read` or `reconciliation.manage` capability.

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| **P12-004** | Bank reconciliation | Bank matching implemented; ingestion working |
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
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. All bank transaction amounts use `Numeric(19,4)`
3. Bank reconciliation is server-side only
4. Reconciliation and PayMatch records must never be conflated
5. All match decisions must be auditable
6. Tenant isolation on all bank reconciliation queries
7. Bank statement files stored securely in object storage

---

## 9. Immediate Next Steps

1. Review bank reconciliation logic with stakeholders
2. Implement bank statement parser (CSV, OFX, QBO)
3. Create bank-to-invoice matching service
4. Add auto-reconciliation rules engine
5. Implement unmatched transaction handling
6. Create bank statement upload endpoint
7. Obtain sign-off on bank reconciliation design
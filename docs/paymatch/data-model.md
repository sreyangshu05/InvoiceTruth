# PayMatch Data Model & Schema

## Overview

PayMatch (Phase 11) stores payment processing, bank statement ingestion, reconciliation, settlement, and investigation data across **26 tenant-scoped PostgreSQL tables** defined in [`backend/src/invoicetruth/paymatch/domain/models.py`](../../backend/src/invoicetruth/paymatch/domain/models.py).

## Migrations

| Migration | Purpose |
| :--- | :--- |
| `0021_paymatch.py` | Creates all 26 core PayMatch tables, FKs, indexes, and constraints |
| `0022_paymatch_rls.py` | Enables PostgreSQL Row-Level Security (`app.tenant_id`) across all 26 tables |
| `0037_paymatch_owner_access.py` | Owner role access policy updates for PayMatch |
| `0038_paymatch_transaction_match_metadata.py` | Additional match metadata columns on bank transaction matching |

## Precision & Integrity Conventions

- **Monetary fields:** `Decimal` backed by `Numeric(19, 4)` (no binary floating-point arithmetic).
- **Tenant isolation:** `organization_id` enforced at both SQLAlchemy query layer and PostgreSQL RLS policies.
- **Soft deletion:** `is_deleted` flag respected on active domain reads and mutations.
- **Auditability:** Allocation history, settlement verification, refunds/reversals, and investigation decisions persist immutable audit records.

## Major Entity Groups

1. **Configuration & Accounts:** Financial accounts, payment methods, reconciliation tolerances (`config.py`).
2. **Obligations & Payments:** Payment obligations, payment records, payment approvals, schedules, allocations, and references.
3. **Bank Statements & Transactions:** Uploaded bank statements (CSV, OFX, QIF, CAMT.053, JSON), parsed bank transactions, balance checks, and categorization rules.
4. **Reconciliation & Matching:** Reconciliation sessions, match candidates, match metadata, decisions, and exceptions.
5. **Settlement & Investigations:** Settlement verifications, refunds/reversals/chargebacks, fee reconciliations, and transaction investigations.

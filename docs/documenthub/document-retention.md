# Document Retention, Archive, and Deletion

**Status:** Policy **APPROVED BY OWNER DIRECTIVE (2026-12-29)** — see [Owner Decision Record](../engineering/owner-decisions-2026-12-29.md). Archive and reversible soft-delete are implemented; automatic permanent purge remains **disabled** pending staging verification of purge/orphan reconciliation.

## Approved Policy (D-10)

| Control | Approved Rule |
|---|---|
| **Financial & tax evidence retention** | **8 years** from fiscal year end for invoices, credit/debit notes, purchase orders, delivery evidence, payment confirmations, and bank statements (configurable upward per tenant). |
| **Audit trail retention** | **8 years minimum**, append-only (`document_audit_events` protected by PostgreSQL mutation-blocking triggers). Never shortened by soft-delete or purge. |
| **Soft-delete recovery window** | **30 calendar days** in *Recently deleted* before a record is eligible for purge consideration. |
| **Legal-hold precedence** | Active legal hold blocks **all** automatic and manual permanent purge across the document, all immutable versions, extracted artifacts, and audit history. Hold release requires privileged authorization, a reason code, and an append-only audit event. |
| **Archive behavior** | Archive changes lifecycle metadata only and preserves object bytes, versions, and audit records. |

## Purge Gate (Before Enabling Permanent Purge)

Permanent purge (manual or scheduled) may only be enabled after staging verification proves that purge:
1. Checks retention elapsed (≥ 8 years from fiscal year end, or higher tenant override).
2. Checks no active legal hold exists on the document or organization scope.
3. Checks soft-delete age ≥ 30 days.
4. Deletes object bytes and metadata consistently with orphan-object reconciliation.
5. Writes an immutable `document.purged` tombstone audit event.

Until that staging verification completes, retaining soft-deleted bytes remains the safe default.

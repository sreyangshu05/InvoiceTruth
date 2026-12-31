# InvoiceTruth Financial Data Strategy

**Phase:** 01 - System Architecture  
**Prompt:** P01-007 - Database Technology & Architecture Design  
**Status:** Proposed data rules for review  
**Date:** 2026-11-30

## 1. Financial data invariants

1. Store all authoritative monetary amounts, quantities, tax rates and exchange rates as exact decimal values. Never use binary floating-point for money or financial decisions.
2. Every monetary amount has an explicit ISO 4217 currency code. Never add, compare or allocate values across different currencies without an explicit, recorded conversion.
3. Preserve source evidence and original extracted values. Corrections, recalculations, match decisions and approvals create new versions/events rather than overwriting history.
4. Payment allocation, invoice balance updates, reconciliation state and related audit events commit atomically.
5. Financial values are tenant-scoped and, where required, business-entity-scoped.
6. Every computed amount is reproducible from its source versions, policy/rounding version, and inputs.

## 2. Numeric representation

### Database types

Use PostgreSQL `NUMERIC` (equivalent to exact decimal), never `REAL`, `DOUBLE PRECISION`, or database floating-point casts for financial calculations.

| Value | Initial type recommendation | Notes |
|---|---|---|
| Currency amount, invoice/credit/debit/payment/tax/allocation | `NUMERIC(18,4)` as the PRD baseline | Confirm maximum magnitude and currency minor-unit needs with representative datasets. Store currency code alongside each amount. |
| Unit price, unit cost, quantity, conversion factor | `NUMERIC(20,6)` | Preserve unit-level precision; final line amount uses explicit rounding policy. |
| Tax/discount/tolerance rate | `NUMERIC(9,6)` | Store as a percent value (for example `18.000000` means 18%); keep unit/convention explicit in the API and schema. |
| FX rate, if enabled | `NUMERIC(24,12)` or a validated equivalent | V1 multi-currency conversion is excluded; later conversion records must include source/target currency, rate source, time and policy. |

These are starting precision proposals, not a substitute for validating legal/accounting ranges and supported currencies before schema freeze. Avoid silent truncation/rounding on insert; reject values outside permitted precision with a visible validation error.

### Currency and scale

- Store currency as an ISO 4217 code, not a locale-specific symbol. Symbol and formatting are presentation concerns.
- Store the currency code at document/transaction level and on any amount that can be allocated or aggregated independently.
- Maintain currency minor-unit metadata for display/rounding, but preserve high-precision inputs where a unit price, tax, or allocation requires it.
- V1 does not perform cross-currency FX reconciliation. Until FX is explicitly approved, allocation across different currency codes is rejected.
- Do not infer a currency solely from a user's locale, currency symbol, bank narration, or browser settings.

### Application/API representation

- Python domain code uses `Decimal` constructed from strings/integers, never from a binary float.
- Pydantic/API models validate decimal strings and enforce bounds/scale.
- Serialize financial values as decimal **strings** in JSON contracts so JavaScript consumers do not round them through IEEE-754 `Number`.
- The frontend stores edit values as strings and uses an exact-decimal library only when client-side previews are required. The server remains authoritative.
- CSV/JSON exports write canonical decimal text and include currency code in a separate explicit field.

## 3. Rounding and calculation policy

Rounding policy is part of the business data, not a formatting choice:

- Define rounding at the appropriate level (line, tax component, invoice total, allocation) based on approved jurisdiction/accounting rules.
- Apply one named, versioned rounding mode and precision consistently in Python and PostgreSQL; do not depend on process locale or implicit database casts.
- Preserve source-observed values, normalized values, calculated values and any accepted manual adjustment separately.
- Store calculation provenance: source line/version IDs, formula/policy version, currency, rounding rule and actor/job.
- Apply configured monetary tolerances only after exact arithmetic. Tolerance does not overwrite the source amount; it records an explicit rounding/variance outcome.
- Geography and accounting rules remain subject to product/legal approval; do not encode a single country's rounding assumptions as universal.

Example conceptual line calculation (not a universal tax rule):

```text
line_net = quantity * unit_price - line_discount
tax_component = apply_tax_rule(line_net, tax_rate, jurisdiction, policy_version)
line_gross = line_net + tax_component
```

Each operation is performed in decimal arithmetic, rounded only at the rule-defined step, and persisted with enough inputs to reproduce the result.

## 4. Financial record design

Use normalized relational records with tenant scope and explicit links. Representative ownership:

| Record | Key data and relationships |
|---|---|
| `Invoice` | Tenant/entity, supplier, document/evidence reference, document number/date, currency, lifecycle status, source extraction version, header totals |
| `InvoiceLine` | Invoice, line sequence, item/description, quantity/unit, unit price, discount, tax-exclusive amount, tax-inclusive amount, source field/version |
| `InvoiceTaxComponent` | Invoice/line, tax code/jurisdiction, taxable base, rate, exact tax amount, currency, policy version |
| `CreditNote` / `DebitNote` | Separate immutable document records linked to one or more original invoices/lines; signed adjustment semantics are explicit and not hidden in a rewritten invoice |
| `PaymentTransaction` | Tenant/entity, source statement/import, transaction date, amount, currency, direction, normalized reference/narration token and provenance |
| `PaymentAllocation` | Payment, invoice, exact allocated amount/currency, allocation status, actor/source, idempotency key and version |
| `EvidenceChainLink` | Tenant, typed source/target references, relationship type, provenance and lifecycle; supports M:N PO/delivery/invoice/note/payment relationships |
| `ReconciliationRun` | Input record/version IDs, policy/tolerance version, engine version, start/completion time and deterministic result |
| `ReconciliationDecision` | Match/variance outcome, confidence components, explanation/evidence references, actor/automation and superseding run |
| `AuditEvent` | Tenant, actor/role, action, target, before/after diff, UTC timestamp, correlation ID and integrity metadata; append-only |

Avoid storing an invoice's lines, tax breakdown, allocations, audit history or evidence-chain relationships only as nested JSON. These records require foreign keys, queryable line-level reporting, exact calculations and independent lifecycle history.

## 5. Partial payments, allocations, and balances

Payment transactions are immutable imported/source records. Allocations are separate rows; never modify a payment amount to force a match.

For each allocation command, one database transaction must:

1. Validate actor, tenant/entity scope, payment currency, invoice currency, payment status and invoice status.
2. Lock the payment and target invoice balance rows in deterministic order to prevent concurrent over-allocation.
3. Recompute available payment amount and remaining invoice balance from authoritative allocation rows (or a transactionally maintained projection verified against them).
4. Ensure the new allocation and all existing allocations do not exceed the payment or invoice amount.
5. Insert allocation rows with unique idempotency keys and update relevant derived balance/status fields.
6. Append audit/reconciliation events in the same transaction.

For an advance or unapplied remainder, record it as an explicit unapplied credit/advance balance with currency and origin. A retry with the same idempotency key returns the existing result rather than creating another allocation. If any invariant fails, roll back the whole command.

## 6. Credit notes, debit notes, and reconciliation history

- Model credit/debit notes as independent source documents with immutable evidence and extraction versions.
- Link adjustments to one or more original invoices/lines using explicit allocation/link records. Enforce duplicate-application prevention and warn/flag adjustments that exceed original amounts according to business rules.
- Preserve original invoice gross/net/tax values. Derived payable/receivable balances are recomputed from approved linked adjustments, withholding, discounts, advances and payment allocations.
- Save every reconciliation attempt as a new run with input versions and policy versions. A corrected OCR value or changed tolerance produces a new result; it does not rewrite a prior decision.
- A superseding run references the prior run and records why it changed. Approval/waiver is a separate workflow event with actor and reason.
- “Ready to Pay” or reconciled status is allowed only under the PRD's confidence/discrepancy/approval gates; the database state transition is server-validated.

## 7. Audit immutability and traceability

- Audit events are inserted in the same transaction as the sensitive business transition.
- Runtime business roles have no `UPDATE` or `DELETE` permission on audit records. Use a constrained append interface and database grants; any maintenance exception is a separately approved, audited procedure.
- Include tenant, actor, role, target, action, UTC timestamp, correlation ID, and meaningful before/after state or a privacy-safe diff.
- Store references to source evidence and extraction/reconciliation versions so an auditor can reproduce what a decision used.
- Hash the original document bytes and include verified hashes in audit exports. Database audit immutability does not replace immutable object storage.
- If tamper-evidence is extended to hash chaining/signing, define key custody, ordering, concurrency, rotation, verification and recovery before claiming cryptographic non-repudiation.

## 8. Reporting and derived values

Reports use typed relational fields and exact SQL `NUMERIC` aggregates. A report should expose its data freshness and filter out void, duplicate and unresolved discrepant records where required by report policy.

Derived totals may be materialized for performance only when:

- The authoritative source rows and calculation version remain available.
- The projection updates transactionally or is clearly marked eventually consistent.
- Rebuild and reconciliation procedures exist.
- Exports and critical decisions can query/recompute from the authoritative records.

Never use an asynchronously stale dashboard projection to authorize a payment allocation or approval.

## 9. Financial integrity tests

Required automated tests include:

- Decimal multiplication, tax calculations, configured tolerances and rounding boundaries.
- Currency mismatch rejection and explicit handling of minor-unit scales.
- Partial-payment allocation, advances, credit/debit notes and concurrent allocation attempts.
- Property-based invariants: `sum(payment allocations) <= payment amount`; invoice balance equals exact source total less approved adjustments/allocations; no unexplained negative/over-allocated result.
- Duplicate idempotency key, transaction rollback and audit append atomicity.
- Reconciliation replay against fixed source versions produces the same deterministic result for the same engine/policy version.
- API/JSON/CSV round trips preserve decimal strings without float conversion.
- Database migration/backfill preserves amounts and verifies totals/checksums.

## 10. Related documents and references

- [Database Architecture](./database-architecture.md)
- [Database Technology Decision](./database-technology-decision.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [PostgreSQL Numeric Types](https://www.postgresql.org/docs/current/datatype-numeric.html)
- [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL JSON Types](https://www.postgresql.org/docs/current/datatype-json.html)


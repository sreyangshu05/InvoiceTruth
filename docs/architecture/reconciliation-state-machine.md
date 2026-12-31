# UERE Reconciliation State Machine

**Phase:** 01 - System Architecture  
**Prompt:** P01-013 - Unified Evidence Reconciliation Engine Architecture  
**Status:** Proposed state model for review  
**Date:** 2026-11-30

## 1. State dimensions

Do not compress evidence, candidate quality, reconciliation, approval, delivery, and settlement into one status column. Store the dimensions separately:

| Dimension | Example values | Meaning |
|---|---|---|
| Run lifecycle | `queued`, `evaluating`, `awaiting_review`, `completed`, `failed`, `cancelled`, `superseded` | Progress of one immutable UERE run. |
| Candidate outcome | `exact_match`, `probable_match`, `partial_match`, `unmatched`, `conflicting_evidence`, `requires_human_review` | Result of comparing one typed relationship. |
| Reconciliation state | `not_started`, `candidate`, `matched`, `discrepant`, `resolved`, `reconciled` | Business comparison state, consistent with the financial rules. |
| Evidence verification | `unverified`, `verified` | Whether required evidence has been reviewed/accepted under authorized policy. |
| Payment readiness/approval | `blocked`, `ready`, `approved`, `cancelled` | Permission/readiness to pay; not evidence that payment happened. |
| Settlement | `unpaid`, `partially_settled`, `settled`, plus `overdue` overlay | Derived from eligible invoice balances and posted allocations/adjustments. |
| Fulfillment | `not_started`, `partially_fulfilled`, `fulfilled`, `closed_short`, `over_delivered`, `return_pending` | Ordered/accepted/returned quantities in Procurement/Delivery ledger. |

The first three dimensions belong to UERE/its candidates. Other dimensions are read from their owning modules and updated only through their commands.

## 2. Run lifecycle

| Current state | Event/guard | Next state | Side effects |
|---|---|---|---|
| none | Authorized request, valid tenant/entity scope, eligible source versions and policy snapshot | `queued` | Create immutable run and outbox event atomically with idempotency key. |
| `queued` | Worker obtains lease; reloads source records and validates pinned versions | `evaluating` | Record start/heartbeat; never accept arbitrary queue-provided data as source of truth. |
| `evaluating` | Candidate generation and rule evaluation finish with no human action required | `completed` | Persist candidates, exact evidence, findings, outcomes and final run summary. |
| `evaluating` | Candidate ambiguous, confidence below automation band, conflict, missing evidence, duplicate or override required | `awaiting_review` | Create review task/discrepancy; preserve candidate evidence and block configured downstream actions. |
| `awaiting_review` | Authorized user confirms/rejects/resolves every blocking item, or approved policy resolves it | `completed` | Append decision/resolution and audit event; trigger owning module command where needed. |
| `evaluating` | Transient worker/provider/storage failure | `queued` | Retry same run idempotently with backoff and attempt metadata. |
| `evaluating` | Retry budget exhausted or permanent rule/input error | `failed` | Store safe error class and diagnostic reference; surface to user/operations. |
| `queued` / `evaluating` | Authorized cancellation before irreversible owning-module command | `cancelled` | Stop future work; retain evidence and any already-committed state with explicit status. |
| any nonterminal | Source/policy superseded or new reconciliation requested | `superseded` | Link successor run; do not edit/delete old result. |

Completed runs are immutable. Reopen/reconcile after source correction, policy change, allocation reversal, return, credit note, or changed decision by creating a new run linked to the prior run.

## 3. Candidate and business-state transitions

### Candidate outcome

```text
generated -> exact_match | probable_match | partial_match | unmatched
generated -> conflicting_evidence | requires_human_review
probable_match / partial_match / conflicting_evidence / requires_human_review
    -> reviewer_confirmed | reviewer_rejected | reviewer_selected_alternative
    -> superseded by a new evaluation when inputs/policy change
```

Reviewer choices are immutable decision events. `Exact` is a comparison result, not an instruction to allocate/settle or claim real-world performance. A low-confidence candidate cannot be forced to `exact_match` by a UI status edit; an authorized override records a distinct human-confirmed relationship and reason.

### Reconciliation state

```text
not_started -> candidate
candidate -> matched | discrepant
matched -> reconciled | discrepant
discrepant -> resolved -> reconciled
```

- `candidate`: a run/candidate exists, but required evidence comparison is incomplete or undecided.
- `matched`: relevant records compare within the pinned relationship rules; verification may still be pending.
- `discrepant`: one or more blocking conflicts/variances remain.
- `resolved`: every blocking discrepancy has an explicit accepted resolution/waiver with reason and approval; discrepancy history remains visible.
- `reconciled`: required evidence scope is complete and all configured checks pass or have an authorized, visible resolution.

Any new source version, policy change, partial delivery/return, payment reversal, credit note, or changed allocation invalidates the current projection and requires a new run/recompute. Prior states and decisions remain in history.

## 4. Required separation from real-world events

- A `matched` invoice-to-delivery document link says only that the records appear related. It does not set delivered/accepted quantities. The Delivery module records observed/authorized receipt and its provenance.
- A `matched` invoice-to-bank-transaction/payment link says only that the records may correspond. It does not create a posted allocation or establish cash settlement. The Payment module validates direction, currency, amount, available balance, idempotency, and authorization.
- `reconciled` means the defined evidence comparisons were completed; it does not mean payment approved, paid, bank-cleared, goods delivered, tax filed, or goods accepted.
- A payment allocation or actual receipt can be recorded even when document evidence remains unresolved; the separate reconciliation/evidence status remains discrepant/unverified as applicable.
- Settlement state is recomputed from posted allocations, reversals, adjustments and outstanding balances. It is never assigned directly by UERE.

## 5. Idempotency, concurrency, and history

- Assign stable run IDs and idempotency keys to user requests, import rows, and owning-module commands. At-least-once delivery must not duplicate candidates, allocations, receipts, adjustments, or discrepancy records.
- Persist a version of every participant and lock/recheck authoritative balances and statuses inside Payment/Delivery/Procurement transactions before state-changing commands.
- Concurrent reviewer decisions use optimistic version checks. If another decision has changed the candidate, reload the latest evidence and ask the reviewer to resolve again; do not silently overwrite.
- Append-only history stores actor/system policy, tenant/entity, before/after state, reason, exact evidence refs, score/tolerance/policy versions, timestamps, correlation ID, and superseding run/decision. Corrections/reversals are new events.
- Audit event and sensitive financial state change commit atomically in the owning module transaction. Queue dispatch uses outbox and idempotent consumers.

## 6. Allowed automatic transitions

Automation may:

- Generate/re-rank candidates and exact comparisons.
- Mark an eligible candidate `auto_eligible` when calibrated confidence, explicit evidence, uniqueness/margin, and hard rules pass.
- Set reconciliation `matched` only for an explicitly approved match type/rule with no hard conflict.
- Resolve only a documented total/tax rounding variance inside the approved policy with a recorded rounding result.
- Mark a run `reconciled` only when the required scope is complete and configured automation policy allows it.

Automation may not:

- Merge canonical suppliers/customers, void a semantic duplicate, fabricate missing delivery evidence, mark a receipt physically delivered, allocate money without Payment-module validation, approve payment, or set settlement directly.
- Suppress conflicting evidence, critical quantity overbilling, incompatible currency, unknown tax, unsupported UOM, or failed balance continuity to force reconciliation.
- Treat a match confidence threshold as permission to override entity-specific approval/SoD requirements. `D-08`/`D-09` and tenant policy control threshold/display decisions.

## 7. Related documents

- [UERE Architecture](./reconciliation-engine-architecture.md)
- [Reconciliation Rules](./reconciliation-rules.md)
- [Reconciliation Examples](./reconciliation-examples.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)

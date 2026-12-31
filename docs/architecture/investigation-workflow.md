# InvoiceTruth Discrepancy Investigation Workflow

**Phase:** 01 - System Architecture  
**Prompt:** P01-014 - Discrepancy Detection & Investigation Architecture  
**Status:** Proposed workflow for review  
**Date:** 2026-11-30

## 1. Workflow principles

Investigations explain and resolve discrepancies in recorded evidence; they do not assign intent. A discrepancy can be caused by data-entry/OCR error, timing, missing paperwork, legitimate partial settlement, import mapping, policy differences, or an actual financial variance. The UI and audit record describe observed facts neutrally; “fraud” or “malicious” is not an automatic category or conclusion.

Every discrepancy has one controlled category, current status, severity, source evidence trail, owner/queue, and resolution history. Resolution/waiver requires a disposition code and reason; rejection/waiver reasons are mandatory per `FR-INT-06`.

## 2. Investigation lifecycle

| Status | Meaning | Allowed next states |
|---|---|---|
| `open` | New discrepancy created by a detection rule and awaiting triage. | `triaged`, `cancelled` (only for invalid/duplicate detection with reason). |
| `triaged` | Category, severity, tenant scope, evidence, blocking effect and owner reviewed. | `in_progress`, `awaiting_evidence`, `pending_approval`, `resolved`, `reopened`. |
| `in_progress` | Assigned investigator is reviewing evidence and comparing source records. | `awaiting_evidence`, `pending_approval`, `resolved`, `reopened`. |
| `awaiting_evidence` | Internal/external evidence or correction requested; timer and request are tracked. | `in_progress`, `pending_approval`, `resolved`, `reopened`. |
| `pending_approval` | Proposed waiver, adjustment, close-short, write-off, or other controlled resolution awaits an authorized approver. | `resolved`, `in_progress`, `reopened`. |
| `resolved` | A disposition was accepted and any required owning-module command completed; resolution remains auditable. | `reopened` only through authorized new event. |
| `cancelled` | Detection was invalid, duplicate of another active discrepancy, or not applicable; reason and surviving reference are required. | `reopened` only if new evidence/rule creates a new linked event. |
| `reopened` | New evidence, source correction, failed resolution, or reversal makes a previously resolved issue active again. | `triaged`, `in_progress`, `awaiting_evidence`, `pending_approval`, `resolved`. |

Transitions are server-enforced, permission-checked, and append an immutable event. `Resolved` means investigation disposition is complete; it does not imply invoice paid, goods delivered, balance settled, or reconciliation verified.

## 3. Assignment and escalation

- Assign by category/severity to tenant-configured role queues (e.g. Procurement for price/quantity, Bookkeeper for extraction/payment, Finance Manager for tax/waiver, Owner/Finance Manager for high-impact approval). A user assignment is valid only while the user has required tenant membership/role.
- Support role/team queues, an individual owner, reassignments, watcher/subscriber roles, due dates, and assignment reason/history. Do not send sensitive details in notification previews to unauthorized roles.
- Route duplicate/quantity/payment blocking issues ahead of low-impact informational warnings, consistent with `FR-INT-05`.
- Aging/escalation timers are configurable by severity/category, business calendar, timezone, tenant policy and due date. No universal SLA duration is approved here. Send reminders to current owner; escalate overdue/high-severity items to the configured Finance Manager/Owner role and retain each notification/escalation event.
- Recalculate severity when source data or impact changes; record prior and new severity, reason and policy version. Do not silently downgrade severity to clear a queue.

## 4. Investigation workspace and collaboration

Provide side-by-side source/evidence and structured discrepancy details:

- Category/subtype, status, severity, amount/quantity impact and whether potential/estimated/known.
- Source document, immutable version/hash, extraction field/box, PO/receipt/bank row/statement/invoice/payment refs and relevant reconciliation run.
- Rule explanation, exact compared values, policy/tolerance, confidence and missing/conflicting evidence.
- Related discrepancies and shared exposure grouping so investigators avoid duplicate work or double counting.
- Actions allowed for that role: compare, request evidence, correct OCR through the extraction workflow, request supplier credit note, accept/waive with reason, reject/mark not a duplicate, mark recurring/legitimate, reassign, resolve, or reopen.

### Comments and external requests

- Comments are append-only discussion records with author/role, timestamp, tenant scope, visibility class, and optional evidence references. Corrections/addenda create a new comment event; do not erase prior investigative context.
- Distinguish internal comments from supplier-facing requests. The supplier query function may generate a clean email/PDF without requiring supplier login (`FR-INT-06`); only authorized, explicitly selected data is included.
- Record outbound query template/version, recipients, sender, timestamp, delivery status and document references. A supplier reply is an unverified evidence item until a staff member reviews/attaches it.
- Do not put credentials, payment instrument secrets, excessive PII, or unsupported accusations in comments or supplier correspondence. UI copy should use neutral language such as “records do not agree” or “please confirm the attached invoice reference.”

## 5. Resolution and approval

Every resolution selects a disposition code and records a mandatory reason for waiver/rejection. Example dispositions:

- `source_corrected` / `ocr_corrected` (through Document/Extraction version workflow).
- `evidence_received` / `missing_evidence_not_required`.
- `candidate_confirmed` / `candidate_rejected` / `not_a_duplicate` / `void_duplicate` / `recurring_legitimate`.
- `price_variance_accepted` / `quantity_close_short_approved` / `tax_mapping_corrected`.
- `credit_note_requested` / `credit_note_received` / `adjustment_applied`.
- `payment_allocated` / `unapplied_credit_retained` / `bank_row_classified`.
- `rounding_adjustment_approved` / `write_off_approved` / `no_action_required`.

A disposition may require a separate command in Procurement, Delivery, Payment, Tax/Finance, Document, or Entity Registry. The discrepancy status changes only after that command succeeds or the system records why no financial command was needed. Use idempotency keys and optimistic concurrency; recheck current balances and versions before posting.

### Approval and segregation of duties

- Apply tenant roles, value thresholds, category controls, and `BR-07` segregation-of-duties rules server-side. The person who ingested/edited an invoice cannot approve a covered waiver/high-value authorization when SoD is enabled.
- The investigator proposes a waiver/adjustment with evidence, exact financial effect, policy version, and reason; a distinct eligible approver approves/rejects where required.
- Approval is permission to perform the specified command, not proof goods arrived or payment cleared. Once approved, the owning module executes the command atomically with its audit event.
- Rejected approval returns the discrepancy to `in_progress` with reason; it does not silently close or delete the exception.

## 6. Reopening and related discrepancies

Reopen through a new event when new evidence arrives, an OCR/source correction changes a comparison, a credit note/payment/return is reversed, a previously applied allocation changes, or an approved resolution is found incomplete. Preserve original discrepancy ID and history; link the new evaluation/run and any successor discrepancy. Recompute impact/severity and reapply blocking policy from current source-of-truth data.

If a new detection duplicates an active discrepancy, link it as supporting evidence or `related_finding` and avoid a second queue item. Do not merge unrelated discrepancies just because they share an invoice. Splitting one discrepancy into multiple independently resolvable issues creates child records with parent/line references and retained history.

## 7. Audit and privacy history

Append an audit event for creation, categorization, severity changes, assignment/reassignment, comment/evidence additions, external query, state transitions, approval request/decision, disposition, domain command result, cancellation, reopening, and escalation. Include:

- Actor/system policy, tenant/entity, role, UTC timestamp, correlation/run ID.
- Before/after status/severity/owner and disposition/reason.
- Exact immutable source/evidence refs and version/policy/rule that supported the decision.
- Financial effect and currency when applicable, approval identity, and owning-module command/idempotency reference.

No update/delete path is available to ordinary users. Correct an audit fact by a linked compensating event. Keep source records intact and enforce field-level masking for bank/payment information.

## 8. Related documents

- [Discrepancy Detection Engine](./discrepancy-engine.md)
- [Discrepancy Taxonomy](./discrepancy-taxonomy.md)
- [UERE Architecture](./reconciliation-engine-architecture.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)

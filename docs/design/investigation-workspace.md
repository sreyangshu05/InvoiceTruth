# InvoiceTruth Investigation Workspace

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-028 - DiscrepancyIQ Investigation Interface  
**Status:** Proposed interaction and screen specification  
**Date:** 2026-12-01

## 1. Workspace structure

The investigation detail is a responsive, sectioned workspace with a persistent case identity and status:

```text
Case header: reference | category | severity | status | owner | due/age
Impact and blocking effect
Associated records and evidence
Evidence comparison | source preview
Investigation comments and evidence requests
Resolution proposal | approval state
Activity and resolution history
```

Keep the case header available while scrolling on desktop; on mobile use a compact summary with status and next action. Sections load independently and identify stale, unavailable, restricted or failed sources without replacing them with blank/success-shaped content.

## 2. Evidence comparison

The comparison area shows each relevant record and the precise finding:

- Category/subtype and detection rule/version.
- Source-observed values, normalized/calculated values and signed difference with explicit currency/UOM.
- Impact kind and formula/assumptions; potential exposure is not realized loss.
- Source record/version, page/region/statement row and secure evidence link.
- Policy/tolerance, confidence dimensions, missing evidence and contradictions.
- Relationship to other findings sharing the same underlying exposure.

Show source and derived values in separate labeled columns. Selecting a source location opens the exact authorized version/page; highlight only when a reliable coordinate exists. A document link does not establish truth, payment or delivery. Unknown or ambiguous amounts remain `not_quantifiable`, not zero. Keep amounts from different currencies separate.

## 3. Assignment and escalation screens

### Assign or reassign

Show current owner/queue, assignment history, eligible queues/active members, category/severity context and any due date from policy. Require a reassignment reason where configured. Validate current tenant membership/capability before saving. Confirm the new owner and notification result separately; notification failure does not undo assignment.

### Escalate

Display why escalation is available (configured severity/age/deadline trigger), destination role/queue, reason, current owner and policy/calendar version. Escalation routes work; it does not grant financial decision authority or change severity/disposition. Record event, actor/system, source trigger, timestamp and notification status. Do not display a fixed SLA where none has been approved.

## 4. Internal comments and evidence requests

- Present a chronological append-only thread with author, timestamp, visibility and linked evidence.
- Add comments as new events; no edit/delete of historical content. A correction is a clearly marked addendum linked to the prior comment.
- Distinguish internal-only notes, evidence attachments, and supplier-facing requests/replies. Clearly label audience before submit.
- Attach only authorized evidence references, not embedded copies of source documents or unrestricted URLs.
- Supplier-facing requests use a safe preview and an explicit set of included fields/documents. Replies enter as unverified evidence until an authorized reviewer confirms relevance.
- Provide concise guidance to avoid secrets, unnecessary personal data and accusations. Apply field masking to comment previews/notifications.
- Preserve unsent comment drafts through recoverable failures where secure; confirm the authoritative save before showing a posted comment.

## 5. Resolution entry

Resolution is a structured proposal, not a free-text close button:

1. Select an allowed disposition (for example source corrected, evidence received, candidate confirmed/rejected, not a duplicate/recurring legitimate, variance accepted, credit note requested/received, or no action required).
2. State the reason; require one for waiver/rejection and any policy-governed disposition.
3. Select/link evidence and exact affected records/versions.
4. Show the financial/quantity effect, currency/UOM, impact kind, calculation/policy and whether an owning-module command is required.
5. Preview the resulting case/workflow state and approval requirement.
6. Submit with current target version and idempotency identity; the server rechecks permissions, state, policy and concurrency.

If a Procurement, Payment, Delivery, Tax/Finance, Document or Entity Registry command is needed, route it to that owner. Keep the discrepancy open/pending until the command succeeds; a recorded proposal is not an executed adjustment. On timeout, check command status before retrying.

## 6. Approval review

Approval is shown only when there is a current approval request for the exact target/action and the current user is assigned, eligible and passes SoD. The screen identifies requester, target/version, requested action, exact amount/effect/currency, evidence, policy/version, required reason, current stage and any conflicts. Require evidence review before enabling approve/reject.

Approval decision and domain-command result are distinct. Show `pending`, `approved`, `rejected`, `expired`, `superseded` or `execution_failed` as applicable, and whether the owning command was actually executed. Rejection requires a reason and returns investigation to the configured state. A changed target supersedes the request; do not apply approval to a new value or version.

## 7. Investigation lifecycle and reopened case

Use the established transitions:

```text
open -> triaged -> in_progress -> awaiting_evidence
                               -> pending_approval -> resolved
resolved/cancelled -> reopened -> triaged/in_progress/awaiting_evidence/pending_approval/resolved
```

Only valid server-approved transitions are offered. `resolved` requires the disposition and any required owning command to be complete. `cancelled` requires a reason and surviving reference when the finding was invalid/duplicated. `reopened` records trigger, prior state/disposition, new evidence/reversal/correction, successor run and recalculated impact/severity; it preserves and links prior history.

The reopened investigation screen starts with “Why reopened?” and a before/after summary. Do not silently restore stale candidate/impact values or erase prior approval/resolution.

## 8. Loading, error and recovery behavior

| Condition | Behavior |
|---|---|
| No attached evidence | Explain what is missing and offer an authorized request/attach route |
| Source preview unavailable | Keep the case and comparison accessible; state preview failure separately |
| Stale source or policy | Block consequential submit and offer refresh/new evaluation; preserve comment draft |
| Assignment/notification failure | Show whether assignment persisted and notification failed; retry notification separately |
| Resolution response unknown | Query the command by idempotency identity before offering retry |
| Approval denied/SoD conflict | Explain the policy boundary and route to an eligible approver; no override |
| Concurrent update | Preserve proposed edits and show latest version/diff before resubmission |
| Permission revoked | Clear restricted cached fields and stop actions |
| Partial source/service failure | Keep unaffected sections available and disable decisions that depend on failed evidence |

Every error explains what persisted, what remains unchanged, whether retry is safe and the next authorized action. Never claim case resolution before authoritative completion.

## 9. Responsive and accessible behavior

- Desktop: comparison and preview side-by-side; activity/history adjacent or below; action summary remains visible.
- Tablet: comparison and preview switcher with the case summary pinned.
- Mobile: stacked summary, evidence, comments, resolution and history sections; labels and source/version remain visible.
- Keyboard access for every state transition, comment action, source link and comparison row; return focus to initiating control.
- Announce status/assignment/save changes. Color is supplementary; severity, status, impact basis and blocking effect always have text labels.
- No inaccessible hover-only evidence, truncated currency/unit, or critical actions hidden in an unlabeled menu.

## 10. Related specifications

- [DiscrepancyIQ Design](./discrepancyiq-design.md)
- [Discrepancy Status Components](./discrepancy-status-components.md)
- [Unified Reconciliation Workspace](./unified-reconciliation-workspace.md)
- [Discrepancy Investigation Workflow](../architecture/investigation-workflow.md)
- [Discrepancy Taxonomy](../architecture/discrepancy-taxonomy.md)
- [Approval Model](../architecture/approval-model.md)
- [Exception and Recovery Flows](./exception-flows.md)

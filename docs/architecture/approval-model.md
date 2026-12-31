# InvoiceTruth Approval Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-015 - Workflow Engine & Approval Architecture  
**Status:** Proposed model for review  
**Date:** 2026-11-30

## 1. Approval boundaries

An approval is an attributable authorization decision for a specific action and target version. It is not evidence that the underlying information is true, goods were delivered, a payment cleared, or an accounting entry was posted. The owning domain module executes the approved action only after revalidating all current rules.

Apply the P00-012 `FR-GOV-01` policy families: `Full Review`, `Exception-Only`, `Amount-Threshold`, and `Supplier-Based`. Basic threshold and SoD controls are V1 scope; multi-stage custom rules are P1. A policy may add stricter review but may not bypass authorization, tenant scope, SoD, currency/financial constraints, or discrepancy gates.

## 2. Approval policy and request

### Policy fields

An effective-dated, immutable approval-policy version specifies:

- Scope: tenant/business entity, workflow/action type, document class, supplier/category and amount band where applicable.
- Review mode: full review, exception-only, amount-threshold, supplier-based, or approved combination.
- Amount basis: authoritative exact-decimal amount, currency, included adjustments, and policy version; do not compare a rounded display value.
- Required approver role/capability, eligible membership, ordered stage, parallel/all-required or quorum rule, backup/escalation mapping, deadline calendar, and SoD constraints.
- Confidence/discrepancy gates and required evidence; a threshold cannot substitute for explicit business approvals.
- Effective dates, owner, publisher, version, change reason and retirement/migration behavior.

Use a distinct `Approval` request/decision record containing target type/ID and version, requested action and exact parameters, policy/version snapshot, requester, stage, eligible role/approver set, due time, status, decision/reason and audit reference. The same approval record is never repurposed for a changed target/action.

### Request lifecycle

`pending -> approved -> executed` when all required approvers approve and the owning command succeeds.

Other terminal/holding states are `rejected`, `expired`, `superseded`, and `execution_failed`. An approval decision and the target command are separate: if command validation fails because the target changed, supersede the stale request and require recalculation/reapproval; do not apply approval to a different amount/version.

## 3. Approval hierarchies and assignments

The PRD's default roles are `Owner`, `Finance Manager`, `Bookkeeper`, `Accountant/CA`, `Procurement`, and `Receiver`, with time-bound `Auditor (Read-Only)` access. Assign by capability and policy, not by an assumed universal role ranking:

| Action class | Typical eligible role(s) | Constraint |
|---|---|---|
| Document field review/correction | Bookkeeper, Accountant/CA, authorized Procurement user | Correction is an append-only extraction version; it is not approval of payment. |
| PO price/quantity discrepancy | Procurement, Finance Manager, Bookkeeper | A receiver may provide quantity evidence but is masked from prices/bank data. |
| Tax/financial adjustment or waiver | Finance Manager, Owner, or explicitly authorized Accountant/CA | Require exact impact, reason, appropriate authority and separate SoD approver. |
| High-value payment readiness/authorization | Finance Manager and/or Owner under tenant policy | Amount thresholds are exact-decimal, currency-specific and versioned; required approval does not execute payment. |
| Workflow policy configuration | Owner/Organization Admin with policy-administration capability | Admin configuration rights do not grant approval on a financial target. |
| Audit review | Auditor (Read-Only) | No mutation, assignment, approval, or override capability. |

For multi-stage configuration, define explicit stages (e.g. Procurement review then Finance Manager approval then Owner above a configured amount). Stage order, `all`/quorum requirements, permitted delegation, and whether parallel approvers may act are stored in the policy. There is no implicit “higher role can approve anything” behavior.

### SoD / maker-checker

- Enforce `BR-07` when SoD is enabled: the user who ingested or manually edited an invoice cannot approve a discrepancy waiver or covered high-value authorization for that invoice.
- Also prohibit self-approval by the request creator when the applicable `FR-GOV-01` policy requires maker-checker; verify actor IDs across membership changes and aliases.
- Enforce eligibility server-side at request creation and again at decision time. If an approver becomes inactive or loses the role, invalidate the assignment and route to an eligible backup/admin reassignment flow.
- An administrator may reassign a blocked request to prevent deadlock, but cannot approve it merely by reassigning. Reassignment reason and full history are required.
- Never resolve SoD failure by accepting a client override, shared account, or silent reassignment to the requester.

## 4. Thresholds, evidence, and decisions

- Approval triggers use authoritative source values from the owning module, not browser-calculated totals, stale projections, confidence scores alone, or values from an unverified extraction.
- Amount thresholds are currency/entity/supplier/action scoped; no conversion or cross-currency comparison is inferred. Keep numeric thresholds and effective policy in exact decimal form.
- `FR-GOV-01` and `FR-INT-06` require explicit disposition/reason for waivers/rejections. Capture the reason, evidence refs, target version, exact approved action and any financial effect.
- Full-review and exception-only policies govern when a human decision is required; amount/supplier rules govern which approver is selected. Approval does not remove a discrepancy: its separate disposition/resolution is recorded.
- If target data, discrepancy, policy or amount changes after approval, mark the request `superseded` and block command execution until re-evaluated. Keep original approval history visible.

## 5. Sequential, parallel, and concurrent approvals

Each stage is a set of unique approval slots with explicit completion semantics:

- **Sequential:** next stage opens only after prior stage requirements pass.
- **Parallel, all-required:** every required slot must approve; any rejection rejects the request.
- **Parallel, quorum:** meet the configured number of eligible distinct approvals; policy must state how rejections affect quorum.
- **Single approver:** one eligible, non-conflicted approver may approve.

Concurrency controls:

1. Approval decisions carry request version/slot ID and an idempotency key.
2. At decision time, lock/recheck request and target versions, current membership/role, SoD, stage status and expiry.
3. Persist a decision once per slot; duplicate requests return the original result.
4. Finalize only after the transaction confirms every required slot/quorum and target state. A simultaneous last-approver race can produce only one final transition/command.
5. A rejection or supersession wins over an approval if the policy makes it terminal; record both submitted events and the deterministic resulting status.
6. Execute the owning command transactionally with approval consumption where possible; otherwise use idempotent outbox command and explicit `execution_failed`/retry handling.

## 6. Rejected requests, resubmission, and expiry

- A rejection requires a reason and immutable decision event. It returns the workflow to the configured correction/investigation state and does not mutate the target.
- Resubmission must include a corrected target version or explicit response to the rejection. Create a new request linked to the rejected request; it must re-evaluate policy/approvers/amount thresholds.
- Do not allow repeated resubmission of unchanged data to bypass a rejection, SoD rule, confidence gate or discrepancy block. Use a policy-defined escalation or request for additional evidence.
- Expired requests are not approved by default. Escalate/reassign to an eligible backup if configured; otherwise set `expired` and notify the responsible owner/administrator. Re-issuing requires a new request or authorized policy-defined extension, with audit.
- Notification failure does not alter approval state; retry notification separately and show status.

## 7. Audit and privacy

Record request, policy/version, target snapshot/reference, requester, eligible approver set, stage/quorum, assignment/reassignment, each decision and reason, SoD/authorization result, timestamps, expiry/escalation, resubmission/supersession, command result, correlation/idempotency and before/after state in append-only audit history.

Restrict approver queues and evidence to tenant membership and target permissions. Mask Receiver-restricted prices/balances and protect bank/payment details. An `Auditor (Read-Only)` can inspect permitted approval history but cannot act. Approval notifications include only a safe summary and authorization-bound link; notification delivery is not an approval event.

## 8. Open decisions and policy configuration

Do not hard-code monetary bands, approval SLA duration, stage hierarchy, default full-review versus exception-only mode, or supplier-specific thresholds. Tenant/Finance owners must configure and approve these values. They are versioned/effective-dated; editing a policy applies only to new requests unless an authorized migration explicitly handles pending approvals.

Related open policy questions include threshold behavior in `D-09`/`OQ-03`, role grants in `FR-ORG-06`, and whether multi-stage custom workflows are V1 or P1 under `FR-GOV-01`.

## 9. Related documents

- [Workflow Engine Architecture](./workflow-engine.md)
- [Workflow State Diagrams](./workflow-state-diagrams.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Investigation Workflow](./investigation-workflow.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

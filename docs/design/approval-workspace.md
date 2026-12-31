# InvoiceTruth Approval Workspace

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-029 - WorkflowFlow Approval Interface  
**Status:** Proposed interaction specification; policy-dependent actions are gated  
**Date:** 2026-12-01

## 1. Workspace layout

Approval detail is a focused review workspace with the requested action and target always visible:

```text
Header: approval reference | state | deadline/expiry | stage
Request summary: requester | action | target + version | exact effect
Evidence links and source review
Policy, required checks and SoD
Approval timeline / prior decisions
Reviewer comments and reason
Approve | Reject | Request evidence / Defer (if allowed)
```

On desktop, show target summary and decision panel beside evidence/timeline. On mobile, sequence **Request**, **Evidence**, **Policy & timeline**, then **Decision**; do not make a user decide before reviewing required evidence.

## 2. My pending approvals

Present only approvals the current actor is authorized to discover and decide (plus explicitly permitted read-only history). Each row/card includes request ID, target reference/type/version, requested action, requester, stage, exact amount/currency if applicable, deadline/expiry, state, evidence-ready indicator and safe next action.

- Provide filters for state, target type, date and due/expiry; persist only non-sensitive filter state.
- Separate **Assigned to me** from **Eligible role queue** when the policy defines pool-based assignment. Do not imply that viewing a queue assigns authority.
- Display stale, superseded or expired requests as non-actionable with a route to the current task/record where authorized.
- A notification/deep link opens the target only after fresh authorization.
- Empty states distinguish no approvals assigned, no eligible requests, and service unavailable.

## 3. Pre-decision review

Before action, identify:

- Requested action, exact target and immutable target version.
- Requester and submitted reason/context.
- Authoritative value/effect, currency and policy basis where financial.
- Required evidence, discrepancy/reconciliation gates and source freshness.
- Policy and workflow versions, current stage, quorum/required distinct approvers and deadline/expiry.
- Current user's eligible capability, assignment and SoD/maker-checker result.
- Prior stage decisions and any conflicts or superseded requests.

Evidence links open only the exact authorized version. An approval document, score, notification or timeline state does not establish that the source facts are correct.

## 4. Approval action

**Approve** is enabled only after current request state, target version, policy, actor eligibility and SoD are confirmed. If policy requires confirmation, the dialog restates the exact action/effect, target/version, evidence reviewed, and whether approval triggers a separate owning-module command. User confirms the approval decision; no hidden financial mutation occurs in the browser.

After approval, display separate statuses:

- Approval decision: pending/approved/rejected/expired/superseded.
- Owning command: not requested, pending, executed, or execution failed.
- Domain state: retrieved from its owning module and labeled precisely.

An approval is not payment execution, settlement, delivery acceptance, or reconciliation verification. If the command fails, keep approval and execution failure distinct; offer only safe, authorized retry/status actions.

## 5. Rejection flow

1. Reviewer selects **Reject** from the current eligible request.
2. Show the exact target/action and explain the configured return state.
3. Require a clear reason; include supporting evidence or a response to the requester where policy allows.
4. Preview impact: request becomes rejected, no target mutation occurs, prior work/history remains, and resubmission requires a new linked request with corrected target or explicit response.
5. Confirm with a specific **Reject approval** action.
6. Show authoritative rejection status, reason, actor/time, notification state and next owner/task.

Do not treat rejection as cancel/delete of the underlying invoice, discrepancy or workflow. A rejection comment does not automatically alter business data.

## 6. Reassignment, delegation and escalation

- Reassignment/delegation controls appear only where an explicit capability and policy allow them. Show current owner, destination eligibility, grant scope, reason requirement, stage and deadline effect.
- Confirm transfer to the named eligible member/queue. Preserve assignment history. Reassignment cannot bypass SoD, change approval thresholds, or authorize the new assignee to execute a domain command.
- Delegation, if supported, is bounded by the policy and time/scope; do not treat notification forwarding as delegation.
- Escalation is driven by configured policy. Display the trigger, destination, due/expiry context and any resulting new assignment. Escalation changes routing, not decision authority.
- If no eligible approver is available, show an actionable reassign/admin route without granting the requester self-approval.

## 7. Timeline and workflow history

### Approval timeline

Show ordered stages and slots with required role/quorum, assignee, decision state, timestamp, reason and evidence reference where authorized. Distinguish parallel slots, all-required stages and quorum if configured. Keep pending slots visible and state why the next stage is blocked.

### Execution history

Show workflow definition/version, trigger, target/source versions, state transitions, task completion, assignments, retries, notification delivery, approval request/decision, domain command result, cancellation/supersession and linked successor execution. The timeline is read-only and append-only. A failed notification is not a failed approval; a completed workflow does not imply the financial action completed.

## 8. Configuration and publication flow

Authorized configuration uses a draft-to-publish process:

1. Edit a supported template and scoped parameters.
2. Validate target/action handlers, transitions, roles, assignment fallback, stages, deadlines, SoD, evidence and domain command behavior.
3. Preview effective scope, impact on newly triggered executions, and immutable policy/version.
4. Require authorized publisher and change reason; publish a new version.
5. Show version/effective date and preserve previous definitions and in-flight execution snapshots.

Do not allow publication that weakens mandatory controls or silently migrates pending requests. Configuration capability does not grant approval on financial targets.

## 9. Loading, error and safe retry

| Condition | Behavior |
|---|---|
| Eligibility resolving | Keep actions disabled until server state arrives |
| Target/policy changed | Mark request superseded or stale; block decision and link to fresh review |
| SoD/self-approval conflict | Explain the restriction and eligible reassignment path; no client override |
| Expired or rejected | Read-only decision history; show configured recovery path |
| Concurrent decision | Refresh authoritative timeline and current request state |
| Approval response unknown | Query request status by idempotency identity before enabling another decision |
| Approval recorded, command failed | Show both outcomes and safe command recovery; never claim execution |
| Notification failed | Preserve approval/task state; retry notification separately if authorized |
| Permission revoked | Clear protected data and stop action |

## 10. Related specifications

- [WorkflowFlow Design](./workflowflow-design.md)
- [Workflow Components](./workflow-components.md)
- [Approval Model](../architecture/approval-model.md)
- [Workflow State Diagrams](../architecture/workflow-state-diagrams.md)
- [Workflow Engine Architecture](../architecture/workflow-engine.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Exception and Recovery Flows](./exception-flows.md)

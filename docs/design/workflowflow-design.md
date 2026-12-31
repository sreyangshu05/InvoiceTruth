# InvoiceTruth WorkflowFlow Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-029 - WorkflowFlow Approval Interface  
**Status:** Proposed interface; workflow and approval policies remain subject to approval  
**Date:** 2026-12-01

## 1. Purpose and boundaries

WorkflowFlow is the task and approval experience for finding assigned work, reviewing the exact request and evidence, and recording an authorized decision. It makes the user's responsibility, target version, policy, deadline and decision effect understandable before they act.

Workflow state is orchestration state, not the underlying financial or operational state. An approval authorizes a specified action; it does not prove a record is correct, execute a payment, accept delivery, allocate funds, or settle an invoice. The owning domain module revalidates and performs the requested command.

## 2. Information architecture and screens

| Screen | Purpose | Primary content and action |
|---|---|---|
| Workflow overview | Operational view of executions the user is authorized to see | Workload by execution/task/approval state, aging and exceptions, workflow health, links to actionable queues |
| My pending approvals | Decisions assigned to the current eligible approver | Target, requester, action, exact effect/currency, due/expiry, evidence readiness and approval stage; open detail |
| Assigned tasks | Human tasks assigned to the user or available role queue | Task kind, target, required evidence/action, assignment, configured due date and state; continue or acknowledge when supported |
| Approval detail | Inspect one target/action and decide | Exact request/version, policy, evidence, requester, SoD/eligibility, reasons and confirm/reject/defer/request-evidence action |
| Workflow history | Trace execution transitions and outcomes | Pinned workflow/policy version, target/source versions, actor/system events, retries, assignments, notifications and command outcomes |
| Approval timeline | Explain sequential/parallel decisions and stage progression | Required approvers/quorum, pending/approved/rejected/expired stages, timestamps and execution status |
| Rejection flow | Record a reasoned rejection and its consequence | Target/action, mandatory reason, optional evidence, confirmation and return-to-work state |
| Reassignment | Route work to an eligible member/queue | Current owner, eligible destinations, reason, due-date continuity and audit confirmation |
| Escalation | Route aging work under configured policy | Trigger, configured destination, due/expiry context, reason and escalation history |
| Workflow configuration | Configure supported workflow parameters where explicitly authorized | Versioned template, trigger/scope, task/approval routing, stage/quorum, deadlines, escalation and publication validation |

These experiences may be queue pages, details, drawers or sections; keep direct task/approval identity and browser navigation stable.

## 3. Overview and queues

### Workflow overview

Prioritize actionable state without conflating orchestration with business outcomes:

- Counts for queued/running, waiting for task, waiting for approval, completed, rejected, failed, cancelled and superseded executions where authorized.
- Assigned/unassigned task counts, pending approvals, approaching deadlines and failed downstream commands.
- Notifications shown as delivery state, never as evidence of approval or task completion.
- Execution-level data freshness and clear unavailable/partial states.

Avoid counts that reveal inaccessible records. Do not equate “completed workflow” with reconciled, approved, paid, delivered or settled.

### My pending approvals and assigned tasks

Use separate, clearly titled queues for approval decisions and non-approval tasks. Suggested columns/cards:

- Safe task/approval reference and task/action type.
- Target record and target version, limited to authorized fields.
- Requester, current stage, assigned role/queue and required action.
- Exact amount/effect and currency when relevant and permitted.
- Status, due/expiry date if policy configured, age and safe evidence indicator.
- Clear primary action: **Review approval** or **Continue task**.

Filters include state, type, target kind, date/due and authorized entity. Provide assigned-to-me versus eligible queue views only when the policy supports them. Do not expose reassignment or decision controls through bulk selection.

## 4. Approval detail and timeline

Approval detail starts with a concise decision summary:

1. **What is requested?** Exact action and target record/version.
2. **Who requested it and why?** Requester identity, reason and request time.
3. **What is the exact effect?** Amount/currency or non-financial effect; show authoritative basis, not rounded display math.
4. **What evidence supports it?** Authorized links to source, discrepancy, reconciliation and related records.
5. **What policy applies?** Workflow/approval policy version, stage, eligible role/quorum, deadline/expiry and required checks.
6. **Can this actor decide?** Current membership, capability, target version and SoD result; server remains authoritative.
7. **What happens next?** Explain the authorized command separately from approval decision and identify downstream execution status.

### Approval timeline

Show stages in configured order, distinguishing sequential stages from parallel approvers/quorum. For each slot show role/assignee, pending/approved/rejected/expired status, timestamp and reason when authorized. Never expose private comments or unrelated approver details. “Approved” and “Executed” are separate timeline events; a failed owning command remains visible as execution failure.

## 5. Rejection, reassignment and escalation

- **Rejection:** require a reason and allow evidence/context when policy permits. Before confirm, state that the approval request will be rejected and returned to the configured correction/investigation path; it will not alter the target or delete prior work. A resubmission must be a new linked request based on corrected target data or an explicit response.
- **Reassignment:** offer only eligible active members or configured role queues. Confirm who will receive responsibility and preserve stage, expiry and assignment history unless policy specifically resets them. An administrator may route a task but does not become an approver by reassigning it.
- **Escalation:** show only when an effective policy trigger is reached; include configured recipient/queue, reason, due date and policy. Escalation routes work, not authority. If no approved deadline/SLA exists, show age but do not invent a deadline.
- **Request evidence/defer:** available only where workflow policy allows. Keep the approval pending or route it to a defined state; explain the effect and due-date behavior.

## 6. Workflow configuration

Configuration is hidden unless the actor has `workflow.configure`/`policy.configure` for the relevant scope. The editor uses supported templates/parameters, not arbitrary executable code.

Configuration sections:

- Name, purpose, trigger, target types and tenant/entity scope.
- Applicability conditions and required evidence.
- Task roles/queues, assignment fallback and eligible delegation.
- Approval mode, target action, stage sequence, parallel/quorum semantics, maker-checker/SoD.
- Exact amount basis, currency-scoped thresholds and discrepancy/confidence gates where supported.
- Deadline calendar, expiry, reminder and escalation routing.
- Owning-module command reference and safe failure/retry behavior.
- Effective date, version, change reason, creator/publisher and review summary.

Validate reachable states, current role/capability grants, fallback, mandatory control preservation and command references before publish. Published versions are immutable. Changes create a new version and do not silently rewrite pending approvals or executions. Multi-stage custom workflows are P1 unless specifically approved; V1 exposes only the policy families and basic controls already approved.

## 7. Confirmation and consequence design

Consequential actions use a confirmation dialog that identifies:

- Action, exact target and target version.
- Exact amount/currency or effect and authoritative source basis.
- Current policy/stage and evidence reviewed.
- Required reason and SoD result.
- What will change and what will not change.
- Whether an owning-module command will run and how its result will be reported.

The dialog must not use a generic “Are you sure?” as the only description. Keep **Approve** and **Reject** visually and semantically distinct, require a reason on rejection where policy requires it, and do not enable action until current request/eligibility is loaded. On success, report the authoritative decision and downstream command outcome separately.

## 8. Roles, privacy, accessibility and responsive behavior

- Every read/action rechecks active tenant membership, target scope, capability, state, policy version and SoD. Hiding a button is not authorization.
- Requester/editor self-approval is blocked when policy requires maker-checker. Organization Admin is not a financial superuser; Auditor is time-bound read-only.
- Notifications include only safe summaries and authorization-bound links.
- Keyboard-operable queues/timelines, persistent labels, visible focus, semantic status text, screen-reader announcements and accessible confirmation dialogs.
- Desktop uses a queue plus detail panel; mobile uses separate queue and review screens with a persistent target/action summary. Preserve evidence review context on return.
- Status color is supplementary; never use color alone for due, rejected, expired, approved or executed.

## 9. Related specifications

- [Approval Workspace](./approval-workspace.md)
- [Workflow Components](./workflow-components.md)
- [Workflow Engine Architecture](../architecture/workflow-engine.md)
- [Workflow State Diagrams](../architecture/workflow-state-diagrams.md)
- [Approval Model](../architecture/approval-model.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [DiscrepancyIQ Design](./discrepancyiq-design.md)

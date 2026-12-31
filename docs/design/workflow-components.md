# InvoiceTruth Workflow Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-029 - WorkflowFlow Approval Interface  
**Status:** Proposed component specification  
**Date:** 2026-12-01

## 1. Component boundaries

Workflow components render workflow-engine and policy state; they do not grant authority or commit domain changes. Current user eligibility and each consequential transition are checked server-side. Every component distinguishes workflow state from the target business state.

## 2. Component inventory

| Component | Purpose and content | States/interaction | Accessibility and responsive behavior |
|---|---|---|---|
| `WorkflowSummaryCard` | Show scoped execution/task/approval counts and freshness | Loading, available, partial, unavailable, zero | Name measure/scope/as-of; never use zero for unavailable data |
| `TaskQueue` | List tasks assigned to user or eligible role queue | Task kind, target, assignee, due, status, next step | Semantic table/list; filters keyboard-operable; mobile labeled cards |
| `ApprovalQueue` | List actionable/read-only approvals | Target/version, requester, action, exact effect, stage, due/expiry | Distinguish assigned versus eligible queue; no bulk approval |
| `ApprovalRequestSummary` | Explain exact requested decision | Target and version, action, requester/reason, effect/currency, policy | Persistent labels; amount/currency not truncated; scoped fields only |
| `ApprovalStatusBadge` | Show request lifecycle state | Pending, approved, rejected, expired, superseded, execution failed/executed as separate dimensions | Text status; distinguish decision from command state; no color-only cue |
| `ApprovalTimeline` | Show stages, slots, quorum and decisions | Sequential/parallel, pending/approved/rejected/expired, execution outcome | Ordered semantic list; names/roles and reasons shown only when authorized |
| `WorkflowTimeline` | Show execution and task transition history | Queued, running, waiting, completed, rejected, failed, cancelled, superseded; retries/events | Append-only chronological list; actor/system, time and target version |
| `ReviewerIdentity` | Identify requester, reviewer, assignee or approver | Active, inactive, system actor, unavailable/restricted | Accessible name and role context; respect PII and scope |
| `DeadlineIndicator` | Display configured due/expiry and urgency | Due, approaching, overdue, expired, no deadline policy, timezone unavailable | Include explicit date/time and business timezone; never invent SLA |
| `EvidenceLinkList` | Link supporting evidence and target records | Available, restricted, stale, unavailable, preview failed | Reauthorize exact resource on open; no raw storage paths or public URLs |
| `ApprovalCommentField` | Collect decision/rejection comment or required reason | Optional/required, draft, invalid, submitting, saved | Persistent label, validation association, character guidance; preserve safe draft on recoverable failure |
| `DecisionConfirmationDialog` | Confirm approve/reject or other consequential intent | Review, submitting, success, stale, denied, unknown outcome | Focus trap/return, explicit target/effect and distinct buttons; no generic confirmation |
| `AssignmentControl` | Assign/reassign task or approval to an eligible destination | Assigned, unassigned, destination unavailable, submitting, conflict | Accessible picker; identify role queue/member; reason and history surfaced |
| `EscalationPanel` | Explain configured trigger and route | Eligible, not eligible, pending, sent, delivery failed | Route and policy visible; escalation is not permission elevation |
| `WorkflowConfigurationEditor` | Edit supported versioned parameters | Draft, validation errors, ready to publish, published/read-only | Grouped labeled controls; preview impact/version; publish confirmation with change reason |

## 3. Lifecycle and outcome vocabulary

### Approval request

Use `pending`, `approved`, `rejected`, `expired`, `superseded`, and `execution_failed`, with `executed` as a separate owning-command outcome where the model exposes it. Never show an undifferentiated “complete” badge for approval plus command execution.

### Workflow execution

Use `queued`, `running`, `waiting_for_task`, `waiting_for_approval`, `completed`, `rejected`, `failed`, `cancelled`, and `superseded`. “Completed” means the configured orchestration ended, not that the domain action succeeded unless the command result explicitly confirms it.

### Task

Display task state and assignment separately from its target record. Completing a task records a workflow event; the owning module's command result determines whether a business state changed.

## 4. Deadline and reviewer presentation

- Deadline is shown only when the pinned workflow/approval policy provides a due time, expiry and calendar/timezone interpretation.
- Distinguish `due` from `expires`; an overdue task is not automatically approved or rejected.
- Show reviewer role and actor only where authorized. A system/policy decision is labeled as such with policy/version reference.
- Disabled controls provide a concise reason (for example target stale, not assigned, expired, SoD conflict, required evidence missing). Do not expose sensitive target details in a tooltip to unauthorized users.

## 5. Confirmation dialog contract

The dialog summarizes the intent, exact target/version, amount/currency/effect, evidence reviewed, required reason, applicable policy and downstream command behavior. **Approve**, **Reject**, and **Cancel** are distinct. Rejection requires a reason when policy mandates it. The dialog checks current eligibility before enabling submit and reports authoritative decision and execution outcomes separately.

If state changes during confirmation, stop submission, retain safe draft context, and show the current request/target. On uncertain result, query status before retrying.

## 6. Workflow configuration component contract

The editor exposes only supported, typed policy parameters; it must not accept executable scripts or arbitrary state transitions. Published definitions are immutable. Validation reports unreachable transitions, unsupported role grants, missing fallback/deadline/command handlers, SoD weakening or other mandatory-control violations. Publish creates a new version with effective date, publisher and change reason; pending executions remain pinned to prior versions.

## 7. Shared states and accessibility

All async components expose loading, empty, stale, partial, error, denied and success states explicitly. Never render stale target data as current or show success before the authoritative operation completes. Keyboard navigation, visible focus, semantic headings/lists/tables, associated labels/errors, screen-reader announcements and high-contrast-safe state cues are required. On narrow screens, preserve target/effect, reviewer responsibility, due/expiry and decision controls without horizontal clipping.

## 8. Related specifications

- [WorkflowFlow Design](./workflowflow-design.md)
- [Approval Workspace](./approval-workspace.md)
- [Component Library Architecture](./component-library.md)
- [Status Colour Map](./status-colour-map.md)
- [Workflow Engine Architecture](../architecture/workflow-engine.md)
- [Workflow State Diagrams](../architecture/workflow-state-diagrams.md)
- [Approval Model](../architecture/approval-model.md)

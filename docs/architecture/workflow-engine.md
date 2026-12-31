# InvoiceTruth Workflow Engine Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-015 - Workflow Engine & Approval Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

Use a tenant-configurable workflow engine inside the existing modular monolith to orchestrate tasks, assignment, deadlines, notifications, and approval requests. Domain modules remain the authority for business state: the workflow engine may request a payment approval or discrepancy resolution, but it cannot write invoice, delivery, reconciliation, allocation, or settlement data directly.

Workflow definitions are versioned and immutable after publication. Each execution pins a definition version, trigger input, target record version, and policy snapshot. Every transition is guarded by server-side authorization and committed atomically with an append-only audit event and an outbox message.

## 2. Scope and responsibilities

The engine owns:

- Workflow definition/version lifecycle and tenant-configured policy parameters.
- Event/condition routing to durable workflow executions.
- User tasks, role queues, assignment/reassignment, due dates and escalation timers.
- Approval request creation, sequential/parallel stage coordination, quorum state and outcomes.
- Notification intents and delivery status, separate from authoritative business state.
- Transition history, idempotency, retries, cancellation and safe replay.

The engine does **not** own:

- Document ingestion/OCR state, reconciliation calculations, discrepancy facts, payment allocations, goods receipt, ledger balances or source records.
- Role grants or tenant membership; those are resolved by Identity/User/Organization modules.
- Financial authority based solely on a workflow state or an approval notification.

Financial and evidence changes are invoked through owning module commands (e.g. Payment, Procurement, Delivery, Document, Discrepancy) which revalidate permissions, source versions, balances, SoD and concurrency before writing.

## 3. Core workflow records

Reuse the `Workflow`, `WorkflowExecution`, `Approval`, `Notification`, and `AuditEvent` concepts in the [Entity Catalogue](./entity-catalogue.md). A minimal implementation can represent immutable transition/task/approval history as append-only execution and audit events rather than duplicating that history across tables.

| Record | Purpose and key data |
|---|---|
| `Workflow` / definition version | Tenant-scoped immutable definition: name, trigger, applicability/industry profile, version, effective period, allowed states/transitions, conditions, action/command references, assignment/approval rules, deadline/escalation rules, notification policy, creator/publisher and status. |
| `WorkflowExecution` | One durable run: tenant/entity, workflow ID and pinned version, target type/ID and target version, trigger event/idempotency key, current state, policy/context snapshot, timestamps, retry/correlation IDs, result and superseded/successor references. |
| `WorkflowTask` | Human action item: execution/target, task kind, assignee role/queue and optional member, status, due/escalation time, required action/evidence, optimistic version and completion event. Assignment history is retained, not overwritten. |
| `Approval` | Approval request/stage and decision: target and target version, policy/version, required role/approver set, stage/quorum, decision/reason, requester, approver, timestamps, expiry, concurrency sequence, superseded/rejected predecessor. Multiple approvals are separate attributable records. |
| `Notification` | Tenant-scoped delivery intent: recipient membership, channel, safe template/data reference, due/reminder/escalation purpose, delivery state and timestamps. Notification delivery is not approval or task completion. |
| Audit/transition event | Immutable `from_state`, `to_state`, event/command, actor/system policy, tenant/entity, reason, target/source versions, authorization/SoD result, timestamp, correlation/idempotency refs and policy version. |

Target references resolve through typed module interfaces and are reauthorized at every action. Avoid unvalidated polymorphic writes or target IDs as permission.

## 4. Workflow definition and publication

1. Begin in `draft`; only an authorized organization administrator/owner may edit configuration.
2. Validate every state, transition, triggering event, role/permission, assignment fallback, deadline, approval route, and owning-module command reference. Reject unreachable states, missing handlers, privilege escalation, or a policy that disables mandatory SoD/financial controls.
3. Publish as a new immutable version with publisher, timestamp, effective date and change reason. A published definition is never edited in place.
4. New executions use the effective version at trigger time and retain it for the life of the execution. A definition update does not silently alter pending approvals.
5. To retire a version, stop new executions and either drain or explicitly migrate/cancel in-flight runs through an audited, authorized action.

Tenants may configure supported parameters/conditions, not arbitrary executable code. Global starter templates are defaults, not executable tenant grants. Configuration changes cannot weaken tenant isolation, RBAC, maker-checker rules, evidence immutability, accounting invariants, or system-required approval controls.

## 5. Triggers, transitions, and example

Triggers are domain events or authorized commands, such as `DocumentAccepted`, `ExtractionCompleted`, `ReconciliationCompleted`, `DiscrepancyCreated`, `ApprovalRequested`, or an aging timer. Event handlers are idempotent and use outbox/consumer deduplication.

Each transition must specify:

- Current and target state, triggering event/action, conditions and required actor capability.
- Tenant/entity and target-version validation.
- Evidence/required fields and any approval/SoD prerequisites.
- Owning module command, if a business mutation is needed.
- Timeout/retry/dead-letter behavior and user-visible failure result.
- Audit event, notification intent, and idempotency key.

The example workflow is an orchestration of independent domain states:

1. Document Management accepts and stores an immutable upload; Workflow opens a processing execution.
2. OCR/Document Intelligence completes or routes the item to review; Workflow receives a status event, not OCR authority.
3. Owning module validates fields; UERE evaluates eligible records and persists evidence-linked results.
4. A discrepancy event creates an investigation task and assignment based on category/severity policy.
5. Investigation requests evidence/correction or proposes a disposition; an approval request is created only when the policy requires it.
6. An authorized approval decision permits the relevant owning-module command. The command rechecks current data, updates its own state atomically with audit, and publishes a result event.
7. Workflow completes only after the required command/result succeeds; reconciliation, approval, delivery, and settlement states remain separate.

## 6. State, retries, and history

Proposed execution states: `queued`, `running`, `waiting_for_task`, `waiting_for_approval`, `completed`, `rejected`, `failed`, `cancelled`, and `superseded`.

- `completed` means the workflow's configured steps ended; it does not mean payment settled, goods delivered, or evidence reconciled.
- Retry transient infrastructure/notification failures with bounded backoff and stable idempotency. A retried step cannot create a duplicate allocation/receipt/approval.
- Permanent step failure is visible as `failed` with safe error class and operator/user recovery instructions; never mark successful after a downstream command fails.
- Rejected requests retain the decision and reason. A resubmission after correction creates a new approval request or workflow execution linked to the rejected one, with a new target version/reason; it does not reopen or erase the rejection.
- Cancellation requires authorization and records which already-committed downstream actions remain. Compensating actions belong to their owning modules.
- Every retry, reassignment, state transition, timeout, notification, rejection, resubmission and completion is queryable through the execution's append-only history.

## 7. Industry-specific configuration

Use versioned, tenant-scoped templates that parameterize the same engine, not separate hard-coded workflows per industry:

- **Wholesale/distribution/retail:** PO-to-invoice and optional GRN/partial-delivery tasks; quantity overbill and delivery-proof gates.
- **Construction/trades:** staged deliveries/returns and configurable supporting-document requirements, only after product scope and evidence rules are approved.
- **Professional services:** two-way PO/invoice or contract/invoice review where physical receipt is not applicable.

Industry preset and V1 beachhead remain subject to `D-04`; if no receipt is required by the approved preset, the engine must not force a three-way workflow. Tenant changes use effective-dated versions and cannot rewrite in-flight decisions.

## 8. Authorization, security, and persistence

- Resolve the authenticated actor's active tenant membership and capabilities server-side for every trigger, task read/write, assignment, comment, approval, configuration change and transition.
- Validate target tenant/entity ownership and target version; a client-supplied role, tenant, approver ID, or workflow state is never trusted.
- Define role/task permissions separately from notification recipients. A notification grants no data access or authority.
- Keep evidence/document data behind source module authorization and field masking (including Receiver limitations); workflow payloads contain typed references and minimal necessary data.
- Commit business action, workflow transition, audit event and outbox record atomically where they share a database transaction. For external side effects use idempotent outbox consumers and explicit delivery status.
- Use optimistic concurrency/compare-and-swap on executions, tasks, approvals and target versions. Concurrent approvals cannot double-execute a command.

## 9. Related documents

- [Approval Model](./approval-model.md)
- [Workflow State Diagrams](./workflow-state-diagrams.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Investigation Workflow](./investigation-workflow.md)
- [Discrepancy Engine](./discrepancy-engine.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

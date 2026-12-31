# InvoiceTruth Workflow State Diagrams

**Phase:** 01 - System Architecture  
**Prompt:** P01-015 - Workflow Engine & Approval Architecture  
**Status:** Proposed state diagrams for review  
**Date:** 2026-11-30

These diagrams define orchestration states only. Domain state (document verification, discrepancy, reconciliation, fulfillment, payment readiness, settlement) remains owned by its module and is changed only through an authorized domain command.

## 1. Workflow definition lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Published: validate and authorize
    Draft --> Retired: discard
    Published --> Retired: stop new executions
    Retired --> [*]
```

Published definitions are immutable. Changes create a new version; retirement affects new triggers and does not silently rewrite in-flight executions.

## 2. Workflow execution lifecycle

```mermaid
stateDiagram-v2
    [*] --> Queued: authorized trigger
    Queued --> Running: worker claims execution
    Running --> WaitingForTask: human action required
    Running --> WaitingForApproval: approval policy applies
    Running --> Completed: no further step required
    WaitingForTask --> Running: task completed
    WaitingForTask --> WaitingForApproval: approval requested
    WaitingForApproval --> Running: approval complete and command succeeds
    WaitingForApproval --> Rejected: approval rejected
    WaitingForApproval --> Failed: permanent command failure
    Running --> Failed: permanent failure or retry limit
    Queued --> Cancelled: authorized cancellation
    Running --> Cancelled: authorized cancellation
    WaitingForTask --> Cancelled: authorized cancellation
    WaitingForApproval --> Cancelled: authorized cancellation
    Queued --> Superseded: target or policy superseded
    Running --> Superseded: target or policy superseded
    WaitingForTask --> Superseded: target or policy superseded
    WaitingForApproval --> Superseded: target or policy superseded
    Failed --> Queued: authorized replay with same pinned version
    Rejected --> [*]
    Completed --> [*]
    Cancelled --> [*]
    Superseded --> [*]
```

A replay is idempotent and retains attempt history. Corrected data after rejection starts a new execution linked to the prior one; it does not erase the rejection.

## 3. Approval request lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: policy creates request
    Pending --> Approved: quorum or required approvals met
    Pending --> Rejected: authorized rejection with reason
    Pending --> Escalated: deadline reached
    Escalated --> Pending: eligible backup assigned
    Pending --> Expired: no eligible approver before expiry
    Pending --> Superseded: target or policy version changed
    Approved --> Executed: owning command succeeds
    Approved --> ExecutionFailed: owning command fails
    ExecutionFailed --> Executed: idempotent retry succeeds
    Rejected --> [*]
    Executed --> [*]
    Expired --> [*]
    Superseded --> [*]
```

`Approved` is not `Executed`. A failed target command never mutates the domain state; it remains visible and may be retried idempotently only if the approved target version is still current.

## 4. Example document-to-resolution workflow

```mermaid
stateDiagram-v2
    [*] --> DocumentAccepted
    DocumentAccepted --> ExtractionQueued
    ExtractionQueued --> DataReview
    ExtractionQueued --> Reconciliation
    DataReview --> Reconciliation: authorized fields accepted
    DataReview --> AwaitingCorrection: fields require correction
    AwaitingCorrection --> DataReview: new extraction version
    Reconciliation --> DiscrepancyInvestigation: discrepancy detected
    Reconciliation --> EvidenceReconciled: required checks pass
    DiscrepancyInvestigation --> EvidenceRequest: evidence missing
    EvidenceRequest --> DiscrepancyInvestigation: evidence reviewed
    DiscrepancyInvestigation --> ApprovalPending: controlled waiver or adjustment proposed
    ApprovalPending --> DiscrepancyInvestigation: rejected with reason
    ApprovalPending --> ResolutionCommand: approved
    ResolutionCommand --> DiscrepancyInvestigation: command fails or needs review
    ResolutionCommand --> EvidenceReconciled: command succeeds and required checks pass
    EvidenceReconciled --> [*]
```

The example workflow does not claim delivery, approval, or settlement from document linkage. If an approved adjustment is executed, its owning module records the financial effect; UERE re-evaluates evidence under a new reconciliation run.

## 5. Transition guard checklist

Before any state change, the engine verifies:

1. Current execution/task/approval state and optimistic version.
2. Authenticated actor, active tenant membership, role/capability, target tenant/entity and field visibility.
3. Published workflow/policy version and effective date.
4. Target record version, source evidence, conditions and applicable discrepancy/confidence gates.
5. SoD/maker-checker eligibility and approval stage/quorum.
6. Deadline/expiry, idempotency key, and whether an owning-module command is allowed.
7. Atomic persistence of transition, domain command (where co-located), audit event and outbox; otherwise durable command status and safe retry.

Failed guards produce a clear denied/stale/expired result and audit event without changing target business state.

## 6. Related documents

- [Workflow Engine Architecture](./workflow-engine.md)
- [Approval Model](./approval-model.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Investigation Workflow](./investigation-workflow.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)

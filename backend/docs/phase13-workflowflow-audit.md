# Phase 13 — WorkflowFlow: Repository Audit & Implementation Blueprint

## 1. Repository Audit

### 1.1 Authentication & Authorization Infrastructure
**Current State:**
- **User Model**: `User` (id, email, account_status, verification_state, external_identity_issuer/subject)
- **Organization Model**: `Organization` (id, name, slug, status, timezone, default_currency)
- **Membership Model**: `Membership` (user_id, organization_id, role, status)
- **Role Model**: `Role` (name, organization_id, description, is_system)
- **RolePermission Model**: `RolePermission` (role_id, permission)
- **Permissions**: 58 organization-level permissions defined in `ORGANIZATION_PERMISSIONS`
- **Authorization Service**: `AuthorizationService.has_capability(user_id, organization_id, capability)` checks role permissions via SQL joins
- **Session Management**: `BrowserSession` with CSRF protection, `OidcLoginTransaction`
- **Tenant Context**: `TenantContext` resolves organization membership for requests

**Available for WorkflowFlow:**
- Complete multi-tenant isolation via organization_id
- Role-based access control with fine-grained permissions
- Session-based authentication with CSRF
- Audit logging infrastructure (`IdentityAuditEvent`, `DocumentAuditEvent`)

### 1.2 Multi-Tenant Organization Architecture
**Current State:**
- Organizations are independent security boundaries
- Membership mediates user-organization access
- Roles are organization-scoped (or system-wide)
- Soft-delete pattern on all mutable tables
- RLS-ready schema with organization_id on all tenant tables

**Integration Points:**
- All WorkflowFlow entities must include `organization_id`
- Foreign keys to `organizations.id` with CASCADE delete
- Membership/role checks for workflow definition and execution access

### 1.3 Database Architecture
**Current State:**
- SQLAlchemy 2.0 with async/sync support
- PostgreSQL production / SQLite testing
- Custom types: `JSONBType` (cross-database JSON), `UUIDType` (cross-database UUID)
- Base model with `id` (UUID), `created_at`, `updated_at`, `is_deleted`, `deleted_at`
- Soft-delete pattern with partial unique indexes
- Check constraints for enum-like fields
- Comprehensive indexing strategy

**Migration System:**
- Alembic for migrations
- Existing migrations for core, purchaseverify, deliveryproof, paymatch, discrepancyiq

### 1.4 Existing Modules & Integration Points

| Module | Key Entities | Integration Opportunities |
|--------|--------------|---------------------------|
| **PurchaseVerify** | PurchaseRequisition, PurchaseOrder, PurchaseInvoice, POInvoiceMatch, VerificationFinding | Workflow triggers: PO approval, invoice verification, three-way match |
| **DeliveryProof** | Shipment, GoodsReceipt, ServiceAgreement, ServiceWorkRecord, AcceptanceRecord | Workflow triggers: delivery receipt, service acceptance, discrepancy investigation |
| **PayMatch** | FinancialAccount, PaymentObligation, PaymentRecord, PaymentAllocation, BankTransaction, SettlementRecord | Workflow triggers: payment approval, payment exception, reconciliation |
| **DiscrepancyIQ** | DiscrepancyCategory, DetectionRule, DetectionRun, DiscrepancyFinding, InvestigationCase | Workflow triggers: discrepancy investigation, corrective action, risk assessment |
| **TruthOCR** | OCRJob, ClassificationJob, ExtractionJob | Workflow triggers: document processing completion |
| **EntityLink** | Entity, EntityLinkJob, EntityAlias | Workflow triggers: entity resolution review |
| **DocumentHub** | Document | Workflow triggers: document upload, review, archival |

### 1.5 Background Job Processing
**Current State:**
- `Job` table with idempotency keys, payload/result JSONB, retry logic
- `OutboxMessage` / `InboxMessage` for event-driven patterns
- `DeadLetterJob` for failed jobs
- Worker with polling, concurrency control, visibility timeout
- Job handlers registered in `HANDLERS` dict
- Transactional outbox pattern supported

**Available for WorkflowFlow:**
- Workflow execution as background jobs
- Event triggers via outbox
- Scheduled reminders/escalations as jobs
- Idempotent workflow instance creation

### 1.6 API Conventions
**Current State:**
- FastAPI with APIRouter per module
- Prefix pattern: `/api/v1/{module}` or `/{module}` for sub-routers
- Pydantic schemas with `ConfigDict(extra="forbid")`
- Dependency injection for DB sessions (`get_session`)
- Authentication via `_tenant_context` / `_authorized_context`
- CSRF verification for mutations
- Standard error responses via `AppError`
- Correlation IDs via request state

### 1.7 Existing Workflow-Related Infrastructure
**Found in Codebase:**
- `invoicetruth/identity/workflows.py` - Identity workflows (invitation, org creation, membership management)
- Job processing framework with event-driven patterns
- Audit event logging for all major operations
- Approval-like patterns in PurchaseVerify (PO approval), PayMatch (payment approval)
- Investigation workflows in DiscrepancyIQ (InvestigationCase, InvestigationTask)

### 1.8 Missing Workflow Capabilities
1. **No generic workflow definition engine** - Each module has ad-hoc state machines
2. **No visual workflow designer** - No node/transition/graph model
3. **No reusable workflow templates** - No template library
4. **No task assignment engine** - No role/team-based task routing
5. **No approval engine** - No multi-level, parallel, quorum approvals
6. **No delegation system** - No temporary substitution
7. **No separation of duties enforcement** - No conflict-of-interest checks
8. **No escalation engine** - No SLA-based escalation
9. **No workflow versioning** - No definition/execution separation
10. **No workflow monitoring dashboard** - No execution timeline view

---

## 2. Workflow Dependency Map

```
┌─────────────────────────────────────────────────────────────────┐
│                      WORKFLOWFLOW CORE                          │
├─────────────────────────────────────────────────────────────────┤
│  WorkflowDefinition ← WorkflowVersion ← WorkflowTrigger        │
│         │                │                   │                 │
│         ▼                ▼                   ▼                 │
│  WorkflowNode ← WorkflowTransition ← WorkflowCondition        │
│         │                                                     │
│         ▼                                                     │
│  WorkflowExecution ← WorkflowExecutionStep                   │
│         │                   │                                 │
│         ▼                   ▼                                 │
│   WorkflowTask ← WorkflowAssignment                          │
│         │                   │                                 │
│         ▼                   ▼                                 │
│  ApprovalRequest ← ApprovalDecision                          │
│         │                   │                                 │
│         ▼                   ▼                                 │
│   WorkflowDelegation ← WorkflowEscalation ← WorkflowDeadline  │
│                                                      │        │
│  WorkflowEvent ← WorkflowAuditEvent ←────────────────────────┘
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CROSS-MODULE INTEGRATIONS                     │
├─────────────────────────────────────────────────────────────────┤
│  PurchaseVerify  ──→ PO Approval, Invoice Verification          │
│  DeliveryProof   ──→ Receipt Acceptance, Discrepancy Review     │
│  PayMatch        ──→ Payment Approval, Exception Review         │
│  DiscrepancyIQ   ──→ Investigation, Corrective Action           │
│  TruthOCR        ──→ Document Processing Complete               │
│  EntityLink      ──→ Entity Resolution Review                   │
│  DocumentHub     ──→ Document Review, Archival                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. WorkflowFlow Architecture

### 3.1 Domain Boundaries

| Domain | Responsibility | Key Models |
|--------|---------------|------------|
| **Definition** | Workflow design, versioning, templates | WorkflowDefinition, WorkflowVersion, WorkflowNode, WorkflowTransition, WorkflowCondition |
| **Execution** | Runtime execution, state machine | WorkflowExecution, WorkflowExecutionStep, WorkflowEvent |
| **Task** | Task lifecycle, assignment, collaboration | WorkflowTask, WorkflowAssignment, WorkflowTaskComment, WorkflowTaskEvidence |
| **Approval** | Approval requests, decisions, delegation | ApprovalRequest, ApprovalDecision, ApprovalDelegation |
| **Escalation** | SLA monitoring, escalation, reminders | WorkflowEscalation, WorkflowDeadline, WorkflowReminder |
| **Integration** | Cross-module triggers, event processing | WorkflowTrigger, WorkflowEventSubscription |

### 3.2 Architectural Principles

1. **Definition ≠ Execution** - Workflow definitions are immutable once published; executions snapshot their definition
2. **Deterministic Execution** - Same inputs + same definition version = same execution path
3. **Tenant Isolation** - All entities scoped to organization_id
4. **Immutable History** - All state changes, decisions, assignments append-only
5. **Authorization at Every Layer** - Definition access, execution access, task access, approval authority
6. **Idempotency** - Event processing, task creation, approval submission all idempotent
7. **Separation of Duties** - Configurable conflict-of-interest prevention
8. **Human-in-the-Loop** - Financial decisions require explicit human approval

---

## 4. Database Implementation Plan

### 4.1 Core Tables (in dependency order)

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `workflow_definitions` | Reusable workflow templates | id, organization_id, name, code, description, status, current_version_id, created_by_user_id |
| `workflow_versions` | Immutable published versions | id, definition_id, version_number, definition_snapshot (JSONB), status, published_by_user_id, published_at |
| `workflow_nodes` | Nodes in a workflow version | id, version_id, node_type, node_config (JSONB), position_x, position_y |
| `workflow_transitions` | Edges between nodes | id, version_id, from_node_id, to_node_id, condition_id, priority |
| `workflow_conditions` | Reusable condition expressions | id, version_id, expression (JSONB), description |
| `workflow_triggers` | Event subscriptions | id, definition_id, event_source, event_type, filter_config (JSONB), is_active |
| `workflow_executions` | Runtime instances | id, version_id, organization_id, status, current_node_ids (JSONB), context (JSONB), idempotency_key, started_by_user_id, started_at, completed_at |
| `workflow_execution_steps` | Step history | id, execution_id, node_id, status, entered_at, exited_at, output_data (JSONB) |
| `workflow_tasks` | Human tasks | id, execution_id, step_id, node_id, title, description, status, priority, assignee_type, assignee_id, due_at, created_at, completed_at |
| `workflow_assignments` | Task assignment history | id, task_id, user_id, assigned_by_user_id, assigned_at, delegation_id |
| `approval_requests` | Approval workflow | id, execution_id, task_id, stage, strategy, required_approvers (JSONB), status, decided_at |
| `approval_decisions` | Individual decisions | id, request_id, user_id, decision, reason, decided_at, delegation_id |
| `workflow_delegations` | Temporary substitution | id, organization_id, delegator_user_id, delegate_user_id, scope (JSONB), starts_at, ends_at, is_active |
| `workflow_escalations` | Escalation events | id, execution_id, task_id, trigger_type, escalated_to_user_id, action_taken, created_at |
| `workflow_deadlines` | SLA tracking | id, execution_id, task_id, deadline_type, deadline_at, business_hours_only, is_breached |
| `workflow_events` | Event log | id, execution_id, event_type, payload (JSONB), correlation_id, idempotency_key, processed_at |
| `workflow_audit_events` | Immutable audit | id, execution_id, actor_user_id, action, details (JSONB), occurred_at |

### 4.2 Index Strategy
- Tenant-scoped: `organization_id` + status/date composites
- Execution lookup: `execution_id` + `node_id`/`step_id`
- Task assignment: `assignee_id` + `status` + `due_at`
- Approval: `request_id` + `user_id` (unique for idempotency)
- Events: `correlation_id`, `idempotency_key` (unique)

### 4.3 Constraints
- Check constraints for all enum-like fields
- Unique constraints for idempotency keys
- Foreign keys with appropriate CASCADE/RESTRICT/SET NULL
- Partial unique indexes for soft-delete patterns

---

## 5. API Implementation Plan

### 5.1 Route Structure
```
/api/v1/workflowflow/
├── definitions/
│   ├── POST   /                          # Create definition (draft)
│   ├── GET    /                          # List definitions
│   ├── GET    /{definition_id}           # Get definition
│   ├── PATCH  /{definition_id}           # Update draft
│   ├── POST   /{definition_id}/publish   # Publish new version
│   ├── POST   /{definition_id}/clone     # Clone definition
│   ├── GET    /{definition_id}/versions  # List versions
│   ├── GET    /{definition_id}/versions/{version_id} # Get version
│   ├── POST   /{definition_id}/activate  # Activate version
│   ├── POST   /{definition_id}/pause     # Pause version
│   └── POST   /{definition_id}/archive   # Archive version
├── designer/
│   ├── GET    /versions/{version_id}/graph     # Get visual graph
│   ├── POST   /versions/{version_id}/nodes     # Add node
│   ├── PATCH  /versions/{version_id}/nodes/{node_id} # Update node
│   ├── DELETE /versions/{version_id}/nodes/{node_id} # Delete node
│   ├── POST   /versions/{version_id}/transitions # Add transition
│   ├── PATCH  /versions/{version_id}/transitions/{transition_id} # Update transition
│   └── POST   /versions/{version_id}/validate  # Validate workflow
├── executions/
│   ├── POST   /                          # Start execution (manual)
│   ├── GET    /                          # List executions
│   ├── GET    /{execution_id}            # Get execution
│   ├── GET    /{execution_id}/timeline   # Get execution timeline
│   ├── GET    /{execution_id}/steps      # Get step history
│   ├── POST   /{execution_id}/pause      # Pause execution
│   ├── POST   /{execution_id}/resume     # Resume execution
│   ├── POST   /{execution_id}/cancel     # Cancel execution
│   └── POST   /{execution_id}/retry      # Retry failed step
├── tasks/
│   ├── GET    /                          # List tasks (my tasks)
│   ├── GET    /{task_id}                 # Get task
│   ├── PATCH  /{task_id}                 # Update task (status, assignee)
│   ├── POST   /{task_id}/complete        # Complete task
│   ├── POST   /{task_id}/comments        # Add comment
│   ├── GET    /{task_id}/comments        # Get comments
│   ├── POST   /{task_id}/evidence        # Add evidence
│   └── GET    /{task_id}/evidence        # Get evidence
├── approvals/
│   ├── GET    /                          # List pending approvals (my approvals)
│   ├── GET    /{request_id}              # Get approval request
│   ├── POST   /{request_id}/approve      # Approve
│   ├── POST   /{request_id}/reject       # Reject
│   ├── POST   /{request_id}/request-changes # Request changes
│   └── GET    /{request_id}/history      # Decision history
├── delegations/
│   ├── POST   /                          # Create delegation
│   ├── GET    /                          # List delegations
│   ├── PATCH  /{delegation_id}           # Update delegation
│   └── DELETE /{delegation_id}           # Revoke delegation
├── templates/
│   ├── GET    /                          # List templates
│   ├── POST   /                          # Create template from definition
│   ├── GET    /{template_id}             # Get template
│   └── POST   /{template_id}/instantiate # Create definition from template
└── dashboard/
    ├── GET    /overview                  # Dashboard stats
    ├── GET    /active-workflows          # Active workflows
    ├── GET    /pending-approvals         # Pending approvals
    ├── GET    /overdue-tasks             # Overdue tasks
    ├── GET    /escalated-cases           # Escalated cases
    └── GET    /team-workload             # Team workload
```

---

## 6. Security Requirements

### 6.1 Authorization Matrix

| Resource | Read | Create | Update | Delete | Execute |
|----------|------|--------|--------|--------|---------|
| WorkflowDefinition | workflow.read | workflow.configure | workflow.configure (draft only) | workflow.configure | - |
| WorkflowVersion | workflow.read | workflow.configure (publish) | - | - | - |
| WorkflowExecution | workflow.read (own/team) | workflow.execute | - | - | workflow.execute |
| WorkflowTask | workflow.read (assignee/team) | - | workflow.manage (assignee/owner) | - | - |
| ApprovalRequest | approval.read (approver/team) | - | - | - | approval.decide (approver) |
| ApprovalDelegation | approval.read | approval.delegate | approval.delegate (delegator) | approval.delegate (delegator) | - |

### 6.2 Separation of Duties
- Configurable policies per organization
- `requester ≠ approver` for financial workflows
- `investigator ≠ resolver` for discrepancy workflows
- `payment_creator ≠ payment_approver` for PayMatch integration
- Enforced at approval decision time

### 6.3 Audit Requirements
- All definition changes audited
- All execution state transitions audited
- All approval decisions audited with reason
- All delegation grants/revocations audited
- All escalation actions audited

---

## 7. Testing Strategy

### 7.1 Unit Tests
- State machine transition validation
- Condition evaluation engine
- Task assignment algorithms
- Approval strategy evaluation (first, all, majority, quorum)
- Delegation scope validation
- Escalation policy evaluation
- SLA business calendar calculations

### 7.2 Integration Tests
- Workflow definition CRUD + versioning
- Execution lifecycle (start → complete)
- Task assignment → completion
- Multi-level approval flows
- Delegation + expiration
- Rejection → rework → resubmission
- Escalation on deadline breach
- Event-driven trigger → execution
- Cross-module integration (PO approval, payment approval)

### 7.3 Concurrency Tests
- Concurrent approval decisions
- Concurrent task assignment
- Duplicate event delivery
- Idempotent execution start

### 7.4 Security Tests
- Unauthorized definition access
- Unauthorized task access
- Unauthorized approval decision
- Cross-tenant data access
- Delegation beyond authority
- Separation of duties bypass attempts

---

## 8. Sequential Implementation Roadmap

### Phase 1: Foundation (P13-002 to P13-005)
1. **P13-002** - Domain model design & core architecture
2. **P13-003** - Database schema & migrations
3. **P13-004** - Workflow lifecycle & state transition engine
4. **P13-005** - Workflow versioning & definition management

### Phase 2: Designer & Configuration (P13-006 to P13-010)
5. **P13-006** - Visual workflow builder architecture
6. **P13-007** - Node & transition management
7. **P13-008** - Conditional routing & business rules engine
8. **P13-009** - Workflow templates & reusable process library
9. **P13-010** - Organization policy management

### Phase 3: Task Management (P13-011 to P13-016)
10. **P13-011** - Task management engine
11. **P13-012** - Role-based task assignment
12. **P13-013** - Team & department workflow management
13. **P13-014** - Task priority & deadline management
14. **P13-015** - Task dependency & sequential execution
15. **P13-016** - Task comments, evidence & collaboration

### Phase 4: Approval Engine (P13-017 to P13-023)
16. **P13-017** - Approval request & decision engine
17. **P13-018** - Multi-level approval workflow
18. **P13-019** - Financial approval limits & delegated authority
19. **P13-020** - Parallel, unanimous & quorum approvals
20. **P13-021** - Separation of duties & conflict-of-interest
21. **P13-022** - Approval delegation & temporary substitution
22. **P13-023** - Approval rejection, rework & resubmission

### Phase 5: Escalation & SLA (P13-024 to P13-027)
23. **P13-024** - Workflow escalation engine
24. **P13-025** - SLA monitoring & business calendar
25. **P13-026** - Overdue task & inactivity detection
26. **P13-027** - Automated reminders & escalation scheduling

### Phase 6: Automation & Events (P13-028 to P13-032)
27. **P13-028** - Workflow trigger & event subscription
28. **P13-029** - Event-driven workflow execution
29. **P13-030** - Automated business action engine
30. **P13-031** - Workflow delay, timer & scheduled execution
31. **P13-032** - Workflow failure handling & recovery

### Phase 7: User Experience (P13-033 to P13-038)
32. **P13-033** - WorkflowFlow dashboard
33. **P13-034** - My tasks & personal work queue
34. **P13-035** - Approval inbox & decision workspace
35. **P13-036** - Visual workflow designer interface
36. **P13-037** - Workflow execution timeline & monitoring
37. **P13-038** - Administration, analytics & reporting

### Phase 8: Integration & Validation (P13-039 to P13-042)
38. **P13-039** - Cross-module integration
39. **P13-040** - Security, authorization & audit hardening
40. **P13-041** - Automated testing & E2E validation
41. **P13-042** - Final validation, documentation & handoff

---

## 9. Key Implementation Decisions

1. **State Machine**: Use explicit status enums with transition validation in service layer
2. **Versioning**: Snapshot entire workflow graph at publish time; executions reference version_id
3. **Conditions**: JSON-based expression trees evaluated server-side (no user code execution)
4. **Tasks**: Separate task table linked to execution steps; supports parallel/sequential
5. **Approvals**: Separate approval request from workflow task; supports multiple strategies
6. **Delegation**: Time-bounded, scope-limited, revocable, audited
7. **Events**: Transactional outbox for reliable event publishing; inbox for deduplication
8. **SLA**: Business calendar with timezone support; separate from calendar-time deadlines
9. **Templates**: System templates (read-only) + organization templates (customizable)
10. **Frontend**: React Flow or similar for visual designer; separate PR for frontend work

---

*Document Version: 1.1*  
*Status: Implemented (8 routers wired in `api/app.py`, migration `0023_workflowflow.py`, 5 system templates, core tests in `backend/tests/test_workflowflow_core.py`)*  
*Updated: 2026-12-29*
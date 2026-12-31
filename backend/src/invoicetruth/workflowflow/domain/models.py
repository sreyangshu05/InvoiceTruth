"""WorkflowFlow domain models.

P13-002 through P13-003 — Workflow Domain Model & Database Schema

STATUS: Implementation in progress.

Defines the complete workflow automation domain:
- Workflow Definitions & Versions (configurable, versioned)
- Workflow Nodes & Transitions (graph-based model)
- Workflow Conditions (deterministic expression evaluation)
- Workflow Triggers (event-driven execution)
- Workflow Executions & Steps (runtime instances)
- Workflow Tasks & Assignments (human work items)
- Approval Requests & Decisions (multi-level, configurable strategies)
- Delegations (temporary substitution)
- Escalations & Deadlines (SLA monitoring)
- Events & Audit Trail (immutable history)

Key design principles:
1. Definition ≠ Execution: Workflow definitions are immutable once published; executions
   snapshot their version
2. Deterministic Execution: Same inputs + same definition version = same execution path
3. Tenant Isolation: All entities scoped to organization_id with RLS
4. Immutable History: All state changes, decisions, assignments append-only
5. Authorization at Every Layer: Definition access, execution access, task access, approval
   authority
6. Idempotency: Event processing, task creation, approval submission all idempotent
7. Separation of Duties: Configurable conflict-of-interest prevention
8. Human-in-the-Loop: Financial decisions require explicit human approval
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType

# =============================================================================
# ENUMS / CONSTANTS (as CheckConstraint values)
# =============================================================================

# WorkflowDefinition.status: draft | published | active | paused | archived
# WorkflowVersion.status: published | active | paused | archived | superseded
# WorkflowNode.node_type: start | end | task | approval | condition | branch | assignment |
# notification | delay | escalation | human_review
# WorkflowExecution.status: pending | running | paused | awaiting_approval | awaiting_task |
# escalated | completed | cancelled | failed
# WorkflowExecutionStep.status: pending | running | completed | failed | skipped | cancelled
# WorkflowTask.status: open | assigned | in_progress | waiting | blocked | completed | cancelled |
# overdue
# WorkflowTask.priority: low | normal | high | urgent
# WorkflowAssignment.assignment_type: direct | role | team | queue | delegation
# ApprovalRequest.status: pending | in_progress | approved | rejected | changes_requested |
# cancelled | expired
# ApprovalRequest.strategy: first_valid | all_required | majority | quorum | designated
# ApprovalDecision.decision: approve | reject | request_changes
# WorkflowDelegation.status: active | expired | revoked
# WorkflowEscalation.trigger_type: deadline_breach | high_priority | high_value |
# critical_discrepancy | inactivity | execution_failure
# WorkflowEscalation.action_taken: notified_supervisor | reassigned | priority_increased |
# additional_review | management_escalation
# WorkflowDeadline.deadline_type: task_due | approval_due | sla_response | sla_resolution |
# workflow_timeout
# WorkflowEvent.event_type: execution_started | execution_completed | execution_failed |
# step_entered | step_completed | step_failed | task_created | task_assigned | task_completed |
# approval_requested | approval_decided | escalation_triggered | delegation_granted |
# delegation_revoked
# WorkflowReminder.reminder_type: upcoming_deadline | overdue | approval_pending |
# escalation_warning


# =============================================================================
# WORKFLOW DEFINITION & VERSIONING
# =============================================================================


class WorkflowDefinition(Base):
    """Reusable workflow definition (template).

    A definition represents a configurable business process that can be
    instantiated multiple times. Definitions are versioned - only published
    versions can be executed.
    """

    __tablename__ = "workflow_definitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal definition identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    # Identification
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable code (e.g., 'invoice_approval', 'payment_exception')",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Human-readable name",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Category for organization
    category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="e.g., procurement, finance, operations, compliance",
    )

    # Tags for filtering
    tags: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of tags for categorization",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="draft",
        comment="draft | published | active | paused | archived",
    )

    # Current published version
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Reference to the active published version",
    )

    # Template info
    is_template: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether this is a reusable template",
    )

    template_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source template if instantiated from one",
    )

    # Ownership
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who created the definition",
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="User who last updated the definition",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_definitions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["current_version_id"],
            ["workflow_versions.id"],
            name="fk_workflow_definitions_current_version",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["template_source_id"],
            ["workflow_definitions.id"],
            name="fk_workflow_definitions_template_source",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_workflow_definitions_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_workflow_definitions_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('draft','published','active','paused','archived')",
            name="ck_workflow_definitions_status",
        ),
        Index(
            "uq_workflow_definitions_org_code",
            "organization_id",
            "code",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_workflow_definitions_org_id", "organization_id"),
        Index("ix_workflow_definitions_status", "status"),
        Index("ix_workflow_definitions_category", "category"),
        Index("ix_workflow_definitions_is_template", "is_template"),
        {"comment": "Workflow definitions - reusable process templates"},
    )

    def __repr__(self) -> str:
        return f"<WorkflowDefinition id={self.id} code={self.code} status={self.status}>"


class WorkflowVersion(Base):
    """Immutable published version of a workflow definition.

    When a definition is published, a complete snapshot of the workflow
    graph (nodes, transitions, conditions) is stored. Executions reference
    a specific version to ensure deterministic behavior.
    """

    __tablename__ = "workflow_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal version identifier",
    )

    definition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    version_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        comment="Sequential version number (1, 2, 3...)",
    )

    # Complete workflow snapshot
    definition_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Complete workflow graph: nodes, transitions, conditions, config",
    )

    # Human-readable change summary
    change_summary: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Description of changes from previous version",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="published",
        comment="published | active | paused | archived | superseded",
    )

    # Publishing info
    published_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    # Activation/deactivation
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    activated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    archived_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Configuration overrides (tenant-specific)
    config_overrides: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Tenant-specific configuration overrides",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["definition_id"],
            ["workflow_definitions.id"],
            name="fk_workflow_versions_definition",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["published_by_user_id"],
            ["users.id"],
            name="fk_workflow_versions_publisher",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["activated_by_user_id"],
            ["users.id"],
            name="fk_workflow_versions_activator",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["archived_by_user_id"],
            ["users.id"],
            name="fk_workflow_versions_archiver",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('published','active','paused','archived','superseded')",
            name="ck_workflow_versions_status",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_workflow_versions_number_positive",
        ),
        UniqueConstraint(
            "definition_id",
            "version_number",
            name="uq_workflow_versions_definition_version",
        ),
        Index("ix_workflow_versions_definition_id", "definition_id"),
        Index("ix_workflow_versions_status", "status"),
        Index("ix_workflow_versions_published_at", "published_at"),
        {"comment": "Immutable published workflow versions"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowVersion id={self.id} definition_id="
            f"{self.definition_id} v={self.version_number} "
            f"status={self.status}>"
        )


class WorkflowNode(Base):
    """Node in a workflow version graph.

    Nodes represent steps in the workflow: start, end, task, approval,
    condition, branch, assignment, notification, delay, escalation, human_review.
    """

    __tablename__ = "workflow_nodes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Node identity within version
    node_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Stable key for this node (e.g., 'start', 'approve_payment', 'check_amount')",
    )

    # Node type
    node_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "start | end | task | approval | condition | "
            "branch | assignment | notification | delay | "
            "escalation | human_review"
        ),
    )

    # Display name
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Node configuration (type-specific)
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=dict,
        comment="Type-specific configuration (assignees, conditions, timeouts, etc.)",
    )

    # Visual position (for designer)
    position_x: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    position_y: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # UI hints
    ui_color: Mapped[str | None] = mapped_column(
        String(7),
        nullable=True,
        comment="Hex color for visual designer",
    )

    ui_icon: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Icon identifier for visual designer",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["version_id"],
            ["workflow_versions.id"],
            name="fk_workflow_nodes_version",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "node_type IN "
                "('start','end','task','approval','condition'"
                ",'branch','assignment','notification','delay"
                "','escalation','human_review')"
            ),
            name="ck_workflow_nodes_type",
        ),
        UniqueConstraint(
            "version_id",
            "node_key",
            name="uq_workflow_nodes_version_key",
        ),
        Index("ix_workflow_nodes_version_id", "version_id"),
        Index("ix_workflow_nodes_type", "node_type"),
        {"comment": "Workflow nodes - steps in a workflow version"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowNode id={self.id} version_id="
            f"{self.version_id} key={self.node_key} type="
            f"{self.node_type}>"
        )


class WorkflowTransition(Base):
    """Transition (edge) between workflow nodes.

    Defines the possible paths through the workflow graph.
    """

    __tablename__ = "workflow_transitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source and target nodes
    from_node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    to_node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Optional condition for conditional transitions
    condition_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Priority for multiple outgoing transitions (higher = evaluated first)
    priority: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # Label for display
    label: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # Whether this is a default/fallback transition
    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["version_id"],
            ["workflow_versions.id"],
            name="fk_workflow_transitions_version",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["from_node_id"],
            ["workflow_nodes.id"],
            name="fk_workflow_transitions_from_node",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["to_node_id"],
            ["workflow_nodes.id"],
            name="fk_workflow_transitions_to_node",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["condition_id"],
            ["workflow_conditions.id"],
            name="fk_workflow_transitions_condition",
            ondelete="SET NULL",
        ),
        # Prevent self-transitions
        CheckConstraint(
            "from_node_id != to_node_id",
            name="ck_workflow_transitions_no_self",
        ),
        Index("ix_workflow_transitions_version_id", "version_id"),
        Index("ix_workflow_transitions_from_node", "from_node_id"),
        Index("ix_workflow_transitions_to_node", "to_node_id"),
        {"comment": "Workflow transitions - edges between nodes"},
    )

    def __repr__(self) -> str:
        return f"<WorkflowTransition id={self.id} from={self.from_node_id} to={self.to_node_id}>"


class WorkflowCondition(Base):
    """Reusable condition expression for workflow routing.

    Conditions are deterministic expression trees evaluated server-side.
    No user-provided code execution.
    """

    __tablename__ = "workflow_conditions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Condition key for reference
    condition_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # Human-readable description
    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Expression tree (JSON)
    # Example: {"and": [{"field": "amount", "op": ">", "value": 10000}, {"field": "department",
    # "op": "=", "value": "finance"}]}
    expression: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Condition expression tree (AND/OR/NOT, comparisons, field references)",
    )

    # Supported operators: =, !=, >, >=, <, <=, in, not_in, contains, starts_with, ends_with,
    # is_null, is_not_null
    # Fields can reference: execution.context, task.data, approval.data, organization.config, etc.

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["version_id"],
            ["workflow_versions.id"],
            name="fk_workflow_conditions_version",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "version_id",
            "condition_key",
            name="uq_workflow_conditions_version_key",
        ),
        Index("ix_workflow_conditions_version_id", "version_id"),
        {"comment": "Workflow conditions - deterministic routing expressions"},
    )

    def __repr__(self) -> str:
        return f"<WorkflowCondition id={self.id} key={self.condition_key}>"


class WorkflowTrigger(Base):
    """Event subscription for workflow execution.

    Defines which external events can trigger a workflow definition.
    """

    __tablename__ = "workflow_triggers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    definition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Event source (module)
    event_source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "Module that emits the event (e.g., "
            "'purchaseverify', 'paymatch', "
            "'discrepancyiq', 'truthocr')"
        ),
    )

    # Event type within source
    event_type: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment=(
            "Specific event (e.g., "
            "'purchase_order.submitted', "
            "'payment.exception', 'discrepancy.found')"
        ),
    )

    # Filter configuration (JSON) - only trigger if event matches
    filter_config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Filter expression to evaluate against event payload",
    )

    # Initial context to pass to execution (can reference event payload)
    initial_context_template: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Template for initial execution context (with {{event.field}} placeholders)",
    )

    # Idempotency key template (to prevent duplicate executions)
    idempotency_key_template: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="Template for idempotency key (with {{event.field}} placeholders)",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["definition_id"],
            ["workflow_definitions.id"],
            name="fk_workflow_triggers_definition",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_workflow_triggers_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "definition_id",
            "event_source",
            "event_type",
            name="uq_workflow_triggers_definition_source_type",
        ),
        Index("ix_workflow_triggers_definition_id", "definition_id"),
        Index("ix_workflow_triggers_source_type", "event_source", "event_type"),
        Index("ix_workflow_triggers_active", "is_active"),
        {"comment": "Workflow triggers - event subscriptions"},
    )

    def __repr__(self) -> str:
        return f"<WorkflowTrigger id={self.id} source={self.event_source} type={self.event_type}>"


# =============================================================================
# WORKFLOW EXECUTION
# =============================================================================


class WorkflowExecution(Base):
    """Runtime instance of a workflow version.

    Each execution tracks the state of a single workflow instance.
    The execution snapshots its version at start time for determinism.
    """

    __tablename__ = "workflow_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    # Version reference (immutable for this execution)
    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Snapshot of version config at execution start
    version_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Snapshot of version definition_snapshot at execution start",
    )

    # Execution status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment=(
            "pending | running | paused | "
            "awaiting_approval | awaiting_task | "
            "escalated | completed | cancelled | failed"
        ),
    )

    # Current active nodes (can be multiple for parallel branches)
    current_node_ids: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="Array of node_keys currently active",
    )

    # Execution context (input data, variables, results)
    context: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=dict,
        comment="Execution context: input data, variables, step results",
    )

    # Idempotency key for duplicate prevention
    idempotency_key: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="Client-provided key to prevent duplicate executions",
    )

    # Correlation ID for tracing
    correlation_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )

    # Trigger info
    trigger_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Reference to WorkflowEvent that triggered this execution",
    )

    trigger_source: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Event source that triggered (manual, purchaseverify, paymatch, etc.)",
    )

    # User who started (or system for event triggers)
    started_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Timing
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    paused_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Error info
    error_class: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    failed_step_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Step that caused failure (FK to workflow_execution_steps)",
    )

    # Retry
    retry_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    max_retries: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3,
    )

    # Parent execution (for sub-workflows)
    parent_execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_executions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["version_id"],
            ["workflow_versions.id"],
            name="fk_workflow_executions_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["started_by_user_id"],
            ["users.id"],
            name="fk_workflow_executions_starter",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["parent_execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_executions_parent",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "status IN "
                "('pending','running','paused','awaiting_appr"
                "oval','awaiting_task','escalated','completed"
                "','cancelled','failed')"
            ),
            name="ck_workflow_executions_status",
        ),
        CheckConstraint(
            "retry_count >= 0 AND retry_count <= max_retries",
            name="ck_workflow_executions_retry_count",
        ),
        Index("ix_workflow_executions_org_id", "organization_id"),
        Index("ix_workflow_executions_version_id", "version_id"),
        Index("ix_workflow_executions_status", "status"),
        Index("ix_workflow_executions_started_at", "started_at"),
        Index(
            "uq_workflow_executions_org_idempotency",
            "organization_id",
            "idempotency_key",
            unique=True,
            postgresql_where=sa.text("idempotency_key IS NOT NULL AND is_deleted = FALSE"),
        ),
        Index(
            "ix_workflow_executions_org_status_started", "organization_id", "status", "started_at"
        ),
        {"comment": "Workflow executions - runtime instances"},
    )

    def __repr__(self) -> str:
        return f"<WorkflowExecution id={self.id} version_id={self.version_id} status={self.status}>"


class WorkflowExecutionStep(Base):
    """History of steps executed in a workflow.

    Immutable audit trail of every node entered/exited.
    """

    __tablename__ = "workflow_execution_steps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Node reference (node_key from version)
    node_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    node_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    # Step status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="pending | running | completed | failed | skipped | cancelled",
    )

    # Input/output data
    input_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    output_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Error info
    error_class: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Timing
    entered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Retry
    attempt_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_execution_steps_execution",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "status IN ('pending','running','completed','failed','skipped','cancelled')",
            name="ck_workflow_execution_steps_status",
        ),
        CheckConstraint(
            "attempt_number >= 1",
            name="ck_workflow_execution_steps_attempt_positive",
        ),
        Index("ix_workflow_execution_steps_execution_id", "execution_id"),
        Index("ix_workflow_execution_steps_node_key", "node_key"),
        Index("ix_workflow_execution_steps_status", "status"),
        {"comment": "Workflow execution step history"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowExecutionStep id={self.id} "
            f"execution_id={self.execution_id} node="
            f"{self.node_key} status={self.status}>"
        )


# =============================================================================
# TASK MANAGEMENT
# =============================================================================


class WorkflowTask(Base):
    """Human task created by workflow execution.

    Tasks represent work items assigned to users or teams.
    Linked to their originating execution step.
    """

    __tablename__ = "workflow_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    step_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Originating execution step",
    )

    node_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Node that created this task",
    )

    # Task identification
    title: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Task type
    task_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="general",
        comment="general | approval | review | data_entry | investigation | verification",
    )

    # Priority
    priority: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="normal",
        comment="low | normal | high | urgent",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="open",
        comment=(
            "open | assigned | in_progress | waiting | blocked | completed | cancelled | overdue"
        ),
    )

    # Assignee (resolved at assignment time)
    assignee_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="unassigned",
        comment="unassigned | user | role | team | queue",
    )

    assignee_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    assignee_role: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    assignee_team: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # Due dates
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Calendar-time deadline",
    )

    business_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Business-time deadline (accounts for working hours/holidays)",
    )

    # SLA
    sla_response_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    sla_resolution_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Related financial records
    related_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="purchase_order | payment_obligation | discrepancy_finding | invoice | shipment",
    )

    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Task data (form data, collected evidence, etc.)
    task_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Completion
    completed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completion_outcome: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="approved | rejected | completed | escalated | cancelled",
    )

    completion_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Dependencies
    depends_on_task_ids: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of task IDs that must complete first",
    )

    # Parent task (for subtasks)
    parent_task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_tasks_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_tasks_execution",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["step_id"],
            ["workflow_execution_steps.id"],
            name="fk_workflow_tasks_step",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["assignee_user_id"],
            ["users.id"],
            name="fk_workflow_tasks_assignee",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["completed_by_user_id"],
            ["users.id"],
            name="fk_workflow_tasks_completer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["parent_task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_tasks_parent",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "status IN "
                "('open','assigned','in_progress','waiting','"
                "blocked','completed','cancelled','overdue')"
            ),
            name="ck_workflow_tasks_status",
        ),
        CheckConstraint(
            "priority IN ('low','normal','high','urgent')",
            name="ck_workflow_tasks_priority",
        ),
        CheckConstraint(
            "assignee_type IN ('unassigned','user','role','team','queue')",
            name="ck_workflow_tasks_assignee_type",
        ),
        Index("ix_workflow_tasks_org_id", "organization_id"),
        Index("ix_workflow_tasks_execution_id", "execution_id"),
        Index("ix_workflow_tasks_assignee_user_id", "assignee_user_id"),
        Index("ix_workflow_tasks_status", "status"),
        Index("ix_workflow_tasks_priority", "priority"),
        Index("ix_workflow_tasks_due_at", "due_at"),
        Index("ix_workflow_tasks_related_entity", "related_entity_type", "related_entity_id"),
        Index("ix_workflow_tasks_parent_id", "parent_task_id"),
        {"comment": "Workflow tasks - human work items"},
    )

    def __repr__(self) -> str:
        return f"<WorkflowTask id={self.id} title={self.title[:30]} status={self.status}>"


class WorkflowAssignment(Base):
    """Task assignment history.

    Tracks every assignment/reassignment of a task.
    """

    __tablename__ = "workflow_assignments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Assignment details
    assignment_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="direct | role | team | queue | delegation | escalation",
    )

    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    assigned_role: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    assigned_team: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # Who made the assignment
    assigned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="User who assigned (NULL for auto-assignment)",
    )

    delegation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="If assigned via delegation",
    )

    # Assignment period
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    unassigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Reason
    reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    is_current: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_assignments_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["assigned_user_id"],
            ["users.id"],
            name="fk_workflow_assignments_user",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_workflow_assignments_assigner",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["delegation_id"],
            ["workflow_delegations.id"],
            name="fk_workflow_assignments_delegation",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "assignment_type IN ('direct','role','team','queue','delegation','escalation')",
            name="ck_workflow_assignments_type",
        ),
        Index("ix_workflow_assignments_task_id", "task_id"),
        Index("ix_workflow_assignments_user_id", "assigned_user_id"),
        Index("ix_workflow_assignments_current", "is_current"),
        {"comment": "Task assignment history"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowAssignment id={self.id} task_id="
            f"{self.task_id} user_id={self.assigned_user_id}"
            f">"
        )


class WorkflowTaskComment(Base):
    """Comments on workflow tasks for collaboration.

    Internal comments, mentions, clarification requests.
    """

    __tablename__ = "workflow_task_comments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    author_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    # Mentioned users (for notifications)
    mentioned_user_ids: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Comment type
    comment_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="comment",
        comment="comment | note | clarification_request | system",
    )

    is_internal: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
        comment="Internal comments not visible to requesters",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_task_comments_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["author_user_id"],
            ["users.id"],
            name="fk_workflow_task_comments_author",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "comment_type IN ('comment','note','clarification_request','system')",
            name="ck_workflow_task_comments_type",
        ),
        Index("ix_workflow_task_comments_task_id", "task_id"),
        Index("ix_workflow_task_comments_author_id", "author_user_id"),
        {"comment": "Workflow task comments - collaboration"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowTaskComment id={self.id} task_id="
            f"{self.task_id} author={self.author_user_id}>"
        )


class WorkflowTaskEvidence(Base):
    """Evidence attached to workflow tasks.

    Documents, screenshots, files supporting task completion.
    """

    __tablename__ = "workflow_task_evidence"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source document in DocumentHub
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Evidence metadata
    evidence_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="document | screenshot | file | link | note",
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # File info (if not from DocumentHub)
    file_name: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    file_size_bytes: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    mime_type: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    checksum_sha256: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Storage reference
    storage_key: Mapped[str | None] = mapped_column(
        String(1024),
        nullable=True,
    )

    storage_bucket: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    # Uploaded by
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_task_evidence_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_workflow_task_evidence_document",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["uploaded_by_user_id"],
            ["users.id"],
            name="fk_workflow_task_evidence_uploader",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "evidence_type IN ('document','screenshot','file','link','note')",
            name="ck_workflow_task_evidence_type",
        ),
        Index("ix_workflow_task_evidence_task_id", "task_id"),
        Index("ix_workflow_task_evidence_document_id", "document_id"),
        {"comment": "Workflow task evidence - supporting documents"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowTaskEvidence id={self.id} task_id={self.task_id} type={self.evidence_type}>"
        )


# =============================================================================
# APPROVAL ENGINE
# =============================================================================


class ApprovalRequest(Base):
    """Approval request within a workflow.

    Supports multiple approval strategies: first_valid, all_required, majority, quorum, designated.
    """

    __tablename__ = "approval_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    node_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # Approval stage (for multi-level)
    stage: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    # Strategy
    strategy: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="all_required",
        comment="first_valid | all_required | majority | quorum | designated",
    )

    # Required approvers (for designated/quorum)
    required_approver_user_ids: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Specific user IDs required to approve (for designated strategy)",
    )

    required_approver_roles: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Roles required to approve",
    )

    # Quorum settings
    quorum_count: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Minimum approvals needed (for quorum strategy)",
    )

    # All eligible approvers (resolved at creation)
    eligible_approver_user_ids: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="All user IDs eligible to approve this request",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment=(
            "pending | in_progress | approved | rejected | changes_requested | cancelled | expired"
        ),
    )

    # Request context
    title: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Financial context
    amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Related entity
    related_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Request data
    request_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Deadline
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Resolution
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    final_decision: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="approved | rejected | changes_requested",
    )

    # Escalation
    escalated: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    escalated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_approval_requests_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_approval_requests_execution",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_approval_requests_task",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["decided_by_user_id"],
            ["users.id"],
            name="fk_approval_requests_decider",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "strategy IN ('first_valid','all_required','majority','quorum','designated')",
            name="ck_approval_requests_strategy",
        ),
        CheckConstraint(
            (
                "status IN "
                "('pending','in_progress','approved','rejecte"
                "d','changes_requested','cancelled','expired'"
                ")"
            ),
            name="ck_approval_requests_status",
        ),
        CheckConstraint(
            "stage >= 1",
            name="ck_approval_requests_stage_positive",
        ),
        CheckConstraint(
            "quorum_count IS NULL OR quorum_count >= 1",
            name="ck_approval_requests_quorum_positive",
        ),
        Index("ix_approval_requests_org_id", "organization_id"),
        Index("ix_approval_requests_execution_id", "execution_id"),
        Index("ix_approval_requests_task_id", "task_id"),
        Index("ix_approval_requests_status", "status"),
        Index("ix_approval_requests_due_at", "due_at"),
        {"comment": "Approval requests - multi-level approval workflows"},
    )

    def __repr__(self) -> str:
        return (
            f"<ApprovalRequest id={self.id} execution_id="
            f"{self.execution_id} stage={self.stage} status="
            f"{self.status}>"
        )


class ApprovalDecision(Base):
    """Individual approval decision by a user.

    Each decision is recorded separately for audit trail.
    """

    __tablename__ = "approval_decisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Decision maker
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Decision
    decision: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="approve | reject | request_changes",
    )

    reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Required for reject and request_changes",
    )

    # Delegation context
    delegation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="If decided on behalf of another user",
    )

    acted_on_behalf_of_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Original approver if delegated",
    )

    # Decision timestamp
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    # Additional data
    decision_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["request_id"],
            ["approval_requests.id"],
            name="fk_approval_decisions_request",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_approval_decisions_user",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["delegation_id"],
            ["workflow_delegations.id"],
            name="fk_approval_decisions_delegation",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["acted_on_behalf_of_user_id"],
            ["users.id"],
            name="fk_approval_decisions_on_behalf",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "decision IN ('approve','reject','request_changes')",
            name="ck_approval_decisions_decision",
        ),
        # Prevent duplicate decisions from same user on same request
        UniqueConstraint(
            "request_id",
            "user_id",
            name="uq_approval_decisions_request_user",
        ),
        Index("ix_approval_decisions_request_id", "request_id"),
        Index("ix_approval_decisions_user_id", "user_id"),
        Index("ix_approval_decisions_decision", "decision"),
        {"comment": "Approval decisions - individual votes"},
    )

    def __repr__(self) -> str:
        return (
            f"<ApprovalDecision id={self.id} request_id="
            f"{self.request_id} user_id={self.user_id} "
            f"decision={self.decision}>"
        )


# =============================================================================
# DELEGATION & ESCALATION
# =============================================================================


class WorkflowDelegation(Base):
    """Temporary delegation of approval/task authority.

    Time-bounded, scope-limited, revocable, audited.
    """

    __tablename__ = "workflow_delegations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Delegator (original authority holder)
    delegator_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Delegate (temporary substitute)
    delegate_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Scope of delegation
    scope: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=dict,
        comment=(
            "Scope definition: workflow_definition_ids, "
            "task_types, approval_stages, max_amount, "
            "etc."
        ),
    )

    # Time bounds
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        comment="active | expired | revoked",
    )

    # Revocation
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    revocation_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Created by (could be delegator or admin)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_delegations_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["delegator_user_id"],
            ["users.id"],
            name="fk_workflow_delegations_delegator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["delegate_user_id"],
            ["users.id"],
            name="fk_workflow_delegations_delegate",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_workflow_delegations_revoker",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_workflow_delegations_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('active','expired','revoked')",
            name="ck_workflow_delegations_status",
        ),
        CheckConstraint(
            "delegator_user_id != delegate_user_id",
            name="ck_workflow_delegations_no_self",
        ),
        CheckConstraint(
            "starts_at < ends_at",
            name="ck_workflow_delegations_time_bounds",
        ),
        Index("ix_workflow_delegations_org_id", "organization_id"),
        Index("ix_workflow_delegations_delegator_id", "delegator_user_id"),
        Index("ix_workflow_delegations_delegate_id", "delegate_user_id"),
        Index("ix_workflow_delegations_status", "status"),
        Index("ix_workflow_delegations_time_range", "starts_at", "ends_at"),
        {"comment": "Workflow delegations - temporary authority substitution"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowDelegation id={self.id} delegator="
            f"{self.delegator_user_id} delegate="
            f"{self.delegate_user_id} status={self.status}>"
        )


class WorkflowEscalation(Base):
    """Escalation event for overdue/critical workflow items.

    Tracks automated and manual escalations.
    """

    __tablename__ = "workflow_escalations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approval_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Escalation trigger
    trigger_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "deadline_breach | high_priority | high_value "
            "| critical_discrepancy | inactivity | "
            "execution_failure"
        ),
    )

    # Who/what was escalated to
    escalated_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    escalated_to_role: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Action taken
    action_taken: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "notified_supervisor | reassigned | "
            "priority_increased | additional_review | "
            "management_escalation"
        ),
    )

    # Details
    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Resolution
    resolved: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    resolution_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_escalations_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_escalations_execution",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_escalations_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["approval_request_id"],
            ["approval_requests.id"],
            name="fk_workflow_escalations_approval",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["escalated_to_user_id"],
            ["users.id"],
            name="fk_workflow_escalations_escalated_to",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_workflow_escalations_resolver",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "trigger_type IN "
                "('deadline_breach','high_priority','high_val"
                "ue','critical_discrepancy','inactivity','exe"
                "cution_failure')"
            ),
            name="ck_workflow_escalations_trigger",
        ),
        CheckConstraint(
            (
                "action_taken IN "
                "('notified_supervisor','reassigned','priorit"
                "y_increased','additional_review','management"
                "_escalation')"
            ),
            name="ck_workflow_escalations_action",
        ),
        Index("ix_workflow_escalations_org_id", "organization_id"),
        Index("ix_workflow_escalations_execution_id", "execution_id"),
        Index("ix_workflow_escalations_task_id", "task_id"),
        Index("ix_workflow_escalations_approval_id", "approval_request_id"),
        Index("ix_workflow_escalations_trigger", "trigger_type"),
        Index("ix_workflow_escalations_resolved", "resolved"),
        Index("ix_workflow_escalations_created_at", "created_at"),
        {"comment": "Workflow escalations - SLA breach and priority escalation tracking"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowEscalation id={self.id} trigger="
            f"{self.trigger_type} action={self.action_taken}"
            f">"
        )


class WorkflowDeadline(Base):
    """SLA deadline tracking for workflow items.

    Supports both calendar-time and business-time deadlines.
    """

    __tablename__ = "workflow_deadlines"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approval_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Deadline type
    deadline_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="task_due | approval_due | sla_response | sla_resolution | workflow_timeout",
    )

    # Deadline timestamp (calendar time)
    deadline_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Business time deadline (accounts for working hours/holidays)
    business_deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Timezone for business hours calculation
    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="UTC",
    )

    # Business hours config reference
    business_hours_config_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Reference to organization business hours config",
    )

    # Status
    is_breached: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    breached_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Pause/resume for SLA
    paused_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    paused_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    total_paused_duration_seconds: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_deadlines_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_deadlines_execution",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_deadlines_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["approval_request_id"],
            ["approval_requests.id"],
            name="fk_workflow_deadlines_approval",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "deadline_type IN "
                "('task_due','approval_due','sla_response','s"
                "la_resolution','workflow_timeout')"
            ),
            name="ck_workflow_deadlines_type",
        ),
        Index("ix_workflow_deadlines_org_id", "organization_id"),
        Index("ix_workflow_deadlines_execution_id", "execution_id"),
        Index("ix_workflow_deadlines_task_id", "task_id"),
        Index("ix_workflow_deadlines_approval_id", "approval_request_id"),
        Index("ix_workflow_deadlines_deadline_at", "deadline_at"),
        Index("ix_workflow_deadlines_breached", "is_breached"),
        {"comment": "Workflow deadlines - SLA tracking"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowDeadline id={self.id} type="
            f"{self.deadline_type} deadline="
            f"{self.deadline_at} breached={self.is_breached}"
            f">"
        )


class WorkflowReminder(Base):
    """Scheduled reminders for workflow items.

    Idempotent, deduplicated reminder scheduling.
    """

    __tablename__ = "workflow_reminders"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approval_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Reminder type
    reminder_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="upcoming_deadline | overdue | approval_pending | escalation_warning",
    )

    # Recipient
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Scheduled time
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Idempotency key (prevents duplicate reminders)
    idempotency_key: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="scheduled",
        comment="scheduled | sent | suppressed | cancelled",
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Suppression
    suppressed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    suppression_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_reminders_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_reminders_execution",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_reminders_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["approval_request_id"],
            ["approval_requests.id"],
            name="fk_workflow_reminders_approval",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_workflow_reminders_user",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "reminder_type IN "
                "('upcoming_deadline','overdue','approval_pen"
                "ding','escalation_warning')"
            ),
            name="ck_workflow_reminders_type",
        ),
        CheckConstraint(
            "status IN ('scheduled','sent','suppressed','cancelled')",
            name="ck_workflow_reminders_status",
        ),
        UniqueConstraint(
            "idempotency_key",
            name="uq_workflow_reminders_idempotency",
        ),
        Index("ix_workflow_reminders_org_id", "organization_id"),
        Index("ix_workflow_reminders_scheduled_at", "scheduled_at"),
        Index("ix_workflow_reminders_status", "status"),
        Index("ix_workflow_reminders_user_id", "user_id"),
        {"comment": "Workflow reminders - scheduled notifications"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowReminder id={self.id} type="
            f"{self.reminder_type} scheduled="
            f"{self.scheduled_at} status={self.status}>"
        )


# =============================================================================
# EVENTS & AUDIT
# =============================================================================


class WorkflowEvent(Base):
    """Event log for workflow execution.

    Used for event-driven triggers, replay, and debugging.
    Supports idempotent processing via idempotency_key.
    """

    __tablename__ = "workflow_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Event classification
    event_type: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment=(
            "execution_started | execution_completed | "
            "execution_failed | step_entered | "
            "step_completed | step_failed | task_created "
            "| task_assigned | task_completed | "
            "approval_requested | approval_decided | "
            "escalation_triggered | delegation_granted | "
            "delegation_revoked"
        ),
    )

    # Event payload
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=dict,
    )

    # Correlation for tracing
    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    # Idempotency key (for exactly-once processing)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
    )

    # Source
    source: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="workflowflow",
        comment="workflowflow | purchaseverify | paymatch | discrepancyiq | truthocr | external",
    )

    # Processing status
    processed: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    processing_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_events_execution",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "event_type IN "
                "('execution_started','execution_completed','"
                "execution_failed','step_entered','step_compl"
                "eted','step_failed','task_created','task_ass"
                "igned','task_completed','approval_requested'"
                ",'approval_decided','escalation_triggered','"
                "delegation_granted','delegation_revoked')"
            ),
            name="ck_workflow_events_type",
        ),
        Index("ix_workflow_events_org_id", "organization_id"),
        Index("ix_workflow_events_execution_id", "execution_id"),
        Index("ix_workflow_events_event_type", "event_type"),
        Index("ix_workflow_events_idempotency_key", "idempotency_key"),
        Index("ix_workflow_events_processed", "processed"),
        Index("ix_workflow_events_occurred_at", "occurred_at"),
        {"comment": "Workflow events - event log for triggers and audit"},
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowEvent id={self.id} type={self.event_type} execution_id={self.execution_id}>"
        )


class WorkflowAuditEvent(Base):
    """Immutable audit trail for workflow operations.

    Records all important administrative and execution actions.
    """

    __tablename__ = "workflow_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approval_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    definition_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Actor
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Action
    action: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment=(
            "definition_created | definition_updated | "
            "definition_published | definition_activated "
            "| definition_paused | definition_archived | "
            "execution_started | execution_paused | "
            "execution_resumed | execution_cancelled | "
            "execution_completed | execution_failed | "
            "step_entered | step_completed | step_failed "
            "| task_created | task_assigned | "
            "task_reassigned | task_completed | "
            "task_cancelled | approval_requested | "
            "approval_decided | approval_escalated | "
            "delegation_created | delegation_revoked | "
            "escalation_triggered | escalation_resolved"
        ),
    )

    # Outcome
    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
    )

    # Details
    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Correlation
    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    # Reason code (safe, structured)
    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_workflow_audit_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["workflow_executions.id"],
            name="fk_workflow_audit_events_execution",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["task_id"],
            ["workflow_tasks.id"],
            name="fk_workflow_audit_events_task",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["approval_request_id"],
            ["approval_requests.id"],
            name="fk_workflow_audit_events_approval",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["definition_id"],
            ["workflow_definitions.id"],
            name="fk_workflow_audit_events_definition",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["version_id"],
            ["workflow_versions.id"],
            name="fk_workflow_audit_events_version",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_workflow_audit_events_actor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_workflow_audit_outcome",
        ),
        Index("ix_workflow_audit_events_org_id", "organization_id"),
        Index("ix_workflow_audit_events_execution_id", "execution_id"),
        Index("ix_workflow_audit_events_action", "action"),
        Index("ix_workflow_audit_events_actor_id", "actor_user_id"),
        Index("ix_workflow_audit_events_occurred_at", "occurred_at"),
        {"comment": "Workflow audit events - immutable audit trail"},
    )

    def __repr__(self) -> str:
        return f"<WorkflowAuditEvent id={self.id} action={self.action} outcome={self.outcome}>"

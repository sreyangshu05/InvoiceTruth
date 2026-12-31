"""WorkflowFlow - Business Workflow Automation Engine.

M08 — WorkflowFlow
Phase 13: Approval, Investigation Tasks, Escalations & Business Process Automation

Provides a secure, configurable, scalable and auditable business workflow automation engine.
"""

from __future__ import annotations

from invoicetruth.workflowflow.api import workflowflow_router
from invoicetruth.workflowflow.domain.models import (
    ApprovalDecision,
    # Approval Engine
    ApprovalRequest,
    WorkflowAssignment,
    WorkflowAuditEvent,
    WorkflowCondition,
    WorkflowDeadline,
    # Workflow Definition & Versioning
    WorkflowDefinition,
    # Delegation & Escalation
    WorkflowDelegation,
    WorkflowEscalation,
    # Events & Audit
    WorkflowEvent,
    # Workflow Execution
    WorkflowExecution,
    WorkflowExecutionStep,
    WorkflowNode,
    WorkflowReminder,
    # Task Management
    WorkflowTask,
    WorkflowTaskComment,
    WorkflowTaskEvidence,
    WorkflowTransition,
    WorkflowTrigger,
    WorkflowVersion,
)

__all__ = [
    # API Router
    "workflowflow_router",
    # Domain Models
    "WorkflowDefinition",
    "WorkflowVersion",
    "WorkflowNode",
    "WorkflowTransition",
    "WorkflowCondition",
    "WorkflowTrigger",
    "WorkflowExecution",
    "WorkflowExecutionStep",
    "WorkflowTask",
    "WorkflowAssignment",
    "WorkflowTaskComment",
    "WorkflowTaskEvidence",
    "ApprovalRequest",
    "ApprovalDecision",
    "WorkflowDelegation",
    "WorkflowEscalation",
    "WorkflowDeadline",
    "WorkflowReminder",
    "WorkflowEvent",
    "WorkflowAuditEvent",
]

"""WorkflowFlow repository layer."""

from __future__ import annotations

from invoicetruth.workflowflow.repository.approvals import (
    ApprovalDecisionRepository,
    ApprovalRequestRepository,
)
from invoicetruth.workflowflow.repository.definitions import (
    WorkflowConditionRepository,
    WorkflowDefinitionRepository,
    WorkflowNodeRepository,
    WorkflowTransitionRepository,
    WorkflowTriggerRepository,
    WorkflowVersionRepository,
)
from invoicetruth.workflowflow.repository.delegations import (
    WorkflowDeadlineRepository,
    WorkflowDelegationRepository,
    WorkflowEscalationRepository,
    WorkflowReminderRepository,
)
from invoicetruth.workflowflow.repository.events import (
    WorkflowAuditEventRepository,
    WorkflowEventRepository,
)
from invoicetruth.workflowflow.repository.executions import (
    WorkflowExecutionRepository,
    WorkflowExecutionStepRepository,
)
from invoicetruth.workflowflow.repository.tasks import (
    WorkflowAssignmentRepository,
    WorkflowTaskCommentRepository,
    WorkflowTaskEvidenceRepository,
    WorkflowTaskRepository,
)

__all__ = [
    # Definitions
    "WorkflowDefinitionRepository",
    "WorkflowVersionRepository",
    "WorkflowNodeRepository",
    "WorkflowTransitionRepository",
    "WorkflowConditionRepository",
    "WorkflowTriggerRepository",
    # Executions
    "WorkflowExecutionRepository",
    "WorkflowExecutionStepRepository",
    # Tasks
    "WorkflowTaskRepository",
    "WorkflowAssignmentRepository",
    "WorkflowTaskCommentRepository",
    "WorkflowTaskEvidenceRepository",
    # Approvals
    "ApprovalRequestRepository",
    "ApprovalDecisionRepository",
    # Delegations & Escalations
    "WorkflowDelegationRepository",
    "WorkflowEscalationRepository",
    "WorkflowDeadlineRepository",
    "WorkflowReminderRepository",
    # Events & Audit
    "WorkflowEventRepository",
    "WorkflowAuditEventRepository",
]

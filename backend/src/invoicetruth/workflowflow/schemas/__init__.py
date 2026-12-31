"""WorkflowFlow Pydantic schemas."""

from __future__ import annotations

from invoicetruth.workflowflow.schemas.approvals import (
    ApprovalDecisionCreate,
    ApprovalDecisionResponse,
    ApprovalHistoryResponse,
    ApprovalRequestResponse,
)
from invoicetruth.workflowflow.schemas.dashboard import (
    ActiveWorkflowResponse,
    DashboardOverviewResponse,
    EscalatedCaseResponse,
    OverdueTaskResponse,
    PendingApprovalResponse,
    TeamWorkloadResponse,
)
from invoicetruth.workflowflow.schemas.definitions import (
    WorkflowDefinitionClone,
    WorkflowDefinitionCreate,
    WorkflowDefinitionResponse,
    WorkflowDefinitionUpdate,
    WorkflowVersionPublish,
    WorkflowVersionResponse,
)
from invoicetruth.workflowflow.schemas.delegations import (
    WorkflowDelegationCreate,
    WorkflowDelegationResponse,
    WorkflowDelegationUpdate,
)
from invoicetruth.workflowflow.schemas.designer import (
    WorkflowConditionCreate,
    WorkflowConditionResponse,
    WorkflowConditionUpdate,
    WorkflowGraphResponse,
    WorkflowNodeCreate,
    WorkflowNodeResponse,
    WorkflowNodeUpdate,
    WorkflowTransitionCreate,
    WorkflowTransitionResponse,
    WorkflowTransitionUpdate,
    WorkflowValidationRequest,
    WorkflowValidationResponse,
)
from invoicetruth.workflowflow.schemas.executions import (
    WorkflowExecutionCreate,
    WorkflowExecutionResponse,
    WorkflowExecutionStepResponse,
    WorkflowExecutionTimelineResponse,
)
from invoicetruth.workflowflow.schemas.tasks import (
    WorkflowAssignmentResponse,
    WorkflowTaskCommentCreate,
    WorkflowTaskCommentResponse,
    WorkflowTaskComplete,
    WorkflowTaskCreate,
    WorkflowTaskEvidenceCreate,
    WorkflowTaskEvidenceResponse,
    WorkflowTaskResponse,
    WorkflowTaskUpdate,
)
from invoicetruth.workflowflow.schemas.triggers import (
    WorkflowTriggerCreate,
    WorkflowTriggerResponse,
    WorkflowTriggerUpdate,
)

__all__ = [
    # Definitions
    "WorkflowDefinitionCreate",
    "WorkflowDefinitionUpdate",
    "WorkflowDefinitionResponse",
    "WorkflowVersionResponse",
    "WorkflowVersionPublish",
    "WorkflowDefinitionClone",
    # Designer
    "WorkflowNodeCreate",
    "WorkflowNodeUpdate",
    "WorkflowNodeResponse",
    "WorkflowTransitionCreate",
    "WorkflowTransitionUpdate",
    "WorkflowTransitionResponse",
    "WorkflowConditionCreate",
    "WorkflowConditionUpdate",
    "WorkflowConditionResponse",
    "WorkflowGraphResponse",
    "WorkflowValidationRequest",
    "WorkflowValidationResponse",
    # Triggers
    "WorkflowTriggerCreate",
    "WorkflowTriggerUpdate",
    "WorkflowTriggerResponse",
    # Executions
    "WorkflowExecutionCreate",
    "WorkflowExecutionResponse",
    "WorkflowExecutionStepResponse",
    "WorkflowExecutionTimelineResponse",
    # Tasks
    "WorkflowTaskCreate",
    "WorkflowTaskUpdate",
    "WorkflowTaskResponse",
    "WorkflowTaskComplete",
    "WorkflowAssignmentResponse",
    "WorkflowTaskCommentCreate",
    "WorkflowTaskCommentResponse",
    "WorkflowTaskEvidenceCreate",
    "WorkflowTaskEvidenceResponse",
    # Approvals
    "ApprovalRequestResponse",
    "ApprovalDecisionCreate",
    "ApprovalDecisionResponse",
    "ApprovalHistoryResponse",
    # Delegations
    "WorkflowDelegationCreate",
    "WorkflowDelegationUpdate",
    "WorkflowDelegationResponse",
    # Dashboard
    "DashboardOverviewResponse",
    "ActiveWorkflowResponse",
    "PendingApprovalResponse",
    "OverdueTaskResponse",
    "EscalatedCaseResponse",
    "TeamWorkloadResponse",
]

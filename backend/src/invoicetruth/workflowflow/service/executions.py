"""WorkflowFlow Execution service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.workflowflow.domain.models import (
    WorkflowExecution,
    WorkflowExecutionStep,
    WorkflowVersion,
)
from invoicetruth.workflowflow.repository.definitions import (
    WorkflowNodeRepository,
    WorkflowTransitionRepository,
    WorkflowVersionRepository,
)
from invoicetruth.workflowflow.repository.executions import (
    WorkflowExecutionRepository,
    WorkflowExecutionStepRepository,
)
from invoicetruth.workflowflow.service.approvals import ApprovalService
from invoicetruth.workflowflow.service.events import EventService
from invoicetruth.workflowflow.service.tasks import TaskService


class ExecutionService:
    """Service for workflow execution lifecycle."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowExecutionRepository(session)
        self._step_repo = WorkflowExecutionStepRepository(session)
        self._version_repo = WorkflowVersionRepository(session)
        self._node_repo = WorkflowNodeRepository(session)
        self._transition_repo = WorkflowTransitionRepository(session)
        self._auth = AuthorizationService(session)
        self._task_service = TaskService(session)
        self._approval_service = ApprovalService(session)
        self._event_service = EventService(session)

    def start_execution(
        self,
        organization_id: UUID,
        version_id: UUID,
        user_id: UUID | None,
        context: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
        trigger_event_id: UUID | None = None,
        trigger_source: str | None = None,
    ) -> WorkflowExecution:
        # Check permissions for manual starts
        if user_id and not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.execute",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot start workflow executions",
            )

        # Get version
        version = self._version_repo.get_by_id(version_id)
        if not version:
            raise AppError(
                status=404,
                code="version_not_found",
                title="Version not found",
                detail="Workflow version not found",
            )

        if version.status != "active":
            raise AppError(
                status=409,
                code="version_not_active",
                title="Version not active",
                detail="Only active versions can be executed",
            )

        # Check definition belongs to organization
        from invoicetruth.workflowflow.repository.definitions import WorkflowDefinitionRepository

        def_repo = WorkflowDefinitionRepository(self._session)
        definition = def_repo.get_by_id(organization_id, version.definition_id)
        if not definition:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Workflow definition not found",
            )

        # Check idempotency
        if idempotency_key:
            existing = self._repo.get_by_idempotency_key(organization_id, idempotency_key)
            if existing:
                return existing

        # Create execution
        execution = WorkflowExecution(
            organization_id=organization_id,
            version_id=version_id,
            version_snapshot=version.definition_snapshot,
            status="pending",
            current_node_ids=[],
            context=context or {},
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            trigger_event_id=trigger_event_id,
            trigger_source=trigger_source,
            started_by_user_id=user_id,
            max_retries=3,
        )
        execution = self._repo.create(execution)

        # Start execution asynchronously (would be a job in production)
        self._execute_workflow(execution, version)

        return execution

    def _execute_workflow(self, execution: WorkflowExecution, version: WorkflowVersion) -> None:
        """Execute workflow from start nodes."""
        execution.status = "running"
        execution.started_at = datetime.now(UTC)
        self._repo.update(execution)

        # Find start nodes from snapshot
        start_node_keys = self._get_start_nodes(version.definition_snapshot)

        if not start_node_keys:
            execution.status = "failed"
            execution.error_class = "NoStartNode"
            execution.error_message = "Workflow has no start node"
            self._repo.update(execution)
            return

        # Enter start nodes
        for node_key in start_node_keys:
            self._enter_node(execution, node_key, version.definition_snapshot)

        self._repo.update(execution)
        self._event_service.publish_event(
            organization_id=execution.organization_id,
            execution_id=execution.id,
            event_type="execution_started",
            payload={"version_id": str(version.id), "started_nodes": start_node_keys},
            correlation_id=execution.correlation_id or str(uuid4()),
        )

    def _get_start_nodes(self, snapshot: dict[str, Any]) -> list[str]:
        """Extract start node keys from workflow snapshot."""
        nodes = snapshot.get("nodes", [])
        return [
            n["node_key"]
            for n in nodes
            if n.get("node_type") == "start" and n.get("is_active", True)
        ]

    def _enter_node(
        self, execution: WorkflowExecution, node_key: str, snapshot: dict[str, Any]
    ) -> None:
        """Enter a workflow node and execute its logic."""
        # Find node in snapshot
        node_data = next((n for n in snapshot.get("nodes", []) if n["node_key"] == node_key), None)
        if not node_data:
            return

        # Create execution step
        step = WorkflowExecutionStep(
            execution_id=execution.id,
            node_key=node_key,
            node_type=node_data["node_type"],
            status="running",
            entered_at=datetime.now(UTC),
            started_at=datetime.now(UTC),
            input_data=execution.context.get(node_key),
        )
        step = self._step_repo.create(step)

        # Update execution current nodes
        current = set(execution.current_node_ids or [])
        current.add(node_key)
        execution.current_node_ids = list(current)
        self._repo.update(execution)

        # Execute node logic based on type
        node_type = node_data["node_type"]
        try:
            if node_type == "task":
                self._execute_task_node(execution, node_data, step)
            elif node_type == "approval":
                self._execute_approval_node(execution, node_data, step)
            elif node_type == "condition":
                self._execute_condition_node(execution, node_data, step, snapshot)
            elif node_type == "branch":
                self._execute_branch_node(execution, node_data, step, snapshot)
            elif node_type == "delay":
                self._execute_delay_node(execution, node_data, step)
            elif node_type == "notification":
                self._execute_notification_node(execution, node_data, step)
            elif node_type == "escalation":
                self._execute_escalation_node(execution, node_data, step)
            elif node_type == "human_review":
                self._execute_human_review_node(execution, node_data, step)
            elif node_type == "end":
                self._execute_end_node(execution, node_data, step)
            # start node just passes through

            step.status = "completed"
            step.completed_at = datetime.now(UTC)
        except Exception as e:
            step.status = "failed"
            step.error_class = type(e).__name__
            step.error_message = str(e)
            execution.status = "failed"
            execution.error_class = type(e).__name__
            execution.error_message = str(e)
            execution.failed_step_id = step.id

        self._step_repo.update(step)
        self._repo.update(execution)

        # Process transitions if completed successfully
        if step.status == "completed":
            self._process_transitions(execution, node_key, step.output_data or {}, snapshot)

    def _execute_task_node(
        self, execution: WorkflowExecution, node_data: dict[str, Any], step: WorkflowExecutionStep
    ) -> None:
        """Execute a task node - creates a human task."""
        config = node_data.get("config", {})

        task = self._task_service.create_task_from_node(
            execution=execution,
            node_key=node_data["node_key"],
            step_id=step.id,
            title=config.get("title", node_data["name"]),
            description=config.get("description"),
            task_type=config.get("task_type", "general"),
            priority=config.get("priority", "normal"),
            assignee_type=config.get("assignee_type", "role"),
            assignee_role=config.get("assignee_role"),
            assignee_team=config.get("assignee_team"),
            due_at=config.get("due_at"),
            business_due_at=config.get("business_due_at"),
            related_entity_type=config.get("related_entity_type"),
            related_entity_id=config.get("related_entity_id"),
            task_data=config.get("task_data"),
            depends_on_task_ids=config.get("depends_on_task_ids"),
        )

        # If task is assigned, workflow waits for task completion
        if task.assignee_user_id:
            execution.status = "awaiting_task"
        else:
            # Unassigned - goes to queue
            execution.status = "awaiting_task"

        step.output_data = {"task_id": str(task.id)}

    def _execute_approval_node(
        self, execution: WorkflowExecution, node_data: dict[str, Any], step: WorkflowExecutionStep
    ) -> None:
        """Execute an approval node - creates approval request."""
        config = node_data.get("config", {})

        approval = self._approval_service.create_approval_from_node(
            execution=execution,
            node_key=node_data["node_key"],
            step_id=step.id,
            title=config.get("title", node_data["name"]),
            description=config.get("description"),
            stage=config.get("stage", 1),
            strategy=config.get("strategy", "all_required"),
            required_approver_user_ids=config.get("required_approver_user_ids"),
            required_approver_roles=config.get("required_approver_roles"),
            quorum_count=config.get("quorum_count"),
            amount=config.get("amount"),
            currency=config.get("currency"),
            related_entity_type=config.get("related_entity_type"),
            related_entity_id=config.get("related_entity_id"),
            due_at=config.get("due_at"),
        )

        execution.status = "awaiting_approval"
        step.output_data = {"approval_request_id": str(approval.id)}

    def _execute_condition_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Execute a condition node - evaluates and determines next path."""
        config = node_data.get("config", {})
        condition_id = config.get("condition_id")

        if not condition_id:
            # Inline condition in config
            expression = config.get("expression", {})
        else:
            # Referenced condition - would load from DB
            expression = {}

        # Evaluate condition against execution context
        result = self._evaluate_condition(expression, execution.context)

        step.output_data = {"condition_result": result}

        # Store result for transition evaluation
        execution.context[f"condition_{node_data['node_key']}"] = result

    def _execute_branch_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Execute a branch node - parallel or exclusive split."""
        config = node_data.get("config", {})
        branch_type = config.get("branch_type", "parallel")  # parallel | exclusive

        step.output_data = {"branch_type": branch_type}
        # Transitions will handle the branching

    def _execute_delay_node(
        self, execution: WorkflowExecution, node_data: dict[str, Any], step: WorkflowExecutionStep
    ) -> None:
        """Execute a delay node - schedules continuation."""
        config = node_data.get("config", {})
        duration_seconds = config.get("duration_seconds", 0)
        business_hours = config.get("business_hours", False)

        # In production, this would schedule a job to continue after delay
        # For now, we'll complete immediately with a note
        step.output_data = {
            "delayed": True,
            "duration_seconds": duration_seconds,
            "business_hours": business_hours,
            "resume_after": datetime.now(UTC).isoformat(),  # Would be calculated
        }

        # Would schedule a background job to resume

    def _execute_notification_node(
        self, execution: WorkflowExecution, node_data: dict[str, Any], step: WorkflowExecutionStep
    ) -> None:
        """Execute a notification node - sends notification."""
        config = node_data.get("config", {})
        # Would integrate with notification service
        step.output_data = {"notified": True, "recipients": config.get("recipients", [])}

    def _execute_escalation_node(
        self, execution: WorkflowExecution, node_data: dict[str, Any], step: WorkflowExecutionStep
    ) -> None:
        """Execute an escalation node - triggers escalation."""
        config = node_data.get("config", {})
        # Would create escalation record
        step.output_data = {
            "escalated": True,
            "action": config.get("action", "notified_supervisor"),
        }

    def _execute_human_review_node(
        self, execution: WorkflowExecution, node_data: dict[str, Any], step: WorkflowExecutionStep
    ) -> None:
        """Execute a human review node - creates review task."""
        # Similar to task node but with review-specific config
        self._execute_task_node(execution, node_data, step)

    def _execute_end_node(
        self, execution: WorkflowExecution, node_data: dict[str, Any], step: WorkflowExecutionStep
    ) -> None:
        """Execute an end node - completes workflow."""
        # Check if all parallel branches have completed
        active_nodes = set(execution.current_node_ids or [])
        active_nodes.discard(node_data["node_key"])

        if not active_nodes:
            execution.status = "completed"
            execution.completed_at = datetime.now(UTC)
            execution.current_node_ids = []

        step.output_data = {"workflow_completed": execution.status == "completed"}

    def _process_transitions(
        self,
        execution: WorkflowExecution,
        from_node_key: str,
        output_data: dict[str, Any],
        snapshot: dict[str, Any],
    ) -> None:
        """Process outgoing transitions from a completed node."""
        transitions = snapshot.get("transitions", [])
        node_transitions = [t for t in transitions if t["from_node_id"] == from_node_key]

        # Sort by priority (higher first)
        node_transitions.sort(key=lambda t: t.get("priority", 0), reverse=True)

        for transition in node_transitions:
            condition_id = transition.get("condition_id")
            is_default = transition.get("is_default", False)

            # Evaluate condition if present
            should_transition = True
            if condition_id:
                # Find condition in snapshot
                condition = next(
                    (c for c in snapshot.get("conditions", []) if c["id"] == condition_id), None
                )
                if condition:
                    should_transition = self._evaluate_condition(
                        condition["expression"], execution.context
                    )

            if should_transition or (
                is_default
                and not any(
                    self._evaluate_condition(
                        next(
                            (
                                c["expression"]
                                for c in snapshot.get("conditions", [])
                                if c["id"] == t.get("condition_id")
                            ),
                            {},
                        ),
                        execution.context,
                    )
                    for t in node_transitions
                    if t.get("condition_id")
                )
            ):
                to_node_key = transition["to_node_id"]
                # Find target node key from snapshot
                target_node = next(
                    (n for n in snapshot.get("nodes", []) if n["id"] == to_node_key), None
                )
                if target_node:
                    self._enter_node(execution, target_node["node_key"], snapshot)

    def _evaluate_condition(self, expression: dict[str, Any], context: dict[str, Any]) -> bool:
        """Evaluate a condition expression against context."""
        if not expression:
            return True

        def get_value(path: str) -> Any:
            """Get value from context using dot notation."""
            parts = path.split(".")
            value = context
            for part in parts:
                if isinstance(value, dict):
                    value = value.get(part)
                else:
                    return None
            return value

        def eval_node(node: Any) -> bool:
            if isinstance(node, dict):
                for op, value in node.items():
                    if op == "and":
                        return all(eval_node(v) for v in value)
                    elif op == "or":
                        return any(eval_node(v) for v in value)
                    elif op == "not":
                        return not eval_node(value)
                    else:
                        # Comparison operator
                        if not isinstance(value, dict) or "field" not in value:
                            return False
                        field_path = value["field"]
                        compare_value = value.get("value")
                        actual_value = get_value(field_path)

                        if op == "=":
                            return actual_value == compare_value
                        elif op == "!=":
                            return actual_value != compare_value
                        elif op == ">":
                            return (actual_value or 0) > (compare_value or 0)
                        elif op == ">=":
                            return (actual_value or 0) >= (compare_value or 0)
                        elif op == "<":
                            return (actual_value or 0) < (compare_value or 0)
                        elif op == "<=":
                            return (actual_value or 0) <= (compare_value or 0)
                        elif op == "in":
                            return actual_value in (compare_value or [])
                        elif op == "not_in":
                            return actual_value not in (compare_value or [])
                        elif op == "contains":
                            return compare_value in str(actual_value or "")
                        elif op == "starts_with":
                            return str(actual_value or "").startswith(str(compare_value or ""))
                        elif op == "ends_with":
                            return str(actual_value or "").endswith(str(compare_value or ""))
                        elif op == "is_null":
                            return actual_value is None
                        elif op == "is_not_null":
                            return actual_value is not None
            return False

        return eval_node(expression)

    def get_execution(self, execution_id: UUID) -> WorkflowExecution | None:
        return self._repo.get_by_id(execution_id)

    def list_executions(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        version_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowExecution]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list workflow executions",
            )

        return self._repo.list_executions(
            organization_id=organization_id,
            status=status,
            version_id=version_id,
            started_by_user_id=user_id,
            limit=limit,
            offset=offset,
        )

    def pause_execution(self, execution_id: UUID, user_id: UUID) -> WorkflowExecution:
        execution = self._repo.get_by_id(execution_id)
        if not execution:
            raise AppError(
                status=404,
                code="execution_not_found",
                title="Execution not found",
                detail="Workflow execution not found",
            )

        if execution.status not in ("running", "awaiting_approval", "awaiting_task"):
            raise AppError(
                status=409,
                code="invalid_status",
                title="Cannot pause execution",
                detail=f"Execution in status '{execution.status}' cannot be paused",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=execution.organization_id,
            capability="workflow.execute",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot pause workflow execution",
            )

        execution.status = "paused"
        execution.paused_at = datetime.now(UTC)
        return self._repo.update(execution)

    def resume_execution(self, execution_id: UUID, user_id: UUID) -> WorkflowExecution:
        execution = self._repo.get_by_id(execution_id)
        if not execution:
            raise AppError(
                status=404,
                code="execution_not_found",
                title="Execution not found",
                detail="Workflow execution not found",
            )

        if execution.status != "paused":
            raise AppError(
                status=409,
                code="invalid_status",
                title="Cannot resume execution",
                detail=f"Execution in status '{execution.status}' cannot be resumed",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=execution.organization_id,
            capability="workflow.execute",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot resume workflow execution",
            )

        execution.status = "running"
        execution.paused_at = None
        return self._repo.update(execution)

    def cancel_execution(
        self, execution_id: UUID, user_id: UUID, reason: str | None = None
    ) -> WorkflowExecution:
        execution = self._repo.get_by_id(execution_id)
        if not execution:
            raise AppError(
                status=404,
                code="execution_not_found",
                title="Execution not found",
                detail="Workflow execution not found",
            )

        if execution.status in ("completed", "cancelled", "failed"):
            raise AppError(
                status=409,
                code="invalid_status",
                title="Cannot cancel execution",
                detail=f"Execution in status '{execution.status}' cannot be cancelled",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=execution.organization_id,
            capability="workflow.execute",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot cancel workflow execution",
            )

        execution.status = "cancelled"
        execution.completed_at = datetime.now(UTC)
        execution.error_class = "Cancelled"
        execution.error_message = reason or "Cancelled by user"
        return self._repo.update(execution)

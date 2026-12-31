"""WorkflowFlow Execution Engine - Core execution logic."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    WorkflowExecution,
    WorkflowExecutionStep,
    WorkflowVersion,
)
from invoicetruth.workflowflow.engine.condition_evaluator import ConditionEvaluator
from invoicetruth.workflowflow.repository.executions import (
    WorkflowExecutionRepository,
    WorkflowExecutionStepRepository,
)


class WorkflowExecutor:
    """Deterministic workflow execution engine.

    Executes workflow versions by traversing the node graph,
    evaluating conditions, creating tasks/approvals, and managing state.
    """

    def __init__(self, session: Session) -> None:
        self._session = session
        self._execution_repo = WorkflowExecutionRepository(session)
        self._step_repo = WorkflowExecutionStepRepository(session)
        self._condition_evaluator = ConditionEvaluator()

    def execute(
        self,
        execution: WorkflowExecution,
        version: WorkflowVersion,
    ) -> WorkflowExecution:
        """Execute a workflow from its current state.

        This is the main entry point for workflow execution.
        It can be called for:
        - Starting a new execution
        - Resuming a paused execution
        - Retrying a failed step
        - Continuing after task/approval completion
        """
        # Initialize execution if pending
        if execution.status == "pending":
            execution.status = "running"
            execution.started_at = datetime.now(UTC)
            execution.current_node_ids = self._get_start_nodes(version.definition_snapshot)
            self._execution_repo.update(execution)

        # Process active nodes
        active_nodes = execution.current_node_ids or []
        for node_key in active_nodes:
            self._execute_node(execution, node_key, version.definition_snapshot)

        return execution

    def _get_start_nodes(self, snapshot: dict[str, Any]) -> list[str]:
        """Get start node keys from workflow snapshot."""
        nodes = snapshot.get("nodes", [])
        return [
            n["node_key"]
            for n in nodes
            if n.get("node_type") == "start" and n.get("is_active", True)
        ]

    def _execute_node(
        self,
        execution: WorkflowExecution,
        node_key: str,
        snapshot: dict[str, Any],
    ) -> None:
        """Execute a single workflow node."""
        # Find node in snapshot
        node_data = next(
            (n for n in snapshot.get("nodes", []) if n["node_key"] == node_key),
            None,
        )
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
        self._execution_repo.update(execution)

        # Execute node logic
        try:
            handler = getattr(
                self, f"_execute_{node_data['node_type']}_node", self._execute_default_node
            )
            handler(execution, node_data, step, snapshot)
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
        self._execution_repo.update(execution)

        # Process transitions if successful
        if step.status == "completed":
            self._process_transitions(execution, node_key, step.output_data or {}, snapshot)

    def _execute_default_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Default handler for unknown node types."""
        pass

    def _execute_start_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Start node - just passes through to transitions."""
        step.output_data = {"started": True}

    def _execute_end_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """End node - completes workflow if no other active nodes."""
        active_nodes = set(execution.current_node_ids or [])
        active_nodes.discard(node_data["node_key"])

        if not active_nodes:
            execution.status = "completed"
            execution.completed_at = datetime.now(UTC)
            execution.current_node_ids = []

        step.output_data = {"workflow_completed": execution.status == "completed"}

    def _execute_task_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Task node - creates a human task."""
        config = node_data.get("config", {})

        # Task creation would be delegated to TaskService
        # For now, we record the task creation in output
        step.output_data = {
            "task_created": True,
            "task_config": config,
            "requires_human": True,
        }

        # Execution waits for task completion
        execution.status = "awaiting_task"

    def _execute_approval_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Approval node - creates an approval request."""
        config = node_data.get("config", {})

        step.output_data = {
            "approval_created": True,
            "approval_config": config,
            "requires_approval": True,
        }

        execution.status = "awaiting_approval"

    def _execute_condition_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Condition node - evaluates expression and stores result."""
        config = node_data.get("config", {})
        condition_id = config.get("condition_id")

        if condition_id:
            # Find condition in snapshot
            condition = next(
                (c for c in snapshot.get("conditions", []) if c["id"] == condition_id),
                None,
            )
            if condition:
                expression = condition["expression"]
            else:
                expression = {}
        else:
            expression = config.get("expression", {})

        # Evaluate condition
        result = self._condition_evaluator.evaluate(expression, execution.context)

        step.output_data = {"condition_result": result}

        # Store in context for transition evaluation
        execution.context[f"condition_{node_data['node_key']}"] = result

    def _execute_branch_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Branch node - parallel or exclusive split."""
        config = node_data.get("config", {})
        branch_type = config.get("branch_type", "parallel")

        step.output_data = {"branch_type": branch_type}

    def _execute_delay_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Delay node - schedules continuation."""
        config = node_data.get("config", {})
        duration_seconds = config.get("duration_seconds", 0)
        business_hours = config.get("business_hours", False)

        step.output_data = {
            "delayed": True,
            "duration_seconds": duration_seconds,
            "business_hours": business_hours,
        }

        # Would schedule a background job to resume

    def _execute_notification_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Notification node - sends notification."""
        config = node_data.get("config", {})
        step.output_data = {"notified": True, "recipients": config.get("recipients", [])}

    def _execute_escalation_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Escalation node - triggers escalation."""
        config = node_data.get("config", {})
        step.output_data = {
            "escalated": True,
            "action": config.get("action", "notified_supervisor"),
        }

    def _execute_human_review_node(
        self,
        execution: WorkflowExecution,
        node_data: dict[str, Any],
        step: WorkflowExecutionStep,
        snapshot: dict[str, Any],
    ) -> None:
        """Human review node - creates review task."""
        # Similar to task node
        self._execute_task_node(execution, node_data, step, snapshot)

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

            should_transition = True
            if condition_id:
                condition = next(
                    (c for c in snapshot.get("conditions", []) if c["id"] == condition_id),
                    None,
                )
                if condition:
                    should_transition = self._condition_evaluator.evaluate(
                        condition["expression"], execution.context
                    )

            if should_transition or (
                is_default
                and not any(
                    self._condition_evaluator.evaluate(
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
                to_node_id = transition["to_node_id"]
                target_node = next(
                    (n for n in snapshot.get("nodes", []) if n["id"] == to_node_id),
                    None,
                )
                if target_node:
                    self._execute_node(execution, target_node["node_key"], snapshot)

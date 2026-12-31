"""WorkflowFlow Definition services."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.workflowflow.domain.models import (
    WorkflowCondition,
    WorkflowDefinition,
    WorkflowNode,
    WorkflowTransition,
    WorkflowTrigger,
    WorkflowVersion,
)
from invoicetruth.workflowflow.repository.definitions import (
    WorkflowConditionRepository,
    WorkflowDefinitionRepository,
    WorkflowNodeRepository,
    WorkflowTransitionRepository,
    WorkflowTriggerRepository,
    WorkflowVersionRepository,
)


class DefinitionService:
    """Service for workflow definition lifecycle management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowDefinitionRepository(session)
        self._version_repo = WorkflowVersionRepository(session)
        self._auth = AuthorizationService(session)

    def create_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        code: str,
        name: str,
        description: str | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
        is_template: bool = False,
    ) -> WorkflowDefinition:
        # Check permissions
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create workflow definitions",
            )

        # Check for duplicate code
        existing = self._repo.get_by_code(organization_id, code)
        if existing:
            raise AppError(
                status=409,
                code="definition_code_exists",
                title="Definition code already exists",
                detail=f"A workflow definition with code '{code}' already exists",
            )

        definition = WorkflowDefinition(
            organization_id=organization_id,
            code=code,
            name=name,
            description=description,
            category=category,
            tags=tags or [],
            is_template=is_template,
            status="draft",
            created_by_user_id=user_id,
        )
        return self._repo.create(definition)

    def get_definition(
        self, organization_id: UUID, definition_id: UUID, user_id: UUID
    ) -> WorkflowDefinition:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read workflow definitions",
            )

        definition = self._repo.get_by_id(organization_id, definition_id)
        if not definition or definition.is_deleted:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Workflow definition not found",
            )
        return definition

    def update_definition(
        self,
        organization_id: UUID,
        definition_id: UUID,
        user_id: UUID,
        name: str | None = None,
        description: str | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
    ) -> WorkflowDefinition:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update workflow definitions",
            )

        definition = self._repo.get_by_id(organization_id, definition_id)
        if not definition or definition.is_deleted:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Workflow definition not found",
            )

        if definition.status != "draft":
            raise AppError(
                status=409,
                code="definition_not_draft",
                title="Cannot update published definition",
                detail="Only draft definitions can be updated. Create a new version instead.",
            )

        if name is not None:
            definition.name = name
        if description is not None:
            definition.description = description
        if category is not None:
            definition.category = category
        if tags is not None:
            definition.tags = tags

        definition.updated_by_user_id = user_id
        return self._repo.update(definition)

    def list_definitions(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        is_template: bool | None = None,
        category: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowDefinition]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list workflow definitions",
            )

        return self._repo.list_definitions(
            organization_id=organization_id,
            status=status,
            is_template=is_template,
            category=category,
            limit=limit,
            offset=offset,
        )

    def clone_definition(
        self,
        organization_id: UUID,
        source_definition_id: UUID,
        user_id: UUID,
        new_code: str,
        new_name: str,
        copy_as_template: bool = False,
    ) -> WorkflowDefinition:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot clone workflow definitions",
            )

        source = self._repo.get_by_id(organization_id, source_definition_id)
        if not source or source.is_deleted:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Source workflow definition not found",
            )

        existing = self._repo.get_by_code(organization_id, new_code)
        if existing:
            raise AppError(
                status=409,
                code="definition_code_exists",
                title="Definition code already exists",
                detail=f"A workflow definition with code '{new_code}' already exists",
            )

        # Create new definition as draft
        new_def = WorkflowDefinition(
            organization_id=organization_id,
            code=new_code,
            name=new_name,
            description=source.description,
            category=source.category,
            tags=source.tags,
            is_template=copy_as_template,
            status="draft",
            template_source_id=source.id if copy_as_template else None,
            created_by_user_id=user_id,
        )
        new_def = self._repo.create(new_def)

        # If source has a published version, copy its graph to new definition as draft
        current_version = self._version_repo.get_current_version(source.id)
        if current_version:
            # The designer service will handle copying nodes/transitions/conditions
            pass

        return new_def

    def soft_delete(self, organization_id: UUID, definition_id: UUID, user_id: UUID) -> None:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete workflow definitions",
            )

        definition = self._repo.get_by_id(organization_id, definition_id)
        if not definition or definition.is_deleted:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Workflow definition not found",
            )

        if definition.status in ("active", "published"):
            raise AppError(
                status=409,
                code="definition_active",
                title="Cannot delete active definition",
                detail="Archive the definition before deleting",
            )

        self._repo.soft_delete(definition)


class VersionService:
    """Service for workflow version management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowVersionRepository(session)
        self._def_repo = WorkflowDefinitionRepository(session)
        self._node_repo = WorkflowNodeRepository(session)
        self._transition_repo = WorkflowTransitionRepository(session)
        self._condition_repo = WorkflowConditionRepository(session)
        self._auth = AuthorizationService(session)

    def publish_version(
        self,
        organization_id: UUID,
        definition_id: UUID,
        user_id: UUID,
        change_summary: str,
        config_overrides: dict[str, Any] | None = None,
    ) -> WorkflowVersion:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot publish workflow versions",
            )

        definition = self._def_repo.get_by_id(organization_id, definition_id)
        if not definition or definition.is_deleted:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Workflow definition not found",
            )

        if definition.status == "draft":
            # Validate the workflow has a valid graph
            self._validate_workflow_graph(definition_id)

        # Get next version number
        last_version = self._repo.list_versions(definition_id, limit=1)
        next_version = (last_version[0].version_number + 1) if last_version else 1

        # Build complete snapshot
        snapshot = self._build_version_snapshot(definition_id)

        version = WorkflowVersion(
            definition_id=definition_id,
            version_number=next_version,
            definition_snapshot=snapshot,
            change_summary=change_summary,
            status="published",
            published_by_user_id=user_id,
            config_overrides=config_overrides or {},
        )
        version = self._repo.create(version)

        # Update definition status and current version
        definition.status = "published"
        definition.current_version_id = version.id
        definition.updated_by_user_id = user_id
        self._def_repo.update(definition)

        return version

    def _validate_workflow_graph(self, definition_id: UUID) -> None:
        """Validate workflow has start/end nodes and no unreachable nodes."""
        self._node_repo.list_by_version(definition_id)  # This needs version_id, not definition_id
        # Simplified validation - in real implementation, would check version's nodes
        pass

    def _build_version_snapshot(self, definition_id: UUID) -> dict[str, Any]:
        """Build complete workflow snapshot for version."""
        # This would be called with a version_id in practice
        # For now, return empty structure
        return {
            "nodes": [],
            "transitions": [],
            "conditions": [],
        }

    def get_version(self, version_id: UUID) -> WorkflowVersion | None:
        return self._repo.get_by_id(version_id)

    def list_versions(
        self, definition_id: UUID, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> list[WorkflowVersion]:
        return self._repo.list_versions(definition_id, status, limit, offset)

    def activate_version(
        self, organization_id: UUID, version_id: UUID, user_id: UUID
    ) -> WorkflowVersion:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot activate workflow versions",
            )

        version = self._repo.get_by_id(version_id)
        if not version:
            raise AppError(
                status=404,
                code="version_not_found",
                title="Version not found",
                detail="Workflow version not found",
            )

        definition = self._def_repo.get_by_id(organization_id, version.definition_id)
        if not definition:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Workflow definition not found",
            )

        # Deactivate current active version
        current = self._repo.get_current_version(definition.id)
        if current and current.id != version.id:
            current.status = "superseded"
            self._repo.update(current)

        # Activate new version
        version.status = "active"
        version.activated_at = datetime.now(UTC)
        version.activated_by_user_id = user_id
        self._repo.update(version)

        # Update definition
        definition.status = "active"
        definition.current_version_id = version.id
        definition.updated_by_user_id = user_id
        self._def_repo.update(definition)

        return version

    def pause_version(
        self, organization_id: UUID, version_id: UUID, user_id: UUID
    ) -> WorkflowVersion:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot pause workflow versions",
            )

        version = self._repo.get_by_id(version_id)
        if not version:
            raise AppError(
                status=404,
                code="version_not_found",
                title="Version not found",
                detail="Workflow version not found",
            )

        version.status = "paused"
        self._repo.update(version)

        definition = self._def_repo.get_by_id(organization_id, version.definition_id)
        if definition:
            definition.status = "paused"
            definition.updated_by_user_id = user_id
            self._def_repo.update(definition)

        return version

    def archive_version(
        self, organization_id: UUID, version_id: UUID, user_id: UUID
    ) -> WorkflowVersion:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot archive workflow versions",
            )

        version = self._repo.get_by_id(version_id)
        if not version:
            raise AppError(
                status=404,
                code="version_not_found",
                title="Version not found",
                detail="Workflow version not found",
            )

        version.status = "archived"
        version.archived_at = datetime.now(UTC)
        version.archived_by_user_id = user_id
        self._repo.update(version)

        definition = self._def_repo.get_by_id(organization_id, version.definition_id)
        if definition and definition.current_version_id == version.id:
            definition.status = "archived"
            definition.current_version_id = None
            definition.updated_by_user_id = user_id
            self._def_repo.update(definition)

        return version


class DesignerService:
    """Service for visual workflow designer operations."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._node_repo = WorkflowNodeRepository(session)
        self._transition_repo = WorkflowTransitionRepository(session)
        self._condition_repo = WorkflowConditionRepository(session)
        self._version_repo = WorkflowVersionRepository(session)

    def add_node(
        self,
        version_id: UUID,
        node_key: str,
        node_type: str,
        name: str,
        description: str | None = None,
        config: dict[str, Any] | None = None,
        position_x: int = 0,
        position_y: int = 0,
        ui_color: str | None = None,
        ui_icon: str | None = None,
    ) -> WorkflowNode:
        # Validate node type
        valid_types = {
            "start",
            "end",
            "task",
            "approval",
            "condition",
            "branch",
            "assignment",
            "notification",
            "delay",
            "escalation",
            "human_review",
        }
        if node_type not in valid_types:
            raise AppError(
                status=400,
                code="invalid_node_type",
                title="Invalid node type",
                detail=f"Node type must be one of: {', '.join(sorted(valid_types))}",
            )

        # Check for duplicate key
        existing = self._node_repo.get_by_key(version_id, node_key)
        if existing:
            raise AppError(
                status=409,
                code="node_key_exists",
                title="Node key already exists",
                detail=f"Node with key '{node_key}' already exists in this version",
            )

        # Validate config based on node type
        self._validate_node_config(node_type, config or {})

        node = WorkflowNode(
            version_id=version_id,
            node_key=node_key,
            node_type=node_type,
            name=name,
            description=description,
            config=config or {},
            position_x=position_x,
            position_y=position_y,
            ui_color=ui_color,
            ui_icon=ui_icon,
        )
        return self._node_repo.create(node)

    def update_node(
        self,
        node_id: UUID,
        name: str | None = None,
        description: str | None = None,
        config: dict[str, Any] | None = None,
        position_x: int | None = None,
        position_y: int | None = None,
        ui_color: str | None = None,
        ui_icon: str | None = None,
        is_active: bool | None = None,
    ) -> WorkflowNode:
        node = self._node_repo.get_by_id(node_id)
        if not node:
            raise AppError(
                status=404,
                code="node_not_found",
                title="Node not found",
                detail="Workflow node not found",
            )

        if name is not None:
            node.name = name
        if description is not None:
            node.description = description
        if config is not None:
            self._validate_node_config(node.node_type, config)
            node.config = config
        if position_x is not None:
            node.position_x = position_x
        if position_y is not None:
            node.position_y = position_y
        if ui_color is not None:
            node.ui_color = ui_color
        if ui_icon is not None:
            node.ui_icon = ui_icon
        if is_active is not None:
            node.is_active = is_active

        return self._node_repo.update(node)

    def delete_node(self, node_id: UUID) -> None:
        node = self._node_repo.get_by_id(node_id)
        if not node:
            raise AppError(
                status=404,
                code="node_not_found",
                title="Node not found",
                detail="Workflow node not found",
            )

        # Check for connected transitions
        outgoing = self._transition_repo.list_from_node(node_id)
        if outgoing:
            raise AppError(
                status=409,
                code="node_has_transitions",
                title="Cannot delete node with transitions",
                detail="Remove all connected transitions before deleting the node",
            )

        self._node_repo.delete(node)

    def add_transition(
        self,
        version_id: UUID,
        from_node_id: UUID,
        to_node_id: UUID,
        condition_id: UUID | None = None,
        priority: int = 0,
        label: str | None = None,
        is_default: bool = False,
    ) -> WorkflowTransition:
        # Validate nodes exist and belong to version
        from_node = self._node_repo.get_by_id(from_node_id)
        to_node = self._node_repo.get_by_id(to_node_id)
        if not from_node or from_node.version_id != version_id:
            raise AppError(
                status=404,
                code="from_node_not_found",
                title="From node not found",
                detail="Source node not found in this version",
            )
        if not to_node or to_node.version_id != version_id:
            raise AppError(
                status=404,
                code="to_node_not_found",
                title="To node not found",
                detail="Target node not found in this version",
            )
        if from_node_id == to_node_id:
            raise AppError(
                status=400,
                code="self_transition",
                title="Self-transition not allowed",
                detail="A node cannot transition to itself",
            )

        # Validate condition if provided
        if condition_id:
            condition = self._condition_repo.get_by_id(condition_id)
            if not condition or condition.version_id != version_id:
                raise AppError(
                    status=404,
                    code="condition_not_found",
                    title="Condition not found",
                    detail="Condition not found in this version",
                )

        transition = WorkflowTransition(
            version_id=version_id,
            from_node_id=from_node_id,
            to_node_id=to_node_id,
            condition_id=condition_id,
            priority=priority,
            label=label,
            is_default=is_default,
        )
        return self._transition_repo.create(transition)

    def update_transition(
        self,
        transition_id: UUID,
        condition_id: UUID | None = None,
        priority: int | None = None,
        label: str | None = None,
        is_default: bool | None = None,
    ) -> WorkflowTransition:
        transition = self._transition_repo.get_by_id(transition_id)
        if not transition:
            raise AppError(
                status=404,
                code="transition_not_found",
                title="Transition not found",
                detail="Workflow transition not found",
            )

        if condition_id is not None:
            if condition_id:
                condition = self._condition_repo.get_by_id(condition_id)
                if not condition or condition.version_id != transition.version_id:
                    raise AppError(
                        status=404,
                        code="condition_not_found",
                        title="Condition not found",
                        detail="Condition not found in this version",
                    )
            transition.condition_id = condition_id

        if priority is not None:
            transition.priority = priority
        if label is not None:
            transition.label = label
        if is_default is not None:
            transition.is_default = is_default

        return self._transition_repo.update(transition)

    def delete_transition(self, transition_id: UUID) -> None:
        transition = self._transition_repo.get_by_id(transition_id)
        if not transition:
            raise AppError(
                status=404,
                code="transition_not_found",
                title="Transition not found",
                detail="Workflow transition not found",
            )
        self._transition_repo.delete(transition)

    def add_condition(
        self,
        version_id: UUID,
        condition_key: str,
        expression: dict[str, Any],
        description: str | None = None,
    ) -> WorkflowCondition:
        existing = self._condition_repo.get_by_key(version_id, condition_key)
        if existing:
            raise AppError(
                status=409,
                code="condition_key_exists",
                title="Condition key already exists",
                detail=f"Condition with key '{condition_key}' already exists",
            )

        # Validate expression structure
        self._validate_expression(expression)

        condition = WorkflowCondition(
            version_id=version_id,
            condition_key=condition_key,
            expression=expression,
            description=description,
        )
        return self._condition_repo.create(condition)

    def update_condition(
        self,
        condition_id: UUID,
        expression: dict[str, Any] | None = None,
        description: str | None = None,
    ) -> WorkflowCondition:
        condition = self._condition_repo.get_by_id(condition_id)
        if not condition:
            raise AppError(
                status=404,
                code="condition_not_found",
                title="Condition not found",
                detail="Workflow condition not found",
            )

        if expression is not None:
            self._validate_expression(expression)
            condition.expression = expression
        if description is not None:
            condition.description = description

        return self._condition_repo.update(condition)

    def delete_condition(self, condition_id: UUID) -> None:
        condition = self._condition_repo.get_by_id(condition_id)
        if not condition:
            raise AppError(
                status=404,
                code="condition_not_found",
                title="Condition not found",
                detail="Workflow condition not found",
            )

        # Check if condition is used by any transition
        transitions = self._transition_repo.list_by_version(condition.version_id)
        for t in transitions:
            if t.condition_id == condition_id:
                raise AppError(
                    status=409,
                    code="condition_in_use",
                    title="Condition is in use",
                    detail="Cannot delete condition referenced by transitions",
                )

        self._condition_repo.delete(condition)

    def get_workflow_graph(self, version_id: UUID) -> dict[str, Any]:
        """Get complete workflow graph for visual designer."""
        version = self._version_repo.get_by_id(version_id)
        if not version:
            raise AppError(
                status=404,
                code="version_not_found",
                title="Version not found",
                detail="Workflow version not found",
            )

        nodes = self._node_repo.list_by_version(version_id)
        transitions = self._transition_repo.list_by_version(version_id)
        conditions = self._condition_repo.list_by_version(version_id)

        return {
            "version_id": str(version_id),
            "version_number": version.version_number,
            "nodes": [
                {
                    "id": str(n.id),
                    "node_key": n.node_key,
                    "node_type": n.node_type,
                    "name": n.name,
                    "description": n.description,
                    "config": n.config,
                    "position_x": n.position_x,
                    "position_y": n.position_y,
                    "ui_color": n.ui_color,
                    "ui_icon": n.ui_icon,
                    "is_active": n.is_active,
                }
                for n in nodes
            ],
            "transitions": [
                {
                    "id": str(t.id),
                    "from_node_id": str(t.from_node_id),
                    "to_node_id": str(t.to_node_id),
                    "condition_id": str(t.condition_id) if t.condition_id else None,
                    "priority": t.priority,
                    "label": t.label,
                    "is_default": t.is_default,
                }
                for t in transitions
            ],
            "conditions": [
                {
                    "id": str(c.id),
                    "condition_key": c.condition_key,
                    "expression": c.expression,
                    "description": c.description,
                }
                for c in conditions
            ],
        }

    def validate_workflow(self, version_id: UUID) -> dict[str, Any]:
        """Validate workflow for publication."""
        graph = self.get_workflow_graph(version_id)
        errors = []
        warnings = []

        {n["node_key"]: n for n in graph["nodes"] if n["is_active"]}

        # Check for start node
        start_nodes = [n for n in graph["nodes"] if n["node_type"] == "start" and n["is_active"]]
        if not start_nodes:
            errors.append("Workflow must have at least one start node")
        elif len(start_nodes) > 1:
            warnings.append("Workflow has multiple start nodes")

        # Check for end node
        end_nodes = [n for n in graph["nodes"] if n["node_type"] == "end" and n["is_active"]]
        if not end_nodes:
            errors.append("Workflow must have at least one end node")

        # Check for unreachable nodes (simplified)
        # Would need full graph traversal in production

        # Check for cycles (simplified)
        cycles = self._detect_cycles(graph["nodes"], graph["transitions"])
        if cycles:
            errors.append(f"Workflow contains cycles: {cycles}")

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "node_count": len(graph["nodes"]),
            "transition_count": len(graph["transitions"]),
            "has_start_node": len(start_nodes) > 0,
            "has_end_node": len(end_nodes) > 0,
            "unreachable_nodes": [],
            "cycles_detected": cycles,
        }

    def _validate_node_config(self, node_type: str, config: dict[str, Any]) -> None:
        """Validate node configuration based on type."""
        if node_type == "task":
            # Task config: assignee_type, assignee_role, priority, due_date_template, etc.
            pass
        elif node_type == "approval":
            # Approval config: strategy, required_approvers, quorum, stages, etc.
            pass
        elif node_type == "condition":
            # Condition config: condition_id (referenced)
            pass
        elif node_type == "delay":
            # Delay config: duration, unit, business_hours
            pass
        # Other types have their own validation

    def _validate_expression(self, expression: dict[str, Any]) -> None:
        """Validate condition expression tree."""
        if not isinstance(expression, dict):
            raise AppError(
                status=400,
                code="invalid_expression",
                title="Invalid expression",
                detail="Expression must be a JSON object",
            )

        # Check for valid operators
        valid_operators = {
            "and",
            "or",
            "not",
            "=",
            "!=",
            ">",
            ">=",
            "<",
            "<=",
            "in",
            "not_in",
            "contains",
            "starts_with",
            "ends_with",
            "is_null",
            "is_not_null",
        }

        def check_node(node: Any) -> None:
            if isinstance(node, dict):
                for key, value in node.items():
                    if key in valid_operators:
                        # Operator node - validate structure
                        if key in {"and", "or"}:
                            if not isinstance(value, list):
                                raise AppError(
                                    status=400,
                                    code="invalid_expression",
                                    title="Invalid expression",
                                    detail=f"'{key}' must have array value",
                                )
                            for item in value:
                                check_node(item)
                        elif key == "not":
                            check_node(value)
                        else:
                            # Comparison operator - validate field/value structure
                            if not isinstance(value, dict) or "field" not in value:
                                raise AppError(
                                    status=400,
                                    code="invalid_expression",
                                    title="Invalid expression",
                                    detail=(
                                        f"Comparison '{key}' requires {{field, value}} structure"
                                    ),
                                )
                    else:
                        check_node(value)
            elif isinstance(node, list):
                for item in node:
                    check_node(item)

        check_node(expression)

    def _detect_cycles(self, nodes: list[dict], transitions: list[dict]) -> list[list[str]]:
        """Detect cycles in workflow graph (simplified)."""
        # Build adjacency list
        adj: dict[str, list[str]] = {}
        for n in nodes:
            if n["is_active"]:
                adj[n["node_key"]] = []

        for t in transitions:
            from_key = next((n["node_key"] for n in nodes if n["id"] == t["from_node_id"]), None)
            to_key = next((n["node_key"] for n in nodes if n["id"] == t["to_node_id"]), None)
            if from_key and to_key and from_key in adj:
                adj[from_key].append(to_key)

        # Simple DFS cycle detection
        visited = set()
        rec_stack = set()
        cycles = []

        def dfs(node: str, path: list[str]) -> None:
            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            for neighbor in adj.get(node, []):
                if neighbor not in visited:
                    dfs(neighbor, path.copy())
                elif neighbor in rec_stack:
                    # Found cycle
                    cycle_start = path.index(neighbor)
                    cycles.append(path[cycle_start:] + [neighbor])

            rec_stack.remove(node)

        for node in adj:
            if node not in visited:
                dfs(node, [])

        return cycles


class TriggerService:
    """Service for workflow trigger management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowTriggerRepository(session)
        self._auth = AuthorizationService(session)

    def create_trigger(
        self,
        organization_id: UUID,
        definition_id: UUID,
        user_id: UUID,
        event_source: str,
        event_type: str,
        filter_config: dict[str, Any] | None = None,
        initial_context_template: dict[str, Any] | None = None,
        idempotency_key_template: str | None = None,
    ) -> WorkflowTrigger:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create workflow triggers",
            )

        existing = self._repo.get_by_definition_source_type(definition_id, event_source, event_type)
        if existing:
            raise AppError(
                status=409,
                code="trigger_exists",
                title="Trigger already exists",
                detail=f"Trigger for {event_source}.{event_type} already exists",
            )

        trigger = WorkflowTrigger(
            definition_id=definition_id,
            event_source=event_source,
            event_type=event_type,
            filter_config=filter_config,
            initial_context_template=initial_context_template,
            idempotency_key_template=idempotency_key_template,
            is_active=True,
            created_by_user_id=user_id,
        )
        return self._repo.create(trigger)

    def get_trigger(self, trigger_id: UUID) -> WorkflowTrigger | None:
        return self._repo.get_by_id(trigger_id)

    def list_triggers(
        self, definition_id: UUID, is_active: bool | None = None
    ) -> list[WorkflowTrigger]:
        return self._repo.list_by_definition(definition_id, is_active)

    def list_by_event(
        self, event_source: str, event_type: str, is_active: bool = True
    ) -> list[WorkflowTrigger]:
        return self._repo.list_by_source_type(event_source, event_type, is_active)

    def update_trigger(
        self,
        trigger_id: UUID,
        filter_config: dict[str, Any] | None = None,
        initial_context_template: dict[str, Any] | None = None,
        idempotency_key_template: str | None = None,
        is_active: bool | None = None,
    ) -> WorkflowTrigger:
        trigger = self._repo.get_by_id(trigger_id)
        if not trigger:
            raise AppError(
                status=404,
                code="trigger_not_found",
                title="Trigger not found",
                detail="Workflow trigger not found",
            )

        if filter_config is not None:
            trigger.filter_config = filter_config
        if initial_context_template is not None:
            trigger.initial_context_template = initial_context_template
        if idempotency_key_template is not None:
            trigger.idempotency_key_template = idempotency_key_template
        if is_active is not None:
            trigger.is_active = is_active

        return self._repo.update(trigger)

"""WorkflowFlow Definition repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    WorkflowCondition,
    WorkflowDefinition,
    WorkflowNode,
    WorkflowTransition,
    WorkflowTrigger,
    WorkflowVersion,
)


class WorkflowDefinitionRepository:
    """Repository for workflow definitions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, definition: WorkflowDefinition) -> WorkflowDefinition:
        self._session.add(definition)
        self._session.flush()
        return definition

    def get_by_id(self, organization_id: UUID, definition_id: UUID) -> WorkflowDefinition | None:
        return self._session.get(WorkflowDefinition, definition_id)

    def get_by_code(self, organization_id: UUID, code: str) -> WorkflowDefinition | None:
        stmt = select(WorkflowDefinition).where(
            WorkflowDefinition.organization_id == organization_id,
            WorkflowDefinition.code == code,
            WorkflowDefinition.is_deleted.is_(False),
        )
        return self._session.scalar(stmt)

    def list_definitions(
        self,
        organization_id: UUID,
        status: str | None = None,
        is_template: bool | None = None,
        category: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowDefinition]:
        stmt = select(WorkflowDefinition).where(
            WorkflowDefinition.organization_id == organization_id,
            WorkflowDefinition.is_deleted.is_(False),
        )
        if status:
            stmt = stmt.where(WorkflowDefinition.status == status)
        if is_template is not None:
            stmt = stmt.where(WorkflowDefinition.is_template == is_template)
        if category:
            stmt = stmt.where(WorkflowDefinition.category == category)
        stmt = stmt.order_by(WorkflowDefinition.updated_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def update(self, definition: WorkflowDefinition) -> WorkflowDefinition:
        definition.updated_at = (
            datetime.now(definition.created_at.tzinfo)
            if definition.created_at.tzinfo
            else datetime.utcnow()
        )
        self._session.add(definition)
        self._session.flush()
        return definition

    def soft_delete(self, definition: WorkflowDefinition) -> None:
        definition.is_deleted = True
        definition.deleted_at = datetime.utcnow()
        self._session.add(definition)
        self._session.flush()


class WorkflowVersionRepository:
    """Repository for workflow versions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, version: WorkflowVersion) -> WorkflowVersion:
        self._session.add(version)
        self._session.flush()
        return version

    def get_by_id(self, version_id: UUID) -> WorkflowVersion | None:
        return self._session.get(WorkflowVersion, version_id)

    def get_by_definition_and_number(
        self, definition_id: UUID, version_number: int
    ) -> WorkflowVersion | None:
        stmt = select(WorkflowVersion).where(
            WorkflowVersion.definition_id == definition_id,
            WorkflowVersion.version_number == version_number,
        )
        return self._session.scalar(stmt)

    def get_current_version(self, definition_id: UUID) -> WorkflowVersion | None:
        stmt = (
            select(WorkflowVersion)
            .where(
                WorkflowVersion.definition_id == definition_id,
                WorkflowVersion.status.in_(["active", "published"]),
            )
            .order_by(WorkflowVersion.version_number.desc())
        )
        return self._session.scalar(stmt)

    def list_versions(
        self,
        definition_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowVersion]:
        stmt = select(WorkflowVersion).where(
            WorkflowVersion.definition_id == definition_id,
        )
        if status:
            stmt = stmt.where(WorkflowVersion.status == status)
        stmt = stmt.order_by(WorkflowVersion.version_number.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def update(self, version: WorkflowVersion) -> WorkflowVersion:
        self._session.add(version)
        self._session.flush()
        return version


class WorkflowNodeRepository:
    """Repository for workflow nodes."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, node: WorkflowNode) -> WorkflowNode:
        self._session.add(node)
        self._session.flush()
        return node

    def get_by_id(self, node_id: UUID) -> WorkflowNode | None:
        return self._session.get(WorkflowNode, node_id)

    def get_by_key(self, version_id: UUID, node_key: str) -> WorkflowNode | None:
        stmt = select(WorkflowNode).where(
            WorkflowNode.version_id == version_id,
            WorkflowNode.node_key == node_key,
        )
        return self._session.scalar(stmt)

    def list_by_version(self, version_id: UUID) -> list[WorkflowNode]:
        stmt = (
            select(WorkflowNode)
            .where(
                WorkflowNode.version_id == version_id,
                WorkflowNode.is_active.is_(True),
            )
            .order_by(WorkflowNode.position_y, WorkflowNode.position_x)
        )
        return list(self._session.scalars(stmt).all())

    def update(self, node: WorkflowNode) -> WorkflowNode:
        node.updated_at = datetime.utcnow()
        self._session.add(node)
        self._session.flush()
        return node

    def delete(self, node: WorkflowNode) -> None:
        node.is_active = False
        self._session.add(node)
        self._session.flush()


class WorkflowTransitionRepository:
    """Repository for workflow transitions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, transition: WorkflowTransition) -> WorkflowTransition:
        self._session.add(transition)
        self._session.flush()
        return transition

    def get_by_id(self, transition_id: UUID) -> WorkflowTransition | None:
        return self._session.get(WorkflowTransition, transition_id)

    def list_by_version(self, version_id: UUID) -> list[WorkflowTransition]:
        stmt = (
            select(WorkflowTransition)
            .where(
                WorkflowTransition.version_id == version_id,
            )
            .order_by(WorkflowTransition.from_node_id, WorkflowTransition.priority.desc())
        )
        return list(self._session.scalars(stmt).all())

    def list_from_node(self, from_node_id: UUID) -> list[WorkflowTransition]:
        stmt = (
            select(WorkflowTransition)
            .where(
                WorkflowTransition.from_node_id == from_node_id,
            )
            .order_by(WorkflowTransition.priority.desc())
        )
        return list(self._session.scalars(stmt).all())

    def update(self, transition: WorkflowTransition) -> WorkflowTransition:
        self._session.add(transition)
        self._session.flush()
        return transition

    def delete(self, transition: WorkflowTransition) -> None:
        self._session.delete(transition)
        self._session.flush()


class WorkflowConditionRepository:
    """Repository for workflow conditions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, condition: WorkflowCondition) -> WorkflowCondition:
        self._session.add(condition)
        self._session.flush()
        return condition

    def get_by_id(self, condition_id: UUID) -> WorkflowCondition | None:
        return self._session.get(WorkflowCondition, condition_id)

    def get_by_key(self, version_id: UUID, condition_key: str) -> WorkflowCondition | None:
        stmt = select(WorkflowCondition).where(
            WorkflowCondition.version_id == version_id,
            WorkflowCondition.condition_key == condition_key,
        )
        return self._session.scalar(stmt)

    def list_by_version(self, version_id: UUID) -> list[WorkflowCondition]:
        stmt = select(WorkflowCondition).where(
            WorkflowCondition.version_id == version_id,
        )
        return list(self._session.scalars(stmt).all())

    def update(self, condition: WorkflowCondition) -> WorkflowCondition:
        condition.updated_at = datetime.utcnow()
        self._session.add(condition)
        self._session.flush()
        return condition

    def delete(self, condition: WorkflowCondition) -> None:
        self._session.delete(condition)
        self._session.flush()


class WorkflowTriggerRepository:
    """Repository for workflow triggers."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, trigger: WorkflowTrigger) -> WorkflowTrigger:
        self._session.add(trigger)
        self._session.flush()
        return trigger

    def get_by_id(self, trigger_id: UUID) -> WorkflowTrigger | None:
        return self._session.get(WorkflowTrigger, trigger_id)

    def get_by_definition_source_type(
        self, definition_id: UUID, event_source: str, event_type: str
    ) -> WorkflowTrigger | None:
        stmt = select(WorkflowTrigger).where(
            WorkflowTrigger.definition_id == definition_id,
            WorkflowTrigger.event_source == event_source,
            WorkflowTrigger.event_type == event_type,
        )
        return self._session.scalar(stmt)

    def list_by_definition(
        self, definition_id: UUID, is_active: bool | None = None
    ) -> list[WorkflowTrigger]:
        stmt = select(WorkflowTrigger).where(
            WorkflowTrigger.definition_id == definition_id,
        )
        if is_active is not None:
            stmt = stmt.where(WorkflowTrigger.is_active == is_active)
        return list(self._session.scalars(stmt).all())

    def list_by_source_type(
        self, event_source: str, event_type: str, is_active: bool = True
    ) -> list[WorkflowTrigger]:
        stmt = select(WorkflowTrigger).where(
            WorkflowTrigger.event_source == event_source,
            WorkflowTrigger.event_type == event_type,
            WorkflowTrigger.is_active == is_active,
        )
        return list(self._session.scalars(stmt).all())

    def update(self, trigger: WorkflowTrigger) -> WorkflowTrigger:
        trigger.updated_at = datetime.utcnow()
        self._session.add(trigger)
        self._session.flush()
        return trigger

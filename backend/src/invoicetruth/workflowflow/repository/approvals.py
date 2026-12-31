"""WorkflowFlow Approval repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    ApprovalDecision,
    ApprovalRequest,
)


class ApprovalRequestRepository:
    """Repository for approval requests."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, request: ApprovalRequest) -> ApprovalRequest:
        self._session.add(request)
        self._session.flush()
        return request

    def get_by_id(self, request_id: UUID) -> ApprovalRequest | None:
        return self._session.get(ApprovalRequest, request_id)

    def get_by_execution_and_stage(self, execution_id: UUID, stage: int) -> ApprovalRequest | None:
        stmt = select(ApprovalRequest).where(
            ApprovalRequest.execution_id == execution_id,
            ApprovalRequest.stage == stage,
        )
        return self._session.scalar(stmt)

    def list_by_execution(self, execution_id: UUID) -> list[ApprovalRequest]:
        stmt = (
            select(ApprovalRequest)
            .where(
                ApprovalRequest.execution_id == execution_id,
            )
            .order_by(ApprovalRequest.stage.asc())
        )
        return list(self._session.scalars(stmt).all())

    def list_pending_for_user(
        self, organization_id: UUID, user_id: UUID, limit: int = 50
    ) -> list[ApprovalRequest]:
        """Get pending approval requests where user is an eligible approver."""
        stmt = select(ApprovalRequest).where(
            ApprovalRequest.organization_id == organization_id,
            ApprovalRequest.status.in_(["pending", "in_progress"]),
        )
        # Filter by eligible_approver_user_ids JSONB array
        # For PostgreSQL: eligible_approver_user_ids ? user_id::text
        # For SQLite: use JSON_EXTRACT
        # We'll do a simpler in-memory filter for now
        results = list(self._session.scalars(stmt.limit(200)).all())
        user_id_str = str(user_id)
        filtered = [
            r
            for r in results
            if r.eligible_approver_user_ids and user_id_str in r.eligible_approver_user_ids
        ]
        return filtered[:limit]

    def list_pending_for_organization(
        self, organization_id: UUID, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> list[ApprovalRequest]:
        stmt = select(ApprovalRequest).where(
            ApprovalRequest.organization_id == organization_id,
        )
        if status:
            stmt = stmt.where(ApprovalRequest.status == status)
        else:
            stmt = stmt.where(ApprovalRequest.status.in_(["pending", "in_progress"]))
        stmt = (
            stmt.order_by(
                ApprovalRequest.due_at.asc().nulls_last(), ApprovalRequest.created_at.asc()
            )
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def get_overdue_approvals(
        self, organization_id: UUID, limit: int = 100
    ) -> list[ApprovalRequest]:
        now = datetime.utcnow()
        stmt = (
            select(ApprovalRequest)
            .where(
                ApprovalRequest.organization_id == organization_id,
                ApprovalRequest.status.in_(["pending", "in_progress"]),
                ApprovalRequest.due_at.is_not(None),
                ApprovalRequest.due_at < now,
            )
            .order_by(ApprovalRequest.due_at.asc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def update(self, request: ApprovalRequest) -> ApprovalRequest:
        request.updated_at = datetime.utcnow()
        self._session.add(request)
        self._session.flush()
        return request


class ApprovalDecisionRepository:
    """Repository for approval decisions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, decision: ApprovalDecision) -> ApprovalDecision:
        self._session.add(decision)
        self._session.flush()
        return decision

    def get_by_id(self, decision_id: UUID) -> ApprovalDecision | None:
        return self._session.get(ApprovalDecision, decision_id)

    def get_by_request_and_user(self, request_id: UUID, user_id: UUID) -> ApprovalDecision | None:
        stmt = select(ApprovalDecision).where(
            ApprovalDecision.request_id == request_id,
            ApprovalDecision.user_id == user_id,
        )
        return self._session.scalar(stmt)

    def list_by_request(self, request_id: UUID) -> list[ApprovalDecision]:
        stmt = (
            select(ApprovalDecision)
            .where(
                ApprovalDecision.request_id == request_id,
            )
            .order_by(ApprovalDecision.decided_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def count_decisions_by_type(self, request_id: UUID, decision: str) -> int:
        stmt = select(ApprovalDecision).where(
            ApprovalDecision.request_id == request_id,
            ApprovalDecision.decision == decision,
        )
        return len(list(self._session.scalars(stmt).all()))

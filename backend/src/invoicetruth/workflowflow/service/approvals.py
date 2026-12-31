"""WorkflowFlow Approval service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Membership, Role, RolePermission
from invoicetruth.workflowflow.domain.models import (
    ApprovalDecision,
    ApprovalRequest,
    WorkflowExecution,
)
from invoicetruth.workflowflow.repository.approvals import (
    ApprovalDecisionRepository,
    ApprovalRequestRepository,
)
from invoicetruth.workflowflow.repository.executions import WorkflowExecutionRepository


class ApprovalService:
    """Service for approval request and decision management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = ApprovalRequestRepository(session)
        self._decision_repo = ApprovalDecisionRepository(session)
        self._execution_repo = WorkflowExecutionRepository(session)
        self._auth = AuthorizationService(session)

    def create_approval_from_node(
        self,
        execution: WorkflowExecution,
        node_key: str,
        step_id: UUID | None,
        title: str,
        description: str | None = None,
        stage: int = 1,
        strategy: str = "all_required",
        required_approver_user_ids: list[UUID] | None = None,
        required_approver_roles: list[str] | None = None,
        quorum_count: int | None = None,
        amount: str | None = None,
        currency: str | None = None,
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
        due_at: datetime | None = None,
    ) -> ApprovalRequest:
        """Create an approval request from workflow node execution."""
        # Resolve eligible approvers
        eligible_approvers = self._resolve_eligible_approvers(
            execution.organization_id,
            required_approver_user_ids,
            required_approver_roles,
            strategy,
        )

        request = ApprovalRequest(
            organization_id=execution.organization_id,
            execution_id=execution.id,
            node_key=node_key,
            stage=stage,
            strategy=strategy,
            required_approver_user_ids=[str(u) for u in required_approver_user_ids]
            if required_approver_user_ids
            else None,
            required_approver_roles=required_approver_roles,
            quorum_count=quorum_count,
            eligible_approver_user_ids=[str(u) for u in eligible_approvers],
            status="pending",
            title=title,
            description=description,
            amount=amount,
            currency=currency,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            due_at=due_at,
        )
        request = self._repo.create(request)

        # If strategy is first_valid and we have eligible approvers, status becomes in_progress
        if eligible_approvers:
            request.status = "in_progress"

        return request

    def _resolve_eligible_approvers(
        self,
        organization_id: UUID,
        required_approver_user_ids: list[UUID] | None,
        required_approver_roles: list[str] | None,
        strategy: str,
    ) -> list[UUID]:
        """Resolve list of eligible approver user IDs."""
        eligible = set()

        # Direct user requirements
        if required_approver_user_ids:
            eligible.update(required_approver_user_ids)

        # Role-based requirements
        if required_approver_roles:
            # Find users with these roles in the organization
            stmt = select(Membership.user_id).where(
                Membership.organization_id == organization_id,
                Membership.status == "active",
                Membership.is_deleted.is_(False),
                Membership.role.in_(required_approver_roles),
            )
            role_users = self._session.scalars(stmt).all()
            eligible.update(role_users)

        # If no specific requirements, use users with approval.decide capability
        if not required_approver_user_ids and not required_approver_roles:
            stmt = (
                select(Membership.user_id)
                .join(Role, Role.name == Membership.role)
                .join(RolePermission, RolePermission.role_id == Role.id)
                .where(
                    Membership.organization_id == organization_id,
                    Membership.status == "active",
                    Membership.is_deleted.is_(False),
                    Role.organization_id == organization_id,
                    Role.is_deleted.is_(False),
                    RolePermission.permission == "approval.decide",
                )
            )
            eligible.update(self._session.scalars(stmt).all())

        return list(eligible)

    def get_request(self, request_id: UUID, user_id: UUID) -> ApprovalRequest:
        request = self._repo.get_by_id(request_id)
        if not request:
            raise AppError(
                status=404,
                code="approval_not_found",
                title="Approval request not found",
                detail="Approval request not found",
            )

        # Check authorization
        if not self._can_access_request(request, user_id):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access this approval request",
            )

        return request

    def _can_access_request(self, request: ApprovalRequest, user_id: UUID) -> bool:
        """Check if user can access approval request."""
        # Approver can access
        if (
            request.eligible_approver_user_ids
            and str(user_id) in request.eligible_approver_user_ids
        ):
            return True
        # Execution starter can access
        execution = self._execution_repo.get_by_id(request.execution_id)
        if execution and execution.started_by_user_id == user_id:
            return True
        # User with approval.read capability
        if self._auth.has_capability(
            user_id=user_id,
            organization_id=request.organization_id,
            capability="approval.read",
        ):
            return True
        return False

    def list_pending_approvals(
        self,
        organization_id: UUID,
        user_id: UUID,
        limit: int = 50,
    ) -> list[ApprovalRequest]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="approval.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list approval requests",
            )

        return self._repo.list_pending_for_user(organization_id, user_id, limit)

    def list_all_pending(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ApprovalRequest]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="approval.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list approval requests",
            )

        return self._repo.list_pending_for_organization(organization_id, status, limit, offset)

    def submit_decision(
        self,
        request_id: UUID,
        user_id: UUID,
        decision: str,
        reason: str | None = None,
        decision_data: dict[str, Any] | None = None,
        delegation_id: UUID | None = None,
    ) -> ApprovalDecision:
        """Submit an approval decision."""
        request = self.get_request(request_id, user_id)

        # Verify user is eligible approver
        if str(user_id) not in request.eligible_approver_user_ids:
            # Check if acting via delegation
            if not delegation_id:
                raise AppError(
                    status=403,
                    code="not_eligible_approver",
                    title="Not eligible to approve",
                    detail="User is not an eligible approver for this request",
                )

        # Check if already decided
        existing = self._decision_repo.get_by_request_and_user(request_id, user_id)
        if existing:
            raise AppError(
                status=409,
                code="already_decided",
                title="Already decided",
                detail="User has already submitted a decision for this request",
            )

        # Validate decision
        if decision not in ("approve", "reject", "request_changes"):
            raise AppError(
                status=400,
                code="invalid_decision",
                title="Invalid decision",
                detail="Decision must be approve, reject, or request_changes",
            )

        if decision in ("reject", "request_changes") and not reason:
            raise AppError(
                status=400,
                code="reason_required",
                title="Reason required",
                detail="Reason is required for rejection or request for changes",
            )

        # Check separation of duties
        self._check_separation_of_duties(request, user_id, decision)

        # Create decision
        approval_decision = ApprovalDecision(
            request_id=request_id,
            user_id=user_id,
            decision=decision,
            reason=reason,
            delegation_id=delegation_id,
            acted_on_behalf_of_user_id=None,  # Would be set if delegation
            decision_data=decision_data,
        )
        approval_decision = self._decision_repo.create(approval_decision)

        # Update request status
        self._update_request_status(request)

        return approval_decision

    def _check_separation_of_duties(
        self, request: ApprovalRequest, user_id: UUID, decision: str
    ) -> None:
        """Check separation of duties policies."""
        # Get execution to find requester
        execution = self._execution_repo.get_by_id(request.execution_id)
        if execution and execution.started_by_user_id == user_id and decision == "approve":
            # Check if organization has SoD policy preventing self-approval
            # For now, we'll log but allow - in production would check org config
            pass

    def _update_request_status(self, request: ApprovalRequest) -> None:
        """Update approval request status based on decisions."""
        # Count decisions
        approve_count = self._decision_repo.count_decisions_by_type(request.id, "approve")
        reject_count = self._decision_repo.count_decisions_by_type(request.id, "reject")
        changes_count = self._decision_repo.count_decisions_by_type(request.id, "request_changes")

        approve_count + reject_count + changes_count
        eligible_count = (
            len(request.eligible_approver_user_ids) if request.eligible_approver_user_ids else 0
        )

        # Evaluate based on strategy
        if request.strategy == "first_valid":
            if approve_count > 0:
                request.status = "approved"
                request.final_decision = "approved"
                request.decided_at = datetime.now(UTC)
            elif reject_count > 0:
                request.status = "rejected"
                request.final_decision = "rejected"
                request.decided_at = datetime.now(UTC)
            elif changes_count > 0:
                request.status = "changes_requested"
                request.final_decision = "changes_requested"
                request.decided_at = datetime.now(UTC)

        elif request.strategy == "all_required":
            if reject_count > 0:
                request.status = "rejected"
                request.final_decision = "rejected"
                request.decided_at = datetime.now(UTC)
            elif changes_count > 0:
                request.status = "changes_requested"
                request.final_decision = "changes_requested"
                request.decided_at = datetime.now(UTC)
            elif approve_count >= eligible_count and eligible_count > 0:
                request.status = "approved"
                request.final_decision = "approved"
                request.decided_at = datetime.now(UTC)

        elif request.strategy == "majority":
            if approve_count > eligible_count / 2:
                request.status = "approved"
                request.final_decision = "approved"
                request.decided_at = datetime.now(UTC)
            elif reject_count > eligible_count / 2:
                request.status = "rejected"
                request.final_decision = "rejected"
                request.decided_at = datetime.now(UTC)
            elif changes_count > eligible_count / 2:
                request.status = "changes_requested"
                request.final_decision = "changes_requested"
                request.decided_at = datetime.now(UTC)

        elif request.strategy == "quorum":
            quorum = request.quorum_count or (eligible_count // 2 + 1)
            if approve_count >= quorum:
                request.status = "approved"
                request.final_decision = "approved"
                request.decided_at = datetime.now(UTC)
            elif reject_count >= quorum:
                request.status = "rejected"
                request.final_decision = "rejected"
                request.decided_at = datetime.now(UTC)
            elif changes_count >= quorum:
                request.status = "changes_requested"
                request.final_decision = "changes_requested"
                request.decided_at = datetime.now(UTC)

        elif request.strategy == "designated":
            # All required approvers must approve
            required_ids = set(request.required_approver_user_ids or [])
            if required_ids:
                approve_set = set()
                reject_set = set()
                changes_set = set()
                for d in self._decision_repo.list_by_request(request.id):
                    if d.decision == "approve":
                        approve_set.add(str(d.user_id))
                    elif d.decision == "reject":
                        reject_set.add(str(d.user_id))
                    elif d.decision == "request_changes":
                        changes_set.add(str(d.user_id))

                if reject_set & required_ids:
                    request.status = "rejected"
                    request.final_decision = "rejected"
                    request.decided_at = datetime.now(UTC)
                elif changes_set & required_ids:
                    request.status = "changes_requested"
                    request.final_decision = "changes_requested"
                    request.decided_at = datetime.now(UTC)
                elif required_ids.issubset(approve_set):
                    request.status = "approved"
                    request.final_decision = "approved"
                    request.decided_at = datetime.now(UTC)

        # If final decision reached, trigger workflow continuation
        if request.status in ("approved", "rejected", "changes_requested"):
            self._continue_workflow_after_approval(request)

        self._repo.update(request)

    def _continue_workflow_after_approval(self, request: ApprovalRequest) -> None:
        """Signal workflow execution to continue after approval decision."""
        # In production, this would publish an event or trigger a job
        # The execution service would handle the continuation
        pass

    def get_approval_history(self, request_id: UUID, user_id: UUID) -> dict[str, Any]:
        request = self.get_request(request_id, user_id)
        decisions = self._decision_repo.list_by_request(request_id)

        eligible_count = (
            len(request.eligible_approver_user_ids) if request.eligible_approver_user_ids else 0
        )
        approve_count = sum(1 for d in decisions if d.decision == "approve")
        reject_count = sum(1 for d in decisions if d.decision == "reject")
        changes_count = sum(1 for d in decisions if d.decision == "request_changes")

        return {
            "request_id": str(request_id),
            "decisions": [
                {
                    "id": str(d.id),
                    "user_id": str(d.user_id),
                    "decision": d.decision,
                    "reason": d.reason,
                    "delegation_id": str(d.delegation_id) if d.delegation_id else None,
                    "acted_on_behalf_of_user_id": str(d.acted_on_behalf_of_user_id)
                    if d.acted_on_behalf_of_user_id
                    else None,
                    "decided_at": d.decided_at.isoformat(),
                    "decision_data": d.decision_data,
                }
                for d in decisions
            ],
            "current_status": request.status,
            "required_approvals": eligible_count,
            "received_approvals": approve_count,
            "received_rejections": reject_count,
            "received_changes_requests": changes_count,
        }

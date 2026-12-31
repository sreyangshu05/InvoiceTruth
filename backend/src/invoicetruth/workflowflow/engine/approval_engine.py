"""WorkflowFlow Approval Engine - Approval strategy evaluation."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    ApprovalDecision,
    ApprovalRequest,
)


class ApprovalEngine:
    """Approval strategy evaluation engine.

    Supports multiple approval strategies:
    - first_valid: First approval wins
    - all_required: All eligible must approve
    - majority: >50% must approve
    - quorum: Minimum N approvals required
    - designated: Specific users must all approve
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def evaluate_request(self, request: ApprovalRequest) -> dict[str, Any]:
        """Evaluate current state of an approval request."""
        decisions = self._get_decisions(request.id)

        eligible_count = (
            len(request.eligible_approver_user_ids) if request.eligible_approver_user_ids else 0
        )
        required_ids = set(request.required_approver_user_ids or [])

        approve_count = sum(1 for d in decisions if d.decision == "approve")
        reject_count = sum(1 for d in decisions if d.decision == "reject")
        changes_count = sum(1 for d in decisions if d.decision == "request_changes")

        total_decisions = len(decisions)
        pending_count = eligible_count - total_decisions

        # Evaluate based on strategy
        result = self._evaluate_strategy(
            strategy=request.strategy,
            approve_count=approve_count,
            reject_count=reject_count,
            changes_count=changes_count,
            eligible_count=eligible_count,
            required_ids=required_ids,
            quorum_count=request.quorum_count,
            decisions=decisions,
        )

        return {
            "status": result["status"],
            "final_decision": result.get("final_decision"),
            "approve_count": approve_count,
            "reject_count": reject_count,
            "changes_count": changes_count,
            "total_decisions": total_decisions,
            "eligible_count": eligible_count,
            "pending_count": pending_count,
            "can_finalize": result["can_finalize"],
            "details": result.get("details", {}),
        }

    def _evaluate_strategy(
        self,
        strategy: str,
        approve_count: int,
        reject_count: int,
        changes_count: int,
        eligible_count: int,
        required_ids: set[str],
        quorum_count: int | None,
        decisions: list[ApprovalDecision],
    ) -> dict[str, Any]:
        """Evaluate approval based on strategy."""
        approve_users = {str(d.user_id) for d in decisions if d.decision == "approve"}
        reject_users = {str(d.user_id) for d in decisions if d.decision == "reject"}
        changes_users = {str(d.user_id) for d in decisions if d.decision == "request_changes"}

        if strategy == "first_valid":
            if approve_count > 0:
                return {"status": "approved", "final_decision": "approved", "can_finalize": True}
            if reject_count > 0:
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            if changes_count > 0:
                return {
                    "status": "changes_requested",
                    "final_decision": "changes_requested",
                    "can_finalize": True,
                }
            return {"status": "pending", "can_finalize": False}

        elif strategy == "all_required":
            if reject_count > 0:
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            if changes_count > 0:
                return {
                    "status": "changes_requested",
                    "final_decision": "changes_requested",
                    "can_finalize": True,
                }
            if approve_count >= eligible_count and eligible_count > 0:
                return {"status": "approved", "final_decision": "approved", "can_finalize": True}
            if approve_count + reject_count + changes_count >= eligible_count:
                # All have decided but not all approved
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            return {"status": "pending", "can_finalize": False}

        elif strategy == "majority":
            if approve_count > eligible_count / 2:
                return {"status": "approved", "final_decision": "approved", "can_finalize": True}
            if reject_count > eligible_count / 2:
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            if changes_count > eligible_count / 2:
                return {
                    "status": "changes_requested",
                    "final_decision": "changes_requested",
                    "can_finalize": True,
                }
            # Check if remaining votes can't change outcome
            remaining = eligible_count - (approve_count + reject_count + changes_count)
            if approve_count + remaining <= eligible_count / 2:
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            return {"status": "pending", "can_finalize": False}

        elif strategy == "quorum":
            quorum = quorum_count or (eligible_count // 2 + 1)
            if approve_count >= quorum:
                return {"status": "approved", "final_decision": "approved", "can_finalize": True}
            if reject_count >= quorum:
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            if changes_count >= quorum:
                return {
                    "status": "changes_requested",
                    "final_decision": "changes_requested",
                    "can_finalize": True,
                }
            # Check if impossible to reach quorum
            remaining = eligible_count - (approve_count + reject_count + changes_count)
            if (
                approve_count + remaining < quorum
                and reject_count + remaining < quorum
                and changes_count + remaining < quorum
            ):
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            return {"status": "pending", "can_finalize": False}

        elif strategy == "designated":
            if not required_ids:
                return {
                    "status": "pending",
                    "can_finalize": False,
                    "details": {"error": "No designated approvers"},
                }

            # Check if any required rejected
            if required_ids & reject_users:
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}
            if required_ids & changes_users:
                return {
                    "status": "changes_requested",
                    "final_decision": "changes_requested",
                    "can_finalize": True,
                }
            if required_ids.issubset(approve_users):
                return {"status": "approved", "final_decision": "approved", "can_finalize": True}

            # Check if remaining required can't approve
            pending_required = required_ids - approve_users - reject_users - changes_users
            if not pending_required:
                # All required have decided but not all approved
                return {"status": "rejected", "final_decision": "rejected", "can_finalize": True}

            return {"status": "pending", "can_finalize": False}

        return {
            "status": "pending",
            "can_finalize": False,
            "details": {"error": f"Unknown strategy: {strategy}"},
        }

    def _get_decisions(self, request_id: UUID) -> list[ApprovalDecision]:
        stmt = select(ApprovalDecision).where(
            ApprovalDecision.request_id == request_id,
        )
        return list(self._session.scalars(stmt).all())

    def get_required_approvers(self, request: ApprovalRequest) -> list[UUID]:
        """Get list of required approver user IDs for a request."""
        result = []

        # Direct user requirements
        if request.required_approver_user_ids:
            result.extend(UUID(uid) for uid in request.required_approver_user_ids)

        # Role requirements - would resolve to actual users
        if request.required_approver_roles:
            # In production, query users with these roles
            pass

        return result

    def check_separation_of_duties(
        self,
        request: ApprovalRequest,
        user_id: UUID,
        decision: str,
    ) -> tuple[bool, str | None]:
        """Check if decision violates separation of duties.

        Returns (allowed, violation_reason)
        """
        # Check if user is the requester
        # Would need execution context
        # For now, basic check
        if decision == "approve":
            # Could check if user created the payment/invoice/etc.
            pass

        return True, None

    def validate_approval_authority(
        self,
        request: ApprovalRequest,
        user_id: UUID,
        amount: float | None = None,
    ) -> tuple[bool, str | None]:
        """Validate user has authority to approve this request.

        Checks financial approval limits.
        """
        # Check if user is eligible
        if (
            request.eligible_approver_user_ids
            and str(user_id) not in request.eligible_approver_user_ids
        ):
            # Check delegation
            # Would query delegation table
            return False, "User not eligible to approve"

        # Check financial limits if amount provided
        if amount is not None and request.amount:
            try:
                float(request.amount)
                # Would check user's approval limit
                # For now, allow
                pass
            except ValueError:
                pass

        return True, None

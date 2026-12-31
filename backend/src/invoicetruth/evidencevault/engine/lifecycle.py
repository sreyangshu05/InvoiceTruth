"""EvidenceVault Lifecycle Engine.

Implements the evidence lifecycle state machine with valid transitions,
transition permissions, and audit events.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.evidencevault.domain.models import EvidenceRecord
from invoicetruth.evidencevault.repository.records import EvidenceRecordRepository
from invoicetruth.evidencevault.service.audit import AuditService


@dataclass(frozen=True)
class LifecycleTransitionResult:
    """Result of a validated lifecycle transition."""

    evidence_record_id: UUID
    previous_status: str
    new_status: str
    actor_user_id: UUID
    organization_id: UUID
    correlation_id: str


class LifecycleEngine:
    """Evidence lifecycle state machine with transition validation."""

    # Valid lifecycle status values
    LIFECYCLE_STATUSES = frozenset(
        {
            "registered",
            "available",
            "processing",
            "verified",
            "restricted",
            "under_legal_hold",
            "archived",
            "expired",
            "quarantined",
            "unavailable",
        }
    )

    # Valid transitions: current_status -> set of valid target statuses
    VALID_TRANSITIONS = {
        "registered": frozenset({"available", "processing", "quarantined", "unavailable"}),
        "available": frozenset(
            {"processing", "verified", "restricted", "under_legal_hold", "archived", "quarantined"}
        ),
        "processing": frozenset({"verified", "available", "quarantined", "unavailable"}),
        "verified": frozenset({"restricted", "under_legal_hold", "archived", "available"}),
        "restricted": frozenset({"verified", "under_legal_hold", "archived"}),
        "under_legal_hold": frozenset({"restricted", "verified", "archived"}),
        "archived": frozenset({"expired"}),
        "expired": frozenset(),
        "quarantined": frozenset({"available", "processing", "unavailable"}),
        "unavailable": frozenset({"available", "quarantined"}),
    }

    # Transition permissions: (current, target) -> required permission or None (system)
    TRANSITION_PERMISSIONS = {
        ("registered", "available"): "evidence.manage",
        ("registered", "processing"): "evidence.verify",
        ("registered", "quarantined"): "evidence.manage",
        ("registered", "unavailable"): "evidence.manage",
        ("available", "processing"): "evidence.verify",
        ("available", "verified"): "evidence.verify",
        ("available", "restricted"): "evidence.manage",
        ("available", "under_legal_hold"): "legal_hold.manage",
        ("available", "archived"): "evidence.manage",
        ("available", "quarantined"): "evidence.manage",
        ("processing", "verified"): "evidence.verify",
        ("processing", "available"): "evidence.manage",
        ("processing", "quarantined"): "evidence.manage",
        ("processing", "unavailable"): "evidence.manage",
        ("verified", "restricted"): "evidence.manage",
        ("verified", "under_legal_hold"): "legal_hold.manage",
        ("verified", "archived"): "evidence.manage",
        ("verified", "available"): "evidence.manage",
        ("restricted", "verified"): "evidence.manage",
        ("restricted", "under_legal_hold"): "legal_hold.manage",
        ("restricted", "archived"): "evidence.manage",
        ("under_legal_hold", "restricted"): "legal_hold.manage",
        ("under_legal_hold", "verified"): "legal_hold.manage",
        ("under_legal_hold", "archived"): "legal_hold.manage",
        ("archived", "expired"): "evidence.manage",
    }

    # Transitions that require legal hold check
    LEGAL_HOLD_BLOCKED_TRANSITIONS = frozenset(
        [
            ("available", "archived"),
            ("verified", "archived"),
            ("restricted", "archived"),
            ("under_legal_hold", "archived"),
            ("restricted", "deleted"),
        ]
    )

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = EvidenceRecordRepository(session)
        self._auth = AuthorizationService(session)
        self._audit = AuditService(session)

    def get_valid_transitions(self, current_status: str) -> frozenset[str]:
        """Return valid target statuses for current status."""
        return self.VALID_TRANSITIONS.get(current_status, frozenset())

    def is_transition_allowed(
        self,
        current_status: str,
        target_status: str,
        actor_permissions: set[str],
        is_under_legal_hold: bool = False,
    ) -> tuple[bool, str | None]:
        """Check if transition is allowed. Returns (allowed, reason)."""
        if current_status not in self.LIFECYCLE_STATUSES:
            return False, f"Invalid current status: {current_status}"
        if target_status not in self.LIFECYCLE_STATUSES:
            return False, f"Invalid target status: {target_status}"

        allowed = self.VALID_TRANSITIONS.get(current_status, frozenset())
        if target_status not in allowed:
            return False, f"Transition from '{current_status}' to '{target_status}' not allowed"

        # Check legal hold
        if (
            is_under_legal_hold
            and (current_status, target_status) in self.LEGAL_HOLD_BLOCKED_TRANSITIONS
        ):
            return False, "Transition blocked by active legal hold"

        # Check permissions
        required_permission = self.TRANSITION_PERMISSIONS.get((current_status, target_status))
        if required_permission and required_permission not in actor_permissions:
            return False, f"Missing required permission: {required_permission}"

        return True, None

    def transition(
        self,
        evidence_record: EvidenceRecord,
        target_status: str,
        actor_user_id: UUID,
        correlation_id: str,
        reason_code: str | None = None,
    ) -> LifecycleTransitionResult:
        """Execute a lifecycle transition."""
        # Check permissions
        actor_permissions = self._get_actor_permissions(
            evidence_record.organization_id, actor_user_id
        )

        # Check legal hold
        is_under_hold = evidence_record.status == "under_legal_hold"

        allowed, reason = self.is_transition_allowed(
            evidence_record.status,
            target_status,
            actor_permissions,
            is_under_hold,
        )
        if not allowed:
            raise AppError(
                status=409,
                code="invalid_transition",
                title="Invalid transition",
                detail=reason
                or f"Transition from '{evidence_record.status}' to '{target_status}' not allowed",
            )

        previous_status = evidence_record.status
        evidence_record.status = target_status
        self._repo.update(evidence_record)

        # Record audit event
        audit = AuditService(self._session)
        audit.record_event(
            organization_id=evidence_record.organization_id,
            actor_user_id=actor_user_id,
            actor_type="human_user",
            action="evidence.lifecycle.transitioned",
            resource_type="evidence_record",
            resource_id=evidence_record.id,
            outcome="success",
            correlation_id=correlation_id,
            source_module="evidencevault",
            previous_values={"status": previous_status},
            new_values={"status": target_status},
            reason_code=reason_code,
        )

        return LifecycleTransitionResult(
            evidence_record_id=evidence_record.id,
            previous_status=previous_status,
            new_status=target_status,
            actor_user_id=actor_user_id,
            organization_id=evidence_record.organization_id,
            correlation_id=correlation_id,
        )

    def _get_actor_permissions(self, organization_id: UUID, user_id: UUID) -> set[str]:
        """Get effective permissions for actor in organization."""
        from sqlalchemy import select

        from invoicetruth.db.models import Membership, Role, RolePermission

        stmt = (
            select(RolePermission.permission)
            .join(Role, Role.id == RolePermission.role_id)
            .join(Membership, Membership.role == Role.name)
            .where(
                Membership.user_id == user_id,
                Membership.organization_id == organization_id,
                Membership.status == "active",
                Membership.is_deleted.is_(False),
                Role.organization_id == organization_id,
                Role.is_deleted.is_(False),
            )
        )
        return set(self._session.scalars(stmt).all())

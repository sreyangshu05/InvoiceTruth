"""EvidenceVault Governance repositories."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    LegalHold,
    RetentionPolicy,
)


class RetentionPolicyRepository:
    """Repository for retention policies."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, policy: RetentionPolicy) -> RetentionPolicy:
        self._session.add(policy)
        self._session.flush()
        return policy

    def get_by_id(self, organization_id: UUID, policy_id: UUID) -> RetentionPolicy | None:
        stmt = select(RetentionPolicy).where(
            RetentionPolicy.id == policy_id,
            RetentionPolicy.organization_id == organization_id,
        )
        return self._session.scalar(stmt)

    def get_active_policy(
        self, organization_id: UUID, evidence_category: str
    ) -> RetentionPolicy | None:
        stmt = (
            select(RetentionPolicy)
            .where(
                RetentionPolicy.organization_id == organization_id,
                RetentionPolicy.evidence_category == evidence_category,
                RetentionPolicy.is_active.is_(True),
            )
            .order_by(RetentionPolicy.version_number.desc())
        )
        return self._session.scalar(stmt)

    def list_policies(
        self,
        organization_id: UUID,
        evidence_category: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[RetentionPolicy]:
        stmt = select(RetentionPolicy).where(
            RetentionPolicy.organization_id == organization_id,
        )
        if evidence_category:
            stmt = stmt.where(RetentionPolicy.evidence_category == evidence_category)
        if is_active is not None:
            stmt = stmt.where(RetentionPolicy.is_active.is_(is_active))
        stmt = (
            stmt.order_by(RetentionPolicy.evidence_category, RetentionPolicy.version_number.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def get_policy_version(
        self, organization_id: UUID, evidence_category: str, version_number: int
    ) -> RetentionPolicy | None:
        stmt = select(RetentionPolicy).where(
            RetentionPolicy.organization_id == organization_id,
            RetentionPolicy.evidence_category == evidence_category,
            RetentionPolicy.version_number == version_number,
        )
        return self._session.scalar(stmt)

    def get_previous_version(self, policy: RetentionPolicy) -> RetentionPolicy | None:
        if policy.previous_version_id:
            return self._session.get(RetentionPolicy, policy.previous_version_id)
        return None

    def update(self, policy: RetentionPolicy) -> RetentionPolicy:
        policy.updated_at = datetime.now(UTC)
        self._session.add(policy)
        self._session.flush()
        return policy

    def deactivate(self, policy: RetentionPolicy) -> RetentionPolicy:
        policy.is_active = False
        policy.updated_at = datetime.now(UTC)
        self._session.add(policy)
        self._session.flush()
        return policy


class LegalHoldRepository:
    """Repository for legal holds."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, hold: LegalHold) -> LegalHold:
        self._session.add(hold)
        self._session.flush()
        return hold

    def get_by_id(self, organization_id: UUID, hold_id: UUID) -> LegalHold | None:
        stmt = select(LegalHold).where(
            LegalHold.id == hold_id,
            LegalHold.organization_id == organization_id,
        )
        return self._session.scalar(stmt)

    def list_holds(
        self,
        organization_id: UUID,
        status: str | None = None,
        requested_by_user_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[LegalHold]:
        stmt = select(LegalHold).where(
            LegalHold.organization_id == organization_id,
        )
        if status:
            stmt = stmt.where(LegalHold.status == status)
        if requested_by_user_id:
            stmt = stmt.where(LegalHold.requested_by_user_id == requested_by_user_id)
        stmt = stmt.order_by(LegalHold.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_active_holds(self, organization_id: UUID) -> list[LegalHold]:
        """Get active legal holds whose time bounds currently apply."""
        now = datetime.now(UTC)
        stmt = select(LegalHold).where(
            LegalHold.organization_id == organization_id,
            LegalHold.status == "active",
            LegalHold.starts_at <= now,
            (LegalHold.ends_at.is_(None)) | (LegalHold.ends_at > now),
        )
        stmt = stmt.order_by(LegalHold.starts_at.asc())
        return list(self._session.scalars(stmt).all())

    def get_expiring_holds(self, organization_id: UUID, within_days: int = 30) -> list[LegalHold]:
        now = datetime.now(UTC)
        threshold = now + timedelta(days=within_days)
        stmt = select(LegalHold).where(
            LegalHold.organization_id == organization_id,
            LegalHold.status == "active",
            LegalHold.starts_at <= threshold,
            LegalHold.ends_at.is_not(None),
            LegalHold.ends_at > now,
            LegalHold.ends_at <= threshold,
        )
        return list(self._session.scalars(stmt).all())

    def activate(self, hold: LegalHold, approver_user_id: UUID) -> LegalHold:
        if hold.status != "pending_approval":
            raise ValueError("Only a pending legal hold can be approved.")
        if hold.requested_by_user_id == approver_user_id:
            raise ValueError("The requester cannot approve their own legal hold.")
        hold.status = "active"
        hold.approved_by_user_id = approver_user_id
        hold.approved_at = datetime.now(UTC)
        self._session.add(hold)
        self._session.flush()
        return hold

    def reject(self, hold: LegalHold, reason: str | None = None) -> LegalHold:
        if hold.status != "pending_approval":
            raise ValueError("Only a pending legal hold can be rejected.")
        hold.status = "rejected"
        if reason:
            hold.hold_metadata = {**(hold.hold_metadata or {}), "rejection_reason": reason}
        self._session.add(hold)
        self._session.flush()
        return hold

    def release(
        self, hold: LegalHold, releaser_user_id: UUID, reason: str | None = None
    ) -> LegalHold:
        if hold.status != "active":
            raise ValueError("Only an active legal hold can be released.")
        hold.status = "released"
        hold.released_at = datetime.now(UTC)
        hold.released_by_user_id = releaser_user_id
        if reason:
            hold.hold_metadata = {**(hold.hold_metadata or {}), "release_reason": reason}
        self._session.add(hold)
        self._session.flush()
        return hold

    def update_scope(self, hold: LegalHold, scope_definition: dict, user_id: UUID) -> LegalHold:
        if hold.status != "pending_approval":
            raise ValueError(
                "An approved legal hold cannot be narrowed or edited; create a new hold."
            )
        hold.scope_definition = scope_definition
        hold.hold_metadata = {
            **(hold.hold_metadata or {}),
            "scope_updated_by": str(user_id),
            "scope_updated_at": datetime.now(UTC).isoformat(),
        }
        self._session.add(hold)
        self._session.flush()
        return hold

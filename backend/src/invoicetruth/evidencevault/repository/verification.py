"""EvidenceVault Verification & Access repositories."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    EvidenceAccessEvent,
    EvidenceVerification,
)


class EvidenceVerificationRepository:
    """Repository for evidence verifications."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, verification: EvidenceVerification) -> EvidenceVerification:
        self._session.add(verification)
        self._session.flush()
        return verification

    def get_by_id(self, verification_id: UUID) -> EvidenceVerification | None:
        return self._session.get(EvidenceVerification, verification_id)

    def get_latest_for_version(
        self, evidence_version_id: UUID, verification_type: str | None = None
    ) -> EvidenceVerification | None:
        stmt = select(EvidenceVerification).where(
            EvidenceVerification.evidence_version_id == evidence_version_id,
        )
        if verification_type:
            stmt = stmt.where(EvidenceVerification.verification_type == verification_type)
        stmt = stmt.order_by(EvidenceVerification.verified_at.desc().nullslast())
        return self._session.scalar(stmt)

    def list_by_record(
        self,
        organization_id: UUID,
        evidence_record_id: UUID,
        verification_type: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Any]:
        stmt = select(EvidenceVerification).where(
            EvidenceVerification.organization_id == organization_id,
            EvidenceVerification.evidence_record_id == evidence_record_id,
        )
        if verification_type:
            stmt = stmt.where(EvidenceVerification.verification_type == verification_type)
        if status:
            stmt = stmt.where(EvidenceVerification.status == status)
        stmt = stmt.order_by(EvidenceVerification.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def list_by_version(
        self, evidence_version_id: UUID, verification_type: str | None = None
    ) -> list[Any]:
        stmt = select(EvidenceVerification).where(
            EvidenceVerification.evidence_version_id == evidence_version_id,
        )
        if verification_type:
            stmt = stmt.where(EvidenceVerification.verification_type == verification_type)
        return list(self._session.scalars(stmt).all())

    def list_pending(self, organization_id: UUID, limit: int = 100) -> list[Any]:
        stmt = (
            select(EvidenceVerification)
            .where(
                EvidenceVerification.organization_id == organization_id,
                EvidenceVerification.status.in_(["pending", "requires_review"]),
            )
            .order_by(EvidenceVerification.created_at.asc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def list_failed(self, organization_id: UUID, limit: int = 100) -> list[Any]:
        stmt = (
            select(EvidenceVerification)
            .where(
                EvidenceVerification.organization_id == organization_id,
                EvidenceVerification.status == "failed",
            )
            .order_by(EvidenceVerification.verified_at.desc().nullslast())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def update(self, verification: EvidenceVerification) -> EvidenceVerification:
        self._session.add(verification)
        self._session.flush()
        return verification


class EvidenceAccessEventRepository:
    """Repository for evidence access events."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, event: EvidenceAccessEvent) -> EvidenceAccessEvent:
        self._session.add(event)
        self._session.flush()
        return event

    def get_by_id(self, event_id: UUID) -> EvidenceAccessEvent | None:
        return self._session.get(EvidenceAccessEvent, event_id)

    def list_by_record(
        self,
        organization_id: UUID,
        evidence_record_id: UUID,
        access_type: str | None = None,
        outcome: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Any]:
        stmt = select(EvidenceAccessEvent).where(
            EvidenceAccessEvent.organization_id == organization_id,
            EvidenceAccessEvent.evidence_record_id == evidence_record_id,
        )
        if access_type:
            stmt = stmt.where(EvidenceAccessEvent.access_type == access_type)
        if outcome:
            stmt = stmt.where(EvidenceAccessEvent.outcome == outcome)
        stmt = stmt.order_by(EvidenceAccessEvent.occurred_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def list_by_actor(
        self,
        organization_id: UUID,
        actor_user_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Any]:
        stmt = (
            select(EvidenceAccessEvent)
            .where(
                EvidenceAccessEvent.organization_id == organization_id,
                EvidenceAccessEvent.actor_user_id == actor_user_id,
            )
            .order_by(EvidenceAccessEvent.occurred_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def list_by_organization(
        self,
        organization_id: UUID,
        access_type: str | None = None,
        outcome: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Any]:
        stmt = select(EvidenceAccessEvent).where(
            EvidenceAccessEvent.organization_id == organization_id,
        )
        if access_type:
            stmt = stmt.where(EvidenceAccessEvent.access_type == access_type)
        if outcome:
            stmt = stmt.where(EvidenceAccessEvent.outcome == outcome)
        stmt = stmt.order_by(EvidenceAccessEvent.occurred_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def list_denied_access(self, organization_id: UUID, limit: int = 100) -> list[Any]:
        stmt = (
            select(EvidenceAccessEvent)
            .where(
                EvidenceAccessEvent.organization_id == organization_id,
                EvidenceAccessEvent.outcome == "denied",
            )
            .order_by(EvidenceAccessEvent.occurred_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def list_failed_access(self, organization_id: UUID, limit: int = 100) -> list[Any]:
        stmt = (
            select(EvidenceAccessEvent)
            .where(
                EvidenceAccessEvent.organization_id == organization_id,
                EvidenceAccessEvent.outcome == "failure",
            )
            .order_by(EvidenceAccessEvent.occurred_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

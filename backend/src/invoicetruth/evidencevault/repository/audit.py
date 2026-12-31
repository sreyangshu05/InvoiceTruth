"""EvidenceVault Audit repositories."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    AuditChain,
    AuditEvent,
    IntegrityCheckpoint,
)


class AuditEventRepository:
    """Repository for audit events."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, event: AuditEvent) -> AuditEvent:
        self._session.add(event)
        self._session.flush()
        return event

    def get_by_id(self, event_id: UUID) -> AuditEvent | None:
        return self._session.get(AuditEvent, event_id)

    def list_by_organization(
        self,
        organization_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        action: str | None = None,
        actor_user_id: UUID | None = None,
        outcome: str | None = None,
        source_module: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditEvent]:
        stmt = select(AuditEvent).where(
            AuditEvent.organization_id == organization_id,
        )
        if resource_type:
            stmt = stmt.where(AuditEvent.resource_type == resource_type)
        if resource_id:
            stmt = stmt.where(AuditEvent.resource_id == resource_id)
        if action:
            stmt = stmt.where(AuditEvent.action == action)
        if actor_user_id:
            stmt = stmt.where(AuditEvent.actor_user_id == actor_user_id)
        if outcome:
            stmt = stmt.where(AuditEvent.outcome == outcome)
        if source_module:
            stmt = stmt.where(AuditEvent.source_module == source_module)
        if start_date:
            stmt = stmt.where(AuditEvent.occurred_at >= start_date)
        if end_date:
            stmt = stmt.where(AuditEvent.occurred_at <= end_date)
        stmt = stmt.order_by(AuditEvent.occurred_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def list_by_resource(self, resource_type: str, resource_id: UUID) -> list[AuditEvent]:
        stmt = (
            select(AuditEvent)
            .where(
                AuditEvent.resource_type == resource_type,
                AuditEvent.resource_id == resource_id,
            )
            .order_by(AuditEvent.occurred_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def list_by_correlation(self, correlation_id: str) -> list[AuditEvent]:
        stmt = (
            select(AuditEvent)
            .where(
                AuditEvent.correlation_id == correlation_id,
            )
            .order_by(AuditEvent.occurred_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def count_by_organization(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> int:
        stmt = select(func.count(AuditEvent.id)).where(
            AuditEvent.organization_id == organization_id,
        )
        if start_date:
            stmt = stmt.where(AuditEvent.occurred_at >= start_date)
        if end_date:
            stmt = stmt.where(AuditEvent.occurred_at <= end_date)
        return self._session.scalar(stmt) or 0


class AuditChainRepository:
    """Repository for audit chains."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, chain: AuditChain) -> AuditChain:
        self._session.add(chain)
        self._session.flush()
        return chain

    def get_by_id(self, chain_id: UUID) -> AuditChain | None:
        return self._session.get(AuditChain, chain_id)

    def get_by_chain_id(self, chain_id: UUID) -> list[AuditChain]:
        stmt = (
            select(AuditChain)
            .where(
                AuditChain.chain_id == chain_id,
            )
            .order_by(AuditChain.sequence_number.asc())
        )
        return list(self._session.scalars(stmt).all())

    def get_last_in_chain(self, chain_id: UUID) -> AuditChain | None:
        stmt = (
            select(AuditChain)
            .where(
                AuditChain.chain_id == chain_id,
            )
            .order_by(AuditChain.sequence_number.desc())
        )
        return self._session.scalar(stmt)

    def get_by_event(self, audit_event_id: UUID) -> AuditChain | None:
        stmt = select(AuditChain).where(
            AuditChain.audit_event_id == audit_event_id,
        )
        return self._session.scalar(stmt)

    def list_chains(
        self,
        organization_id: UUID,
        chain_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditChain]:
        stmt = select(AuditChain).where(
            AuditChain.organization_id == organization_id,
        )
        if chain_type:
            stmt = stmt.where(AuditChain.chain_type == chain_type)
        stmt = stmt.order_by(AuditChain.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_chain_stats(self, chain_id: UUID) -> dict[str, Any]:
        """Get statistics for an audit chain."""
        chain_events = self.get_by_chain_id(chain_id)
        if not chain_events:
            return {"event_count": 0, "sequence_range": None, "hash": None}

        seq_numbers = [e.sequence_number for e in chain_events]
        return {
            "event_count": len(chain_events),
            "sequence_range": (min(seq_numbers), max(seq_numbers)),
            "first_hash": chain_events[0].previous_hash if chain_events else None,
            "last_hash": chain_events[-1].current_hash if chain_events else None,
            "chain_type": chain_events[0].chain_type if chain_events else None,
        }


class IntegrityCheckpointRepository:
    """Repository for integrity checkpoints."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, checkpoint: IntegrityCheckpoint) -> IntegrityCheckpoint:
        self._session.add(checkpoint)
        self._session.flush()
        return checkpoint

    def get_by_id(self, checkpoint_id: UUID) -> IntegrityCheckpoint | None:
        return self._session.get(IntegrityCheckpoint, checkpoint_id)

    def list_by_chain(
        self, chain_id: UUID, limit: int = 50, offset: int = 0
    ) -> list[IntegrityCheckpoint]:
        stmt = (
            select(IntegrityCheckpoint)
            .where(
                IntegrityCheckpoint.chain_id == chain_id,
            )
            .order_by(IntegrityCheckpoint.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def list_by_organization(
        self,
        organization_id: UUID,
        checkpoint_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[IntegrityCheckpoint]:
        stmt = select(IntegrityCheckpoint).where(
            IntegrityCheckpoint.organization_id == organization_id,
        )
        if checkpoint_type:
            stmt = stmt.where(IntegrityCheckpoint.checkpoint_type == checkpoint_type)
        stmt = stmt.order_by(IntegrityCheckpoint.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_latest_for_chain(self, chain_id: UUID) -> IntegrityCheckpoint | None:
        stmt = (
            select(IntegrityCheckpoint)
            .where(
                IntegrityCheckpoint.chain_id == chain_id,
            )
            .order_by(IntegrityCheckpoint.created_at.desc())
        )
        return self._session.scalar(stmt)

    def get_by_type(self, organization_id: UUID, checkpoint_type: str) -> list[IntegrityCheckpoint]:
        stmt = (
            select(IntegrityCheckpoint)
            .where(
                IntegrityCheckpoint.organization_id == organization_id,
                IntegrityCheckpoint.checkpoint_type == checkpoint_type,
            )
            .order_by(IntegrityCheckpoint.created_at.desc())
        )
        return list(self._session.scalars(stmt).all())

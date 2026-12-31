"""EvidenceVault Audit Chain Engine.

Implements cryptographic hash chain for tamper-evident audit trail.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    AuditChain,
    AuditEvent,
    IntegrityCheckpoint,
)
from invoicetruth.evidencevault.engine.checksum import ChecksumEngine


class AuditChainEngine:
    """Manages cryptographic audit hash chains for tamper-evident audit trails."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._checksum = ChecksumEngine(session)

    def initialize_chain(
        self,
        organization_id: UUID,
        chain_type: str = "evidence_audit",
        chain_id: UUID | None = None,
    ) -> AuditChain:
        """Create the first entry in a new audit chain."""
        if chain_id is None:
            chain_id = uuid.uuid4()

        # Create genesis event
        genesis_event = AuditEvent(
            organization_id=organization_id,
            actor_user_id=None,
            actor_type="system_service",
            action="chain_initialized",
            resource_type="audit_chain",
            resource_id=chain_id,
            outcome="success",
            source_module="evidencevault",
            new_values={"chain_type": chain_type, "genesis": True},
        )
        self._session.add(genesis_event)
        self._session.flush()

        # Calculate genesis hash using event hash (for verification consistency)
        genesis_hash = self._calculate_event_hash(
            audit_event=genesis_event,
            sequence_number=1,
            previous_hash=None,
        )

        # Create genesis chain entry
        genesis_chain = AuditChain(
            organization_id=organization_id,
            chain_id=chain_id,
            audit_event_id=genesis_event.id,
            sequence_number=1,
            previous_hash=None,
            current_hash=genesis_hash,
            chain_type=chain_type,
        )
        return genesis_chain

    def _calculate_genesis_hash(self, chain_id: UUID, chain_type: str) -> str:
        """Calculate genesis hash for chain initialization."""
        data = {
            "chain_id": str(chain_id),
            "chain_type": chain_type,
            "genesis": True,
        }
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    def append_event(
        self,
        chain_id: UUID,
        audit_event: AuditEvent,
        previous_chain: AuditChain | None = None,
    ) -> AuditChain:
        """Append an audit event to the chain."""
        if previous_chain is None:
            # Get last entry in chain
            previous_chain = self._get_last_in_chain(audit_event.organization_id, chain_id)

        if previous_chain is None:
            # This is the first event after genesis
            sequence_number = 2
            previous_hash = None
        else:
            sequence_number = previous_chain.sequence_number + 1
            previous_hash = previous_chain.current_hash

        # Calculate current hash
        current_hash = self._calculate_event_hash(
            audit_event=audit_event,
            sequence_number=sequence_number,
            previous_hash=previous_hash,
        )

        chain_entry = AuditChain(
            organization_id=audit_event.organization_id,
            chain_id=chain_id,
            audit_event_id=audit_event.id,
            sequence_number=sequence_number,
            previous_hash=previous_hash,
            current_hash=current_hash,
            chain_type="evidence_audit",  # Would come from context
        )
        return chain_entry

    def _calculate_event_hash(
        self,
        audit_event: AuditEvent,
        sequence_number: int,
        previous_hash: str | None,
    ) -> str:
        """Calculate hash for audit event in chain."""
        canonical = {
            "chain_sequence": sequence_number,
            "previous_hash": previous_hash,
            "event_id": str(audit_event.id),
            "organization_id": str(audit_event.organization_id),
            "actor_user_id": str(audit_event.actor_user_id) if audit_event.actor_user_id else None,
            "actor_type": audit_event.actor_type,
            "action": audit_event.action,
            "resource_type": audit_event.resource_type,
            "resource_id": str(audit_event.resource_id),
            "outcome": audit_event.outcome,
            "correlation_id": audit_event.correlation_id,
            "source_module": audit_event.source_module,
            "previous_values": audit_event.previous_values,
            "new_values": audit_event.new_values,
            "reason_code": audit_event.reason_code,
            "occurred_at": audit_event.occurred_at.isoformat() if audit_event.occurred_at else None,
        }
        return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()

    def _get_last_in_chain(self, organization_id: UUID, chain_id: UUID) -> AuditChain | None:
        """Get the last entry in an audit chain."""
        from invoicetruth.evidencevault.repository.audit import AuditChainRepository

        repo = AuditChainRepository(self._session)
        return repo.get_last_in_chain(chain_id)

    def verify_chain(self, chain_id: UUID) -> dict[str, Any]:
        """Verify the integrity of an audit chain.

        Returns verification result with details.
        """
        entries = self._get_chain_entries(chain_id)

        if not entries:
            return {
                "valid": True,
                "chain_id": str(chain_id),
                "event_count": 0,
                "errors": [],
            }

        errors = []
        previous_hash = None

        for i, entry in enumerate(entries):
            expected_sequence = i + 1

            # Check sequence number
            if entry.sequence_number != expected_sequence:
                errors.append(
                    {
                        "type": "sequence_mismatch",
                        "position": i,
                        "expected": expected_sequence,
                        "actual": entry.sequence_number,
                    }
                )

            # Verify previous hash
            if i == 0:
                # Genesis entry - skip genesis hash check, current hash check will verify it
                pass
            else:
                if entry.previous_hash != previous_hash:
                    errors.append(
                        {
                            "type": "previous_hash_mismatch",
                            "position": i,
                            "expected": previous_hash,
                            "actual": entry.previous_hash,
                        }
                    )

            # Verify current hash
            audit_event = (
                self._session.get(AuditEvent, entry.audit_event_id)
                if entry.audit_event_id
                else None
            )
            if audit_event:
                expected_hash = self._calculate_event_hash(
                    audit_event, entry.sequence_number, previous_hash
                )
                if entry.current_hash != expected_hash:
                    errors.append(
                        {
                            "type": "current_hash_mismatch",
                            "position": i,
                            "expected": expected_hash,
                            "actual": entry.current_hash,
                        }
                    )

            previous_hash = entry.current_hash

        return {
            "valid": len(errors) == 0,
            "chain_id": str(chain_id),
            "event_count": len(entries),
            "errors": errors,
        }

    def _get_chain_entries(self, chain_id: UUID) -> list[AuditChain]:
        from invoicetruth.evidencevault.repository.audit import AuditChainRepository

        repo = AuditChainRepository(self._session)
        return repo.get_by_chain_id(chain_id)

    def create_checkpoint(
        self,
        organization_id: UUID,
        chain_id: UUID,
        checkpoint_type: str = "periodic",
        external_reference: str | None = None,
        verified_by_user_id: UUID | None = None,
    ) -> IntegrityCheckpoint:
        """Create an integrity checkpoint for an audit chain."""
        last_entry = self._get_last_in_chain(organization_id, chain_id)

        if not last_entry:
            raise ValueError("Cannot create checkpoint for empty chain")

        checkpoint = IntegrityCheckpoint(
            organization_id=organization_id,
            chain_id=chain_id,
            checkpoint_hash=last_entry.current_hash,
            last_event_id=last_entry.audit_event_id,
            last_sequence_number=last_entry.sequence_number,
            checkpoint_type=checkpoint_type,
            external_reference=external_reference,
            verified_by_user_id=verified_by_user_id,
            verified_at=datetime.now(UTC),
        )
        self._session.add(checkpoint)
        self._session.flush()
        return checkpoint

    def verify_checkpoint(self, checkpoint: IntegrityCheckpoint) -> dict[str, Any]:
        """Verify an integrity checkpoint against the chain."""
        chain_id = checkpoint.chain_id
        verification = self.verify_chain(chain_id)

        # Check if checkpoint hash matches
        last_entry = self._get_last_in_chain(checkpoint.organization_id, chain_id)
        if not last_entry:
            return {"valid": False, "error": "Chain is empty"}

        checkpoint_matches = checkpoint.checkpoint_hash == last_entry.current_hash
        checkpoint_sequence_matches = checkpoint.last_sequence_number == last_entry.sequence_number

        return {
            "valid": verification["valid"] and checkpoint_matches and checkpoint_sequence_matches,
            "chain_verification": verification,
            "checkpoint_hash_matches": checkpoint_matches,
            "checkpoint_sequence_matches": checkpoint_sequence_matches,
            "checkpoint_hash": checkpoint.checkpoint_hash,
            "chain_current_hash": last_entry.current_hash,
            "checkpoint_sequence": checkpoint.last_sequence_number,
            "chain_sequence": last_entry.sequence_number,
        }

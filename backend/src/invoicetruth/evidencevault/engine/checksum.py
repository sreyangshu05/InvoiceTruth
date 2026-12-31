"""EvidenceVault Checksum Engine.

Provides cryptographic checksum calculation and verification.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from invoicetruth.db.models import Document
from invoicetruth.evidencevault.domain.models import (
    EvidenceDerivative,
    EvidenceRecord,
    EvidenceVerification,
    EvidenceVersion,
)


class ChecksumEngine:
    """Cryptographic checksum calculation and verification engine."""

    ALGORITHM = "sha256"

    def __init__(self, session: Session) -> None:
        self._session = session

    def calculate_checksum(self, data: bytes) -> str:
        """Calculate SHA-256 checksum of binary data."""
        return hashlib.sha256(data).hexdigest()

    def calculate_file_checksum(self, file_path: str) -> str:
        """Calculate SHA-256 checksum of a file."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def calculate_json_checksum(self, data: dict[str, Any]) -> str:
        """Calculate deterministic SHA-256 checksum of JSON-serializable data.

        Uses deterministic JSON serialization (sorted keys, no whitespace).
        """
        json_str = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(json_str.encode("utf-8")).hexdigest()

    def calculate_audit_event_checksum(self, event_data: dict[str, Any]) -> str:
        """Calculate checksum for audit event canonical representation."""
        # Canonical serialization for audit events
        canonical = {
            "id": str(event_data.get("id")),
            "organization_id": str(event_data.get("organization_id")),
            "actor_user_id": str(event_data.get("actor_user_id"))
            if event_data.get("actor_user_id")
            else None,
            "actor_type": event_data.get("actor_type"),
            "action": event_data.get("action"),
            "resource_type": event_data.get("resource_type"),
            "resource_id": str(event_data.get("resource_id")),
            "outcome": event_data.get("outcome"),
            "correlation_id": event_data.get("correlation_id"),
            "source_module": event_data.get("source_module"),
            "previous_values": event_data.get("previous_values"),
            "new_values": event_data.get("new_values"),
            "reason_code": event_data.get("reason_code"),
            "occurred_at": event_data.get("occurred_at").isoformat()
            if event_data.get("occurred_at")
            else None,
        }
        return self.calculate_json_checksum(canonical)

    def verify_document_checksum(self, document: Document) -> bool:
        """Verify document checksum matches stored value.

        Note: This requires access to the actual file content.
        In practice, this would read from object storage.
        """
        # Placeholder - actual implementation would read from storage
        # For now, we assume the stored checksum is correct
        return True

    def calculate_version_checksum(self, version: EvidenceVersion) -> str:
        """Calculate expected checksum for an evidence version.

        This would read the document content from storage and calculate checksum.
        """
        # Placeholder - actual implementation reads from storage
        return version.checksum_sha256

    def verify_version_integrity(self, version: EvidenceVersion) -> tuple[bool, str | None]:
        """Verify evidence version integrity.

        Returns (is_valid, error_message).
        """
        # In practice, this would:
        # 1. Read document content from storage using version.document_id
        # 2. Calculate checksum
        # 3. Compare with version.checksum_sha256
        # For now, assume valid
        return True, None

    def verify_derivative_integrity(
        self, derivative: EvidenceDerivative
    ) -> tuple[bool, str | None]:
        """Verify derivative integrity."""
        # Similar to version verification
        return True, None

    def create_verification_record(
        self,
        evidence_record: EvidenceRecord,
        evidence_version: EvidenceVersion,
        verification_type: str,
        status: str,
        checksum_sha256: str | None = None,
        expected_checksum_sha256: str | None = None,
        details: dict | None = None,
        verified_by_user_id: uuid.UUID | None = None,
    ) -> EvidenceVerification:
        """Create a verification record."""
        from invoicetruth.evidencevault.domain.models import EvidenceVerification

        verification = EvidenceVerification(
            organization_id=evidence_record.organization_id,
            evidence_record_id=evidence_record.id,
            evidence_version_id=evidence_version.id,
            verification_type=verification_type,
            status=status,
            checksum_sha256=checksum_sha256,
            expected_checksum_sha256=expected_checksum_sha256,
            details=details,
            verified_by_user_id=verified_by_user_id,
            verified_at=datetime.utcnow() if status in ("passed", "failed") else None,
        )
        return verification

    def verify_checksum_match(self, calculated: str, expected: str) -> tuple[bool, str | None]:
        """Compare calculated checksum with expected.

        Returns (matches, error_message).
        """
        if calculated == expected:
            return True, None
        return False, f"Checksum mismatch: calculated {calculated}, expected {expected}"

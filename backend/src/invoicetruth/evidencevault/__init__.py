"""EvidenceVault — Evidence Management, Immutable Audit Trails & Financial Traceability.

M09 — EvidenceVault
Phase 14: Evidence Management, Immutable Audit Trails & Financial Traceability

Provides a secure, tamper-evident, traceable and auditable evidence management system.
"""

from __future__ import annotations

from invoicetruth.evidencevault.api import evidencevault_router
from invoicetruth.evidencevault.domain.models import (
    AuditChain,
    # Audit & tamper evidence
    AuditEvent,
    EvidenceAccessEvent,
    EvidenceBundle,
    EvidenceBundleItem,
    # Collections & bundles
    EvidenceCollection,
    EvidenceCollectionItem,
    EvidenceDerivative,
    # Exports
    EvidenceExport,
    EvidenceExportItem,
    # Core evidence
    EvidenceRecord,
    EvidenceReference,
    EvidenceRelationship,
    # Verification & integrity
    EvidenceVerification,
    EvidenceVersion,
    IntegrityCheckpoint,
    LegalHold,
    # Governance
    RetentionPolicy,
)

__all__ = [
    # API Router
    "evidencevault_router",
    # Core evidence
    "EvidenceRecord",
    "EvidenceReference",
    "EvidenceVersion",
    "EvidenceDerivative",
    "EvidenceRelationship",
    # Collections & bundles
    "EvidenceCollection",
    "EvidenceCollectionItem",
    "EvidenceBundle",
    "EvidenceBundleItem",
    # Verification & integrity
    "EvidenceVerification",
    "EvidenceAccessEvent",
    # Audit & tamper evidence
    "AuditEvent",
    "AuditChain",
    "IntegrityCheckpoint",
    # Governance
    "RetentionPolicy",
    "LegalHold",
    # Exports
    "EvidenceExport",
    "EvidenceExportItem",
]

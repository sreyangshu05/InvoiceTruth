"""EvidenceVault repository layer."""

from __future__ import annotations

from invoicetruth.evidencevault.repository.audit import (
    AuditChainRepository,
    AuditEventRepository,
    IntegrityCheckpointRepository,
)
from invoicetruth.evidencevault.repository.collections import (
    EvidenceBundleItemRepository,
    EvidenceBundleRepository,
    EvidenceCollectionItemRepository,
    EvidenceCollectionRepository,
)
from invoicetruth.evidencevault.repository.exports import (
    EvidenceExportItemRepository,
    EvidenceExportRepository,
)
from invoicetruth.evidencevault.repository.governance import (
    LegalHoldRepository,
    RetentionPolicyRepository,
)
from invoicetruth.evidencevault.repository.records import (
    EvidenceDerivativeRepository,
    EvidenceRecordRepository,
    EvidenceReferenceRepository,
    EvidenceVersionRepository,
)
from invoicetruth.evidencevault.repository.relationships import (
    EvidenceRelationshipRepository,
)
from invoicetruth.evidencevault.repository.verification import (
    EvidenceAccessEventRepository,
    EvidenceVerificationRepository,
)

__all__ = [
    # Records
    "EvidenceRecordRepository",
    "EvidenceReferenceRepository",
    "EvidenceVersionRepository",
    "EvidenceDerivativeRepository",
    # Relationships
    "EvidenceRelationshipRepository",
    # Collections & Bundles
    "EvidenceCollectionRepository",
    "EvidenceCollectionItemRepository",
    "EvidenceBundleRepository",
    "EvidenceBundleItemRepository",
    # Verification & Access
    "EvidenceVerificationRepository",
    "EvidenceAccessEventRepository",
    # Audit
    "AuditEventRepository",
    "AuditChainRepository",
    "IntegrityCheckpointRepository",
    # Governance
    "RetentionPolicyRepository",
    "LegalHoldRepository",
    # Exports
    "EvidenceExportRepository",
    "EvidenceExportItemRepository",
]

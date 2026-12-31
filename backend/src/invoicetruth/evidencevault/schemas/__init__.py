"""EvidenceVault Pydantic schemas."""

from __future__ import annotations

from invoicetruth.evidencevault.schemas.audit import (
    AuditChainResponse,
    AuditEventCreate,
    AuditEventResponse,
    IntegrityCheckpointCreate,
    IntegrityCheckpointResponse,
)
from invoicetruth.evidencevault.schemas.collections import (
    EvidenceBundleCreate,
    EvidenceBundleItemCreate,
    EvidenceBundleItemResponse,
    EvidenceBundleResponse,
    EvidenceCollectionCreate,
    EvidenceCollectionItemCreate,
    EvidenceCollectionItemResponse,
    EvidenceCollectionResponse,
    EvidenceCollectionUpdate,
)
from invoicetruth.evidencevault.schemas.dashboard import (
    DashboardOverviewResponse,
)
from invoicetruth.evidencevault.schemas.exports import (
    EvidenceExportCreate,
    EvidenceExportItemResponse,
    EvidenceExportResponse,
    EvidenceExportVerifyResponse,
)
from invoicetruth.evidencevault.schemas.governance import (
    LegalHoldAction,
    LegalHoldCreate,
    LegalHoldResponse,
    LegalHoldUpdate,
    RetentionComplianceResponse,
    RetentionPolicyCreate,
    RetentionPolicyResponse,
    RetentionPolicyUpdate,
)
from invoicetruth.evidencevault.schemas.records import (
    EvidenceRecordCreate,
    EvidenceRecordResponse,
    EvidenceRecordUpdate,
    EvidenceReferenceCreate,
    EvidenceReferenceResponse,
    EvidenceVersionCreate,
    EvidenceVersionResponse,
)
from invoicetruth.evidencevault.schemas.relationships import (
    EvidenceRelationshipCreate,
    EvidenceRelationshipResponse,
)
from invoicetruth.evidencevault.schemas.verification import (
    EvidenceVerificationResponse,
    VerificationCrossDocumentRequest,
    VerificationHumanRequest,
    VerificationIntegrityRequest,
    VerificationSourceIdentityRequest,
)

__all__ = [
    # Records
    "EvidenceRecordCreate",
    "EvidenceRecordUpdate",
    "EvidenceRecordResponse",
    "EvidenceVersionCreate",
    "EvidenceVersionResponse",
    "EvidenceReferenceCreate",
    "EvidenceReferenceResponse",
    # Relationships
    "EvidenceRelationshipCreate",
    "EvidenceRelationshipResponse",
    # Collections
    "EvidenceCollectionCreate",
    "EvidenceCollectionUpdate",
    "EvidenceCollectionResponse",
    "EvidenceCollectionItemCreate",
    "EvidenceCollectionItemResponse",
    "EvidenceBundleCreate",
    "EvidenceBundleResponse",
    "EvidenceBundleItemCreate",
    "EvidenceBundleItemResponse",
    # Verification
    "EvidenceVerificationResponse",
    "VerificationIntegrityRequest",
    "VerificationSourceIdentityRequest",
    "VerificationCrossDocumentRequest",
    "VerificationHumanRequest",
    # Audit
    "AuditEventCreate",
    "AuditEventResponse",
    "AuditChainResponse",
    "IntegrityCheckpointCreate",
    "IntegrityCheckpointResponse",
    # Governance
    "RetentionPolicyCreate",
    "RetentionPolicyUpdate",
    "RetentionPolicyResponse",
    "LegalHoldCreate",
    "LegalHoldUpdate",
    "LegalHoldAction",
    "LegalHoldResponse",
    "RetentionComplianceResponse",
    # Exports
    "EvidenceExportCreate",
    "EvidenceExportResponse",
    "EvidenceExportVerifyResponse",
    "EvidenceExportItemResponse",
    # Dashboard
    "DashboardOverviewResponse",
]

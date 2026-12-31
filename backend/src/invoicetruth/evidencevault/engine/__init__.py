"""EvidenceVault Engine components."""

from __future__ import annotations

from invoicetruth.evidencevault.engine.audit_chain import AuditChainEngine
from invoicetruth.evidencevault.engine.checksum import ChecksumEngine
from invoicetruth.evidencevault.engine.provenance import ProvenanceEngine
from invoicetruth.evidencevault.engine.retention import RetentionEngine
from invoicetruth.evidencevault.engine.verification import VerificationEngine

__all__ = [
    "ChecksumEngine",
    "AuditChainEngine",
    "ProvenanceEngine",
    "RetentionEngine",
    "VerificationEngine",
    "LifecycleEngine",
]


def __getattr__(name: str):
    """Load lifecycle lazily to avoid the audit/service import cycle."""
    if name == "LifecycleEngine":
        from invoicetruth.evidencevault.engine.lifecycle import LifecycleEngine

        return LifecycleEngine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

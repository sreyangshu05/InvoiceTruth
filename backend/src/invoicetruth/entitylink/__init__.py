"""EntityLink — Supplier, Customer & Financial Entity Resolution.

P08-001 through P08-032 — EntityLink Implementation

STATUS: Implementation in progress against the existing InvoiceTruth foundation.

EntityLink resolves business entity identities from TruthOCR extractions and
DocumentHub documents, providing a unified supplier/customer directory with
match review, duplicate detection, and audit history.
"""

from __future__ import annotations

__all__ = [
    "domain",
    "pipeline",
    "matching",
    "normalization",
    "api",
    "integration",
    "review",
    "audit",
    "security",
]

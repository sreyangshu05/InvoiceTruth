"""EntityLink integration with DocumentHub and downstream modules.

P08-029 — EntityLink Integration with DocumentHub & Downstream Modules

Implements integration points between EntityLink and:
- DocumentHub (document management)
- EvidenceVault (provenance storage)
- WorkflowFlow (review workflows)
- PurchaseVerify (purchase order matching)
- DeliveryProof (delivery verification)
- PayMatch (payment matching)
"""

from __future__ import annotations

from .documenthub import DocumentHubIntegrationResult, DocumentHubIntegrator

__all__ = [
    "DocumentHubIntegrator",
    "DocumentHubIntegrationResult",
]

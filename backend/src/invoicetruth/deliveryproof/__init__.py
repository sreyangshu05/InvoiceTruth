"""DeliveryProof — Goods Receipt, Service Completion & Delivery Evidence Verification.

P10-001 through P10-034 — DeliveryProof Implementation

Phase 10 implementation for InvoiceTruth.

DeliveryProof verifies whether ordered goods were actually delivered and received,
or whether contracted services were actually performed and accepted.

Key principles:
- Carrier delivery claims ≠ buyer receipt ≠ buyer acceptance
- Submitted service work ≠ verified completion ≠ accepted completion
- Evidence provenance preserved from DocumentHub → TruthOCR → Evidence → Verification
"""

from __future__ import annotations

__version__ = "0.1.0"

# Import submodules to make them available
from invoicetruth.deliveryproof import domain as domain

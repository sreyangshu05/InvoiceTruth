"""DeliveryProof domain models package.

P10-002 through P10-003 — Delivery Evidence Domain Model & Database Schema

Exports all DeliveryProof domain models.
"""

from invoicetruth.deliveryproof.domain.models import (
    AcceptanceRecord,
    # Audit
    DeliveryAuditEvent,
    DeliveryDiscrepancy,
    # Delivery Events
    DeliveryEvent,
    DeliveryEventSource,
    # Evidence
    DeliveryEvidence,
    DeliveryMatchResult,
    DeliveryStatusHistory,
    # Timeline
    DeliveryTimelineEvent,
    DeliveryVerificationDecision,
    # Verification Engine
    DeliveryVerificationJob,
    EventSourceReliability,
    EvidenceMapping,
    EvidenceProvenance,
    FulfilmentReconciliation,
    # Inspection & Acceptance
    InspectionRecord,
    ServiceAcceptance,
    # Service Completion
    ServiceAgreement,
    ServiceMilestone,
    ServiceWorkRecord,
    # Shipment & Dispatch
    Shipment,
    ShipmentEvent,
    ShipmentItem,
)

__all__ = [
    # Shipment & Dispatch
    "Shipment",
    "ShipmentItem",
    "ShipmentEvent",
    # Delivery Events
    "DeliveryEvent",
    "DeliveryEventSource",
    # Inspection & Acceptance
    "InspectionRecord",
    "AcceptanceRecord",
    # Service Completion
    "ServiceAgreement",
    "ServiceMilestone",
    "ServiceWorkRecord",
    "ServiceAcceptance",
    # Evidence
    "DeliveryEvidence",
    "EvidenceMapping",
    "EvidenceProvenance",
    # Timeline
    "DeliveryTimelineEvent",
    "EventSourceReliability",
    # Verification Engine
    "DeliveryVerificationJob",
    "DeliveryMatchResult",
    "FulfilmentReconciliation",
    "DeliveryDiscrepancy",
    "DeliveryVerificationDecision",
    # Audit
    "DeliveryAuditEvent",
    "DeliveryStatusHistory",
]

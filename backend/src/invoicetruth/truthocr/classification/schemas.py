"""TruthOCR classification schemas.

P07-013 — Document Classification Engine
P07-014 — Document Classification Review & Correction Workflow

STATUS: Implemented against the existing backend foundation.

API schemas for classification requests/responses.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DocumentTypeInfo(BaseModel):
    """Information about a supported document type."""

    model_config = ConfigDict(frozen=True)

    type: str = Field(..., description="Document type identifier")
    label: str = Field(..., description="Human-readable label")
    description: str = Field(..., description="Description of when this type applies")
    schema_name: str | None = Field(default=None, description="Associated extraction schema")
    category: str = Field(..., description="Category grouping")


class ClassificationResponse(BaseModel):
    """Document classification result with review status."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Classification identifier")
    document_id: UUID = Field(..., description="Source document identifier")
    ocr_job_id: UUID = Field(..., description="Orchestration job identifier")
    predicted_type: str = Field(..., description="System-predicted document type")
    predicted_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    predicted_signals: dict[str, Any] | None = Field(default=None)
    corrected_type: str | None = Field(default=None, description="Human-corrected type")
    corrected_by_user_id: UUID | None = Field(default=None)
    corrected_at: datetime | None = Field(default=None)
    correction_note: str | None = Field(default=None)
    review_status: str = Field(..., description="Review state")
    provider: str = Field(..., description="Classification provider")
    provider_metadata: dict[str, Any] | None = Field(default=None)
    created_at: datetime = Field(..., description="Classification timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class ClassificationCorrectionRequest(BaseModel):
    """Request to correct a document classification."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    corrected_type: str = Field(
        ..., min_length=1, max_length=64, description="Corrected document type"
    )
    note: str | None = Field(default=None, max_length=2000, description="Reviewer note")


class ClassificationCorrectionResponse(BaseModel):
    """Response after correcting a classification."""

    model_config = ConfigDict(from_attributes=True)

    classification_id: UUID = Field(..., description="Classification identifier")
    corrected_type: str = Field(..., description="New corrected type")
    review_status: str = Field(..., description="Updated review status")
    corrected_at: datetime = Field(..., description="Correction timestamp")


class ClassificationConfirmationRequest(BaseModel):
    """Request to confirm a classification."""

    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(
        default=None, max_length=2000, description="Optional confirmation note"
    )


class ClassificationConfirmationResponse(BaseModel):
    """Response after confirming a classification."""

    model_config = ConfigDict(from_attributes=True)

    classification_id: UUID = Field(..., description="Classification identifier")
    review_status: str = Field(..., description="Updated review status")
    confirmed_at: datetime = Field(..., description="Confirmation timestamp")


class ClassificationRejectionRequest(BaseModel):
    """Request to reject a classification."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    note: str | None = Field(default=None, max_length=2000, description="Rejection note")


class ClassificationRejectionResponse(BaseModel):
    """Response after rejecting a classification."""

    model_config = ConfigDict(from_attributes=True)

    classification_id: UUID = Field(..., description="Classification identifier")
    review_status: str = Field(..., description="Updated review status")
    rejected_at: datetime = Field(..., description="Rejection timestamp")


class ClassificationReviewDecisionResponse(BaseModel):
    """Review decision audit record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Decision identifier")
    document_classification_id: UUID = Field(..., description="Classification identifier")
    action: str = Field(..., description="Action: correct, confirm, reject, start_review")
    previous_value: str | None = Field(default=None)
    corrected_value: str | None = Field(default=None)
    reviewer_user_id: UUID = Field(..., description="Reviewer identifier")
    note: str | None = Field(default=None)
    created_at: datetime = Field(..., description="Decision timestamp")


class ClassificationReviewHistoryResponse(BaseModel):
    """Paginated review history."""

    model_config = ConfigDict(from_attributes=True)

    items: list[ClassificationReviewDecisionResponse]
    total: int
    limit: int
    offset: int


# Document type catalog (matching engine.py)
DOCUMENT_TYPE_CATALOG: list[DocumentTypeInfo] = [
    DocumentTypeInfo(
        type="sales_invoice",
        label="Sales Invoice",
        description="Invoice issued by a seller to a buyer for goods/services sold",
        schema_name="invoice_v1",
        category="invoice",
    ),
    DocumentTypeInfo(
        type="purchase_invoice",
        label="Purchase Invoice",
        description="Invoice received from a supplier for goods/services purchased",
        schema_name="invoice_v1",
        category="invoice",
    ),
    DocumentTypeInfo(
        type="credit_note",
        label="Credit Note",
        description="Document reducing amount owed by buyer (return, discount, error correction)",
        schema_name="credit_note_v1",
        category="adjustment",
    ),
    DocumentTypeInfo(
        type="debit_note",
        label="Debit Note",
        description="Document increasing amount owed by buyer (additional charges, correction)",
        schema_name="debit_note_v1",
        category="adjustment",
    ),
    DocumentTypeInfo(
        type="purchase_order",
        label="Purchase Order",
        description="Buyer's formal offer to purchase goods/services from a supplier",
        schema_name="purchase_order_v1",
        category="order",
    ),
    DocumentTypeInfo(
        type="sales_order",
        label="Sales Order",
        description="Seller's confirmation of an order from a buyer",
        schema_name="sales_order_v1",
        category="order",
    ),
    DocumentTypeInfo(
        type="delivery_challan",
        label="Delivery Challan",
        description="Document accompanying goods delivery without invoicing",
        schema_name="delivery_challan_v1",
        category="delivery",
    ),
    DocumentTypeInfo(
        type="goods_receipt_note",
        label="Goods Receipt Note",
        description="Buyer's acknowledgment of goods received",
        schema_name="goods_receipt_v1",
        category="delivery",
    ),
    DocumentTypeInfo(
        type="proof_of_delivery",
        label="Proof of Delivery",
        description="Carrier/recipient confirmation of delivery completion",
        schema_name="proof_of_delivery_v1",
        category="delivery",
    ),
    DocumentTypeInfo(
        type="receipt",
        label="Receipt",
        description="Acknowledgment of payment received",
        schema_name="receipt_v1",
        category="payment",
    ),
    DocumentTypeInfo(
        type="bank_statement",
        label="Bank Statement",
        description="Periodic statement of account activity from a financial institution",
        schema_name="bank_statement_v1",
        category="financial",
    ),
    DocumentTypeInfo(
        type="payment_confirmation",
        label="Payment Confirmation",
        description="Confirmation that a payment was initiated or completed",
        schema_name="payment_confirmation_v1",
        category="payment",
    ),
    DocumentTypeInfo(
        type="expense_document",
        label="Expense Document",
        description="Employee expense report or reimbursement request",
        schema_name="expense_v1",
        category="expense",
    ),
    DocumentTypeInfo(
        type="contract",
        label="Contract",
        description="Legally binding agreement between parties",
        schema_name="contract_v1",
        category="legal",
    ),
    DocumentTypeInfo(
        type="service_agreement",
        label="Service Agreement",
        description="Agreement defining terms of service provision",
        schema_name="service_agreement_v1",
        category="legal",
    ),
    DocumentTypeInfo(
        type="other_business_document",
        label="Other Business Document",
        description="Business document not matching other categories",
        schema_name=None,
        category="other",
    ),
    DocumentTypeInfo(
        type="unknown",
        label="Unknown / Unclassified",
        description="Document could not be classified",
        schema_name=None,
        category="unknown",
    ),
]

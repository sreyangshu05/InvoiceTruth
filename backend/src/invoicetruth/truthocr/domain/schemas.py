"""TruthOCR API schemas.

P07-002 — TruthOCR Domain Model & Processing Lifecycle

STATUS: Implemented against the existing backend foundation.

Pydantic schemas for API request/response contracts. Follows existing
API conventions: camelCase JSON, decimal strings for money, ISO timestamps.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OCRJobStatus(BaseModel):
    """Current status of an OCR processing job."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Job identifier")
    document_id: UUID = Field(..., description="Source document identifier")
    status: str = Field(..., description="Current job status")
    current_stage: str | None = Field(default=None, description="Current pipeline stage")
    schema_version: str = Field(..., description="Processing schema version")
    correlation_id: str = Field(..., description="Request correlation identifier")
    error_class: str | None = Field(default=None, description="Error class if failed")
    error_detail: str | None = Field(default=None, description="Error detail if failed")
    started_at: datetime | None = Field(default=None, description="Processing start timestamp")
    completed_at: datetime | None = Field(
        default=None, description="Processing completion timestamp"
    )
    created_at: datetime = Field(..., description="Job creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class OCRJobStartRequest(BaseModel):
    """Request to start OCR processing for a document."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    idempotency_key: str = Field(
        ...,
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Client-generated retry key (scoped to organization+document)",
    )
    correlation_id: str | None = Field(
        default=None,
        max_length=64,
        description="Optional client correlation ID",
    )
    force_reprocess: bool = Field(
        default=False,
        description="Force reprocessing even if previous job exists",
    )


class OCRJobStartResponse(BaseModel):
    """Response after starting an OCR job."""

    model_config = ConfigDict(from_attributes=True)

    job_id: UUID = Field(..., description="Created job identifier")
    status: str = Field(..., description="Initial job status (queued)")
    message: str = Field(..., description="Human-readable status message")


class ExtractedTextPage(BaseModel):
    """Single page of extracted text with metadata."""

    model_config = ConfigDict(from_attributes=True)

    page_number: int = Field(..., description="1-based page number")
    text_content: str = Field(..., description="Extracted text content")
    extraction_method: str = Field(..., description="Method: ocr, embedded, hybrid")
    provider: str = Field(..., description="Provider that produced this text")
    confidence: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Provider confidence"
    )
    bbox_data: dict[str, Any] | None = Field(default=None, description="Layout bounding boxes")
    language: str | None = Field(default=None, description="Detected language code")
    character_count: int = Field(..., description="Character count")


class ExtractedTextResponse(BaseModel):
    """Paginated response for extracted text."""

    model_config = ConfigDict(from_attributes=True)

    items: list[ExtractedTextPage]
    total: int
    limit: int
    offset: int


class DocumentClassificationResponse(BaseModel):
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


class StructuredExtractionResponse(BaseModel):
    """Schema-validated structured extraction result."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Extraction identifier")
    document_id: UUID = Field(..., description="Source document identifier")
    ocr_job_id: UUID = Field(..., description="Orchestration job identifier")
    schema_name: str = Field(..., description="Extraction schema name")
    schema_version: str = Field(..., description="Schema version")
    extraction_data: dict[str, Any] = Field(..., description="Extracted data conforming to schema")
    extraction_method: str = Field(..., description="Method: llm, deterministic, hybrid")
    provider: str = Field(..., description="Extraction provider")
    status: str = Field(..., description="Extraction status")
    validation_summary: dict[str, Any] | None = Field(default=None)
    created_at: datetime = Field(..., description="Extraction timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class FieldExtractionResponse(BaseModel):
    """Field-level extracted value with provenance."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Field extraction identifier")
    structured_extraction_id: UUID = Field(..., description="Parent extraction identifier")
    field_name: str = Field(..., description="Field name from schema")
    raw_value: str | None = Field(default=None, description="Raw extracted value")
    normalized_value: str | None = Field(default=None, description="Normalized value")
    source_page: int | None = Field(default=None, description="Source page number")
    source_bbox: dict[str, Any] | None = Field(
        default=None, description="Bounding box in page coordinates"
    )
    source_snippet: str | None = Field(default=None, description="Surrounding text snippet")
    extraction_method: str = Field(..., description="Extraction method")
    provider: str = Field(..., description="Extraction provider")
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    validation_status: str = Field(..., description="Validation state")
    revision: int = Field(..., description="Revision number")
    corrected_value: str | None = Field(default=None, description="Human-corrected value")
    corrected_by_user_id: UUID | None = Field(default=None)
    corrected_at: datetime | None = Field(default=None)
    correction_note: str | None = Field(default=None)
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class FieldCorrectionRequest(BaseModel):
    """Request to correct a field extraction."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    corrected_value: str = Field(..., description="Corrected field value")
    note: str | None = Field(default=None, max_length=2000, description="Reviewer note")


class FieldCorrectionResponse(BaseModel):
    """Response after correcting a field."""

    model_config = ConfigDict(from_attributes=True)

    field_extraction_id: UUID = Field(..., description="Field extraction identifier")
    corrected_value: str = Field(..., description="New corrected value")
    validation_status: str = Field(..., description="Updated validation status")
    revision: int = Field(..., description="New revision number")
    corrected_at: datetime = Field(..., description="Correction timestamp")


class FieldConfirmationRequest(BaseModel):
    """Request to confirm a field extraction as correct."""

    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(
        default=None, max_length=2000, description="Optional confirmation note"
    )


class FieldConfirmationResponse(BaseModel):
    """Response after confirming a field."""

    model_config = ConfigDict(from_attributes=True)

    field_extraction_id: UUID = Field(..., description="Field extraction identifier")
    validation_status: str = Field(..., description="Updated validation status")
    confirmed_at: datetime = Field(..., description="Confirmation timestamp")


class ValidationFindingResponse(BaseModel):
    """Deterministic validation rule finding."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Finding identifier")
    structured_extraction_id: UUID = Field(..., description="Parent extraction identifier")
    rule_code: str = Field(..., description="Unique rule identifier")
    severity: str = Field(..., description="Severity: info, warning, error, critical")
    message: str = Field(..., description="Human-readable explanation")
    expected: str | None = Field(default=None, description="Expected value")
    actual: str | None = Field(default=None, description="Actual extracted value")
    field_references: list[str] | None = Field(default=None, description="Referenced field names")
    rule_metadata: dict[str, Any] | None = Field(default=None)
    created_at: datetime = Field(..., description="Finding timestamp")


class ValidationFindingsResponse(BaseModel):
    """Paginated validation findings."""

    model_config = ConfigDict(from_attributes=True)

    items: list[ValidationFindingResponse]
    total: int
    limit: int
    offset: int


class ReviewDecisionResponse(BaseModel):
    """Human review decision audit record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Decision identifier")
    field_extraction_id: UUID | None = Field(default=None)
    document_classification_id: UUID | None = Field(default=None)
    action: str = Field(..., description="Action: confirm, correct, reject, mark_unreadable")
    previous_value: str | None = Field(default=None)
    corrected_value: str | None = Field(default=None)
    reviewer_user_id: UUID = Field(..., description="Reviewer identifier")
    note: str | None = Field(default=None)
    created_at: datetime = Field(..., description="Decision timestamp")


class ReviewHistoryResponse(BaseModel):
    """Paginated review history."""

    model_config = ConfigDict(from_attributes=True)

    items: list[ReviewDecisionResponse]
    total: int
    limit: int
    offset: int


class ProviderMetadataResponse(BaseModel):
    """Provider execution metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Metadata identifier")
    ocr_attempt_id: UUID = Field(..., description="Associated attempt identifier")
    provider_name: str = Field(..., description="Provider identifier")
    model_version: str | None = Field(default=None)
    request_id: str | None = Field(default=None)
    latency_ms: int | None = Field(default=None)
    pages_processed: int | None = Field(default=None)
    cost_estimate: str | None = Field(default=None, description="Cost as decimal string")
    cost_currency: str | None = Field(default=None, description="ISO 4217 currency code")
    raw_response_ref: str | None = Field(default=None)
    error_info: dict[str, Any] | None = Field(default=None)
    created_at: datetime = Field(..., description="Metadata timestamp")


class OCRAttemptResponse(BaseModel):
    """Individual provider execution attempt."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Attempt identifier")
    ocr_job_id: UUID = Field(..., description="Parent job identifier")
    attempt_number: int = Field(..., description="Sequential attempt number")
    stage: str = Field(..., description="Pipeline stage")
    provider: str = Field(..., description="Provider identifier")
    status: str = Field(..., description="Attempt status")
    started_at: datetime | None = Field(default=None)
    completed_at: datetime | None = Field(default=None)
    error_class: str | None = Field(default=None)
    error_detail: str | None = Field(default=None)
    provider_metadata: ProviderMetadataResponse | None = Field(default=None)
    created_at: datetime = Field(..., description="Attempt record timestamp")


class OCRJobDetailResponse(BaseModel):
    """Complete job detail with attempts and results."""

    model_config = ConfigDict(from_attributes=True)

    job: OCRJobStatus
    attempts: list[OCRAttemptResponse]
    extracted_text: ExtractedTextResponse | None = None
    classification: DocumentClassificationResponse | None = None
    extraction: StructuredExtractionResponse | None = None
    validation_findings: ValidationFindingsResponse | None = None


# Supported document types for classification
SUPPORTED_DOCUMENT_TYPES: frozenset[str] = frozenset(
    {
        "sales_invoice",
        "purchase_invoice",
        "credit_note",
        "debit_note",
        "purchase_order",
        "sales_order",
        "delivery_challan",
        "goods_receipt_note",
        "proof_of_delivery",
        "receipt",
        "bank_statement",
        "payment_confirmation",
        "expense_document",
        "contract",
        "service_agreement",
        "other_business_document",
        "unknown",
    }
)


class DocumentTypeInfo(BaseModel):
    """Information about a supported document type."""

    model_config = ConfigDict(frozen=True)

    type: str = Field(..., description="Document type identifier")
    label: str = Field(..., description="Human-readable label")
    description: str = Field(..., description="Description of when this type applies")
    schema_name: str | None = Field(default=None, description="Associated extraction schema")


# Document type catalog for API discovery
DOCUMENT_TYPE_CATALOG: list[DocumentTypeInfo] = [
    DocumentTypeInfo(
        type="sales_invoice",
        label="Sales Invoice",
        description="Invoice issued by a seller to a buyer for goods/services sold",
        schema_name="invoice_v1",
    ),
    DocumentTypeInfo(
        type="purchase_invoice",
        label="Purchase Invoice",
        description="Invoice received from a supplier for goods/services purchased",
        schema_name="invoice_v1",
    ),
    DocumentTypeInfo(
        type="credit_note",
        label="Credit Note",
        description="Document reducing amount owed by buyer (return, discount, error correction)",
        schema_name="credit_note_v1",
    ),
    DocumentTypeInfo(
        type="debit_note",
        label="Debit Note",
        description="Document increasing amount owed by buyer (additional charges, correction)",
        schema_name="debit_note_v1",
    ),
    DocumentTypeInfo(
        type="purchase_order",
        label="Purchase Order",
        description="Buyer's formal offer to purchase goods/services from a supplier",
        schema_name="purchase_order_v1",
    ),
    DocumentTypeInfo(
        type="sales_order",
        label="Sales Order",
        description="Seller's confirmation of an order from a buyer",
        schema_name="sales_order_v1",
    ),
    DocumentTypeInfo(
        type="delivery_challan",
        label="Delivery Challan",
        description="Document accompanying goods delivery without invoicing",
        schema_name="delivery_challan_v1",
    ),
    DocumentTypeInfo(
        type="goods_receipt_note",
        label="Goods Receipt Note",
        description="Buyer's acknowledgment of goods received",
        schema_name="goods_receipt_v1",
    ),
    DocumentTypeInfo(
        type="proof_of_delivery",
        label="Proof of Delivery",
        description="Carrier/recipient confirmation of delivery completion",
        schema_name="proof_of_delivery_v1",
    ),
    DocumentTypeInfo(
        type="receipt",
        label="Receipt",
        description="Acknowledgment of payment received",
        schema_name="receipt_v1",
    ),
    DocumentTypeInfo(
        type="bank_statement",
        label="Bank Statement",
        description="Periodic statement of account activity from a financial institution",
        schema_name="bank_statement_v1",
    ),
    DocumentTypeInfo(
        type="payment_confirmation",
        label="Payment Confirmation",
        description="Confirmation that a payment was initiated or completed",
        schema_name="payment_confirmation_v1",
    ),
    DocumentTypeInfo(
        type="expense_document",
        label="Expense Document",
        description="Employee expense report or reimbursement request",
        schema_name="expense_v1",
    ),
    DocumentTypeInfo(
        type="contract",
        label="Contract",
        description="Legally binding agreement between parties",
        schema_name="contract_v1",
    ),
    DocumentTypeInfo(
        type="service_agreement",
        label="Service Agreement",
        description="Agreement defining terms of service provision",
        schema_name="service_agreement_v1",
    ),
    DocumentTypeInfo(
        type="other_business_document",
        label="Other Business Document",
        description="Business document not matching other categories",
        schema_name=None,
    ),
    DocumentTypeInfo(
        type="unknown",
        label="Unknown / Unclassified",
        description="Document could not be classified",
        schema_name=None,
    ),
]

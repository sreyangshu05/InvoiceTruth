"""TruthOCR document classification engine.

P07-013 — Document Classification Engine

STATUS: Implemented against the existing backend foundation.

Implements document classification using OCR text, metadata, and approved
classification methods. Supports 17 business document categories.

Classification must be configurable and extensible.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.truthocr.domain.lifecycle import (
    transition_ocr_attempt,
)
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    ExtractedText,
    OCRAttempt,
    OCRJob,
    ProviderMetadata,
)
from invoicetruth.truthocr.pipeline.quality import assess_classification_quality
from invoicetruth.truthocr.pipeline.stages import StageHandlerError
from invoicetruth.truthocr.providers.base import ClassificationResult
from invoicetruth.truthocr.providers.registry import get_provider_for_stage
from invoicetruth.truthocr.security.hardening import PromptInjectionGuard


@dataclass(frozen=True)
class ClassificationOutput:
    """Result of document classification."""

    predicted_type: str
    confidence: float | None
    signals: dict[str, Any] | None
    provider: str
    model_version: str | None
    processing_time_ms: int
    request_id: str | None
    quality_assessment: Any | None = None


class ClassificationEngine:
    """Document classification engine using provider adapters."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def classify_document(
        self,
        job: OCRJob,
        *,
        force_reclassify: bool = False,
    ) -> ClassificationOutput:
        """Classify a document using extracted text.

        Args:
            job: OCR job with extracted text
            force_reclassify: Reclassify even if classification exists

        Returns:
            ClassificationOutput with predicted type and confidence
        """
        # Check for existing classification
        existing = self._get_existing_classification(job.id)
        if existing and not force_reclassify:
            return ClassificationOutput(
                predicted_type=existing.predicted_type,
                confidence=existing.predicted_confidence,
                signals=existing.predicted_signals,
                provider=existing.provider,
                model_version=None,
                processing_time_ms=0,
                request_id=None,
            )

        # Get extracted text for this job
        extracted_texts = self._get_extracted_texts(job.id)
        if not extracted_texts:
            raise StageHandlerError(
                "No extracted text available for classification",
                error_class="NoExtractedText",
                retryable=False,
            )

        # Get classification provider
        classify_provider = get_provider_for_stage("classification")
        if not classify_provider:
            raise StageHandlerError(
                "No classification provider available",
                error_class="ProviderNotAvailable",
                retryable=False,
            )

        # Create attempt record
        attempt = self._create_attempt(job, "classification", classify_provider.provider_name)
        transition_ocr_attempt(
            self._session,
            attempt,
            "running",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
        )

        try:
            # Prepare and sanitize text pages against prompt injection
            text_pages = [
                PromptInjectionGuard.sanitize_input(t.text_content) for t in extracted_texts
            ]

            # Run classification
            result = asyncio.run(
                classify_provider.classify(
                    text_pages=text_pages,
                    job_id=job.id,
                    correlation_id=job.correlation_id,
                )
            )

            # Store classification
            classification = self._store_classification(job, result, attempt)

            # Assess quality
            quality = assess_classification_quality(classification, job.document_id)

            # Store provider metadata
            provider_meta = ProviderMetadata(
                ocr_attempt_id=attempt.id,
                provider_name=result.provider,
                model_version=result.model_version,
                request_id=result.request_id,
                latency_ms=result.processing_time_ms,
                cost_estimate=None,
                cost_currency=None,
            )
            self._session.add(provider_meta)

            # Mark attempt completed
            transition_ocr_attempt(
                self._session,
                attempt,
                "completed",
                actor_user_id=job.initiated_by_user_id,
                correlation_id=job.correlation_id,
            )

            return ClassificationOutput(
                predicted_type=result.predicted_type,
                confidence=result.confidence,
                signals=result.signals,
                provider=result.provider,
                model_version=result.model_version,
                processing_time_ms=result.processing_time_ms,
                request_id=result.request_id,
                quality_assessment=quality,
            )

        except Exception as e:
            transition_ocr_attempt(
                self._session,
                attempt,
                "failed",
                actor_user_id=job.initiated_by_user_id,
                correlation_id=job.correlation_id,
                error_class=type(e).__name__,
                error_detail=str(e),
            )
            raise

    def _get_extracted_texts(self, job_id: UUID) -> list[ExtractedText]:
        """Get extracted texts for a job, ordered by page."""
        from sqlalchemy import select

        return list(
            self._session.execute(
                select(ExtractedText)
                .where(ExtractedText.ocr_job_id == job_id)
                .order_by(ExtractedText.page_number)
            )
            .scalars()
            .all()
        )

    def _get_existing_classification(self, job_id: UUID) -> DocumentClassification | None:
        """Get existing classification for a job."""
        from sqlalchemy import select

        return self._session.execute(
            select(DocumentClassification).where(DocumentClassification.ocr_job_id == job_id)
        ).scalar_one_or_none()

    def _create_attempt(self, job: OCRJob, stage: str, provider: str) -> OCRAttempt:
        """Create a new attempt record."""
        from sqlalchemy import func, select

        from invoicetruth.core.ids import new_id

        max_attempt = (
            self._session.scalar(
                select(func.max(OCRAttempt.attempt_number)).where(
                    OCRAttempt.ocr_job_id == job.id,
                    OCRAttempt.stage == stage,
                )
            )
            or 0
        )

        attempt = OCRAttempt(
            id=new_id(),
            ocr_job_id=job.id,
            attempt_number=max_attempt + 1,
            stage=stage,
            provider=provider,
            status="pending",
        )
        self._session.add(attempt)
        self._session.flush()
        return attempt

    def _store_classification(
        self,
        job: OCRJob,
        result: ClassificationResult,
        attempt: OCRAttempt,
    ) -> DocumentClassification:
        """Store classification result."""
        classification = DocumentClassification(
            document_id=job.document_id,
            ocr_job_id=job.id,
            predicted_type=result.predicted_type,
            predicted_confidence=result.confidence,
            predicted_signals=result.signals,
            review_status="unreviewed",
            provider=result.provider,
            provider_metadata=result.provider_metadata or {},
        )
        self._session.add(classification)
        self._session.flush()
        return classification


# Document type definitions (matching schemas.py)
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


def get_document_type_info(doc_type: str) -> dict[str, Any] | None:
    """Get information about a document type."""
    type_info = {
        "sales_invoice": {
            "label": "Sales Invoice",
            "description": "Invoice issued by a seller to a buyer for goods/services sold",
            "schema_name": "invoice_v1",
            "category": "invoice",
        },
        "purchase_invoice": {
            "label": "Purchase Invoice",
            "description": "Invoice received from a supplier for goods/services purchased",
            "schema_name": "invoice_v1",
            "category": "invoice",
        },
        "credit_note": {
            "label": "Credit Note",
            "description": "Document reducing amount owed by buyer (return, discount, correction)",
            "schema_name": "credit_note_v1",
            "category": "adjustment",
        },
        "debit_note": {
            "label": "Debit Note",
            "description": "Document increasing amount owed by buyer (additional charges)",
            "schema_name": "debit_note_v1",
            "category": "adjustment",
        },
        "purchase_order": {
            "label": "Purchase Order",
            "description": "Buyer's formal offer to purchase goods/services from a supplier",
            "schema_name": "purchase_order_v1",
            "category": "order",
        },
        "sales_order": {
            "label": "Sales Order",
            "description": "Seller's confirmation of an order from a buyer",
            "schema_name": "sales_order_v1",
            "category": "order",
        },
        "delivery_challan": {
            "label": "Delivery Challan",
            "description": "Document accompanying goods delivery without invoicing",
            "schema_name": "delivery_challan_v1",
            "category": "delivery",
        },
        "goods_receipt_note": {
            "label": "Goods Receipt Note",
            "description": "Buyer's acknowledgment of goods received",
            "schema_name": "goods_receipt_v1",
            "category": "delivery",
        },
        "proof_of_delivery": {
            "label": "Proof of Delivery",
            "description": "Carrier/recipient confirmation of delivery completion",
            "schema_name": "proof_of_delivery_v1",
            "category": "delivery",
        },
        "receipt": {
            "label": "Receipt",
            "description": "Acknowledgment of payment received",
            "schema_name": "receipt_v1",
            "category": "payment",
        },
        "bank_statement": {
            "label": "Bank Statement",
            "description": "Periodic statement of account activity from a financial institution",
            "schema_name": "bank_statement_v1",
            "category": "financial",
        },
        "payment_confirmation": {
            "label": "Payment Confirmation",
            "description": "Confirmation that a payment was initiated or completed",
            "schema_name": "payment_confirmation_v1",
            "category": "payment",
        },
        "expense_document": {
            "label": "Expense Document",
            "description": "Employee expense report or reimbursement request",
            "schema_name": "expense_v1",
            "category": "expense",
        },
        "contract": {
            "label": "Contract",
            "description": "Legally binding agreement between parties",
            "schema_name": "contract_v1",
            "category": "legal",
        },
        "service_agreement": {
            "label": "Service Agreement",
            "description": "Agreement defining terms of service provision",
            "schema_name": "service_agreement_v1",
            "category": "legal",
        },
        "other_business_document": {
            "label": "Other Business Document",
            "description": "Business document not matching other categories",
            "schema_name": None,
            "category": "other",
        },
        "unknown": {
            "label": "Unknown / Unclassified",
            "description": "Document could not be classified",
            "schema_name": None,
            "category": "unknown",
        },
    }
    return type_info.get(doc_type)


def validate_document_type(doc_type: str) -> bool:
    """Validate that a document type is supported."""
    return doc_type in SUPPORTED_DOCUMENT_TYPES


def get_schema_for_document_type(doc_type: str) -> str | None:
    """Get the extraction schema name for a document type."""
    info = get_document_type_info(doc_type)
    return info.get("schema_name") if info else None


def get_document_type_categories() -> dict[str, list[str]]:
    """Get document types grouped by category."""
    categories = {}
    for doc_type in SUPPORTED_DOCUMENT_TYPES:
        info = get_document_type_info(doc_type)
        if info:
            cat = info["category"]
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(doc_type)
    return categories


def classify_document(
    session: Session,
    job: OCRJob,
    *,
    force_reclassify: bool = False,
) -> ClassificationOutput:
    """Convenience function for document classification."""
    engine = ClassificationEngine(session)
    return engine.classify_document(job, force_reclassify=force_reclassify)

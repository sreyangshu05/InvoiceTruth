"""TruthOCR classification package.

P07-013 — Document Classification Engine
P07-014 — Document Classification Review & Correction Workflow

Public exports for classification engine, review workflow, and schemas.
"""

from __future__ import annotations

from invoicetruth.truthocr.classification.engine import (
    SUPPORTED_DOCUMENT_TYPES,
    ClassificationEngine,
    ClassificationOutput,
    classify_document,
    get_document_type_categories,
    get_document_type_info,
    get_schema_for_document_type,
    validate_document_type,
)
from invoicetruth.truthocr.classification.review import (
    ClassificationReviewResult,
    ClassificationReviewService,
    review_classification_confirm,
    review_classification_correction,
    review_classification_reject,
)
from invoicetruth.truthocr.classification.schemas import (
    DOCUMENT_TYPE_CATALOG,
    ClassificationConfirmationRequest,
    ClassificationConfirmationResponse,
    ClassificationCorrectionRequest,
    ClassificationCorrectionResponse,
    ClassificationRejectionRequest,
    ClassificationRejectionResponse,
    ClassificationResponse,
    ClassificationReviewDecisionResponse,
    ClassificationReviewHistoryResponse,
    DocumentTypeInfo,
)

__all__ = [
    # Engine
    "ClassificationEngine",
    "ClassificationOutput",
    "classify_document",
    "SUPPORTED_DOCUMENT_TYPES",
    "get_document_type_info",
    "validate_document_type",
    "get_schema_for_document_type",
    "get_document_type_categories",
    # Review
    "ClassificationReviewService",
    "ClassificationReviewResult",
    "review_classification_correction",
    "review_classification_confirm",
    "review_classification_reject",
    # Schemas
    "DocumentTypeInfo",
    "ClassificationResponse",
    "ClassificationCorrectionRequest",
    "ClassificationCorrectionResponse",
    "ClassificationConfirmationRequest",
    "ClassificationConfirmationResponse",
    "ClassificationRejectionRequest",
    "ClassificationRejectionResponse",
    "ClassificationReviewDecisionResponse",
    "ClassificationReviewHistoryResponse",
    "DOCUMENT_TYPE_CATALOG",
]

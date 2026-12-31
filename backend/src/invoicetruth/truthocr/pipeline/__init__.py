"""TruthOCR processing pipeline package.

P07-005 through P07-012 — Processing Pipeline Implementation

Public exports for the processing pipeline and stage handlers.
"""

from __future__ import annotations

from invoicetruth.truthocr.pipeline.eligibility import (
    EligibilityResult,
    EligibilityService,
    check_document_eligibility,
)
from invoicetruth.truthocr.pipeline.hybrid import (
    HybridExtractionResult as HybridExtractionResult,
)
from invoicetruth.truthocr.pipeline.hybrid import (
    HybridExtractor as HybridExtractor,
)
from invoicetruth.truthocr.pipeline.hybrid import (
    extract_text_hybrid as extract_text_hybrid,
)
from invoicetruth.truthocr.pipeline.layout import (
    AbsoluteBoundingBox,
    BoundingBox,
    DocumentLayout,
    LayoutElement,
    LayoutElementType,
    LayoutNormalizer,
    PageLayout,
    ReadingOrder,
    create_layout_normalizer,
)
from invoicetruth.truthocr.pipeline.preparation import (
    PreparationResult,
    PreparationService,
    prepare_document_processing,
)
from invoicetruth.truthocr.pipeline.quality import (
    QualityAssessment,
    QualityAssessor,
    QualityDimension,
    QualityLevel,
    QualityMetric,
    assess_classification_quality,
    assess_extraction_quality,
    assess_ocr_quality,
)
from invoicetruth.truthocr.pipeline.reliability import (
    DEFAULT_RETRY_POLICIES,
    CancellationManager,
    DeadLetterHandler,
    ErrorClassification,
    ErrorClassifier,
    IdempotencyManager,
    JobTimeoutMonitor,
    RetryContext,
    RetryExecutor,
    RetryPolicy,
    RetryStrategy,
    get_retry_policy,
)
from invoicetruth.truthocr.pipeline.retrieval import (
    RetrievedDocument,
    SecureDocumentRetriever,
    create_retriever,
    retrieve_document_for_ocr,
)
from invoicetruth.truthocr.pipeline.stages import (
    StageHandlerError,
    handle_classification_stage,
    handle_extraction_stage,
    handle_ocr_stage,
    handle_preparing_stage,
    handle_validation_stage,
    register_truthocr_handlers,
)

__all__ = [
    # Eligibility
    "EligibilityResult",
    "EligibilityService",
    "check_document_eligibility",
    # Layout
    "LayoutElementType",
    "ReadingOrder",
    "BoundingBox",
    "AbsoluteBoundingBox",
    "LayoutElement",
    "PageLayout",
    "DocumentLayout",
    "LayoutNormalizer",
    "create_layout_normalizer",
    # Quality
    "QualityLevel",
    "QualityDimension",
    "QualityMetric",
    "QualityAssessment",
    "QualityAssessor",
    "assess_ocr_quality",
    "assess_classification_quality",
    "assess_extraction_quality",
    # Reliability
    "RetryStrategy",
    "ErrorClassification",
    "RetryPolicy",
    "RetryContext",
    "IdempotencyManager",
    "ErrorClassifier",
    "RetryExecutor",
    "JobTimeoutMonitor",
    "CancellationManager",
    "DeadLetterHandler",
    "get_retry_policy",
    "DEFAULT_RETRY_POLICIES",
    # Preparation
    "PreparationResult",
    "PreparationService",
    "prepare_document_processing",
    # Retrieval
    "RetrievedDocument",
    "SecureDocumentRetriever",
    "create_retriever",
    "retrieve_document_for_ocr",
    # Stage handlers
    "handle_preparing_stage",
    "handle_ocr_stage",
    "handle_classification_stage",
    "handle_extraction_stage",
    "handle_validation_stage",
    "register_truthocr_handlers",
    "StageHandlerError",
]

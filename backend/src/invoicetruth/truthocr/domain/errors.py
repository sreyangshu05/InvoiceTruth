"""TruthOCR domain-specific errors.

P07-002 — TruthOCR Domain Model & Processing Lifecycle

STATUS: Implemented against the existing backend foundation.

Error classes specific to TruthOCR domain operations.
"""

from __future__ import annotations

from invoicetruth.core.errors import AppError


class TruthOCRError(AppError):
    """Base class for TruthOCR domain errors."""

    pass


class DocumentNotEligibleError(TruthOCRError):
    """Raised when a document is not eligible for OCR processing."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        status: int = 409,
    ) -> None:
        super().__init__(status=status, code=code, title=title, detail=detail)


class ProviderError(TruthOCRError):
    """Raised when a provider operation fails."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        error_class: str,
        detail: str,
        retryable: bool = False,
        status: int = 502,
    ) -> None:
        self.provider = provider
        self.operation = operation
        self.error_class = error_class
        self.retryable = retryable
        super().__init__(
            status=status,
            code=f"provider_{error_class.lower()}",
            title=f"Provider {operation} failed",
            detail=detail,
        )


class ProviderConfigurationError(TruthOCRError):
    """Raised when provider configuration is missing or invalid."""

    def __init__(
        self,
        *,
        provider: str,
        detail: str,
        status: int = 503,
    ) -> None:
        self.provider = provider
        super().__init__(
            status=status,
            code="provider_configuration_error",
            title="Provider configuration error",
            detail=f"Provider '{provider}': {detail}",
        )


class ProviderRateLimitError(ProviderError):
    """Raised when provider rate limit is exceeded."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        retry_after_seconds: int | None = None,
        detail: str = "Provider rate limit exceeded",
    ) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            provider=provider,
            operation=operation,
            error_class="RateLimitExceeded",
            detail=detail,
            retryable=True,
            status=429,
        )


class ProviderTimeoutError(ProviderError):
    """Raised when provider request times out."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        timeout_seconds: int,
        detail: str | None = None,
    ) -> None:
        detail = detail or f"Provider {operation} timed out after {timeout_seconds}s"
        super().__init__(
            provider=provider,
            operation=operation,
            error_class="Timeout",
            detail=detail,
            retryable=True,
            status=504,
        )


class ExtractionError(TruthOCRError):
    """Raised when structured extraction fails."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        extraction_id: str | None = None,
        field_name: str | None = None,
        status: int = 500,
    ) -> None:
        self.extraction_id = extraction_id
        self.field_name = field_name
        super().__init__(status=status, code=code, title=title, detail=detail)


class ValidationError(TruthOCRError):
    """Raised when validation rules detect inconsistencies that require attention.

    Note: This is distinct from Pydantic validation errors. Validation findings
    are stored as ValidationFinding records; this error is for exceptional cases.
    """

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        extraction_id: str | None = None,
        findings: list[dict] | None = None,
        status: int = 422,
    ) -> None:
        self.extraction_id = extraction_id
        self.findings = findings or []
        super().__init__(status=status, code=code, title=title, detail=detail)


class ReviewError(TruthOCRError):
    """Raised when a review operation fails."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        target_id: str | None = None,
        target_type: str | None = None,
        status: int = 400,
    ) -> None:
        self.target_id = target_id
        self.target_type = target_type
        super().__init__(status=status, code=code, title=title, detail=detail)


class SchemaError(TruthOCRError):
    """Raised when an extraction schema is invalid or not found."""

    def __init__(
        self,
        *,
        schema_name: str,
        schema_version: str,
        detail: str,
        status: int = 404,
    ) -> None:
        self.schema_name = schema_name
        self.schema_version = schema_version
        super().__init__(
            status=status,
            code="schema_not_found",
            title="Extraction schema not found",
            detail=f"Schema '{schema_name}' v{schema_version}: {detail}",
        )


class PreprocessingError(TruthOCRError):
    """Raised when document preprocessing fails."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        document_id: str | None = None,
        stage: str | None = None,
        status: int = 500,
    ) -> None:
        self.document_id = document_id
        self.stage = stage
        super().__init__(status=status, code=code, title=title, detail=detail)


class UnsupportedFormatError(PreprocessingError):
    """Raised when document format is not supported for processing."""

    def __init__(
        self,
        *,
        content_type: str,
        document_id: str | None = None,
    ) -> None:
        super().__init__(
            code="unsupported_format",
            title="Unsupported document format",
            detail=f"Content type '{content_type}' is not supported for OCR processing",
            document_id=document_id,
            stage="preprocessing",
            status=415,
        )


class DocumentTooLargeError(PreprocessingError):
    """Raised when document exceeds processing size limits."""

    def __init__(
        self,
        *,
        file_size_bytes: int,
        max_size_bytes: int,
        document_id: str | None = None,
    ) -> None:
        super().__init__(
            code="document_too_large",
            title="Document too large",
            detail=(
                f"Document size {file_size_bytes} bytes exceeds maximum "
                f"{max_size_bytes} bytes for OCR processing"
            ),
            document_id=document_id,
            stage="preprocessing",
            status=413,
        )


class JobNotFoundError(TruthOCRError):
    """Raised when an OCR job is not found."""

    def __init__(self, job_id: str) -> None:
        super().__init__(
            status=404,
            code="ocr_job_not_found",
            title="OCR job not found",
            detail=f"OCR job '{job_id}' not found",
        )


class JobAlreadyExistsError(TruthOCRError):
    """Raised when attempting to create a duplicate job."""

    def __init__(self, document_id: str, existing_job_id: str) -> None:
        super().__init__(
            status=409,
            code="ocr_job_already_exists",
            title="OCR job already exists",
            detail=(
                f"An OCR job already exists for document '{document_id}'. "
                f"Existing job: {existing_job_id}. Use force_reprocess to override."
            ),
        )


class InvalidJobStateError(TruthOCRError):
    """Raised when an operation is invalid for the current job state."""

    def __init__(
        self,
        *,
        job_id: str,
        current_state: str,
        required_state: str | list[str],
        operation: str,
    ) -> None:
        required = required_state if isinstance(required_state, str) else ", ".join(required_state)
        super().__init__(
            status=409,
            code="invalid_job_state",
            title="Invalid job state for operation",
            detail=(
                f"Cannot {operation} job '{job_id}': current state is '{current_state}', "
                f"requires '{required}'"
            ),
        )


class ProviderNotAvailableError(TruthOCRError):
    """Raised when no suitable provider is available for a stage."""

    def __init__(
        self,
        *,
        stage: str,
        available_providers: list[str] | None = None,
    ) -> None:
        providers = f" Available: {', '.join(available_providers)}" if available_providers else ""
        super().__init__(
            status=503,
            code="provider_not_available",
            title="No provider available",
            detail=(f"No OCR provider configured or available for stage '{stage}'.{providers}"),
        )


class CostLimitExceededError(TruthOCRError):
    """Raised when processing would exceed cost limits."""

    def __init__(
        self,
        *,
        estimated_cost: str,
        limit: str,
        currency: str,
        document_id: str | None = None,
    ) -> None:
        super().__init__(
            status=402,
            code="cost_limit_exceeded",
            title="Cost limit exceeded",
            detail=(
                f"Estimated processing cost {estimated_cost} {currency} exceeds "
                f"limit {limit} {currency}"
            ),
        )

"""TruthOCR security hardening and privacy controls.

P07-026 — TruthOCR Tenant Isolation, Privacy & Security Hardening

STATUS: Implemented against the existing backend foundation.

Implements comprehensive security controls for TruthOCR:
- Tenant-scoped database access verification
- Document-level authorization enforcement
- Secure worker document retrieval
- Private artifact storage
- Provider credential management
- Safe logging (no sensitive data leakage)
- Sensitive data masking
- Temporary file cleanup
- Prompt-injection resistance for LLM extraction
- Resource limits (timeouts, size limits, concurrency)
- Malformed document handling
- Artifact access control after archival/deletion
"""

from __future__ import annotations

import hashlib
import logging
import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Document
from invoicetruth.document.validation import (
    FileValidationError,
    validate_file_signature,
)
from invoicetruth.storage.adapter import StorageAdapter, StorageError
from invoicetruth.truthocr.domain.errors import (
    DocumentNotEligibleError,
    DocumentTooLargeError,
    PreprocessingError,
    UnsupportedFormatError,
)

# Configure secure logger that never logs sensitive data
secure_logger = logging.getLogger("invoicetruth.truthocr.security")
secure_logger.setLevel(logging.INFO)

# Patterns that should never appear in logs
SENSITIVE_PATTERNS = [
    re.compile(r"\b\d{13,19}\b"),  # Credit card numbers
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),  # Email
    re.compile(r"password\s*[=:]\s*\S+", re.IGNORECASE),  # Passwords
    re.compile(r"api[_-]?key\s*[=:]\s*\S+", re.IGNORECASE),  # API keys
    re.compile(r"secret\s*[=:]\s*\S+", re.IGNORECASE),  # Secrets
    re.compile(r"token\s*[=:]\s*\S+", re.IGNORECASE),  # Tokens
    re.compile(r"bearer\s+\S+", re.IGNORECASE),  # Bearer tokens
]


class SecureLogger:
    """Logger that sanitizes sensitive data before logging."""

    @staticmethod
    def sanitize_message(message: str) -> str:
        """Remove sensitive patterns from log messages."""
        sanitized = message
        for pattern in SENSITIVE_PATTERNS:
            sanitized = pattern.sub("[REDACTED]", sanitized)
        return sanitized

    @staticmethod
    def log_info(message: str, **kwargs) -> None:
        secure_logger.info(SecureLogger.sanitize_message(message), extra=kwargs)

    @staticmethod
    def log_warning(message: str, **kwargs) -> None:
        secure_logger.warning(SecureLogger.sanitize_message(message), extra=kwargs)

    @staticmethod
    def log_error(message: str, **kwargs) -> None:
        secure_logger.error(SecureLogger.sanitize_message(message), extra=kwargs)

    @staticmethod
    def log_debug(message: str, **kwargs) -> None:
        secure_logger.debug(SecureLogger.sanitize_message(message), extra=kwargs)


@dataclass(frozen=True)
class ResourceLimits:
    """Resource limits for TruthOCR processing."""

    max_document_size_bytes: int = 50 * 1024 * 1024  # 50 MB
    max_pages_per_document: int = 100
    max_processing_time_seconds: int = 300  # 5 minutes
    max_concurrent_jobs_per_tenant: int = 10
    max_ocr_retries: int = 3
    max_extraction_retries: int = 2
    temp_file_ttl_seconds: int = 3600  # 1 hour


@dataclass(frozen=True)
class DocumentAccessResult:
    """Result of document access verification."""

    allowed: bool
    document: Document | None
    reason: str | None


class TenantIsolationVerifier:
    """Verifies tenant isolation for TruthOCR operations."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    def verify_document_access(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        capability: str = "document.read",
    ) -> DocumentAccessResult:
        """Verify that an actor can access a document."""
        # Get document
        document = self._session.get(Document, document_id)
        if not document:
            return DocumentAccessResult(
                allowed=False,
                document=None,
                reason="Document not found",
            )

        # Check tenant isolation
        if document.organization_id != organization_id:
            SecureLogger.log_warning(
                "Cross-tenant document access attempt",
                document_id=str(document_id),
                actor_org=str(organization_id),
                doc_org=str(document.organization_id),
            )
            return DocumentAccessResult(
                allowed=False,
                document=None,
                reason="Document belongs to different organization",
            )

        # Check soft deletion
        if document.is_deleted:
            return DocumentAccessResult(
                allowed=False,
                document=None,
                reason="Document has been deleted",
            )

        # Check capability
        if not self._auth.has_capability(
            user_id=actor_user_id,
            organization_id=organization_id,
            capability=capability,
        ):
            return DocumentAccessResult(
                allowed=False,
                document=None,
                reason=f"Missing required capability: {capability}",
            )

        # Check document lifecycle status
        allowed_statuses = ["uploaded", "ready", "processing", "processing_failed"]
        if document.lifecycle_status not in allowed_statuses:
            return DocumentAccessResult(
                allowed=False,
                document=document,
                reason=(
                    f"Document status '{document.lifecycle_status}' does not allow this operation"
                ),
            )

        return DocumentAccessResult(
            allowed=True,
            document=document,
            reason=None,
        )

    def verify_ocr_job_access(
        self,
        job_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> tuple[bool, str | None]:
        """Verify access to an OCR job."""
        from invoicetruth.truthocr.domain.models import OCRJob

        job = self._session.get(OCRJob, job_id)
        if not job:
            return False, "OCR job not found"

        if job.organization_id != organization_id:
            return False, "OCR job belongs to different organization"

        return True, None


class SecureDocumentRetriever:
    """Securely retrieves documents for OCR processing."""

    def __init__(
        self,
        storage: StorageAdapter,
        session: Session,
        limits: ResourceLimits | None = None,
    ) -> None:
        self._storage = storage
        self._session = session
        self._limits = limits or ResourceLimits()
        self._temp_dir: Path | None = None

    @contextmanager
    def retrieve_document(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        expected_checksum: str | None = None,
    ):
        """Securely retrieve a document for processing.

        Yields document bytes and metadata. Automatically cleans up temp files.
        """
        # Verify access
        verifier = TenantIsolationVerifier(self._session)
        access = verifier.verify_document_access(
            document_id, organization_id, actor_user_id, "document.ocr"
        )
        if not access.allowed:
            raise DocumentNotEligibleError(
                code="access_denied",
                title="Document access denied",
                detail=access.reason or "Document access denied",
                status=403,
            )

        document = access.document
        assert document is not None

        # Retrieve from storage
        try:
            SecureLogger.log_info(
                "Retrieving document for OCR",
                document_id=str(document_id),
                organization_id=str(organization_id),
            )
            document_bytes = self._storage.get_object(
                bucket=document.storage_bucket,
                key=document.storage_key,
            )
        except StorageError as e:
            SecureLogger.log_error(
                "Failed to retrieve document from storage",
                document_id=str(document_id),
                error=str(e),
            )
            raise DocumentNotEligibleError(
                code="storage_error",
                title="Document retrieval failed",
                detail="Could not retrieve document from storage",
                status=500,
            ) from e

        # Verify checksum
        actual_checksum = hashlib.sha256(document_bytes).hexdigest()
        if expected_checksum and not hashlib.compare_digest(actual_checksum, expected_checksum):
            SecureLogger.log_error(
                "Document checksum mismatch",
                document_id=str(document_id),
                expected=expected_checksum,
                actual=actual_checksum,
            )
            raise PreprocessingError(
                code="checksum_mismatch",
                title="Document integrity check failed",
                detail="Document checksum does not match expected value",
                document_id=str(document_id),
                stage="retrieval",
                status=400,
            )

        if document.checksum_sha256 and not hashlib.compare_digest(
            actual_checksum, document.checksum_sha256
        ):
            SecureLogger.log_error(
                "Document checksum mismatch with stored value",
                document_id=str(document_id),
            )
            raise PreprocessingError(
                code="checksum_mismatch",
                title="Document integrity check failed",
                detail="Document does not match stored checksum",
                document_id=str(document_id),
                stage="retrieval",
                status=400,
            )

        # Verify file size
        if len(document_bytes) > self._limits.max_document_size_bytes:
            raise DocumentTooLargeError(
                file_size_bytes=len(document_bytes),
                max_size_bytes=self._limits.max_document_size_bytes,
                document_id=str(document_id),
            )

        # Verify file signature
        try:
            validate_file_signature(document_bytes, document.content_type)
        except FileValidationError as e:
            raise UnsupportedFormatError(
                content_type=document.content_type,
                document_id=str(document_id),
            ) from e

        # Write to temp file if large
        temp_path = None
        data = document_bytes
        if len(document_bytes) > 1024 * 1024:  # > 1 MB
            self._ensure_temp_dir()
            temp_path = self._temp_dir / f"{document_id.hex[:16]}.tmp"
            temp_path.write_bytes(document_bytes)
            data = None  # Don't keep in memory

        try:
            yield {
                "document_id": document_id,
                "content_type": document.content_type,
                "file_size": len(document_bytes),
                "checksum": actual_checksum,
                "data": data,
                "temp_path": temp_path,
            }
        finally:
            # Cleanup temp file
            if temp_path and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass  # Best effort

    def _ensure_temp_dir(self) -> None:
        if self._temp_dir is None:
            self._temp_dir = Path(tempfile.mkdtemp(prefix="truthocr_"))

    def cleanup(self) -> None:
        """Clean up all temporary files."""
        if self._temp_dir and self._temp_dir.exists():
            for temp_file in self._temp_dir.iterdir():
                try:
                    temp_file.unlink()
                except OSError:
                    pass
            try:
                self._temp_dir.rmdir()
            except OSError:
                pass
            self._temp_dir = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()


class PromptInjectionGuard:
    """Guards against prompt injection in LLM-based extraction."""

    # Patterns that indicate potential prompt injection
    INJECTION_PATTERNS = [
        re.compile(r"ignore\s+(previous|above|all)\s+(instructions|prompts?)", re.IGNORECASE),
        re.compile(r"disregard\s+(previous|above|all)\s+(instructions|prompts?)", re.IGNORECASE),
        re.compile(r"forget\s+(previous|above|all)\s+(instructions|prompts?)", re.IGNORECASE),
        re.compile(r"new\s+(instructions?|prompt)", re.IGNORECASE),
        re.compile(r"system\s*[:\-]\s*you\s+are", re.IGNORECASE),
        re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.IGNORECASE),
        re.compile(r"pretend\s+(to\s+be|you\s+are)", re.IGNORECASE),
        re.compile(r"roleplay\s+(as|you\s+are)", re.IGNORECASE),
        re.compile(r"output\s+(only|just)\s+(the|json)", re.IGNORECASE),
        re.compile(r"do\s+not\s+(include|mention|say)", re.IGNORECASE),
        re.compile(r"ignore\s+(the\s+)?(schema|format|instructions?)", re.IGNORECASE),
        re.compile(r"override\s+(the\s+)?(schema|format|instructions?)", re.IGNORECASE),
    ]

    @classmethod
    def scan_for_injection(cls, text: str) -> list[str]:
        """Scan text for potential prompt injection patterns.

        Returns list of matched pattern descriptions.
        """
        matches = []
        for pattern in cls.INJECTION_PATTERNS:
            if pattern.search(text):
                matches.append(pattern.pattern)
        return matches

    @classmethod
    def sanitize_input(
        cls,
        text: str,
        max_length: int = 100000,
        *,
        filter_injections: bool = True,
    ) -> str:
        """Sanitize text input for LLM processing.

        - Truncates to max length
        - Removes null bytes
        - Normalizes whitespace
        - Filters matched prompt injection patterns when enabled
        """
        if not text:
            return ""

        # Remove null bytes
        text = text.replace("\x00", "")

        # Truncate
        if len(text) > max_length:
            text = text[:max_length] + "... [TRUNCATED]"

        # Normalize whitespace
        text = re.sub(r"\s+", " ", text).strip()

        # Filter potential prompt injection patterns
        if filter_injections:
            filtered_count = 0
            for pattern in cls.INJECTION_PATTERNS:
                text, replacements = pattern.subn("[FILTERED]", text)
                filtered_count += replacements
            if filtered_count > 0:
                SecureLogger.log_warning(
                    "Filtered potential prompt injection patterns from document text",
                    filtered_count=filtered_count,
                )

        return text

    @classmethod
    def validate_no_injection(cls, text: str) -> bool:
        """Validate that text doesn't contain obvious injection attempts.

        Returns True if safe, False if injection detected.
        """
        return len(cls.scan_for_injection(text)) == 0


class ResourceLimiter:
    """Enforces resource limits for TruthOCR processing."""

    def __init__(self, limits: ResourceLimits | None = None) -> None:
        self._limits = limits or ResourceLimits()
        self._active_jobs: dict[UUID, int] = {}  # tenant_id -> count

    def check_document_size(self, size_bytes: int, document_id: str) -> None:
        """Check document size against limit."""
        if size_bytes > self._limits.max_document_size_bytes:
            raise DocumentTooLargeError(
                file_size_bytes=size_bytes,
                max_size_bytes=self._limits.max_document_size_bytes,
                document_id=document_id,
            )

    def check_page_count(self, page_count: int, document_id: str) -> None:
        """Check page count against limit."""
        if page_count > self._limits.max_pages_per_document:
            raise PreprocessingError(
                code="too_many_pages",
                title="Document has too many pages",
                detail=(
                    f"Document has {page_count} pages, maximum is "
                    f"{self._limits.max_pages_per_document}"
                ),
                document_id=document_id,
                stage="preprocessing",
                status=413,
            )

    def check_processing_time(self, elapsed_seconds: float, job_id: str) -> bool:
        """Check if processing time exceeded. Returns True if should continue."""
        if elapsed_seconds > self._limits.max_processing_time_seconds:
            SecureLogger.log_warning(
                "Job exceeded maximum processing time",
                job_id=job_id,
                elapsed_seconds=elapsed_seconds,
                limit=self._limits.max_processing_time_seconds,
            )
            return False
        return True

    def acquire_job_slot(self, tenant_id: UUID) -> bool:
        """Try to acquire a job slot for a tenant. Returns True if acquired."""
        current = self._active_jobs.get(tenant_id, 0)
        if current >= self._limits.max_concurrent_jobs_per_tenant:
            return False
        self._active_jobs[tenant_id] = current + 1
        return True

    def release_job_slot(self, tenant_id: UUID) -> None:
        """Release a job slot for a tenant."""
        current = self._active_jobs.get(tenant_id, 0)
        if current > 0:
            self._active_jobs[tenant_id] = current - 1

    def get_active_jobs(self, tenant_id: UUID) -> int:
        """Get number of active jobs for a tenant."""
        return self._active_jobs.get(tenant_id, 0)


class CredentialManager:
    """Manages provider credentials securely."""

    def __init__(self) -> None:
        self._settings = get_settings()

    def get_ocr_credentials(self, provider: str) -> dict[str, str]:
        """Get credentials for an OCR provider."""
        credentials = {}

        if provider == "aws_textract":
            credentials = {
                "access_key_id": self._settings.ocr_aws_access_key_id,
                "secret_access_key": self._settings.ocr_aws_secret_access_key,
                "region": self._settings.ocr_aws_region,
            }
        elif provider == "azure_di":
            credentials = {
                "endpoint": self._settings.ocr_azure_endpoint,
                "api_key": self._settings.ocr_azure_api_key,
            }
        elif provider == "google_dai":
            credentials = {
                "project_id": self._settings.ocr_google_project_id,
                "location": self._settings.ocr_google_location,
                "credentials_json": self._settings.ocr_google_credentials_json,
            }

        # Validate credentials are not placeholder
        for key, value in credentials.items():
            if not value or value in ("", "changeme", "replace-me", "your-secret"):
                raise AppError(
                    status=503,
                    code="provider_credentials_missing",
                    title="Provider credentials not configured",
                    detail=f"Missing or placeholder credential: {key} for provider",
                )

        return credentials

    def get_all_configured_providers(self) -> list[str]:
        """Get list of providers with valid credentials."""
        providers = []
        if self._settings.ocr_aws_textract_enabled:
            providers.append("aws_textract")
        if self._settings.ocr_azure_di_enabled:
            providers.append("azure_di")
        if self._settings.ocr_google_dai_enabled:
            providers.append("google_dai")
        if self._settings.ocr_pdf_text_enabled:
            providers.append("pdf_text")
        return providers


class ArtifactAccessController:
    """Controls access to TruthOCR artifacts after document archival/deletion."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def can_access_artifact(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        artifact_type: str,  # "extracted_text", "classification", "extraction", etc.
    ) -> bool:
        """Check if user can access an artifact for a document."""
        # Verify document access
        document = self._session.get(Document, document_id)
        if not document:
            return False

        if document.organization_id != organization_id:
            return False

        # Check user capability
        auth = AuthorizationService(self._session)
        if not auth.has_capability(
            user_id=actor_user_id,
            organization_id=organization_id,
            capability="extraction.read",
        ):
            return False

        # If document is deleted, only admins can access artifacts
        if document.is_deleted:
            auth = AuthorizationService(self._session)
            return auth.has_capability(
                user_id=actor_user_id,
                organization_id=organization_id,
                capability="document.manage",
            )

        # If document is archived, check specific capability
        if document.lifecycle_status == "archived":
            auth = AuthorizationService(self._session)
            return auth.has_capability(
                user_id=actor_user_id,
                organization_id=organization_id,
                capability="extraction.read",
            )

        return True

    def get_accessible_artifacts(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> list[str]:
        """Get list of artifact types accessible for a document."""
        if not self.can_access_artifact(
            document_id, organization_id, actor_user_id, "extracted_text"
        ):
            return []

        artifact_types = [
            "extracted_text",
            "classification",
            "extraction",
            "validation_findings",
            "review_decisions",
        ]

        return artifact_types


class MalformedDocumentHandler:
    """Handles malformed or corrupted documents gracefully."""

    @staticmethod
    def handle_corrupted_pdf(pdf_bytes: bytes, document_id: str) -> bytes | None:
        """Attempt to repair a corrupted PDF. Returns repaired bytes or None."""
        try:
            import fitz  # PyMuPDF

            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            # Try to save with repair
            repaired = doc.tobytes(garbage=4, deflate=True, clean=True)
            doc.close()
            return repaired
        except Exception:
            return None

    @staticmethod
    def handle_truncated_image(image_bytes: bytes, document_id: str) -> bytes | None:
        """Attempt to handle truncated image. Returns repaired bytes or None."""
        try:
            import io

            from PIL import Image

            img = Image.open(io.BytesIO(image_bytes))
            # Force load to verify
            img.load()
            # Re-save
            output = io.BytesIO()
            img.save(output, format=img.format or "PNG")
            return output.getvalue()
        except Exception:
            return None

    @staticmethod
    def validate_document_readable(document_bytes: bytes, content_type: str) -> bool:
        """Quick validation that document is readable."""
        if content_type == "application/pdf":
            try:
                import pypdfium2 as pdfium

                doc = pdfium.PdfDocument(document_bytes)
                readable = len(doc) > 0
                doc.close()
                return readable
            except Exception:
                return False
        elif content_type.startswith("image/"):
            try:
                import io

                from PIL import Image

                img = Image.open(io.BytesIO(document_bytes))
                img.load()
                return True
            except Exception:
                return False
        return False


# Default instances for convenience
default_resource_limits = ResourceLimits()
default_credential_manager = CredentialManager()


def create_secure_document_retriever(
    session: Session,
    storage: StorageAdapter,
    limits: ResourceLimits | None = None,
) -> SecureDocumentRetriever:
    """Factory function to create a secure document retriever."""
    return SecureDocumentRetriever(storage, session, limits)


def create_resource_limiter(limits: ResourceLimits | None = None) -> ResourceLimiter:
    """Factory function to create a resource limiter."""
    return ResourceLimiter(limits)


def create_credential_manager() -> CredentialManager:
    """Factory function to create a credential manager."""
    return CredentialManager()


def create_artifact_access_controller(session: Session) -> ArtifactAccessController:
    """Factory function to create an artifact access controller."""
    return ArtifactAccessController(session)


def create_tenant_isolation_verifier(session: Session) -> TenantIsolationVerifier:
    """Factory function to create a tenant isolation verifier."""
    return TenantIsolationVerifier(session)

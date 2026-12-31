"""Tests for TruthOCR domain models and lifecycle.

P07-002 — TruthOCR Domain Model & Processing Lifecycle
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from invoicetruth.db.base import Base
from invoicetruth.db.models import Document, Organization, User
from invoicetruth.identity.tenant_context import set_database_tenant_context
from invoicetruth.truthocr.domain.lifecycle import (
    STATUS_TO_STAGE,
    VALID_ATTEMPT_TRANSITIONS,
    VALID_JOB_TRANSITIONS,
    OCRJobLifecycleError,
    can_retry_job,
    is_attempt_transition_allowed,
    is_job_terminal,
    is_job_transition_allowed,
    transition_ocr_attempt,
    transition_ocr_job,
    validate_job_transition,
)
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    ExtractedText,
    FieldExtraction,
    OCRAttempt,
    OCRJob,
    ProviderMetadata,
    ReviewDecision,
    StructuredExtraction,
    ValidationFinding,
)


# Unit tests for lifecycle logic (no database required)
class TestOCRJobLifecycleLogic:
    """Tests for OCR job lifecycle state machine logic (no DB)."""

    def test_valid_job_transitions(self):
        """Test all valid job transitions are allowed."""
        for current, targets in VALID_JOB_TRANSITIONS.items():
            for target in targets:
                assert is_job_transition_allowed(current, target), (
                    f"Transition {current} -> {target} should be allowed"
                )

    def test_invalid_job_transitions_rejected(self):
        """Test invalid job transitions are rejected."""
        invalid_transitions = [
            ("queued", "completed"),
            ("preparing", "review_required"),
            ("ocr_running", "extracting"),
            ("completed", "queued"),
            ("failed", "completed"),
            ("cancelled", "preparing"),
        ]
        for current, target in invalid_transitions:
            assert not is_job_transition_allowed(current, target), (
                f"Transition {current} -> {target} should be rejected"
            )

    def test_validate_job_transition_raises_on_invalid(self):
        """Test validate_job_transition raises on invalid transition."""
        with pytest.raises(OCRJobLifecycleError) as exc_info:
            validate_job_transition("queued", "completed")
        assert exc_info.value.code == "ocr_job_transition_not_allowed"

    def test_terminal_statuses(self):
        """Test terminal status detection."""
        assert is_job_terminal("completed")
        assert is_job_terminal("failed")
        assert is_job_terminal("cancelled")
        assert not is_job_terminal("queued")
        assert not is_job_terminal("preparing")
        assert not is_job_terminal("ocr_running")

    def test_can_retry_only_failed(self):
        """Test only failed jobs can be retried."""
        assert can_retry_job("failed")
        assert not can_retry_job("completed")
        assert not can_retry_job("cancelled")
        assert not can_retry_job("queued")

    def test_status_to_stage_mapping(self):
        """Test status to stage mapping."""
        assert STATUS_TO_STAGE["queued"] is None
        assert STATUS_TO_STAGE["preparing"] == "preparing"
        assert STATUS_TO_STAGE["ocr_running"] == "ocr"
        assert STATUS_TO_STAGE["text_ready"] == "ocr"
        assert STATUS_TO_STAGE["classifying"] == "classification"
        assert STATUS_TO_STAGE["extracting"] == "extraction"
        assert STATUS_TO_STAGE["validating"] == "validation"
        assert STATUS_TO_STAGE["review_required"] == "review"
        assert STATUS_TO_STAGE["completed"] is None
        assert STATUS_TO_STAGE["failed"] is None
        assert STATUS_TO_STAGE["cancelled"] is None


class TestOCRAttemptLifecycleLogic:
    """Tests for OCR attempt lifecycle logic (no DB)."""

    def test_valid_attempt_transitions(self):
        """Test all valid attempt transitions are allowed."""
        for current, targets in VALID_ATTEMPT_TRANSITIONS.items():
            for target in targets:
                assert is_attempt_transition_allowed(current, target), (
                    f"Attempt transition {current} -> {target} should be allowed"
                )

    def test_invalid_attempt_transitions(self):
        """Test invalid attempt transitions are rejected."""
        invalid_transitions = [
            ("pending", "completed"),
            ("running", "pending"),
            ("completed", "running"),
            ("failed", "running"),
            ("cancelled", "pending"),
        ]
        for current, target in invalid_transitions:
            assert not is_attempt_transition_allowed(current, target), (
                f"Attempt transition {current} -> {target} should be rejected"
            )


class TestValidationRulesLogic:
    """Tests for validation rule transitions (no DB)."""

    def test_classification_review_transitions(self):
        """Test classification review status transitions."""
        from invoicetruth.truthocr.domain.lifecycle import (
            validate_classification_review_transition,
        )

        # Valid transitions
        validate_classification_review_transition("unreviewed", "in_review")
        validate_classification_review_transition("unreviewed", "review_required")
        validate_classification_review_transition("in_review", "reviewed")
        validate_classification_review_transition("review_required", "reviewed")
        validate_classification_review_transition("reviewed", "unreviewed")

        # Invalid transitions
        with pytest.raises(OCRJobLifecycleError):
            validate_classification_review_transition("unreviewed", "reviewed")

    def test_field_validation_transitions(self):
        """Test field validation status transitions."""
        from invoicetruth.truthocr.domain.lifecycle import (
            validate_field_validation_transition,
        )

        # Valid transitions
        validate_field_validation_transition("pending", "valid")
        validate_field_validation_transition("pending", "invalid")
        validate_field_validation_transition("pending", "requires_review")
        validate_field_validation_transition("valid", "invalid")
        validate_field_validation_transition("invalid", "valid")
        validate_field_validation_transition("requires_review", "valid")

        # Invalid transitions
        with pytest.raises(OCRJobLifecycleError):
            validate_field_validation_transition("pending", "unknown")


# Database integration tests (require PostgreSQL)
# These are marked as integration tests and only run when DB is available
DATABASE_URL = os.environ.get(
    "INVOICETRUTH_DATABASE_URL",
    "postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
)

# Skip DB tests if no PostgreSQL available
skip_db_tests = not os.environ.get("INVOICETRUTH_RUN_DB_TESTS", "").lower() == "true"


@pytest.fixture(scope="function")
def db_session():
    """Create a PostgreSQL database session for testing."""
    if skip_db_tests:
        pytest.skip("Database tests skipped (set INVOICETRUTH_RUN_DB_TESTS=true to enable)")

    engine = create_engine(DATABASE_URL, echo=False)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


@pytest.fixture
def test_org(db_session: Session) -> Organization:
    """Create a test organization."""
    org = Organization(
        id=uuid.uuid4(),
        name="Test Org",
        slug=f"test-org-{uuid.uuid4().hex[:8]}",
        status="active",
    )
    db_session.add(org)
    db_session.flush()
    set_database_tenant_context(db_session, org.id)
    return org


@pytest.fixture
def test_user(db_session: Session, test_org: Organization) -> User:
    """Create a test user."""
    user = User(
        id=uuid.uuid4(),
        email=f"test-{uuid.uuid4().hex[:8]}@example.com",
        email_lower=f"test-{uuid.uuid4().hex[:8]}@example.com",
        account_status="active",
        verification_state="verified",
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def test_document(db_session: Session, test_org: Organization, test_user: User) -> Document:
    """Create a test document."""
    doc = Document(
        id=uuid.uuid4(),
        organization_id=test_org.id,
        uploader_user_id=test_user.id,
        original_filename="test_invoice.pdf",
        storage_key=f"documents/{test_org.id}/{uuid.uuid4()}",
        storage_bucket="test-bucket",
        content_type="application/pdf",
        file_size_bytes=1024,
        checksum_sha256="a" * 64,
        category="supplier_invoice",
        lifecycle_status="uploaded",
        security_scan_status="clean",
    )
    db_session.add(doc)
    db_session.flush()
    return doc


@pytest.mark.integration
@pytest.mark.skipif(
    skip_db_tests, reason="Database tests require PostgreSQL and INVOICETRUTH_RUN_DB_TESTS=true"
)
class TestOCRJobLifecycleDB:
    """Tests for OCR job lifecycle with database."""

    def test_full_lifecycle_transition(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test complete job lifecycle transition through all stages."""
        # Create job
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-1",
            status="queued",
            schema_version="1",
            correlation_id="corr-1",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        # Transition through lifecycle
        stages = [
            ("preparing", "preparing"),
            ("ocr_running", "ocr"),
            ("text_ready", "ocr"),
            ("classifying", "classification"),
            ("extracting", "extraction"),
            ("validating", "validation"),
            ("review_required", "review"),
            ("completed", None),
        ]

        for target_status, expected_stage in stages:
            result = transition_ocr_job(
                db_session,
                job,
                target_status,
                actor_user_id=test_user.id,
                organization_id=test_document.organization_id,
                correlation_id="corr-1",
            )
            assert result.new_status == target_status
            assert result.new_stage == expected_stage
            assert job.status == target_status
            assert job.current_stage == expected_stage
            db_session.flush()

        assert job.status == "completed"
        assert job.completed_at is not None

    def test_failed_job_can_retry(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test failed job can transition back to preparing for retry."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-2",
            status="queued",
            schema_version="1",
            correlation_id="corr-2",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        # Move to failed
        transition_ocr_job(
            db_session,
            job,
            "failed",
            actor_user_id=test_user.id,
            organization_id=test_document.organization_id,
            correlation_id="corr-2",
        )
        assert job.status == "failed"

        # Retry: failed -> preparing
        transition_ocr_job(
            db_session,
            job,
            "preparing",
            actor_user_id=test_user.id,
            organization_id=test_document.organization_id,
            correlation_id="corr-2",
        )
        assert job.status == "preparing"
        assert job.current_stage == "preparing"

    def test_cancelled_is_terminal(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test cancelled job cannot transition further."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-3",
            status="queued",
            schema_version="1",
            correlation_id="corr-3",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        transition_ocr_job(
            db_session,
            job,
            "cancelled",
            actor_user_id=test_user.id,
            organization_id=test_document.organization_id,
            correlation_id="corr-3",
        )
        assert job.status == "cancelled"

        # No transitions allowed from cancelled
        with pytest.raises(OCRJobLifecycleError):
            transition_ocr_job(
                db_session,
                job,
                "preparing",
                actor_user_id=test_user.id,
                organization_id=test_document.organization_id,
                correlation_id="corr-3",
            )


@pytest.mark.integration
@pytest.mark.skipif(
    skip_db_tests, reason="Database tests require PostgreSQL and INVOICETRUTH_RUN_DB_TESTS=true"
)
class TestOCRAttemptLifecycleDB:
    """Tests for OCR attempt lifecycle with database."""

    def test_attempt_transition(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test attempt status transition."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-4",
            status="queued",
            schema_version="1",
            correlation_id="corr-4",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        attempt = OCRAttempt(
            id=uuid.uuid4(),
            ocr_job_id=job.id,
            attempt_number=1,
            stage="ocr",
            provider="mock_ocr",
            status="pending",
        )
        db_session.add(attempt)
        db_session.flush()

        # pending -> running
        result = transition_ocr_attempt(
            db_session,
            attempt,
            "running",
            actor_user_id=test_user.id,
            correlation_id="corr-4",
        )
        assert result.new_status == "running"
        assert attempt.started_at is not None

        # running -> completed
        result = transition_ocr_attempt(
            db_session,
            attempt,
            "completed",
            actor_user_id=test_user.id,
            correlation_id="corr-4",
        )
        assert result.new_status == "completed"
        assert attempt.completed_at is not None

    def test_attempt_failure_captures_error(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test attempt failure captures error details."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-5",
            status="queued",
            schema_version="1",
            correlation_id="corr-5",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        attempt = OCRAttempt(
            id=uuid.uuid4(),
            ocr_job_id=job.id,
            attempt_number=1,
            stage="ocr",
            provider="mock_ocr",
            status="pending",
        )
        db_session.add(attempt)
        db_session.flush()

        transition_ocr_attempt(
            db_session,
            attempt,
            "failed",
            actor_user_id=test_user.id,
            correlation_id="corr-5",
            error_class="ProviderTimeout",
            error_detail="Request timed out after 120s",
        )
        assert attempt.status == "failed"
        assert attempt.error_class == "ProviderTimeout"
        assert attempt.error_detail == "Request timed out after 120s"
        assert attempt.completed_at is not None


@pytest.mark.integration
@pytest.mark.skipif(
    skip_db_tests, reason="Database tests require PostgreSQL and INVOICETRUTH_RUN_DB_TESTS=true"
)
class TestDomainModelsDB:
    """Tests for domain model creation and relationships with database."""

    def test_create_ocr_job(self, db_session: Session, test_document: Document, test_user: User):
        """Test creating an OCR job."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-job",
            status="queued",
            schema_version="1",
            correlation_id="corr-job",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        assert job.id is not None
        assert job.status == "queued"
        assert job.document_id == test_document.id
        assert job.organization_id == test_document.organization_id

    def test_create_extracted_text(self, db_session: Session, test_document: Document):
        """Test creating extracted text artifact."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-text",
            status="queued",
            schema_version="1",
            correlation_id="corr-text",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        text = ExtractedText(
            ocr_job_id=job.id,
            document_id=test_document.id,
            page_number=1,
            text_content="INVOICE\nTotal: $100.00",
            extraction_method="ocr",
            provider="mock_ocr",
            confidence=0.95,
            bbox_data={"blocks": []},
            language="en",
            character_count=20,
        )
        db_session.add(text)
        db_session.flush()

        assert text.id is not None
        assert text.page_number == 1
        assert text.extraction_method == "ocr"

    def test_create_classification(self, db_session: Session, test_document: Document):
        """Test creating document classification."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-class",
            status="queued",
            schema_version="1",
            correlation_id="corr-class",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        classification = DocumentClassification(
            document_id=test_document.id,
            ocr_job_id=job.id,
            predicted_type="sales_invoice",
            predicted_confidence=0.92,
            predicted_signals={"keywords": ["invoice", "total"]},
            review_status="unreviewed",
            provider="mock_classification",
        )
        db_session.add(classification)
        db_session.flush()

        assert classification.id is not None
        assert classification.predicted_type == "sales_invoice"
        assert classification.review_status == "unreviewed"

    def test_create_structured_extraction(self, db_session: Session, test_document: Document):
        """Test creating structured extraction."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-extract",
            status="queued",
            schema_version="1",
            correlation_id="corr-extract",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={"invoice_number": "INV-123", "total": "100.00"},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        assert extraction.id is not None
        assert extraction.schema_name == "invoice_v1"
        assert extraction.extraction_data["invoice_number"] == "INV-123"
        assert extraction.organization_id == test_document.organization_id

    def test_create_field_extraction(self, db_session: Session, test_document: Document):
        """Test creating field extraction with provenance."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-field",
            status="queued",
            schema_version="1",
            correlation_id="corr-field",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        field = FieldExtraction(
            structured_extraction_id=extraction.id,
            field_name="invoice_number",
            raw_value="INV-123",
            normalized_value="INV-123",
            source_page=1,
            source_bbox={"x": 100, "y": 100, "width": 200, "height": 20},
            source_snippet="Invoice Number: INV-123",
            extraction_method="llm",
            provider="mock_extraction",
            confidence=0.95,
            validation_status="pending",
            revision=1,
        )
        db_session.add(field)
        db_session.flush()

        assert field.id is not None
        assert field.field_name == "invoice_number"
        assert field.revision == 1
        assert field.validation_status == "pending"

    def test_create_validation_finding(self, db_session: Session, test_document: Document):
        """Test creating validation finding."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-val",
            status="queued",
            schema_version="1",
            correlation_id="corr-val",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={"subtotal": "100.00", "tax": "8.50", "total": "109.00"},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        finding = ValidationFinding(
            structured_extraction_id=extraction.id,
            rule_code="invoice.total_matches_subtotal_plus_tax",
            severity="error",
            message="Total (109.00) does not match subtotal (100.00) + tax (8.50) = 108.50",
            expected="108.50",
            actual="109.00",
            field_references=["subtotal", "tax", "total"],
        )
        db_session.add(finding)
        db_session.flush()

        assert finding.id is not None
        assert finding.rule_code == "invoice.total_matches_subtotal_plus_tax"
        assert finding.severity == "error"

    def test_create_review_decision(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test creating review decision."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-review",
            status="queued",
            schema_version="1",
            correlation_id="corr-review",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        field = FieldExtraction(
            structured_extraction_id=extraction.id,
            field_name="total",
            raw_value="109.00",
            normalized_value="109.00",
            source_page=1,
            source_bbox={"x": 100, "y": 200, "width": 100, "height": 20},
            source_snippet="Total: $109.00",
            extraction_method="llm",
            provider="mock_extraction",
            confidence=0.95,
            validation_status="invalid",
            revision=1,
        )
        db_session.add(field)
        db_session.flush()

        decision = ReviewDecision(
            field_extraction_id=field.id,
            action="correct",
            previous_value="109.00",
            corrected_value="108.50",
            reviewer_user_id=test_user.id,
            note="Corrected to match subtotal + tax",
        )
        db_session.add(decision)
        db_session.flush()

        assert decision.id is not None
        assert decision.action == "correct"
        assert decision.corrected_value == "108.50"

    def test_create_provider_metadata(self, db_session: Session, test_document: Document):
        """Test creating provider metadata."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-meta",
            status="queued",
            schema_version="1",
            correlation_id="corr-meta",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        attempt = OCRAttempt(
            ocr_job_id=job.id,
            attempt_number=1,
            stage="ocr",
            provider="mock_ocr",
            status="pending",
        )
        db_session.add(attempt)
        db_session.flush()

        metadata = ProviderMetadata(
            ocr_attempt_id=attempt.id,
            provider_name="mock_ocr",
            model_version="mock-v1.0",
            request_id="mock-req-123",
            latency_ms=150,
            pages_processed=2,
            cost_estimate="0.002",
            cost_currency="USD",
            raw_response_ref=None,
        )
        db_session.add(metadata)
        db_session.flush()

        assert metadata.id is not None
        assert metadata.provider_name == "mock_ocr"
        assert metadata.latency_ms == 150


class TestOCRJobLifecycle:
    """Tests for OCR job lifecycle state machine."""

    def test_valid_job_transitions(self):
        """Test all valid job transitions are allowed."""
        for current, targets in VALID_JOB_TRANSITIONS.items():
            for target in targets:
                assert is_job_transition_allowed(current, target), (
                    f"Transition {current} -> {target} should be allowed"
                )

    def test_invalid_job_transitions_rejected(self):
        """Test invalid job transitions are rejected."""
        invalid_transitions = [
            ("queued", "completed"),
            ("preparing", "review_required"),
            ("ocr_running", "extracting"),
            ("completed", "queued"),
            ("failed", "completed"),
            ("cancelled", "preparing"),
        ]
        for current, target in invalid_transitions:
            assert not is_job_transition_allowed(current, target), (
                f"Transition {current} -> {target} should be rejected"
            )

    def test_validate_job_transition_raises_on_invalid(self):
        """Test validate_job_transition raises on invalid transition."""
        with pytest.raises(OCRJobLifecycleError) as exc_info:
            validate_job_transition("queued", "completed")
        assert exc_info.value.code == "ocr_job_transition_not_allowed"

    def test_terminal_statuses(self):
        """Test terminal status detection."""
        assert is_job_terminal("completed")
        assert is_job_terminal("failed")
        assert is_job_terminal("cancelled")
        assert not is_job_terminal("queued")
        assert not is_job_terminal("preparing")
        assert not is_job_terminal("ocr_running")

    def test_can_retry_only_failed(self):
        """Test only failed jobs can be retried."""
        assert can_retry_job("failed")
        assert not can_retry_job("completed")
        assert not can_retry_job("cancelled")
        assert not can_retry_job("queued")

    def test_status_to_stage_mapping(self):
        """Test status to stage mapping."""
        assert STATUS_TO_STAGE["queued"] is None
        assert STATUS_TO_STAGE["preparing"] == "preparing"
        assert STATUS_TO_STAGE["ocr_running"] == "ocr"
        assert STATUS_TO_STAGE["text_ready"] == "ocr"
        assert STATUS_TO_STAGE["classifying"] == "classification"
        assert STATUS_TO_STAGE["extracting"] == "extraction"
        assert STATUS_TO_STAGE["validating"] == "validation"
        assert STATUS_TO_STAGE["review_required"] == "review"
        assert STATUS_TO_STAGE["completed"] is None
        assert STATUS_TO_STAGE["failed"] is None
        assert STATUS_TO_STAGE["cancelled"] is None

    def test_full_lifecycle_transition(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test complete job lifecycle transition through all stages."""
        # Create job
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-1",
            status="queued",
            schema_version="1",
            correlation_id="corr-1",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        # Transition through lifecycle
        stages = [
            ("preparing", "preparing"),
            ("ocr_running", "ocr"),
            ("text_ready", "ocr"),
            ("classifying", "classification"),
            ("extracting", "extraction"),
            ("validating", "validation"),
            ("review_required", "review"),
            ("completed", None),
        ]

        for target_status, expected_stage in stages:
            result = transition_ocr_job(
                db_session,
                job,
                target_status,
                actor_user_id=test_user.id,
                organization_id=test_document.organization_id,
                correlation_id="corr-1",
            )
            assert result.new_status == target_status
            assert result.new_stage == expected_stage
            assert job.status == target_status
            assert job.current_stage == expected_stage
            db_session.flush()

        assert job.status == "completed"
        assert job.completed_at is not None

    def test_failed_job_can_retry(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test failed job can transition back to preparing for retry."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-2",
            status="queued",
            schema_version="1",
            correlation_id="corr-2",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        # Move to failed
        transition_ocr_job(
            db_session,
            job,
            "failed",
            actor_user_id=test_user.id,
            organization_id=test_document.organization_id,
            correlation_id="corr-2",
        )
        assert job.status == "failed"

        # Retry: failed -> preparing
        transition_ocr_job(
            db_session,
            job,
            "preparing",
            actor_user_id=test_user.id,
            organization_id=test_document.organization_id,
            correlation_id="corr-2",
        )
        assert job.status == "preparing"
        assert job.current_stage == "preparing"

    def test_cancelled_is_terminal(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test cancelled job cannot transition further."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-3",
            status="queued",
            schema_version="1",
            correlation_id="corr-3",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        transition_ocr_job(
            db_session,
            job,
            "cancelled",
            actor_user_id=test_user.id,
            organization_id=test_document.organization_id,
            correlation_id="corr-3",
        )
        assert job.status == "cancelled"

        # No transitions allowed from cancelled
        with pytest.raises(OCRJobLifecycleError):
            transition_ocr_job(
                db_session,
                job,
                "preparing",
                actor_user_id=test_user.id,
                organization_id=test_document.organization_id,
                correlation_id="corr-3",
            )


class TestOCRAttemptLifecycle:
    """Tests for OCR attempt lifecycle."""

    def test_valid_attempt_transitions(self):
        """Test all valid attempt transitions are allowed."""
        for current, targets in VALID_ATTEMPT_TRANSITIONS.items():
            for target in targets:
                assert is_attempt_transition_allowed(current, target), (
                    f"Attempt transition {current} -> {target} should be allowed"
                )

    def test_attempt_transition(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test attempt status transition."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-4",
            status="queued",
            schema_version="1",
            correlation_id="corr-4",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        attempt = OCRAttempt(
            id=uuid.uuid4(),
            ocr_job_id=job.id,
            attempt_number=1,
            stage="ocr",
            provider="mock_ocr",
            status="pending",
        )
        db_session.add(attempt)
        db_session.flush()

        # pending -> running
        result = transition_ocr_attempt(
            db_session,
            attempt,
            "running",
            actor_user_id=test_user.id,
            correlation_id="corr-4",
        )
        assert result.new_status == "running"
        assert attempt.started_at is not None

        # running -> completed
        result = transition_ocr_attempt(
            db_session,
            attempt,
            "completed",
            actor_user_id=test_user.id,
            correlation_id="corr-4",
        )
        assert result.new_status == "completed"
        assert attempt.completed_at is not None

    def test_attempt_failure_captures_error(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test attempt failure captures error details."""
        job = OCRJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-5",
            status="queued",
            schema_version="1",
            correlation_id="corr-5",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        attempt = OCRAttempt(
            id=uuid.uuid4(),
            ocr_job_id=job.id,
            attempt_number=1,
            stage="ocr",
            provider="mock_ocr",
            status="pending",
        )
        db_session.add(attempt)
        db_session.flush()

        transition_ocr_attempt(
            db_session,
            attempt,
            "failed",
            actor_user_id=test_user.id,
            correlation_id="corr-5",
            error_class="ProviderTimeout",
            error_detail="Request timed out after 120s",
        )
        assert attempt.status == "failed"
        assert attempt.error_class == "ProviderTimeout"
        assert attempt.error_detail == "Request timed out after 120s"
        assert attempt.completed_at is not None


class TestDomainModels:
    """Tests for domain model creation and relationships."""

    def test_create_ocr_job(self, db_session: Session, test_document: Document, test_user: User):
        """Test creating an OCR job."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-job",
            status="queued",
            schema_version="1",
            correlation_id="corr-job",
            initiated_by_user_id=test_user.id,
        )
        db_session.add(job)
        db_session.flush()

        assert job.id is not None
        assert job.status == "queued"
        assert job.document_id == test_document.id
        assert job.organization_id == test_document.organization_id

    def test_create_extracted_text(self, db_session: Session, test_document: Document):
        """Test creating extracted text artifact."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-text",
            status="queued",
            schema_version="1",
            correlation_id="corr-text",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        text = ExtractedText(
            ocr_job_id=job.id,
            document_id=test_document.id,
            page_number=1,
            text_content="INVOICE\nTotal: $100.00",
            extraction_method="ocr",
            provider="mock_ocr",
            confidence=0.95,
            bbox_data={"blocks": []},
            language="en",
            character_count=20,
        )
        db_session.add(text)
        db_session.flush()

        assert text.id is not None
        assert text.page_number == 1
        assert text.extraction_method == "ocr"

    def test_create_classification(self, db_session: Session, test_document: Document):
        """Test creating document classification."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-class",
            status="queued",
            schema_version="1",
            correlation_id="corr-class",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        classification = DocumentClassification(
            document_id=test_document.id,
            ocr_job_id=job.id,
            predicted_type="sales_invoice",
            predicted_confidence=0.92,
            predicted_signals={"keywords": ["invoice", "total"]},
            review_status="unreviewed",
            provider="mock_classification",
        )
        db_session.add(classification)
        db_session.flush()

        assert classification.id is not None
        assert classification.predicted_type == "sales_invoice"
        assert classification.review_status == "unreviewed"

    def test_create_structured_extraction(self, db_session: Session, test_document: Document):
        """Test creating structured extraction."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-extract",
            status="queued",
            schema_version="1",
            correlation_id="corr-extract",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={"invoice_number": "INV-123", "total": "100.00"},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        assert extraction.id is not None
        assert extraction.schema_name == "invoice_v1"
        assert extraction.extraction_data["invoice_number"] == "INV-123"

    def test_create_field_extraction(self, db_session: Session, test_document: Document):
        """Test creating field extraction with provenance."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-field",
            status="queued",
            schema_version="1",
            correlation_id="corr-field",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        field = FieldExtraction(
            structured_extraction_id=extraction.id,
            field_name="invoice_number",
            raw_value="INV-123",
            normalized_value="INV-123",
            source_page=1,
            source_bbox={"x": 100, "y": 100, "width": 200, "height": 20},
            source_snippet="Invoice Number: INV-123",
            extraction_method="llm",
            provider="mock_extraction",
            confidence=0.95,
            validation_status="pending",
            revision=1,
        )
        db_session.add(field)
        db_session.flush()

        assert field.id is not None
        assert field.field_name == "invoice_number"
        assert field.revision == 1
        assert field.validation_status == "pending"

    def test_create_validation_finding(self, db_session: Session, test_document: Document):
        """Test creating validation finding."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-val",
            status="queued",
            schema_version="1",
            correlation_id="corr-val",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={"subtotal": "100.00", "tax": "8.50", "total": "109.00"},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        finding = ValidationFinding(
            structured_extraction_id=extraction.id,
            rule_code="invoice.total_matches_subtotal_plus_tax",
            severity="error",
            message="Total (109.00) does not match subtotal (100.00) + tax (8.50) = 108.50",
            expected="108.50",
            actual="109.00",
            field_references=["subtotal", "tax", "total"],
        )
        db_session.add(finding)
        db_session.flush()

        assert finding.id is not None
        assert finding.rule_code == "invoice.total_matches_subtotal_plus_tax"
        assert finding.severity == "error"

    def test_create_review_decision(
        self, db_session: Session, test_document: Document, test_user: User
    ):
        """Test creating review decision."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-review",
            status="queued",
            schema_version="1",
            correlation_id="corr-review",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        extraction = StructuredExtraction(
            document_id=test_document.id,
            ocr_job_id=job.id,
            schema_name="invoice_v1",
            schema_version="1",
            extraction_data={},
            extraction_method="llm",
            provider="mock_extraction",
            status="pending_validation",
        )
        db_session.add(extraction)
        db_session.flush()

        field = FieldExtraction(
            structured_extraction_id=extraction.id,
            field_name="total",
            raw_value="109.00",
            normalized_value="109.00",
            source_page=1,
            source_bbox={"x": 100, "y": 200, "width": 100, "height": 20},
            source_snippet="Total: $109.00",
            extraction_method="llm",
            provider="mock_extraction",
            confidence=0.95,
            validation_status="invalid",
            revision=1,
        )
        db_session.add(field)
        db_session.flush()

        decision = ReviewDecision(
            field_extraction_id=field.id,
            action="correct",
            previous_value="109.00",
            corrected_value="108.50",
            reviewer_user_id=test_user.id,
            note="Corrected to match subtotal + tax",
        )
        db_session.add(decision)
        db_session.flush()

        assert decision.id is not None
        assert decision.action == "correct"
        assert decision.corrected_value == "108.50"

    def test_create_provider_metadata(self, db_session: Session, test_document: Document):
        """Test creating provider metadata."""
        job = OCRJob(
            document_id=test_document.id,
            organization_id=test_document.organization_id,
            idempotency_key="test-key-meta",
            status="queued",
            schema_version="1",
            correlation_id="corr-meta",
            initiated_by_user_id=test_document.uploader_user_id,
        )
        db_session.add(job)
        db_session.flush()

        attempt = OCRAttempt(
            ocr_job_id=job.id,
            attempt_number=1,
            stage="ocr",
            provider="mock_ocr",
            status="pending",
        )
        db_session.add(attempt)
        db_session.flush()

        metadata = ProviderMetadata(
            ocr_attempt_id=attempt.id,
            provider_name="mock_ocr",
            model_version="mock-v1.0",
            request_id="mock-req-123",
            latency_ms=150,
            pages_processed=2,
            cost_estimate="0.002",
            cost_currency="USD",
            raw_response_ref=None,
        )
        db_session.add(metadata)
        db_session.flush()

        assert metadata.id is not None
        assert metadata.provider_name == "mock_ocr"
        assert metadata.latency_ms == 150


class TestValidationRules:
    """Tests for validation rule transitions."""

    def test_classification_review_transitions(self):
        """Test classification review status transitions."""
        from invoicetruth.truthocr.domain.lifecycle import (
            validate_classification_review_transition,
        )

        # Valid transitions
        validate_classification_review_transition("unreviewed", "in_review")
        validate_classification_review_transition("unreviewed", "review_required")
        validate_classification_review_transition("in_review", "reviewed")
        validate_classification_review_transition("review_required", "reviewed")
        validate_classification_review_transition("reviewed", "unreviewed")

        # Invalid transitions
        with pytest.raises(OCRJobLifecycleError):
            validate_classification_review_transition("unreviewed", "reviewed")

    def test_field_validation_transitions(self):
        """Test field validation status transitions."""
        from invoicetruth.truthocr.domain.lifecycle import (
            validate_field_validation_transition,
        )

        # Valid transitions
        validate_field_validation_transition("pending", "valid")
        validate_field_validation_transition("pending", "invalid")
        validate_field_validation_transition("pending", "requires_review")
        validate_field_validation_transition("valid", "invalid")
        validate_field_validation_transition("invalid", "valid")
        validate_field_validation_transition("requires_review", "valid")

        # Invalid transitions
        with pytest.raises(OCRJobLifecycleError):
            validate_field_validation_transition("pending", "unknown")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

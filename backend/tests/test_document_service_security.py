from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from invoicetruth.db.models import Document
from invoicetruth.document.schemas import DocumentUploadRequest
from invoicetruth.document.service import DocumentService, DocumentServiceError


def _service() -> DocumentService:
    return DocumentService(session=Mock(), storage_adapter=Mock())


def test_signature_validation_accepts_matching_pdf() -> None:
    _service()._validate_file_signature("application/pdf", b"%PDF-1.7", "invoice.pdf")


def test_signature_validation_rejects_mismatched_content() -> None:
    with pytest.raises(DocumentServiceError) as error:
        _service()._validate_file_signature("application/pdf", b"not a pdf", "invoice.pdf")
    assert error.value.code == "file_type_mismatch"


def test_signature_validation_rejects_mismatched_extension() -> None:
    with pytest.raises(DocumentServiceError) as error:
        _service()._validate_file_signature("application/pdf", b"%PDF-1.7", "invoice.png")
    assert error.value.code == "file_extension_mismatch"


def test_signature_validation_rejects_unsupported_type() -> None:
    with pytest.raises(DocumentServiceError) as error:
        _service()._validate_file_signature("text/html", b"<html>", "invoice.html")
    assert error.value.code == "unsupported_file_type"


def test_upload_contract_does_not_require_client_checksum_or_size() -> None:
    request = DocumentUploadRequest(original_filename="invoice.pdf", content_type="application/pdf")
    assert request.file_size_bytes is None
    assert request.checksum_sha256 is None


def test_storage_key_is_not_derived_from_filename() -> None:
    service = _service()
    organization_id = uuid4()
    key_a = service._generate_storage_key(organization_id, "../../private.pdf")
    key_b = service._generate_storage_key(organization_id, "../../private.pdf")
    assert key_a.startswith(f"documents/{organization_id}/")
    assert key_a != key_b
    assert "private" not in key_a


def test_upload_calculates_integrity_and_keeps_new_document_quarantined(monkeypatch) -> None:
    import invoicetruth.document.service as service_module
    from invoicetruth.core.config import reset_settings_cache

    # Disable malware scanner for this test to simulate no scanner configured
    monkeypatch.setenv("INVOICETRUTH_MALWARE_SCANNER_ENABLED", "false")
    reset_settings_cache()

    class FakeRepository:
        def __init__(self, _session):
            pass

        def create(self, **fields):
            doc = Document(**fields)
            doc.id = uuid4()
            doc.created_at = datetime.now(UTC)
            doc.security_scan_status = fields["security_scan_status"]
            doc.lifecycle_status = fields["lifecycle_status"]
            return doc

        def get_by_idempotency_key(self, _organization_id, _key):
            return None

        def get_by_checksum(self, _organization_id, _checksum):
            return None

    class FakeStorage:
        def __init__(self):
            self.objects = {}

        def put_object(self, *, bucket, key, data, content_type):
            self.objects[(bucket, key)] = (data, content_type)

    monkeypatch.setattr(service_module, "DocumentRepository", FakeRepository)
    storage = FakeStorage()
    service = DocumentService(session=Mock(), storage_adapter=storage)
    data = b"%PDF-1.7 example"
    context = SimpleNamespace(user_id=uuid4(), organization_id=uuid4())
    result = service.upload_document(
        tenant_context=context,
        upload_request=DocumentUploadRequest(
            original_filename="evidence.pdf", content_type="application/pdf"
        ),
        file_data=data,
        correlation_id="trace123",
        idempotency_key="upload-attempt-1",
    )

    import hashlib

    assert result.file_size_bytes == len(data)
    assert result.checksum_sha256 == hashlib.sha256(data).hexdigest()
    assert result.security_scan_status == "quarantined"
    assert len(storage.objects) == 1
    assert service.last_uploaded_object is not None


def test_upload_retry_reuses_existing_document_without_writing_a_second_object(monkeypatch) -> None:
    import hashlib

    import invoicetruth.document.service as service_module

    data = b"%PDF-1.7 example"
    org_id = uuid4()
    existing = Document(
        id=uuid4(),
        organization_id=org_id,
        uploader_user_id=uuid4(),
        original_filename="evidence.pdf",
        storage_key="opaque-key",
        storage_bucket="test",
        content_type="application/pdf",
        file_size_bytes=len(data),
        checksum_sha256=hashlib.sha256(data).hexdigest(),
        category=None,
        lifecycle_status="uploaded",
        security_scan_status="quarantined",
    )
    existing.created_at = datetime.now(UTC)

    class ExistingRepository:
        def __init__(self, _session):
            pass

        def get_by_idempotency_key(self, _organization_id, key):
            assert key == "stable-retry-key"
            return existing

    monkeypatch.setattr(service_module, "DocumentRepository", ExistingRepository)
    storage = Mock()
    service = DocumentService(session=Mock(), storage_adapter=storage)
    result = service.upload_document(
        tenant_context=SimpleNamespace(user_id=uuid4(), organization_id=org_id),
        upload_request=DocumentUploadRequest(
            original_filename="evidence.pdf", content_type="application/pdf"
        ),
        file_data=data,
        correlation_id="trace123",
        idempotency_key="stable-retry-key",
    )

    assert result.id == existing.id
    storage.put_object.assert_not_called()


def test_upload_marks_document_clean_only_after_scanner_verdict(monkeypatch) -> None:
    import invoicetruth.document.service as service_module

    class FakeRepository:
        def __init__(self, _session):
            pass

        def get_by_idempotency_key(self, _organization_id, _key):
            return None

        def get_by_checksum(self, _organization_id, _checksum):
            return None

        def create(self, **fields):
            doc = Document(**fields)
            doc.id = uuid4()
            doc.created_at = datetime.now(UTC)
            return doc

    class CleanScanner:
        def scan(self, _content):
            return SimpleNamespace(status="clean")

    monkeypatch.setattr(service_module, "DocumentRepository", FakeRepository)
    service = DocumentService(session=Mock(), storage_adapter=Mock(), scanner=CleanScanner())
    result = service.upload_document(
        tenant_context=SimpleNamespace(user_id=uuid4(), organization_id=uuid4()),
        upload_request=DocumentUploadRequest(
            original_filename="evidence.pdf", content_type="application/pdf"
        ),
        file_data=b"%PDF-1.7 sample",
        correlation_id="trace-clean",
        idempotency_key="scanned-clean",
    )
    assert result.security_scan_status == "clean"


@pytest.mark.parametrize(
    ("verdict", "expected_code"),
    [("rejected", "malware_detected"), ("unavailable", "scanner_unavailable")],
)
def test_upload_fails_closed_for_non_clean_scanner_verdicts(verdict, expected_code) -> None:
    class Scanner:
        def scan(self, _content):
            if verdict == "unavailable":
                from invoicetruth.document.malware import ScannerUnavailableError

                raise ScannerUnavailableError("scanner test failure")
            return SimpleNamespace(status=verdict)

    service = DocumentService(session=Mock(), storage_adapter=Mock(), scanner=Scanner())
    service._repository.get_by_idempotency_key = lambda _organization_id, _key: None
    with pytest.raises(DocumentServiceError) as error:
        service.upload_document(
            tenant_context=SimpleNamespace(user_id=uuid4(), organization_id=uuid4()),
            upload_request=DocumentUploadRequest(
                original_filename="evidence.pdf", content_type="application/pdf"
            ),
            file_data=b"%PDF-1.7 sample",
            correlation_id="trace-fail-closed",
            idempotency_key="scanned-not-clean",
        )
    assert error.value.code == expected_code

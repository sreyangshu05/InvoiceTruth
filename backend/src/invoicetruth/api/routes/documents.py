"""Tenant-scoped DocumentHub APIs.

Document binaries remain private. New uploads stay quarantined until a trusted
scanner integration marks them clean; no scanner is currently configured.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from typing import Literal
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.document_repository import DocumentRepository
from invoicetruth.db.models import (
    BrowserSession,
    Document,
    DocumentAuditEvent,
    DocumentDuplicateReview,
    DocumentVersion,
)
from invoicetruth.db.session import get_session
from invoicetruth.document.malware import ScannerUnavailableError, configured_scanner
from invoicetruth.document.schemas import (
    DocumentAuditEntry,
    DocumentListResponse,
    DocumentMetadataUpdate,
    DocumentUploadRequest,
    DocumentUploadResponse,
)
from invoicetruth.document.service import DocumentService, DocumentServiceError
from invoicetruth.document.validation import (
    FileValidationError,
    validate_extension_content_type,
    validate_file_signature,
)
from invoicetruth.identity.tenant_context import TenantContextError
from invoicetruth.storage.adapter import StorageError, create_storage_adapter

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


class BulkDocumentAction(BaseModel):
    document_ids: list[UUID] = Field(min_length=1, max_length=100)
    action: str = Field(pattern="^(archive|restore)$")


class BulkDocumentResult(BaseModel):
    document_id: UUID
    status: str
    reason_code: str | None = None


class BulkDocumentResponse(BaseModel):
    results: list[BulkDocumentResult]


class DuplicateReviewRequest(BaseModel):
    decision: Literal["duplicate", "distinct"]


class DuplicateReviewResponse(BaseModel):
    id: UUID
    document_id: UUID
    candidate_document_id: UUID
    candidate_filename: str
    status: str
    decision: str | None
    created_at: datetime


class DocumentVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    version_number: int
    original_filename: str
    content_type: str
    file_size_bytes: int
    checksum_sha256: str
    security_scan_status: str
    uploader_user_id: UUID
    created_at: datetime


def _get_storage_adapter():
    settings = get_settings()
    return create_storage_adapter(settings)


def _authorized_context(request: Request, db: Session, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id = UUID(context.organization_id)
    try:
        tenant = _tenant_context(request, db, organization_id)
    except TenantContextError as exc:
        raise AppError(
            status=404,
            code="document_unavailable",
            title="Document unavailable",
            detail="The requested document is unavailable.",
        ) from exc
    if not AuthorizationService(db).has_capability(
        user_id=UUID(context.user_id), organization_id=organization_id, capability=capability
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return context, tenant, settings


def _verify_csrf(request: Request, db: Session, context, settings) -> None:
    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)


def _record_event(
    db: Session,
    *,
    document: Document,
    actor_id: UUID,
    request: Request,
    event_type: str,
    reason_code: str,
    outcome: str = "success",
) -> None:
    correlation_id = str(getattr(request.state, "correlation_id", ""))[:64]
    if not correlation_id:
        raise RuntimeError("Request correlation ID is required for document audit")
    db.add(
        DocumentAuditEvent(
            document_id=document.id,
            organization_id=document.organization_id,
            actor_user_id=actor_id,
            event_type=event_type,
            outcome=outcome,
            correlation_id=correlation_id,
            reason_code=reason_code,
        )
    )


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    category: str | None = Form(None),
    file_size_bytes: int | None = Form(None),
    checksum_sha256: str | None = Form(None),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    db: Session = Depends(get_session),
) -> DocumentUploadResponse:
    context, tenant, settings = _authorized_context(request, db, "document.upload")
    _verify_csrf(request, db, context, settings)
    if (
        not idempotency_key
        or len(idempotency_key) > 128
        or not all(char.isalnum() or char in "-_" for char in idempotency_key)
    ):
        raise AppError(
            status=400,
            code="idempotency_key_required",
            title="Upload key required",
            detail="Retry-safe uploads require a valid Idempotency-Key header.",
        )

    max_bytes = min(settings.request_body_limit_bytes, 10 * 1024 * 1024)
    content = bytearray()
    while chunk := await file.read(64 * 1024):
        if len(content) + len(chunk) > max_bytes:
            raise AppError(
                status=413,
                code="file_too_large",
                title="File too large",
                detail=f"Files must not exceed {max_bytes} bytes.",
            )
        content.extend(chunk)
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    if any(ord(char) < 32 or ord(char) == 127 for char in filename):
        raise AppError(
            status=400,
            code="invalid_filename",
            title="Invalid filename",
            detail="The filename contains unsupported characters.",
        )
    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if not filename or not content_type:
        raise AppError(
            status=400,
            code="invalid_upload",
            title="Invalid upload",
            detail="A filename and supported content type are required.",
        )

    try:
        upload = DocumentUploadRequest(
            original_filename=filename,
            content_type=content_type,
            file_size_bytes=file_size_bytes,
            checksum_sha256=checksum_sha256,
            category=category,
        )
    except ValidationError as exc:
        raise AppError(
            status=422,
            code="invalid_upload_metadata",
            title="Invalid upload metadata",
            detail="The supplied document metadata is invalid.",
        ) from exc
    storage = _get_storage_adapter()
    service = DocumentService(db, storage)
    try:
        result = service.upload_document(
            tenant_context=tenant,
            upload_request=upload,
            file_data=bytes(content),
            correlation_id=str(request.state.correlation_id),
            idempotency_key=idempotency_key,
        )
        db.commit()
        return result
    except DocumentServiceError as exc:
        db.rollback()
        raise AppError(
            status=exc.status, code=exc.code, title=exc.title, detail=exc.detail
        ) from exc
    except Exception as exc:
        db.rollback()
        if service.last_uploaded_object:
            try:
                storage.delete_object(*service.last_uploaded_object)
            except StorageError:
                # Orphan cleanup is an operational recovery item; never hide the failed upload.
                pass
        raise AppError(
            status=503,
            code="upload_not_committed",
            title="Upload not completed",
            detail="The document could not be committed. Retry the upload.",
        ) from exc


@router.get("", response_model=DocumentListResponse)
def list_documents(
    request: Request,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    search: str | None = Query(None, max_length=128),
    category: str | None = Query(None, max_length=64),
    status_filter: str | None = Query(None, alias="status", max_length=32),
    processing_status: str | None = Query(None, max_length=32),
    created_after: date | None = Query(None),
    created_before: date | None = Query(None),
    sort: str = Query("created_at", pattern="^(created_at|filename|size|status)$"),
    descending: bool = True,
    db: Session = Depends(get_session),
):
    _, tenant, _ = _authorized_context(request, db, "document.read")
    if created_after and created_before and created_before < created_after:
        raise AppError(
            status=422,
            code="invalid_date_range",
            title="Invalid date range",
            detail="The end date must be the same as or after the start date.",
        )
    items, total = DocumentRepository(db).list_page(
        tenant.organization_id,
        limit=limit,
        offset=offset,
        status=status_filter,
        search=search,
        category=category,
        processing_status=processing_status,
        created_after=(
            datetime.combine(created_after, time.min, tzinfo=UTC) if created_after else None
        ),
        created_before=(
            datetime.combine(created_before + timedelta(days=1), time.min, tzinfo=UTC)
            if created_before
            else None
        ),
        sort=sort,
        descending=descending,
    )
    return {
        "items": [DocumentUploadResponse.model_validate(item) for item in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/trash", response_model=DocumentListResponse)
def list_deleted_documents(
    request: Request,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
) -> DocumentListResponse:
    _, tenant, _ = _authorized_context(request, db, "document.manage")
    items, total = DocumentRepository(db).list_deleted_page(
        tenant.organization_id, limit=limit, offset=offset
    )
    return DocumentListResponse(
        items=[DocumentUploadResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentUploadResponse)
def get_document(document_id: UUID, request: Request, db: Session = Depends(get_session)):
    _, tenant, _ = _authorized_context(request, db, "document.read")
    document = DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
    if document is None:
        raise _not_found()
    return DocumentUploadResponse.model_validate(document)


@router.get("/{document_id}/versions", response_model=list[DocumentVersionResponse])
def list_document_versions(
    document_id: UUID, request: Request, db: Session = Depends(get_session)
) -> list[DocumentVersionResponse]:
    _, tenant, _ = _authorized_context(request, db, "document.read")
    if (
        DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
        is None
    ):
        raise _not_found()
    rows = db.scalars(
        select(DocumentVersion)
        .where(
            DocumentVersion.document_id == document_id,
            DocumentVersion.organization_id == tenant.organization_id,
        )
        .order_by(DocumentVersion.version_number.desc())
    ).all()
    return [DocumentVersionResponse.model_validate(row) for row in rows]


@router.post("/{document_id}/versions", response_model=DocumentVersionResponse, status_code=201)
async def create_document_version(
    document_id: UUID,
    request: Request,
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    db: Session = Depends(get_session),
) -> DocumentVersionResponse:
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    if (
        not idempotency_key
        or len(idempotency_key) > 128
        or not all(char.isalnum() or char in "-_" for char in idempotency_key)
    ):
        raise AppError(
            status=400,
            code="idempotency_key_required",
            title="Upload key required",
            detail="A valid Idempotency-Key header is required.",
        )
    document = DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
    if document is None:
        raise _not_found()
    retry = db.scalar(
        select(DocumentVersion).where(
            DocumentVersion.organization_id == tenant.organization_id,
            DocumentVersion.idempotency_key == idempotency_key,
        )
    )
    if retry is not None:
        if retry.document_id != document_id:
            raise AppError(
                status=409,
                code="idempotency_conflict",
                title="Upload retry conflict",
                detail="This upload key belongs to a different document.",
            )
    if document.lifecycle_status in {"archived", "deleted"}:
        raise AppError(
            status=409,
            code="document_not_active",
            title="Document is not active",
            detail="Restore the document before adding a version.",
        )

    max_bytes = min(settings.request_body_limit_bytes, 10 * 1024 * 1024)
    content = bytearray()
    while chunk := await file.read(64 * 1024):
        if len(content) + len(chunk) > max_bytes:
            raise AppError(
                status=413,
                code="file_too_large",
                title="File too large",
                detail="The file exceeds the upload limit.",
            )
        content.extend(chunk)
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if (
        not filename
        or not content_type
        or not content
        or any(ord(char) < 32 or ord(char) == 127 for char in filename)
    ):
        raise AppError(
            status=400,
            code="invalid_upload",
            title="Invalid upload",
            detail="A non-empty file is required.",
        )
    try:
        validate_extension_content_type(filename, content_type)
        validate_file_signature(bytes(content), content_type)
    except FileValidationError as exc:
        raise AppError(
            status=422,
            code="invalid_file",
            title="Invalid file",
            detail="The file type could not be verified.",
        ) from exc
    checksum = sha256(content).hexdigest()
    if retry is not None:
        if checksum != retry.checksum_sha256:
            raise AppError(
                status=409,
                code="idempotency_conflict",
                title="Upload retry conflict",
                detail="This upload key was already used for different file content.",
            )
        return DocumentVersionResponse.model_validate(retry)
    if checksum == document.checksum_sha256:
        raise AppError(
            status=409,
            code="duplicate_version_content",
            title="Duplicate file content",
            detail="This file matches the current version. No new version was created.",
        )

    scanner = configured_scanner(settings)
    scan_status = "quarantined"
    if scanner is not None:
        try:
            verdict = scanner.scan(bytes(content))
        except ScannerUnavailableError as exc:
            raise AppError(
                status=503,
                code="scanner_unavailable",
                title="Security scan unavailable",
                detail="The file could not be scanned; no version was stored.",
            ) from exc
        if verdict.status == "rejected":
            raise AppError(
                status=422,
                code="malware_detected",
                title="File rejected",
                detail="The file did not pass security scanning.",
            )
        if verdict.status != "clean":
            raise AppError(
                status=503,
                code="scanner_unavailable",
                title="Security scan unavailable",
                detail="The scan did not return a clean verdict.",
            )
        scan_status = "clean"

    storage = _get_storage_adapter()
    storage_key = f"documents/{tenant.organization_id}/{uuid4()}"
    bucket = settings.object_storage_bucket
    try:
        storage.put_object(
            bucket=bucket, key=storage_key, data=bytes(content), content_type=content_type
        )
    except StorageError as exc:
        raise AppError(
            status=503,
            code="storage_unavailable",
            title="Storage unavailable",
            detail="The document version could not be stored.",
        ) from exc

    next_number = (
        int(
            db.scalar(
                select(func.coalesce(func.max(DocumentVersion.version_number), 0)).where(
                    DocumentVersion.organization_id == tenant.organization_id,
                    DocumentVersion.document_id == document_id,
                )
            )
            or 0
        )
        + 1
    )
    version = DocumentVersion(
        organization_id=tenant.organization_id,
        document_id=document.id,
        version_number=next_number,
        idempotency_key=idempotency_key,
        uploader_user_id=tenant.user_id,
        original_filename=filename,
        storage_key=storage_key,
        storage_bucket=bucket,
        content_type=content_type,
        file_size_bytes=len(content),
        checksum_sha256=checksum,
        security_scan_status=scan_status,
    )
    document.original_filename = filename
    document.storage_key = storage_key
    document.storage_bucket = bucket
    document.content_type = content_type
    document.file_size_bytes = len(content)
    document.checksum_sha256 = checksum
    document.security_scan_status = scan_status
    document.lifecycle_status = "uploaded"
    document.processing_status = None
    document.review_status = None
    db.add(version)
    _record_event(
        db,
        document=document,
        actor_id=tenant.user_id,
        request=request,
        event_type="document.version.created",
        reason_code="new_file_version",
    )
    try:
        db.commit()
        db.refresh(version)
    except Exception as exc:
        db.rollback()
        try:
            storage.delete_object(bucket, storage_key)
        except StorageError:
            pass
        raise AppError(
            status=503,
            code="version_not_committed",
            title="Version not saved",
            detail="The uploaded version could not be committed. Retry the request.",
        ) from exc
    return DocumentVersionResponse.model_validate(version)


@router.get("/{document_id}/duplicates", response_model=list[DuplicateReviewResponse])
def list_duplicate_reviews(
    document_id: UUID, request: Request, db: Session = Depends(get_session)
) -> list[DuplicateReviewResponse]:
    _, tenant, _ = _authorized_context(request, db, "document.read")
    if (
        DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
        is None
    ):
        raise _not_found()
    rows = db.execute(
        select(DocumentDuplicateReview, Document)
        .join(Document, Document.id == DocumentDuplicateReview.candidate_document_id)
        .where(
            DocumentDuplicateReview.organization_id == tenant.organization_id,
            DocumentDuplicateReview.document_id == document_id,
        )
        .order_by(DocumentDuplicateReview.created_at.desc())
    ).all()
    return [
        DuplicateReviewResponse(
            id=review.id,
            document_id=review.document_id,
            candidate_document_id=candidate.id,
            candidate_filename=candidate.original_filename,
            status=review.status,
            decision=review.decision,
            created_at=review.created_at,
        )
        for review, candidate in rows
    ]


@router.post("/{document_id}/duplicates/{review_id}", response_model=DuplicateReviewResponse)
def decide_duplicate_review(
    document_id: UUID,
    review_id: UUID,
    payload: DuplicateReviewRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> DuplicateReviewResponse:
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    source = DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
    if source is None:
        raise _not_found()
    review = db.scalar(
        select(DocumentDuplicateReview).where(
            DocumentDuplicateReview.id == review_id,
            DocumentDuplicateReview.document_id == document_id,
            DocumentDuplicateReview.organization_id == tenant.organization_id,
        )
    )
    if review is None:
        raise _not_found()
    if review.status != "pending":
        raise AppError(
            status=409,
            code="duplicate_already_reviewed",
            title="Already reviewed",
            detail="This duplicate has already been reviewed.",
        )
    review.status = "reviewed"
    review.decision = payload.decision
    review.reviewed_by_user_id = UUID(context.user_id)
    review.reviewed_at = datetime.now(UTC)
    if payload.decision == "duplicate":
        if source.lifecycle_status != "archived":
            DocumentRepository(db).archive(document_id, organization_id=tenant.organization_id)
        event_type = "document.archived"
        reason_code = "duplicate_confirmed"
    else:
        event_type = "document.review.completed"
        reason_code = "duplicate_review_distinct"
    _record_event(
        db,
        document=source,
        actor_id=UUID(context.user_id),
        request=request,
        event_type=event_type,
        reason_code=reason_code,
    )
    db.commit()
    candidate = DocumentRepository(db).get_by_id(
        review.candidate_document_id, organization_id=tenant.organization_id
    )
    if candidate is None:
        raise _not_found()
    return DuplicateReviewResponse(
        id=review.id,
        document_id=review.document_id,
        candidate_document_id=candidate.id,
        candidate_filename=candidate.original_filename,
        status=review.status,
        decision=review.decision,
        created_at=review.created_at,
    )


@router.get("/{document_id}/versions/{version_id}/download")
def download_document_version(
    document_id: UUID,
    version_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
):
    context, tenant, _ = _authorized_context(request, db, "document.read")
    document = DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
    version = db.scalar(
        select(DocumentVersion).where(
            DocumentVersion.id == version_id,
            DocumentVersion.document_id == document_id,
            DocumentVersion.organization_id == tenant.organization_id,
        )
    )
    if document is None or version is None:
        raise _not_found()
    if version.security_scan_status != "clean":
        raise AppError(
            status=409,
            code="document_quarantined",
            title="Document unavailable",
            detail="This version is unavailable until a security scan completes.",
        )
    try:
        content = _get_storage_adapter().get_object(
            bucket=version.storage_bucket, key=version.storage_key
        )
    except StorageError as exc:
        raise _not_found() from exc
    _record_event(
        db,
        document=document,
        actor_id=UUID(context.user_id),
        request=request,
        event_type="document.downloaded",
        reason_code="version_download_completed",
    )
    db.commit()
    disposition = f"attachment; filename*=UTF-8''{quote(version.original_filename, safe='')}"
    return StreamingResponse(
        iter([content]),
        media_type="application/octet-stream",
        headers={"Content-Disposition": disposition, "Cache-Control": "no-store"},
    )


@router.post("/bulk", response_model=BulkDocumentResponse)
def bulk_document_action(
    payload: BulkDocumentAction,
    request: Request,
    db: Session = Depends(get_session),
) -> BulkDocumentResponse:
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    document_ids = list(dict.fromkeys(payload.document_ids))
    repository = DocumentRepository(db)
    results: list[BulkDocumentResult] = []
    for document_id in document_ids:
        document = repository.get_by_id(document_id, organization_id=tenant.organization_id)
        if document is None:
            results.append(
                BulkDocumentResult(
                    document_id=document_id, status="failed", reason_code="document_unavailable"
                )
            )
            continue
        try:
            if payload.action == "archive":
                document = repository.archive(document_id, organization_id=tenant.organization_id)
                event_type = "document.archived"
                reason_code = "bulk_user_archived"
            else:
                document = repository.restore(document_id, organization_id=tenant.organization_id)
                event_type = "document.restored"
                reason_code = "bulk_user_restored"
        except ValueError:
            results.append(
                BulkDocumentResult(
                    document_id=document_id, status="failed", reason_code="lifecycle_conflict"
                )
            )
            continue
        _record_event(
            db,
            document=document,
            actor_id=UUID(context.user_id),
            request=request,
            event_type=event_type,
            reason_code=reason_code,
        )
        results.append(BulkDocumentResult(document_id=document_id, status="completed"))
    db.commit()
    return BulkDocumentResponse(results=results)


@router.get("/{document_id}/audit", response_model=list[DocumentAuditEntry])
def get_document_audit(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
):
    _, tenant, _ = _authorized_context(request, db, "document.read")
    document = DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
    if document is None:
        raise _not_found()
    rows = db.scalars(
        select(DocumentAuditEvent)
        .where(
            DocumentAuditEvent.document_id == document_id,
            DocumentAuditEvent.organization_id == tenant.organization_id,
        )
        .order_by(DocumentAuditEvent.occurred_at.desc(), DocumentAuditEvent.id.desc())
        .limit(100)
    ).all()
    return rows


@router.patch("/{document_id}", response_model=DocumentUploadResponse)
def update_document(
    document_id: UUID,
    payload: DocumentMetadataUpdate,
    request: Request,
    db: Session = Depends(get_session),
):
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    repo = DocumentRepository(db)
    document = repo.get_by_id(document_id, organization_id=tenant.organization_id)
    if document is None:
        raise _not_found()
    try:
        document = repo.update_metadata(
            document_id, organization_id=tenant.organization_id, category=payload.category
        )
    except ValueError as exc:
        raise AppError(
            status=422, code="invalid_category", title="Invalid category", detail=str(exc)
        ) from exc
    _record_event(
        db,
        document=document,
        actor_id=UUID(context.user_id),
        request=request,
        event_type="document.metadata.updated",
        reason_code="category_changed",
    )
    db.commit()
    return DocumentUploadResponse.model_validate(document)


@router.post("/{document_id}/archive", response_model=DocumentUploadResponse)
def archive_document(document_id: UUID, request: Request, db: Session = Depends(get_session)):
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    repo = DocumentRepository(db)
    document = repo.get_by_id(document_id, organization_id=tenant.organization_id)
    if document is None:
        raise _not_found()
    try:
        document = repo.archive(document_id, organization_id=tenant.organization_id)
    except ValueError as exc:
        raise AppError(
            status=409, code="archive_not_allowed", title="Archive not allowed", detail=str(exc)
        ) from exc
    _record_event(
        db,
        document=document,
        actor_id=UUID(context.user_id),
        request=request,
        event_type="document.archived",
        reason_code="user_archived",
    )
    db.commit()
    return DocumentUploadResponse.model_validate(document)


@router.delete("/{document_id}", response_model=DocumentUploadResponse)
def delete_document(document_id: UUID, request: Request, db: Session = Depends(get_session)):
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    try:
        document = DocumentRepository(db).soft_delete(
            document_id, organization_id=tenant.organization_id
        )
    except ValueError as exc:
        raise _not_found() from exc
    _record_event(
        db,
        document=document,
        actor_id=UUID(context.user_id),
        request=request,
        event_type="document.deleted",
        reason_code="user_soft_deleted",
    )
    db.commit()
    return DocumentUploadResponse.model_validate(document)


@router.post("/{document_id}/restore-deleted", response_model=DocumentUploadResponse)
def restore_deleted_document(
    document_id: UUID, request: Request, db: Session = Depends(get_session)
):
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    try:
        document = DocumentRepository(db).restore_deleted(
            document_id, organization_id=tenant.organization_id
        )
    except ValueError as exc:
        raise _not_found() from exc
    _record_event(
        db,
        document=document,
        actor_id=UUID(context.user_id),
        request=request,
        event_type="document.restored",
        reason_code="user_restored_from_trash",
    )
    db.commit()
    return DocumentUploadResponse.model_validate(document)


@router.post("/{document_id}/restore", response_model=DocumentUploadResponse)
def restore_document(document_id: UUID, request: Request, db: Session = Depends(get_session)):
    context, tenant, settings = _authorized_context(request, db, "document.manage")
    _verify_csrf(request, db, context, settings)
    repo = DocumentRepository(db)
    document = repo.get_by_id(document_id, organization_id=tenant.organization_id)
    if document is None:
        raise _not_found()
    try:
        document = repo.restore(document_id, organization_id=tenant.organization_id)
    except ValueError as exc:
        raise AppError(
            status=409, code="restore_not_allowed", title="Restore not allowed", detail=str(exc)
        ) from exc
    _record_event(
        db,
        document=document,
        actor_id=UUID(context.user_id),
        request=request,
        event_type="document.restored",
        reason_code="user_restored_from_archive",
    )
    db.commit()
    return DocumentUploadResponse.model_validate(document)


@router.get("/{document_id}/download")
def download_document(document_id: UUID, request: Request, db: Session = Depends(get_session)):
    context, tenant, _ = _authorized_context(request, db, "document.read")
    document = DocumentRepository(db).get_by_id(document_id, organization_id=tenant.organization_id)
    if document is None:
        raise _not_found()
    if document.security_scan_status != "clean":
        _record_event(
            db,
            document=document,
            actor_id=UUID(context.user_id),
            request=request,
            event_type="document.downloaded",
            reason_code="scan_not_clean",
            outcome="denied",
        )
        db.commit()
        raise AppError(
            status=409,
            code="document_quarantined",
            title="Document unavailable",
            detail="This document is unavailable until a security scan completes.",
        )
    storage = _get_storage_adapter()
    try:
        content = storage.get_object(bucket=document.storage_bucket, key=document.storage_key)
    except StorageError as exc:
        _record_event(
            db,
            document=document,
            actor_id=UUID(context.user_id),
            request=request,
            event_type="document.downloaded",
            reason_code="storage_unavailable",
            outcome="failure",
        )
        db.commit()
        raise _not_found() from exc
    _record_event(
        db,
        document=document,
        actor_id=UUID(context.user_id),
        request=request,
        event_type="document.downloaded",
        reason_code="download_completed",
    )
    db.commit()
    disposition = f"attachment; filename*=UTF-8''{quote(document.original_filename, safe='')}"
    return StreamingResponse(
        iter([content]),
        media_type="application/octet-stream",
        headers={"Content-Disposition": disposition, "Cache-Control": "no-store"},
    )


def _not_found() -> AppError:
    return AppError(
        status=404,
        code="document_unavailable",
        title="Document unavailable",
        detail="The requested document is unavailable.",
    )

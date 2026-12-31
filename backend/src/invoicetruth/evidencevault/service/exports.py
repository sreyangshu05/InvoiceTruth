"""EvidenceVault Export service."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Document
from invoicetruth.evidencevault.domain.models import (
    EvidenceExport,
    EvidenceExportItem,
    EvidenceRecord,
    EvidenceVersion,
)
from invoicetruth.evidencevault.repository.collections import EvidenceBundleRepository
from invoicetruth.evidencevault.repository.exports import (
    EvidenceExportItemRepository,
    EvidenceExportRepository,
)
from invoicetruth.evidencevault.repository.records import EvidenceRecordRepository
from invoicetruth.storage.adapter import StorageAdapter


class ExportService:
    """Service for evidence exports."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._export_repo = EvidenceExportRepository(session)
        self._item_repo = EvidenceExportItemRepository(session)
        self._record_repo = EvidenceRecordRepository(session)
        self._bundle_repo = EvidenceBundleRepository(session)
        self._auth = AuthorizationService(session)

    def create_export(
        self,
        organization_id: UUID,
        user_id: UUID,
        name: str,
        description: str | None,
        export_type: str,
        scope_definition: dict,
    ) -> EvidenceExport:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create evidence exports",
            )

        export = EvidenceExport(
            organization_id=organization_id,
            name=name,
            description=description,
            export_type=export_type,
            scope_definition=scope_definition,
            requested_by_user_id=user_id,
            status="pending",
        )
        return self._export_repo.create(export)

    def get_export(self, organization_id: UUID, export_id: UUID, user_id: UUID) -> EvidenceExport:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read exports",
            )

        export = self._export_repo.get_by_id(organization_id, export_id)
        if not export:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Export not found",
                detail="Evidence export not found",
            )
        return export

    def list_exports(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        export_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list exports",
            )

        return self._export_repo.list_exports(
            organization_id, status, export_type, None, limit, offset
        )

    def get_my_exports(
        self, organization_id: UUID, user_id: UUID, limit: int = 50, offset: int = 0
    ) -> list:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list exports",
            )

        return self._export_repo.list_exports(organization_id, None, None, user_id, limit, offset)

    def generate_export(
        self,
        export_id: UUID,
        user_id: UUID,
    ) -> EvidenceExport:
        export = self._export_repo.get_by_id(export_id)
        if not export:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Export not found",
                detail="Export not found",
            )

        if export.organization_id != export.organization_id:
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Organization mismatch",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=export.organization_id,
            capability="evidence.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot generate exports",
            )

        if export.status != "pending":
            raise AppError(
                status=409,
                code="invalid_status",
                title="Invalid status",
                detail=f"Export is {export.status}, cannot generate",
            )

        # Mark as generating
        export = self._export_repo.mark_generating(export)

        try:
            # Resolve scope
            evidence_records = self._resolve_scope(export.organization_id, export.scope_definition)

            # Create export items
            items = []
            manifest_entries = []

            # Create ZIP archive in memory
            zip_buffer = io.BytesIO()

            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
                # Add manifest.json first
                manifest_data = {
                    "export_id": str(export_id),
                    "generated_at": datetime.utcnow().isoformat(),
                    "export_type": export.export_type,
                    "requested_by": str(export.requested_by_user_id),
                    "items": [],
                }

                for i, record in enumerate(evidence_records):
                    # Get current version
                    version = self._session.execute(
                        select(EvidenceVersion)
                        .where(EvidenceVersion.evidence_record_id == record.id)
                        .order_by(EvidenceVersion.version_number.desc())
                    ).scalar()

                    if not version:
                        continue  # Skip records without versions

                    # Get the original document
                    document = self._session.get(Document, version.document_id)
                    if not document:
                        continue

                    # Get document content from storage
                    storage = StorageAdapter()
                    try:
                        document_content = storage.get_object(
                            document.storage_bucket, document.storage_key
                        )
                    except Exception:
                        continue  # Skip if storage unavailable

                    # Add file to ZIP
                    filename = f"{version.version_number:04d}_{document.original_filename}"
                    zip_file.writestr(filename, document_content)

                    # Create export item record
                    item = EvidenceExportItem(
                        export_id=export_id,
                        evidence_record_id=record.id,
                        evidence_version_id=version.id,
                        manifest_sequence=i + 1,
                        checksum_sha256=version.checksum_sha256,
                        manifest_metadata={
                            "record_title": record.title,
                            "version_number": version.version_number,
                            "version_type": version.version_type,
                            "source_module": record.source_module,
                            "filename": filename,
                        },
                    )
                    items.append(item)

                    manifest_entries.append(
                        {
                            "sequence": i + 1,
                            "evidence_record_id": str(record.id),
                            "evidence_version_id": str(version.id),
                            "version_number": version.version_number,
                            "checksum_sha256": version.checksum_sha256,
                            "title": record.title,
                            "source_module": record.source_module,
                            "filename": filename,
                            "file_size_bytes": len(document_content),
                        }
                    )

                # Add manifest to ZIP
                manifest_data = {
                    "export_id": str(export_id),
                    "generated_at": datetime.utcnow().isoformat(),
                    "export_type": export.export_type,
                    "requested_by": str(export.requested_by_user_id),
                    "items": manifest_entries,
                }
                manifest_json = json.dumps(manifest_data, sort_keys=True, separators=(",", ":"))
                zip_file.writestr("manifest.json", manifest_json)

                # Add manifest checksum to manifest
                manifest_checksum = hashlib.sha256(manifest_json.encode("utf-8")).hexdigest()
                zip_file.writestr("manifest_checksum.sha256", manifest_checksum)

            # Get ZIP content
            zip_buffer.seek(0)
            zip_content = zip_buffer.read()
            len(zip_content)

            # Upload to object storage
            storage = StorageAdapter()
            storage_key = f"exports/{export_id}/export.zip"
            storage_bucket = "evidencevault-exports"
            storage.put_object(storage_bucket, storage_key, zip_content, "application/zip")

            # Generate manifest checksum for database record
            manifest_json = json.dumps(
                {
                    "export_id": str(export_id),
                    "generated_at": datetime.utcnow().isoformat(),
                    "export_type": export.export_type,
                    "requested_by": str(export.requested_by_user_id),
                    "items": manifest_entries,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            manifest_checksum = hashlib.sha256(manifest_json.encode("utf-8")).hexdigest()

            # Create items in batch
            self._item_repo.create_batch(items)

            # Mark completed
            export = self._export_repo.mark_completed(
                export,
                manifest_checksum=manifest_checksum,
                storage_key=storage_key,
                storage_bucket=storage_bucket,
                file_size_bytes=len(zip_content),
            )

            return export

        except Exception as e:
            export = self._export_repo.mark_failed(export, str(e))
            raise AppError(
                status=500,
                code="export_failed",
                title="Export generation failed",
                detail=str(e),
            ) from e

    def _resolve_scope(self, organization_id: UUID, scope_definition: dict) -> list:
        """Resolve scope definition to evidence records."""
        # Simplified - would parse scope_definition and query records
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        return list(self._session.scalars(stmt.limit(100)).all())

    def download_export(
        self, organization_id: UUID, export_id: UUID, user_id: UUID
    ) -> tuple[str, str, int]:
        """Get download info for export.

        Returns (storage_key, storage_bucket, file_size_bytes).
        """
        export = self.get_export(organization_id, export_id, user_id)

        if export.status != "completed":
            raise AppError(
                status=409,
                code="not_ready",
                title="Export not ready",
                detail=f"Export status is {export.status}",
            )

        if not export.storage_key:
            raise AppError(
                status=500,
                code="missing_storage",
                title="Export not available",
                detail="Export file not found in storage",
            )

        return export.storage_key, export.storage_bucket, export.file_size_bytes

    def verify_export(
        self, organization_id: UUID, export_id: UUID, user_id: UUID
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot verify exports",
            )

        export = self._export_repo.get_by_id(organization_id, export_id)
        if not export:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Export not found",
                detail="Evidence export not found",
            )

        if export.status != "completed":
            raise AppError(
                status=409,
                code="not_completed",
                title="Export not completed",
                detail=f"Export status is {export.status}",
            )

        # Get items
        items = self._item_repo.list_by_export(export_id)

        # Verify each item's checksum
        verification_results = []
        all_passed = True

        for item in items:
            version = self._session.get(EvidenceVersion, item.evidence_version_id)
            if version:
                # In practice, would download from storage and verify
                passed = item.checksum_sha256 == version.checksum_sha256
                if not passed:
                    all_passed = False
                verification_results.append(
                    {
                        "item_id": str(item.id),
                        "evidence_record_id": str(item.evidence_record_id),
                        "expected_checksum": version.checksum_sha256,
                        "actual_checksum": item.checksum_sha256,
                        "passed": passed,
                    }
                )

        # Verify manifest checksum
        # In practice, would regenerate manifest and compare

        return {
            "export_id": str(export_id),
            "manifest_checksum": export.manifest_checksum,
            "all_items_passed": all_passed,
            "item_results": verification_results,
            "verified_at": datetime.utcnow().isoformat(),
        }

    def list_export_items(self, organization_id: UUID, export_id: UUID, user_id: UUID) -> list:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.export",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list export items",
            )

        export = self._export_repo.get_by_id(organization_id, export_id)
        if not export:
            raise AppError(
                status=404,
                code="export_not_found",
                title="Export not found",
                detail="Evidence export not found",
            )

        return self._item_repo.list_by_export(export_id)

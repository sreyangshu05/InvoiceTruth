"""Apply transaction-scoped PostgreSQL RLS to document and TruthOCR data.

Revision ID: 0017_tenant_rls
Revises: 0016_document_audit_append_only
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0017_tenant_rls"
down_revision: str | None = "0016_document_audit_append_only"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_TENANT_EXPRESSION = "organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def _enable(table: str, using: str, check: str | None = None) -> None:
    policy = f"it_tenant_isolation_{table}"
    check = using if check is None else check
    op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
    op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
    op.execute(
        f'''CREATE POLICY "{policy}" ON "{table}"
            USING ({using}) WITH CHECK ({check})'''
    )


def upgrade() -> None:
    # Preserve queued stage jobs across the new worker context requirement.
    op.execute(
        """
        UPDATE jobs AS q
        SET payload = q.payload || jsonb_build_object('organization_id', o.organization_id::text)
        FROM ocr_jobs AS o
        WHERE q.job_type LIKE 'truthocr.%'
          AND q.payload->>'ocr_job_id' = o.id::text
          AND NOT (q.payload ? 'organization_id')
        """
    )

    # Parent tenant tables have an immutable organization_id.
    for table in (
        "documents",
        "document_audit_events",
        "ocr_jobs",
        "structured_extractions",
    ):
        _enable(table, _TENANT_EXPRESSION)

    # Child records inherit authorization from their persisted tenant parent.
    _enable(
        "ocr_attempts",
        "EXISTS (SELECT 1 FROM ocr_jobs j WHERE j.id = ocr_attempts.ocr_job_id)",
    )
    _enable(
        "extracted_texts",
        "EXISTS (SELECT 1 FROM ocr_jobs j WHERE j.id = extracted_texts.ocr_job_id)",
    )
    _enable(
        "document_classifications",
        "EXISTS (SELECT 1 FROM ocr_jobs j WHERE j.id = document_classifications.ocr_job_id)",
    )
    _enable(
        "field_extractions",
        "EXISTS (SELECT 1 FROM structured_extractions e WHERE e.id = field_extractions.structured_extraction_id)",
    )
    _enable(
        "validation_findings",
        "EXISTS (SELECT 1 FROM structured_extractions e WHERE e.id = validation_findings.structured_extraction_id)",
    )
    _enable(
        "review_decisions",
        "(field_extraction_id IS NOT NULL AND EXISTS (SELECT 1 FROM field_extractions f JOIN structured_extractions e ON e.id = f.structured_extraction_id WHERE f.id = review_decisions.field_extraction_id)) OR (document_classification_id IS NOT NULL AND EXISTS (SELECT 1 FROM document_classifications c JOIN ocr_jobs j ON j.id = c.ocr_job_id WHERE c.id = review_decisions.document_classification_id))",
    )
    _enable(
        "provider_metadata",
        "EXISTS (SELECT 1 FROM ocr_attempts a WHERE a.id = provider_metadata.ocr_attempt_id)",
    )


def downgrade() -> None:
    tables = (
        "provider_metadata",
        "review_decisions",
        "validation_findings",
        "field_extractions",
        "document_classifications",
        "extracted_texts",
        "ocr_attempts",
        "structured_extractions",
        "ocr_jobs",
        "document_audit_events",
        "documents",
    )
    for table in tables:
        op.execute(f'DROP POLICY IF EXISTS "it_tenant_isolation_{table}" ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')

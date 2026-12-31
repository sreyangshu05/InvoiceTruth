"""Tests for TruthOCR downstream outbox contracts and synthetic corpus evaluation.

Covers:
1. Durable outbox publishing + consumer dispatch for EvidenceVault, WorkflowFlow,
   EntityLink, PurchaseVerify, DeliveryProof, and PayMatch.
2. Strict tenant isolation inside downstream consumers.
3. Labeled synthetic local corpus evaluation for Tier 1 deterministic providers
   (PDFTextProvider + RuleBasedClassificationProvider + RuleBasedExtractionProvider).
   Results represent a synthetic local benchmark only — not production SLO claims.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from invoicetruth.core.ids import new_id
from invoicetruth.db.models import (
    Document,
    InboxMessage,
    Job,
    Membership,
    Organization,
    OutboxMessage,
    Role,
    RolePermission,
    User,
)
from invoicetruth.jobs.handlers import HANDLERS, dispatch, register_truthocr_handlers
from invoicetruth.truthocr.domain.models import (
    FieldExtraction,
    OCRJob,
    StructuredExtraction,
)
from invoicetruth.truthocr.integration.documenthub import DocumentHubIntegrator
from invoicetruth.truthocr.integration.events import (
    DOWNSTREAM_EVENT_CONTRACTS,
    clear_downstream_consumers,
)
from invoicetruth.truthocr.providers.pdf_text import PDFTextProvider
from invoicetruth.truthocr.providers.rule_based import (
    RuleBasedClassificationProvider,
    RuleBasedExtractionProvider,
)


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kwargs) -> str:
    return "JSON"


def _build_pdf(lines: list[str]) -> bytes:
    content_ops = ["BT", "/F1 11 Tf", "50 740 Td", "15 TL"]
    for idx, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content_ops.append(f"({escaped}) Tj" if idx == 0 else f"T* ({escaped}) Tj")
    content_ops.append("ET")
    stream_bytes = "\n".join(content_ops).encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_start = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)


@pytest.fixture()
def downstream_db() -> Iterator[tuple[Session, UUID, UUID, UUID, UUID]]:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(
        engine,
        "connect",
        lambda conn, _: (
            conn.create_function("gen_random_uuid", 0, lambda: uuid4().hex),
            conn.create_function("now", 0, lambda: datetime.now(UTC).isoformat(sep=" ")),
        ),
    )
    for table in (
        User.__table__,
        Organization.__table__,
        Membership.__table__,
        Role.__table__,
        RolePermission.__table__,
        Document.__table__,
        Job.__table__,
        OutboxMessage.__table__,
        InboxMessage.__table__,
        OCRJob.__table__,
        StructuredExtraction.__table__,
        FieldExtraction.__table__,
    ):
        table.create(engine)

    session = Session(engine, expire_on_commit=False)
    user_id = new_id()
    org_a = new_id()
    org_b = new_id()
    doc_a = new_id()
    payload_bytes = b"%PDF-1.4 synthetic"
    session.add_all(
        [
            User(
                id=user_id,
                email="integrator@example.com",
                email_lower="integrator@example.com",
                account_status="active",
                verification_state="verified",
            ),
            Organization(id=org_a, name="Org A", slug="org-a"),
            Organization(id=org_b, name="Org B", slug="org-b"),
            Membership(
                id=new_id(), user_id=user_id, organization_id=org_a, role="owner", status="active"
            ),
            Document(
                id=doc_a,
                organization_id=org_a,
                uploader_user_id=user_id,
                original_filename="inv.pdf",
                storage_key=f"documents/{org_a}/{doc_a}/inv.pdf",
                storage_bucket="test-bucket",
                content_type="application/pdf",
                file_size_bytes=len(payload_bytes),
                checksum_sha256=hashlib.sha256(payload_bytes).hexdigest(),
                category="supplier_invoice",
                lifecycle_status="uploaded",
                security_scan_status="clean",
            ),
        ]
    )
    session.commit()
    register_truthocr_handlers()
    try:
        yield session, user_id, org_a, org_b, doc_a
    finally:
        clear_downstream_consumers()
        session.close()


def test_all_downstream_event_contracts_enqueue_and_consume(downstream_db) -> None:
    session, user_id, org_a, _, doc_a = downstream_db
    ocr_job = OCRJob(
        id=new_id(),
        document_id=doc_a,
        organization_id=org_a,
        idempotency_key="ds-test-job",
        status="completed",
        schema_version="1",
        correlation_id="corr-ds-001",
        initiated_by_user_id=user_id,
    )
    extraction = StructuredExtraction(
        id=new_id(),
        document_id=doc_a,
        organization_id=org_a,
        ocr_job_id=ocr_job.id,
        schema_name="invoice_v1",
        schema_version="1",
        extraction_data={"invoice_number": "INV-42", "total": "100.00"},
        extraction_method="deterministic",
        provider="rule_based",
        status="valid",
    )
    field = FieldExtraction(
        id=new_id(),
        structured_extraction_id=extraction.id,
        field_name="invoice_number",
        raw_value="INV-42",
        normalized_value=None,
        source_page=1,
        source_bbox=None,
        source_snippet="Invoice Number: INV-42",
        extraction_method="deterministic",
        provider="rule_based",
        confidence=0.9,
        validation_status="valid",
        revision=1,
    )
    session.add_all([ocr_job, extraction, field])
    session.commit()

    class _NoopStorage:
        pass

    integrator = DocumentHubIntegrator(session, _NoopStorage())  # type: ignore[arg-type]
    seen: list[str] = []
    for event_type in DOWNSTREAM_EVENT_CONTRACTS:
        assert event_type in HANDLERS
        integrator.register_downstream_handler(
            event_type,
            lambda payload, _s, et=event_type: (seen.append(et), {"ok": True})[1],
        )

    integrator.store_provenance_in_evidencevault(
        doc_a, org_a, {"invoice_number": "INV-42"}, correlation_id="corr-ev-0001"
    )
    wf_job_id = integrator.create_review_workflow(
        doc_a, org_a, user_id, "extraction_review", "corr-wf-0001"
    )
    integrator.complete_review_workflow(wf_job_id, doc_a, org_a, "approved", "corr-wf-0002")
    el_res = integrator.link_entities_from_extraction(doc_a, org_a, extraction.id, "corr-el-0001")
    pv_res = integrator.match_purchase_order(doc_a, org_a, extraction.id, "corr-pv-0001")
    integrator.handle_po_match_result(doc_a, org_a, "PO-10", {"matched": True}, "corr-pv-0002")
    dp_res = integrator.verify_delivery_against_extraction(
        doc_a, org_a, extraction.id, new_id(), "corr-dp-0001"
    )
    pm_res = integrator.match_payment_to_invoice(
        doc_a, org_a, extraction.id, new_id(), "corr-pm-0001"
    )
    integrator.handle_payment_match_result(
        doc_a, org_a, new_id(), {"settled": True}, "corr-pm-0002"
    )
    session.commit()

    assert el_res["target_module"] == "entitylink"
    assert pv_res["target_module"] == "purchaseverify"
    assert dp_res["target_module"] == "deliveryproof"
    assert pm_res["target_module"] == "paymatch"

    # Every event wrote a durable OutboxMessage row
    outbox_count = session.scalar(sa.select(sa.func.count()).select_from(OutboxMessage))
    assert outbox_count == len(DOWNSTREAM_EVENT_CONTRACTS)

    # Dispatch all queued consumer jobs
    queued = session.execute(sa.select(Job).where(Job.status == "queued")).scalars().all()
    assert len(queued) == len(DOWNSTREAM_EVENT_CONTRACTS)
    for job in queued:
        res = dispatch(job, session)
        assert res["status"] == "accepted"
        assert res["handlers_invoked"] == 1
        assert res["organization_id"] == str(org_a)

    assert set(seen) == set(DOWNSTREAM_EVENT_CONTRACTS)

    # Persisted provenance lookup is tenant-scoped
    prov = integrator.get_provenance_from_evidencevault(doc_a, org_a)
    assert prov is not None
    assert prov["fields"]["invoice_number"]["raw_value"] == "INV-42"


def test_downstream_consumer_rejects_cross_tenant_document(downstream_db) -> None:
    session, _, org_a, org_b, doc_a = downstream_db

    class _NoopStorage:
        pass

    integrator = DocumentHubIntegrator(session, _NoopStorage())  # type: ignore[arg-type]
    # Enqueue with mismatched org_b for doc_a (owned by org_a)
    job_id = integrator.store_provenance_in_evidencevault(
        doc_a, org_b, {"x": "y"}, correlation_id="bad-tenant"
    )
    session.commit()
    job = session.get(Job, job_id)
    assert job is not None
    with pytest.raises(ValueError, match="tenant mismatch"):
        dispatch(job, session)


def test_synthetic_labeled_corpus_evaluation() -> None:
    """Evaluate Tier 1 deterministic providers on a labeled synthetic corpus.

    NOTE: Synthetic local benchmark only — not a customer accuracy or SLO claim.
    """
    corpus = [
        (
            "purchase_invoice",
            [
                "PURCHASE INVOICE",
                "Invoice Number: INV-101",
                "Invoice Date: 2026-01-15",
                "Supplier: Alpha Goods Pvt Ltd",
                "Customer: Beta Corp",
                "Currency: INR",
                "Subtotal: 1000.00",
                "Tax Amount: 180.00",
                "Total: 1180.00",
            ],
            {"invoice_number": "INV-101", "total": "1180.00", "currency": "INR"},
        ),
        (
            "sales_invoice",
            [
                "SALES INVOICE",
                "Invoice Number: SINV-202",
                "Invoice Date: 2026-02-01",
                "Customer: Gamma Retail",
                "Currency: USD",
                "Subtotal: 500.00",
                "Tax Amount: 50.00",
                "Total: 550.00",
            ],
            {"invoice_number": "SINV-202", "total": "550.00", "currency": "USD"},
        ),
        (
            "credit_note",
            [
                "CREDIT NOTE",
                "Credit Note Number: CN-303",
                "Original Invoice Reference: INV-101",
                "Currency: INR",
                "Total: -100.00",
            ],
            {
                "credit_note_number": "CN-303",
                "original_invoice_reference": "INV-101",
                "currency": "INR",
            },
        ),
        (
            "purchase_order",
            [
                "PURCHASE ORDER",
                "PO Number: PO-404",
                "Order Date: 2026-01-10",
                "Supplier: Delta Manufacturing",
                "Currency: USD",
                "Total: 2500.00",
            ],
            {"po_number": "PO-404", "currency": "USD", "total": "2500.00"},
        ),
        (
            "receipt",
            [
                "PAYMENT RECEIPT",
                "Receipt Number: RCP-505",
                "Payment Date: 2026-02-10",
                "Amount Paid: 550.00",
                "Currency: USD",
            ],
            {"receipt_number": "RCP-505", "currency": "USD"},
        ),
    ]

    pdf_provider = PDFTextProvider()
    classifier = RuleBasedClassificationProvider()
    extractor = RuleBasedExtractionProvider()

    from invoicetruth.truthocr.extraction.schemas import get_schema
    from invoicetruth.truthocr.pipeline.stages import _get_schema_for_document_type

    async def run_eval() -> tuple[int, int, int, int, float]:
        cls_hits = 0
        field_hits = 0
        field_total = 0
        started = time.monotonic()
        for expected_type, lines, expected_fields in corpus:
            pdf_bytes = _build_pdf(lines)
            text_res = await pdf_provider.extract_embedded_text(
                pdf_bytes, job_id=new_id(), correlation_id="eval"
            )
            page_texts = [p.text for p in text_res.pages]
            cls_res = await classifier.classify(page_texts, job_id=new_id(), correlation_id="eval")
            if cls_res.predicted_type == expected_type:
                cls_hits += 1
            schema_name = _get_schema_for_document_type(cls_res.predicted_type)
            schema = get_schema(schema_name) or {"title": schema_name, "properties": {}}
            ext_res = await extractor.extract(
                page_texts, schema, job_id=new_id(), correlation_id="eval"
            )
            for key, expected_val in expected_fields.items():
                field_total += 1
                if ext_res.extraction_data.get(key) == expected_val:
                    field_hits += 1
        elapsed_ms = (time.monotonic() - started) * 1000
        return cls_hits, len(corpus), field_hits, field_total, elapsed_ms

    cls_hits, cls_total, field_hits, field_total, elapsed_ms = asyncio.run(run_eval())
    assert cls_hits / cls_total == 1.0
    assert field_hits / field_total >= 0.90
    assert elapsed_ms < 5000

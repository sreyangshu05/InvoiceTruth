"""Reusable TruthOCR corpus benchmark CLI.

Evaluates configured TruthOCR providers (Tier 1 PDF-text + rule-based,
and optional local Tesseract OCR / cloud provider) against any labeled
corpus directory containing a `manifest.jsonl` file.

Each line in `manifest.jsonl` must be a JSON object:
{
  "id": "doc-001",
  "path": "samples/inv-001.pdf",
  "content_type": "application/pdf",
  "expected_type": "purchase_invoice",
  "expected_fields": {"invoice_number": "INV-101", "total": "1180.00", "currency": "INR"},
  "source": "synthetic" | "labeled_customer_corpus"
}

Usage:
  python backend/scripts/benchmark_truthocr_corpus.py --corpus <dir> --out <report.json>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from invoicetruth.core.ids import new_id
from invoicetruth.truthocr.extraction.schemas import get_schema
from invoicetruth.truthocr.pipeline.stages import _get_schema_for_document_type
from invoicetruth.truthocr.providers.pdf_text import PDFTextProvider
from invoicetruth.truthocr.providers.rule_based import (
    RuleBasedClassificationProvider,
    RuleBasedExtractionProvider,
)


@dataclass(frozen=True)
class DocumentBenchmarkResult:
    doc_id: str
    source: str
    expected_type: str
    predicted_type: str
    classification_correct: bool
    classification_confidence: float | None
    field_hits: int
    field_total: int
    field_misses: dict[str, dict[str, Any]]
    latency_ms: float
    estimated_cost_usd: float


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[rank], 2)


def _create_builtin_synthetic_corpus(target_dir: Path) -> Path:
    """Create a labeled synthetic PDF corpus strictly for harness verification."""
    from tests.test_truthocr_downstream_and_eval import _build_pdf

    samples_dir = target_dir / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)
    items = [
        {
            "id": "syn-pinv-001",
            "filename": "pinv-001.pdf",
            "expected_type": "purchase_invoice",
            "lines": [
                "PURCHASE INVOICE",
                "Invoice Number: INV-2026-101",
                "Invoice Date: 2026-01-15",
                "Due Date: 2026-02-14",
                "Supplier: Alpha Industrial Pvt Ltd",
                "Customer: Beta Wholesale Corp",
                "Currency: INR",
                "Subtotal: 1000.00",
                "Tax Amount: 180.00",
                "Total: 1180.00",
            ],
            "expected_fields": {
                "invoice_number": "INV-2026-101",
                "invoice_date": "2026-01-15",
                "supplier_name": "Alpha Industrial Pvt Ltd",
                "currency": "INR",
                "subtotal": "1000.00",
                "tax_amount": "180.00",
                "total": "1180.00",
            },
        },
        {
            "id": "syn-sinv-002",
            "filename": "sinv-002.pdf",
            "expected_type": "sales_invoice",
            "lines": [
                "SALES INVOICE",
                "Invoice Number: SINV-2026-202",
                "Invoice Date: 2026-02-01",
                "Customer: Gamma Retail LLC",
                "Currency: USD",
                "Subtotal: 500.00",
                "Tax Amount: 50.00",
                "Total: 550.00",
            ],
            "expected_fields": {
                "invoice_number": "SINV-2026-202",
                "invoice_date": "2026-02-01",
                "customer_name": "Gamma Retail LLC",
                "currency": "USD",
                "total": "550.00",
            },
        },
        {
            "id": "syn-cn-003",
            "filename": "cn-003.pdf",
            "expected_type": "credit_note",
            "lines": [
                "CREDIT NOTE",
                "Credit Note Number: CN-2026-303",
                "Original Invoice Reference: INV-2026-101",
                "Currency: INR",
                "Total: -100.00",
            ],
            "expected_fields": {
                "credit_note_number": "CN-2026-303",
                "original_invoice_reference": "INV-2026-101",
                "currency": "INR",
                "total": "-100.00",
            },
        },
        {
            "id": "syn-po-004",
            "filename": "po-004.pdf",
            "expected_type": "purchase_order",
            "lines": [
                "PURCHASE ORDER",
                "PO Number: PO-2026-404",
                "Order Date: 2026-01-10",
                "Supplier: Delta Manufacturing",
                "Currency: USD",
                "Total: 2500.00",
            ],
            "expected_fields": {
                "po_number": "PO-2026-404",
                "supplier_name": "Delta Manufacturing",
                "currency": "USD",
                "total": "2500.00",
            },
        },
        {
            "id": "syn-rcp-005",
            "filename": "rcp-005.pdf",
            "expected_type": "receipt",
            "lines": [
                "PAYMENT RECEIPT",
                "Receipt Number: RCP-2026-505",
                "Payment Date: 2026-02-10",
                "Amount Paid: 550.00",
                "Currency: USD",
            ],
            "expected_fields": {
                "receipt_number": "RCP-2026-505",
                "amount": "550.00",
                "currency": "USD",
            },
        },
    ]

    manifest_path = target_dir / "manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8") as handle:
        for item in items:
            file_path = samples_dir / item["filename"]
            file_path.write_bytes(_build_pdf(item["lines"]))
            handle.write(
                json.dumps(
                    {
                        "id": item["id"],
                        "path": f"samples/{item['filename']}",
                        "content_type": "application/pdf",
                        "expected_type": item["expected_type"],
                        "expected_fields": item["expected_fields"],
                        "source": "synthetic",
                    }
                )
                + "\n"
            )
    return manifest_path


async def _run_benchmark(manifest_path: Path) -> dict[str, Any]:
    corpus_root = manifest_path.parent
    pdf_provider = PDFTextProvider()
    classifier = RuleBasedClassificationProvider()
    extractor = RuleBasedExtractionProvider()

    results: list[DocumentBenchmarkResult] = []
    sources: set[str] = set()
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        doc_path = corpus_root / entry["path"]
        doc_bytes = doc_path.read_bytes()
        sources.add(entry.get("source", "unknown"))

        started = time.monotonic()
        text_res = await pdf_provider.extract_embedded_text(
            doc_bytes, job_id=new_id(), correlation_id=f"bench-{entry['id']}"[:64]
        )
        page_texts = [p.text for p in text_res.pages]
        cls_res = await classifier.classify(
            page_texts, job_id=new_id(), correlation_id=f"bench-{entry['id']}"[:64]
        )
        schema_name = _get_schema_for_document_type(cls_res.predicted_type)
        schema = get_schema(schema_name) or {"title": schema_name, "properties": {}}
        ext_res = await extractor.extract(
            page_texts, schema, job_id=new_id(), correlation_id=f"bench-{entry['id']}"[:64]
        )
        latency_ms = round((time.monotonic() - started) * 1000, 2)

        expected_fields: dict[str, Any] = entry.get("expected_fields", {})
        field_hits = 0
        misses: dict[str, dict[str, Any]] = {}
        for field_name, expected_val in expected_fields.items():
            actual_val = ext_res.extraction_data.get(field_name)
            if actual_val == expected_val:
                field_hits += 1
            else:
                misses[field_name] = {"expected": expected_val, "actual": actual_val}

        results.append(
            DocumentBenchmarkResult(
                doc_id=entry["id"],
                source=entry.get("source", "unknown"),
                expected_type=entry["expected_type"],
                predicted_type=cls_res.predicted_type,
                classification_correct=cls_res.predicted_type == entry["expected_type"],
                classification_confidence=cls_res.confidence,
                field_hits=field_hits,
                field_total=len(expected_fields),
                field_misses=misses,
                latency_ms=latency_ms,
                estimated_cost_usd=0.0,
            )
        )

    latencies = [r.latency_ms for r in results]
    total_fields = sum(r.field_total for r in results)
    hit_fields = sum(r.field_hits for r in results)
    cls_hits = sum(1 for r in results if r.classification_correct)

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "corpus_sources": sorted(sources),
        "is_production_slo_claim": sources == {"labeled_customer_corpus"},
        "providers": {
            "text_extraction": pdf_provider.provider_name,
            "classification": classifier.provider_name,
            "extraction": extractor.provider_name,
        },
        "summary": {
            "documents_evaluated": len(results),
            "classification_hits": cls_hits,
            "classification_accuracy": round(cls_hits / len(results), 4) if results else 0.0,
            "field_hits": hit_fields,
            "field_total": total_fields,
            "field_exact_match_accuracy": round(hit_fields / total_fields, 4)
            if total_fields
            else 0.0,
            "latency_p50_ms": _percentile(latencies, 50),
            "latency_p95_ms": _percentile(latencies, 95),
            "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
            "total_estimated_cost_usd": round(sum(r.estimated_cost_usd for r in results), 4),
        },
        "documents": [asdict(r) for r in results],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark TruthOCR against a labeled corpus.")
    parser.add_argument(
        "--corpus",
        type=Path,
        default=None,
        help="Path to corpus directory containing manifest.jsonl",
    )
    parser.add_argument(
        "--generate-synthetic",
        type=Path,
        default=None,
        help="Generate a synthetic local test corpus at this directory and evaluate it",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional output path for JSON benchmark report",
    )
    args = parser.parse_args()

    if args.generate_synthetic is not None:
        manifest = _create_builtin_synthetic_corpus(args.generate_synthetic)
    elif args.corpus is not None:
        manifest = args.corpus / "manifest.jsonl"
    else:
        raise SystemExit("Provide either --corpus <dir> or --generate-synthetic <dir>.")

    if not manifest.is_file():
        raise SystemExit(f"Corpus manifest not found: {manifest}")

    report = asyncio.run(_run_benchmark(manifest))
    rendered = json.dumps(report, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()

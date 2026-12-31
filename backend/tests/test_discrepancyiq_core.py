"""Focused pytest suite for DiscrepancyIQ parsers, matchers, and defect fixes."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest

from invoicetruth.discrepancyiq.matching import (
    DiscrepancyDetectionEngine,
    RuleBasedMatcher,
    StatisticalMatcher,
)
from invoicetruth.discrepancyiq.parsers import CSVParser


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"])
def test_csv_parser_handles_utf8_and_utf16_encodings(encoding: str) -> None:
    sample = "invoice_number,amount\nINV-001,125.50\nINV-002,300.00\n"
    raw = sample.encode(encoding)
    if encoding == "utf-16-le":
        raw = b"\xff\xfe" + raw
    elif encoding == "utf-16-be":
        raw = b"\xfe\xff" + raw

    parser = CSVParser()
    result = parser.parse(raw)
    assert result.successful == 2
    assert result.failed == 0
    assert result.records[0].data["invoice_number"] == "INV-001"
    assert result.records[1].data["amount"] == "300.00"


def test_rule_based_matcher_respects_custom_amount_field() -> None:
    matcher = RuleBasedMatcher(amount_tolerance=Decimal("0.01"))
    p_id, s_id = uuid4(), uuid4()
    matches = matcher.match_by_amount(
        [{"id": p_id, "entity_type": "invoice", "total": "100.00"}],
        [{"id": s_id, "entity_type": "payment", "total": "100.01"}],
        amount_field="total",
    )
    assert len(matches) == 1
    assert matches[0].primary_entity_id == p_id
    assert matches[0].secondary_entity_id == s_id
    assert matches[0].amount_difference == Decimal("0.01")


def test_statistical_matcher_skips_sparse_data_and_flags_outliers() -> None:
    matcher = StatisticalMatcher(min_samples=10, iqr_multiplier=1.5)

    # Sparse dataset (< min_samples) must return no false positives (DIQ-002)
    sparse = [{"id": uuid4(), "amount": v} for v in [10, 12, 11, 5000]]
    assert matcher.detect_amount_anomalies(sparse) == []

    # Sufficient dataset detects genuine high outlier
    normal_vals = [100, 102, 98, 101, 99, 103, 97, 100, 104, 96, 101]
    records = [{"id": uuid4(), "amount": v} for v in normal_vals]
    outlier_id = uuid4()
    records.append({"id": outlier_id, "amount": 5000})

    anomalies = matcher.detect_amount_anomalies(records)
    assert len(anomalies) == 1
    assert anomalies[0]["record_id"] == outlier_id
    assert anomalies[0]["amount"] == 5000.0


def test_detection_engine_match_records_deduplicates() -> None:
    engine = DiscrepancyDetectionEngine(session=None)  # type: ignore[arg-type]
    p_id, s_id = uuid4(), uuid4()
    primary = [{"id": p_id, "amount": "250.00", "reference": "REF-1"}]
    secondary = [{"id": s_id, "amount": "250.00", "reference": "REF-1"}]

    result = engine.match_records(
        primary,
        secondary,
        {"match_by_amount": True, "match_by_reference": True, "match_by_date": False},
    )
    assert len(result.matches) == 1
    assert result.unmatched_primary == []
    assert result.unmatched_secondary == []
    assert result.match_rate == 1.0


def test_investigation_templates_and_streaming_batches() -> None:
    from invoicetruth.discrepancyiq.templates import (
        INVESTIGATION_TEMPLATES,
        get_investigation_template,
        stream_detection_batches,
    )

    assert {"duplicate_invoice", "price_variance", "missing_grn"} <= set(INVESTIGATION_TEMPLATES)
    tpl = get_investigation_template("DUPLICATE_INVOICE")
    assert tpl.default_priority == "high"
    assert len(tpl.checklist) >= 3

    with pytest.raises(KeyError):
        get_investigation_template("nonexistent")

    records = [{"id": i} for i in range(5)]
    batches = list(stream_detection_batches(records, batch_size=2))
    assert [len(b) for b in batches] == [2, 2, 1]

    with pytest.raises(ValueError):
        list(stream_detection_batches(records, batch_size=0))


def test_migration_0054_and_diq003_and_bulk_routes_present() -> None:
    from pathlib import Path

    from invoicetruth.discrepancyiq.api.routes import detection_runs, findings

    mig_path = (
        Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0054_discrepancyiq.py"
    )
    mig_src = mig_path.read_text(encoding="utf-8")
    assert 'revision = "0054"' in mig_src
    assert 'down_revision = "0053"' in mig_src
    assert "discrepancy_categories" in mig_src
    assert "discrepancy_findings" in mig_src
    assert "discrepancy_audit_events" in mig_src

    runs_src = Path(detection_runs.__file__).read_text(encoding="utf-8")
    assert "/{run_id}/cancel" in runs_src
    assert "delete(DetectionResult)" in runs_src

    findings_src = Path(findings.__file__).read_text(encoding="utf-8")
    assert "/bulk-status" in findings_src
    assert "resolved|waived" in findings_src

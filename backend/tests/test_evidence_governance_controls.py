from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from invoicetruth.evidencevault.engine.retention import (
    _scope_matches,
    validate_legal_hold_scope,
)


def test_legal_hold_scope_matches_evidence_id_category_module_and_date() -> None:
    evidence_id = uuid4()
    record = SimpleNamespace(
        id=evidence_id,
        category="financial_document",
        source_module="documenthub",
        source_entity_type="invoice",
        source_entity_id=uuid4(),
        related_entity_type=None,
        related_entity_id=None,
        registered_at=datetime(2026, 1, 2, tzinfo=UTC),
    )
    scope = validate_legal_hold_scope(
        {
            "evidence_ids": [str(evidence_id)],
            "categories": ["financial_document"],
            "modules": ["documenthub"],
            "date_range": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-31T00:00:00Z"},
        }
    )
    assert _scope_matches(scope, record)
    assert not _scope_matches({"categories": ["payment_evidence"]}, record)
    assert _scope_matches({"evidence_ids": "malformed"}, record)


def test_legal_hold_scope_rejects_empty_and_conflicting_definitions() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        validate_legal_hold_scope({})
    with pytest.raises(ValueError, match="cannot be combined"):
        validate_legal_hold_scope({"all": True, "categories": ["financial_document"]})


def test_legal_hold_date_range_normalizes_timezone_and_rejects_reversed_bounds() -> None:
    normalized = validate_legal_hold_scope({"date_range": {"from": "2026-01-01T00:00:00+05:30"}})
    assert normalized["date_range"]["from"] == "2025-12-31T18:30:00+00:00"
    with pytest.raises(ValueError, match="must not be after"):
        validate_legal_hold_scope(
            {
                "date_range": {
                    "from": "2026-02-01T00:00:00Z",
                    "to": "2026-01-01T00:00:00Z",
                }
            }
        )

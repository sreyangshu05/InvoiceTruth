"""Investigation templates and bounded-memory streaming detection helpers."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class InvestigationTemplate:
    key: str
    title: str
    default_priority: str
    checklist: tuple[str, ...]


INVESTIGATION_TEMPLATES: dict[str, InvestigationTemplate] = {
    "duplicate_invoice": InvestigationTemplate(
        key="duplicate_invoice",
        title="Duplicate Invoice Investigation",
        default_priority="high",
        checklist=(
            "Compare invoice numbers, dates, and totals across candidates",
            "Confirm whether either invoice has already been scheduled or paid",
            "Verify with supplier whether this is a re-bill or true duplicate",
        ),
    ),
    "price_variance": InvestigationTemplate(
        key="price_variance",
        title="PO / Invoice Price Variance Investigation",
        default_priority="medium",
        checklist=(
            "Compare billed unit prices against approved PO line items",
            "Check for approved contract amendments or price escalations",
            "Request credit memo or update finding waiver with justification",
        ),
    ),
    "missing_grn": InvestigationTemplate(
        key="missing_grn",
        title="Missing Goods Receipt Investigation",
        default_priority="high",
        checklist=(
            "Check DeliveryProof shipments and carrier delivery events",
            "Confirm physical receipt status with warehouse contact",
            "Hold payment until GRN is recorded or exception is approved",
        ),
    ),
}


def get_investigation_template(key: str) -> InvestigationTemplate:
    normalized = key.strip().lower()
    if normalized not in INVESTIGATION_TEMPLATES:
        raise KeyError(f"Unknown investigation template: {key}")
    return INVESTIGATION_TEMPLATES[normalized]


def stream_detection_batches(
    records: Iterable[dict[str, Any]],
    *,
    batch_size: int = 250,
) -> Iterator[list[dict[str, Any]]]:
    """Yield bounded batches from an iterable for streaming detection runs."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    batch: list[dict[str, Any]] = []
    for record in records:
        batch.append(record)
        if len(batch) >= batch_size:
            yield batch
            batch = []
    if batch:
        yield batch

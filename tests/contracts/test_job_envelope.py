from __future__ import annotations

import json
from pathlib import Path

from invoicetruth.jobs.contracts import JobEnvelope

ROOT = Path(__file__).resolve().parents[2]


def test_job_envelope_matches_schema_required_fields() -> None:
    schema = json.loads(
        (ROOT / "contracts/jobs/job-envelope.v1.json").read_text(encoding="utf-8")
    )
    envelope = JobEnvelope(
        job_id="11111111-1111-1111-1111-111111111111",
        job_type="foundation.ping",
        correlation_id="correlation-1",
        idempotency_key="idempotency-1",
        payload={"message": "ok"},
    )
    dumped = envelope.model_dump(mode="json")
    for key in schema["required"]:
        assert key in dumped

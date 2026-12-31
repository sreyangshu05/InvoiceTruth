# TruthOCR Testing and Evaluation

**Status:** Test scaffolding exists; production evaluation has not been performed.

## Current test coverage

The repository includes TruthOCR domain, quality, provider-safety and end-to-end test modules. Some end-to-end checks require PostgreSQL/object storage and are skipped when services are unavailable. Frontend tests do not currently exercise TruthOCR processing/review end to end. A passing unit test does not establish provider quality or production readiness.

## Required automated checks

- Domain lifecycle transition and invalid-state tests.
- Tenant A/B read/write denial tests using PostgreSQL.
- Job idempotency, retry, dead-letter and worker dispatch tests.
- Provider contract tests for supported file types, limits, timeouts, rate limits, invalid responses and secret redaction.
- Scanner quarantine, clean, rejected and unavailable tests.
- PDF text, scanned PDF, image and mixed-content tests using synthetic fixtures.
- Extraction schema, provenance, normalization, validation and correction-history tests.
- API authorization and frontend processing/review flow tests.
- Live migration, storage and worker integration checks.

## Quality evaluation

No approved labeled corpus or configured provider exists. OCR accuracy, classification accuracy, field-level precision/recall, latency, cost per page/document and production SLOs are unknown. Do not publish numeric targets or results until the provider and representative, approved evaluation dataset are available. Keep raw evidence, model/provider output, normalized values, human corrections and downstream conclusions separately attributable.

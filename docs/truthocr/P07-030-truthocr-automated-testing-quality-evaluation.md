# P07-030 — Automated Testing and Quality Evaluation

**Status:** Test scaffold exists; provider quality has not been evaluated.

## Repository tests

The backend has separate TruthOCR domain, quality, provider-safety and service-gated end-to-end test modules. Some tests require PostgreSQL/object storage and are skipped when dependencies are unavailable. The frontend test suite does not establish a working TruthOCR user journey.

## Validation categories

- Domain state transitions and invalid operations.
- API authorization and tenant A/B denial, including PostgreSQL-backed resource queries.
- Queue idempotency, retry, dead letter and worker dispatch.
- Provider adapter timeouts, rate limits, invalid results and safe error handling.
- File scanning, quarantine, resource limits and hostile-document handling.
- Extraction schema, source provenance, normalization, validation, correction and revision history.
- End-to-end frontend review and correction flow.

## Quality measurements

No provider, approved labeled invoice corpus, or provider output exists for evaluation. OCR character error rate, classification accuracy, field precision/recall, line-item matching, latency and cost are unknown. Tests using hard-coded examples validate code behavior only and do not demonstrate model quality. Do not claim quality gates or benchmark results until independently computed on an approved representative corpus.

## Release gate

Require all applicable tests to run (not merely skip), migrations on PostgreSQL, tenant isolation checks, provider contract tests, scanner tests, browser flow coverage, dependency scans, and hosted CI. Capture exact command, exit code, skips and logs in `truthocr-phase-validation-results.md`.

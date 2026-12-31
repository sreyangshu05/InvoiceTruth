# TruthOCR Architecture

**Status:** Development scaffold; not production-ready.

TruthOCR is intended to process business documents into reviewable text and structured financial data. The repository provides domain models, lifecycle transitions, API routes, queue handlers, provider interfaces, preprocessing utilities, review operations, and UI pages. Provider execution and live infrastructure are not complete.

## Current request flow

1. Authenticated API request resolves its active organization from the server session.
2. The document is looked up inside that organization and capability checked.
3. Eligibility checks document lifecycle, size/type, object existence, idempotency, and persisted security scan state. Only `clean` scan status is eligible.
4. A job is persisted and the first stage is queued.
5. Worker dispatch loads the job and rechecks document/org/security state before stage handling.
6. OCR and extraction require explicitly configured provider adapters. No provider is selected or implemented, so those paths are unavailable.
7. Extracted text, classification, fields, validations, and human review are modeled as separate records. Raw evidence must not be overwritten by normalized/corrected values.

## Boundaries

- Document binary storage is handled by the existing storage adapter.
- TruthOCR processing and review state belongs to the TruthOCR domain.
- Provider contracts are isolated under `providers/` and default to unavailable.
- Cross-module integrations require real consumers/contracts. External modules are absent; their methods fail explicitly.

## Required before production

Select and approve providers, implement scanning, lock runtime dependencies, apply and test migrations on PostgreSQL, run worker jobs with real object storage, prove tenant isolation, add UI/API integration tests, and complete security/data-handling review. No accuracy, compliance, or availability target is claimed by this architecture document.

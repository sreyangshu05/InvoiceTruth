# Phase 06 TruthOCR Readiness

**Decision:** **NOT READY**

## Reusable boundary already present

- Documents have stable IDs, organization association, object-storage references, server-computed SHA-256 and size, content type, upload actor/time, lifecycle state, separate security-scan status, and document audit rows.
- Repository/API paths are designed to require active organization scope and backend capabilities.
- Processing status is distinct from storage/quarantine status, and the application does not claim OCR output.

## Blocking prerequisites

- Phase 03 foundation is BLOCKED and Phase 05 readiness is NOT READY.
- Live PostgreSQL migration and tenant-isolation tests have not run.
- No live private object-storage integration is verified; storage/provider and data-handling decisions remain open.
- No scanner exists. TruthOCR must not read unscanned or rejected content; an approved scan state transition and storage access contract must precede OCR.
- TruthOCR API endpoints, persisted OCR jobs/results/review decisions, worker dispatch, stage retry behavior, schemas, and processing audit events exist in the repository. They have not been proven end-to-end on live PostgreSQL/storage.
- Eligibility and worker stages correctly reject documents whose scan status is not `clean`; no scanner can currently move uploads out of quarantine, so the pipeline cannot process real uploads.
- No production OCR/classification provider is configured. Region/data-residency (D-07), retention (D-10), and provider approval remain unresolved.
- No immutable `DocumentVersion` model exists, so provenance is tied to the current single document object rather than a versioned source.

## Required gates before Phase 07 implementation

1. Close Phase 03/04/05 blockers and reconcile approval records.
2. Approve private storage, scanner, file policy, retention, region, and failure behavior.
3. Run PostgreSQL migrations and prove cross-tenant denial and membership revocation.
4. Implement and test scanner-driven quarantine → clean/rejected transitions; only clean originals may be read by downstream workers.
5. Define durable processing jobs, idempotency, retry, audit/provenance, output schema/versioning, and failure recovery.
6. Approve the OCR provider and data-processing boundaries before transmitting business documents.

Current DocumentHub code supplies a possible metadata boundary for later work; it is not an OCR-ready operational pipeline.

# Phase 06 Known Issues

**Status:** Open issues block Phase 06 approval.

## Critical blockers

1. **No malware scanner or release path.** Every upload stays quarantined; the application cannot serve a document download. Do not mark records clean manually outside a reviewed, audited scanner integration.
2. **No live persistence/storage proof.** Docker daemon is unavailable; PostgreSQL migration/seed and MinIO integration are not executed. Offline Alembic SQL is not a live migration.
3. **Tenant isolation is not proven on production persistence.** Repository methods and API tests are scoped, but PostgreSQL/RLS, cross-tenant reads across all paths, and revoked-membership behavior lack end-to-end validation.
4. **Upstream phase gates remain open.** Phase 03 is BLOCKED and Phase 05 is NOT READY. Phase 01 storage/security decisions remain proposals; no production storage or scanner provider is approved.

## Missing functionality

- Permanent purge, retention/legal hold, backup and orphan-object reconciliation remain unimplemented; archive, reversible soft-delete, trash restore, version history, duplicate review and bulk archive/restore are implemented in code.
- The browser preview uses the existing clean-gated download route; scanner and private storage runtime validation remain blocked.
- Production OCR/classification providers and verified end-to-end processing from scanner-cleared storage; API, worker stages, classification/review code, and tenant eligibility checks already exist.
- Retention/legal hold, permanent purge, backup and orphan-object reconciliation remain open policy/operations items.
- Full audit coverage for denied/failed actions and operational retention controls.
- Document-specific accessibility, responsive, and performance reports backed by actual validation.

## Operational and quality gaps

- Uploads are bounded but buffered in process memory; concurrent upload resource behavior is unmeasured.
- The current local `.env` fails settings validation because `INVOICETRUTH_SESSION_SECRET` is invalid or missing. A task-local placeholder was used only for the startup probe; the local file was left untouched.
- No hosted CI result is available.
- Python dependency audit and dedicated dynamic/security scan results are outstanding. The frontend offline dependency audit found zero advisories in its local data, which is not a current online advisory check.
- Three preexisting frontend Fast Refresh lint warnings remain.

## Safe current behavior

- Do not grant `document.*` permissions by default. Existing routes enforce backend capability checks and may deny users until approved grants are provisioned.
- Do not expose document bytes while quarantine remains unresolved.
- Do not call uploads safe, scanned, OCR-ready, verified, reconciled, or production ready.

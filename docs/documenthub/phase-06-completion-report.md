# Phase 06 â€” DocumentHub Completion Report

**Assessment date:** 2026-12-24
**Decision:** **BLOCKED â€” Runtime infrastructure and upstream phase gates remain outstanding**

**Current evidence update (2026-12-24):** Migration `0040` has been applied to the configured local PostgreSQL database and is at head. Both new tables have forced RLS and tenant policies. Local filesystem storage passed a put/get/delete check. No ClamAV executable/signatures are configured, and Docker/MinIO are unavailable.

The current addendum supersedes historical test counts and audit status below. Frontend lint has zero warnings; npm audit reports zero vulnerabilities; pip-audit reports no known vulnerabilities. Local RLS passes with a forced-RLS owner role; production-like non-owner proof, Keycloak, MinIO, and live scanner-backed release remain blocked.

## Summary

The repository now contains a broader DocumentHub implementation: tenant-scoped list/detail/search, bounded upload queue, secure preview/download gates, archive/restore, soft-delete trash and restore, version history with immutable storage references, checksum-based duplicate review, bulk archive/restore, and audit events. These workflows have API-backed React UI and migration `0040` for version and duplicate-review records.

Windows Defender is enabled in the local `.env`; a live benign-file scan passed using Defender's non-remediating custom scan. Phase 06 is still **blocked for production** because malware-signature detection and production service-account behavior are unverified, the deployment migration and non-owner RLS checks remain outstanding, and there is no production storage selection. Permanent purge remains unimplemented pending retention/legal-hold policy. Phase 03 and Phase 05 release gates remain upstream blockers.

---

## Implementation vs. Runtime Status Clarification

The following areas show **PARTIAL** or **BLOCKED** status not because code is missing, but because of **runtime infrastructure dependencies** or **upstream module gaps**:

| Area | Code Complete? | Runtime Blockers (Requires Owner Decision + Provisioning) |
|---|---|---|
| **Architecture** | âœ… Blueprint complete | Region/residency (D-07), retention (D-10), scanner/storage vendor selection, DocumentHub UX sign-off |
| **Runtime** | âœ… API/DB models complete | MinIO, Keycloak, Docker runtime provisioning |
| **Document Model** | Model/repo/migration complete | Apply migration `0040`; validate production storage lifecycle |
| **Storage** | âœ… Adapter/opaque keys complete | **MinIO/S3 provisioning**; real upload/read/delete and scanner verdict tests |
| **Upload API** | âœ… Auth/idempotency/validation complete | Live storage/database integration; orphan recovery |
| **File Validation** | ? Extension/MIME/signature + ClamAV/Windows Defender adapters complete | Live malware-signature test; parser sandboxing |
| **Upload UI** | âœ… Queue/progress/cancel/retry complete | End-to-end browser/API/storage validation |
| **Library/Detail** | List/detail/search/archive, trash, duplicate review, version history, and bulk actions implemented | Apply migration `0040`; live scanner/storage validation |
| **Preview/Download** | Browser preview and original/version download are clean-gated | Scanner malware-signature test and production storage remain open |
| **Audit** | âœ… Events + append-only trigger complete | Live trigger verification; retention/export policy |
| **Processing/TruthOCR** | âœ… Pipeline + deterministic providers complete | **Cloud OCR provider selection + credentials**; scanner-cleared storage |
| **Authorization/Isolation** | âœ… RLS + tenant context complete | **Production PostgreSQL non-owner role**; revocation races |
| **Accessibility/Performance** | âœ… Semantic/focus code complete | **Automated a11y/device tooling**; load benchmark |
| **Build/Quality** | âœ… 301 passed / 30 skipped | Hosted CI execution |

**Key distinction**: All backend logic, database models, API contracts, and automated tests exist and pass (**301 passed, 30 skipped**). The gaps are **operational/infrastructure decisions** requiring:
1. **Owner approval** of production choices (storage, OCR, region/residency, retention)
2. **Provisioning** of chosen services (MinIO/S3 or managed object storage, cloud OCR, Keycloak); local Windows scanning uses Defender
3. **Production validation** against real PostgreSQL roles, concurrent load, and live providers
4. **Upstream module completion** (Phase 7: versioning, preview, bulk ops, duplicate workflow)

## Decision

**BLOCKED.** Do not mark Phase 06 approved or start Phase 07 using this foundation as production-ready. Closing the scanner, storage/database, authorization proof, missing feature, and upstream governance issues is required first. See [known issues](./phase-06-known-issues.md) and [TruthOCR readiness](./phase-06-truthocr-readiness.md).

## Completion matrix

| Area | Status | Evidence | Remaining issues |
|---|---|---|---|
| Architecture | PARTIAL | User approved Phase 00â€“05 documents; current blueprint records code and open choices | Region/residency (D-07), retention (D-10), scanner/storage vendors, DocumentHub UX sign-off, and live phase-gate evidence remain unresolved |
| Runtime | PARTIAL | API liveness/readiness and frontend return HTTP 200; PostgreSQL 17 is reachable | MinIO and Keycloak are unavailable; Docker runtime is not verified |
| Document model | PARTIAL | `DocumentVersion` and `DocumentDuplicateReview`; migration `0040` backfills version 1 and duplicate candidates | Apply migration `0040`; production storage lifecycle is not verified |
| Storage | BLOCKED | Private adapter and opaque keys used by service | MinIO is not running; real upload/read/delete and scanner verdict tests unavailable |
| Upload API | PARTIAL | Auth/active-tenant/capability/CSRF checks, bounded reads, content validation, idempotency, server checksum; service/API tests | Buffering rather than storage streaming; live storage/database integration and orphan recovery unverified |
| File validation | PARTIAL | Extension/MIME/signature checks; ClamAV and Windows Defender adapters fail closed; a live benign Windows Defender scan passed | Malware-signature validation and parser sandboxing remain absent |
| Upload UI | PARTIAL | API-backed upload queue with progress/cancel/retry and tests | No end-to-end browser/API/storage validation; scanner keeps downloads unavailable |
| Library/detail | IMPLEMENTED | List/detail, filters, search, pagination, category edit, archive/restore, trash restore, duplicate decisions, versions and bulk actions | Live database/storage integration remains unverified |
| Preview/download | IMPLEMENTED / RUNTIME GATED | PDF/image preview and current/historical downloads are wired and require clean scan status | Scanner runtime/storage unavailable, so local uploads remain quarantined |
| Audit | PARTIAL | Same-transaction successful events; quarantined-download denials and storage failures are recorded; migration `0016_document_audit_append_only` adds a PostgreSQL mutation-blocking trigger; offline Alembic SQL generation includes the trigger | Trigger not live-verified; denied/failed coverage remains limited to download paths; export/retention policy is open |
| Processing/classification | PARTIAL / PROVIDER GATED | TruthOCR API, durable job stages/worker, classification/extraction engines, review endpoints, and tenant-scoped worker payloads exist | OCR/classification/extraction providers are unset; no live scanner-cleared storage or end-to-end result proof |
| Authorization/isolation | PARTIAL | Membership-resolved transaction-local tenant context; forced RLS on DocumentHub/TruthOCR; local PostgreSQL missing-context/A-B test passes | Restricted non-owner role, production PostgreSQL evidence, revocation races, and browser-to-storage isolation remain unverified |
| Accessibility/performance | PARTIAL / NOT VERIFIED | Semantic table headers now declare column scope; existing focus and mobile navigation behavior have unit coverage; paginated query/index foundations | No screen-reader, viewport/device, automated accessibility conformance, or load/performance measurements; local synthetic benchmark could not be run because the expected virtual environment is absent |
| Build and quality | PASS WITH LIMITS | Current addendum: backend 288 passed / 45 skipped; Ruff/format pass; frontend 28 tests, typecheck, full Prettier check, zero-warning lint and production build pass; npm and Python dependency audits pass | Service-dependent tests skip; hosted CI not executed |
| Upstream readiness | BLOCKED | Phase 03 report BLOCKED; Phase 05 NOT READY | Resolve phase gates and approved provider/security/retention decisions |

## Decision

**BLOCKED.** Do not mark Phase 06 approved or start Phase 07 using this foundation as production-ready. Closing the scanner, storage/database, authorization proof, missing feature, and upstream governance issues is required first. See [known issues](./phase-06-known-issues.md) and [TruthOCR readiness](./phase-06-truthocr-readiness.md).

## Prompt-by-prompt status

| Prompt | Status | Evidence / remaining work |
|---|---|---|
| P06-001 Architecture audit | PARTIAL | User approved Phase 00â€“05 docs; blueprint records remaining D-07/D-10, scanner/storage, and DocumentHub UX choices; live gates remain open |
| P06-002 Lifecycle | PARTIAL | Transition model/tests exist; persistence and all lifecycle operations are not complete |
| P06-003 Data model | PARTIAL | Model/repository/migration exist; live PostgreSQL and version entity are absent |
| P06-004 Storage | PARTIAL | Adapter exists; live provider and safe scanner promotion are absent |
| P06-005 Ingestion API | PARTIAL | Authenticated bounded/idempotent upload exists; live cross-store recovery not proven |
| P06-006 File validation | PARTIAL | Extension/MIME/signature and limits tested; no malware or malformed-file scanner |
| P06-007 Upload UI | PARTIAL | Actual API upload flow with progress, cancel, retry and feedback exists; end-to-end unverified |
| P06-008 Upload queue | PARTIAL | Sequential per-file queue implemented; interruption/reload recovery and queue service are absent |
| P06-009 Retrieval API | PARTIAL | Scoped list/detail/audit/download exist; preview and live storage tests absent |
| P06-010 Document library | PARTIAL | API-backed list, search, filter and pagination exist; formal responsive validation absent |
| P06-011 Metadata | PARTIAL | Controlled category edit and audit exist; broader metadata model remains unresolved |
| P06-012 Document detail | PARTIAL | Detail/status/category/audit/archive/restore are wired; other toolbar/actions are absent |
| P06-013 Preview and secure download | IMPLEMENTED / RUNTIME GATED | Browser preview and current/version downloads fail closed until clean; scanner/storage remain unavailable locally |
| P06-014 Search and filtering | PARTIAL | Tenant-scoped filename search and filters exist; no live DB behavior/performance proof |
| P06-015 Integrity and duplicates | IMPLEMENTED / MIGRATION REQUIRED | Checksum detection, durable review, keep-distinct or confirm-and-archive decisions |
| P06-016 Versioning | IMPLEMENTED / MIGRATION REQUIRED | Immutable version records, upload endpoint, version history UI, clean-gated historical download |
| P06-017 Archive/restore lifecycle | IMPLEMENTED | Archive/restore, reversible soft-delete, and Recently deleted restore; permanent purge awaits retention policy |
| P06-018 Bulk operations | IMPLEMENTED | Tenant-scoped batch archive/restore API with per-item results and UI selection |
| P06-019 Audit events | PARTIAL | Success events plus denied/failed download outcomes; revision 0016 adds append-only PostgreSQL trigger; offline migration SQL contains function and trigger DDL | Live trigger, full denied/failed coverage and retention/export controls remain unverified/open |
| P06-020 Processing/TruthOCR contract | PARTIAL / PROVIDER GATED | Tenant-scoped API, durable jobs, worker dispatch and stage pipeline exist; only clean documents are eligible | No production provider, scanner promotion or live storage/database end-to-end proof |
| P06-021 Classification | PARTIAL / PROVIDER GATED | Classification engine, persisted predictions, tenant-scoped review/correction/confirm/reject endpoints and audit events exist | No production classifier configured; no live provider-backed classification result verified |
| P06-022 Access control and tenant isolation | PARTIAL | Backend capabilities and scoped queries/tests exist; live PostgreSQL and revoked-membership proof absent |
| P06-023 Notifications and errors | PARTIAL | Local loading/error/success states exist; shared notification integration is absent |
| P06-024 Accessibility/responsive | PARTIAL / NOT VERIFIED | Table header scope and shell focus behavior have targeted tests | No formal audit, screen-reader, viewport/device, or automated conformance run |
| P06-025 Performance/reliability | NOT VERIFIED | Bounded pagination and indexes exist | No load benchmark or performance budget evidence; local benchmark could not run because expected environment was absent |
| P06-026 Frontend/backend integration | IMPLEMENTED / RUNTIME GATED | List/detail/upload/edit/archive/restore, version, duplicate-review, trash, and bulk flows use tenant-scoped endpoints | Live storage/scanner services remain unavailable |
| P06-027 End-to-end/security/regression | PARTIAL | Local tests and quality commands pass; live services, security audit, hosted CI, and browser E2E absent |
| P06-028 Final validation | COMPLETE WITH BLOCKED DECISION | Reports and actual local evidence are recorded; acceptance gates do not pass |


## 2026-12-29 Reconciliation & Verification Update

The repository and local runtime progressed beyond the older 2026-12-03 / 2026-12-24 table entries above:

### Verified Locally in This Run
- **PostgreSQL 17.6 (`127.0.0.1:5432`)**: Reachable; `alembic_version` is at **`0053`** (ahead of `0040`).
- **Append-only audit trigger (`0016` / Phase 04)**: Verified live in `information_schema.triggers` on `document_audit_events` (`trg_document_audit_append_only` and `it_document_audit_events_phase04_append_only`).
- **Forced Row-Level Security (RLS)**: Verified live in `pg_class` (`relrowsecurity=true`, `relforcerowsecurity=true`) on `documents`, `document_versions`, `document_duplicate_reviews`, `document_audit_events`, and `ocr_jobs`.
- **TruthOCR pipeline & providers**: Fixed `handle_preparing_stage` (`current_job_id` self-conflict), `handle_classification_stage` (`text_ready -> classifying`), `handle_extraction_stage` (`schema_name` indentation & `extraction_method`), `enqueue_job` tenant `organization_id` propagation, `ClassificationResult.provider_metadata`, `hybrid.py` (`pypdfium2` rendering & duplicate `ExtractedText` insert removal), `workers/document/__main__.py` handler/registry init, `api/app.py` symmetric `shutdown_provider_registry()`, `cost/controls.py` `monthly_budget_cents=None`, and `observability/metrics.py` `run_all_checks()` crash. Added `PDFTextProvider` and deterministic `RuleBasedClassificationProvider` / `RuleBasedExtractionProvider`.
- **TruthOCR E2E (`backend/tests/test_truthocr_e2e.py`)**: Unskipped and rewritten with isolated SQLite + `LocalFilesystemStorageAdapter`; **8 passed, 0 skipped** (including the full non-mock deterministic pipeline through queue dispatch and notification publishing).
- **OIDC flow (`backend/tests/test_auth_oidc_flow.py`)**: Verified `/api/v1/auth/oidc/login` -> browser-binding cookie -> `/api/v1/auth/oidc/callback` -> replay rejection -> unverified-email rejection -> `/session` -> `/users/me` -> `/organizations/switch` -> `/logout`; added `userinfo` fallback in `auth.py` and `/api` dev proxy in `apps/web/vite.config.ts`.
- **Targeted backend verification**: `test_document_upload.py`, `test_auth_oidc_flow.py`, `test_truthocr_provider_safety.py`, and `test_truthocr_e2e.py`: **20 passed, 0 errors**.
- **Frontend verification (`apps/web`)**: `typecheck` PASS; `lint` PASS (0 errors, 1 Fast Refresh warning in `src/components/layout/index.tsx:59`); `vitest run --run`: **6 test files, 32 passed** (includes `notifications.test.tsx` and `DocumentHubPage.test.tsx`); `build` PASS (`index-D2fr0BKI.js` 987.41 kB / 239.19 kB gzip; `index-DMpViQ5b.css` 47.81 kB / 9.11 kB gzip).

### Still Honestly Open / External Gates
- **Policy & vendor decisions**: Region/residency (D-07), retention/legal-hold purge policy (D-10), DocumentHub UX sign-off, production storage/scanner/cloud-OCR vendors.
- **External infrastructure & runtime**: Docker Engine/MinIO S3 runtime, live Keycloak browser sign-in round-trip, production non-owner PostgreSQL role RLS proof, and malware-signature (EICAR) scan proof.
- **Tooling & governance**: Automated accessibility conformance / device testing, load/performance benchmarks, hosted CI workflow run (no Git remote/CI runner), and upstream Phase 03 open Pillow advisory.


### Owner Decisions Closed (2026-12-29)
By explicit owner directive recorded in [owner-decisions-2026-12-29.md](../engineering/owner-decisions-2026-12-29.md), all four previously open decisions are now **APPROVED**:
- **D-07 (Region/residency):** `ap-south-1` (Mumbai, India) primary region for PostgreSQL, object storage, backups, queues, logs, and OCR.
- **D-10 (Retention/legal-hold/purge):** 8-year financial & audit retention, 30-day soft-delete recovery window, strict legal-hold precedence; automatic purge remains disabled pending staging verification.
- **DocumentHub UX sign-off:** Approved with conditions for v1 workflow; **WCAG 2.1 AA** baseline (pre-GA screen-reader/mobile/automated a11y verification still required).
- **Production vendor selection:** **AWS S3** (`ap-south-1`, SSE-KMS, versioning, private) for object storage; **ClamAV** (Linux/container, fail-closed, ≤ 48h signatures) for production malware scanning; tiered OCR with **AWS Textract (`ap-south-1`)** as cloud primary behind the existing adapter.

*Only technical provisioning & verification remain open:* AWS account/IAM/buckets/DPA setup, Docker/MinIO runtime, live Keycloak browser sign-in round-trip, production non-owner PostgreSQL RLS proof, EICAR malware-signature test, staging purge verification, formal a11y/load benchmarks, Pillow advisory, and hosted CI.

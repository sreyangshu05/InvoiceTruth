# DocumentHub Dependencies and Integration Map

**Prompt:** P06-001 — Architecture Audit & Implementation Blueprint  
**Assessment date:** 2026-12-03  
**Status:** Inventory updated after partial implementation; no production provider or Phase 06 approval implied.

## Initial audit snapshot (superseded by implementation)

The first inventory below predates the P06 hardening and UI implementation. Current code and remaining gaps are summarized in the [implementation audit](./documenthub-implementation-audit.md) and [final validation](./phase-06-validation-results.md). It is retained only as historical context.

## Existing repository dependencies

| Dependency | Repository evidence | Current use / limitation |
|---|---|---|
| API framework | FastAPI backend | Document routes registered; upload has a known runtime defect and metadata lookup tenant defect. |
| Persistence | SQLAlchemy models/session, Alembic | `Document` and migration `0008_documents` exist; live DB migration is not verified. |
| Identity/authorization | Server-side sessions, organization tenant resolver, `AuthorizationService` | Reuse is intended, but document-scoped authorization is not currently safe; upstream Phase 04/05 readiness is blocked. |
| Object storage | MinIO/S3 adapter and `INVOICETRUTH_OBJECT_STORAGE_*` settings | Adapter exists; no live connectivity or production vendor/region approval evidence. |
| Background worker | Generic job/worker foundation | No document scan, preview, OCR, or promotion handler proven. A generic queue is not evidence of a document processing pipeline. |
| Frontend | React/Vite shell and shared UI components | Sidebar entry exists; no DocumentHub page or upload integration found. |
| Tests | pytest document model/lifecycle/validation/upload suites | Must be supplemented with database-backed cross-tenant tests and storage/API integration tests. |

No new package is justified by this audit. Whether scanner, preview, antivirus, or production storage dependencies are needed must be decided after the relevant security/provider approvals; do not invent or install a provider.

## Verified upload dependency correction

The FastAPI upload route declares `File`/`Form` parameters, which require `python-multipart`. The locked backend environment did not contain that package and failed application import. `python-multipart==0.0.20` is now explicitly pinned in backend project metadata and the lockfile; the backend starts after installation. This parser dependency does not select a storage or scanning provider.

## Required integration contracts before release

| Integration | Required contract | Current state |
|---|---|---|
| Browser to API | Authenticated session + CSRF policy; bounded upload; server-generated ID/key; actual byte count/hash | Partial route exists; currently reads full body and trusts supplied size/hash. |
| API to tenant authorization | Resolve current membership and capability; scope each SQL lookup/mutation by organization | Active-org permission check exists; metadata repository call is unscoped. Critical blocker. |
| API to database | Metadata and approved audit event commit atomically, or use recoverable outbox/compensation | Repository flushes; document audit event is outside accepted identity event constraint; transaction/recovery incomplete. |
| API to object storage | Private bucket, opaque key, bounded stream, checksum validation, safe compensation | Adapter exists for bytes; no scan/quarantine, actual checksum validation, streaming or cross-store recovery. |
| Worker to document | Queue carries identifiers only; worker reloads metadata and rechecks organization/state; idempotent results | No document processing handler or safe scanner flow verified. |
| Frontend to API | Typed contracts, tenant-safe UX, error/empty/loading states; backend remains authority | No document API client/pages found; sidebar link alone is not integration. |
| Audit and observability | Approved event vocabulary, actor/org/correlation, redaction, traceable failures | Event vocabulary currently rejects `document.uploaded`; service uses empty correlation ID. |

## Approval and operational gates

- Phase 01 system stack and document storage/security/ingestion designs are recommendations/proposals, not approved provider decisions.
- Phase 02 design system approval is user-confirmed; DocumentHub-specific flow remains marked proposed in its design file.
- Phase 03 completion is BLOCKED, Phase 05 readiness is NOT READY, and Phase 06 readiness is NOT READY. Do not interpret local source code or unit tests as live-service evidence.
- Docker/PostgreSQL/MinIO availability, migration execution, hosted CI, and production scanning/storage have not been established by this audit.
- Do not transmit financial evidence to external storage, scanning, OCR, or AI providers until the applicable vendor, region, privacy, retention, and security reviews are explicitly approved.

## Prompt dependencies

P06-001 establishes the inventory and open decisions. Later prompts must close the relevant gates in order: align lifecycle and data model; harden storage and upload; add tenant-scoped API and negative tests; implement frontend; then retrieval, search, lifecycle operations, audit, processing contracts, and final end-to-end/security validation. Final Phase 06 approval depends on upstream phase gates and verified tenant isolation, not only successful unit tests.

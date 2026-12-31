# DocumentHub Architecture Blueprint

**Prompt:** P06-001 — Architecture Audit & Implementation Blueprint  
**Phase:** 06 — Document Ingestion & Management Foundation  
**Status:** Working architecture; implementation is partial and release is blocked  
**Assessment date:** 2026-12-07

## 1. Decision boundary

The user has explicitly approved the Phase 00–05 documents. This records approval of those documents, but does not select among choices they still mark open, including deployment region/residency (D-07), retention (D-10), a malware scanner, and a production object-storage vendor. Phase 03 remains BLOCKED and Phase 05 readiness is NOT READY based on missing runtime evidence. Product-specific DocumentHub UX approval is also not recorded. This blueprint records current code and unresolved decisions without treating approval as runtime verification.

**Current gate: BLOCKED.** The original cross-tenant metadata disclosure and upload runtime defects have been fixed and unit/API tests added. However, PostgreSQL tenant isolation, scanner-backed clean promotion, live storage, and the upstream Phase 03–05 gates remain unverified. See the current [implementation audit](./documenthub-implementation-audit.md).

## 2. Scope and module boundary

DocumentHub owns document intake, immutable source identity, tenant-scoped metadata, private storage references, document lifecycle, retrieval authorization, and document activity audit. It does not claim to perform OCR, extraction, automated classification, reconciliation, supplier matching, or payment verification. Those remain separate future capabilities. Status fields must not imply that unimplemented processing happened.

The existing product is a modular monolith with FastAPI/SQLAlchemy/Alembic and React/Vite. These are observed repository technologies; the Phase 01 technology recommendation is not an approved production stack. Continue using the existing session and organization membership/permission model only after Phase 04/05 gates are reconciled and document-specific isolation has been proven.

## 3. Initial audit snapshot (superseded by 2026-12-03 implementation)

| Layer | Present | Gaps / limitations |
|---|---|---|
This inventory describes the first P06-001 inspection only. Later implementation and current limits are recorded in the linked audit and final validation report; do not treat this table as current state.

## 4. Target boundary contracts (conditional on approval)

1. **Tenant source:** derive the active organization from the validated server session/membership. A document ID, slug, header, storage key, bucket, or browser organization selector is only an untrusted selector.
2. **Data access:** all read/write repository methods require organization context and filter by both document ID and organization ID. Return a non-enumerating unavailable response for cross-tenant resources. Authorization and tenant filter are checked on every operation.
3. **Binary storage:** keep bytes outside PostgreSQL in a private adapter. Use opaque, server-generated object keys. Never expose credentials or public object URLs. Development MinIO is not the production vendor decision.
4. **Upload facts:** stream with an enforced byte cap, compute actual byte count and SHA-256 server-side, validate actual type against an allowlist, and reject mismatch with client claims. Do not claim safety until a scanner/quarantine policy has been approved and implemented.
5. **Consistency:** object storage and SQL do not share a transaction. Specify idempotency, failure compensation/outbox, and orphan cleanup before release; never report accepted upload before durable bytes and metadata are reconciled.
6. **Audit:** document events require a compatible approved append-only event model, nonempty request correlation ID, actor and organization, and atomic or recoverable association with the operation. Never log document bytes, tokens, or secrets.
7. **Processing:** separate storage, security scan, OCR/classification, and human review states. An absent scanner/OCR worker is unavailable, not clean/complete.
8. **Originals and versions:** originals are immutable. Version rows, retention, object versioning/lock, and deletion behavior are unimplemented and remain design decisions until approved.

## 5. Open product/security/operations decisions

- Reconcile Phase 03, 04 and 05 readiness evidence; document approval does not replace missing runtime validation.
- Approve the DocumentHub data model and whether version history is mandatory for the first release.
- Approve file formats, byte limits, scanning/quarantine provider and fail-closed behavior.
- Select production object storage and region only after vendor/privacy/data-residency review; none is selected by these docs.
- Define retention classes, legal hold, archive, deletion, recovery, and backup behavior.
- Approve exact duplicate behavior, search fields, audit event ownership, and role/permission semantics.
- Confirm DocumentHub UX against the approved Phase 02 design system and obtain product-specific design review.

## 6. Implementation sequence

Follow the supplied P06 prompt dependencies rather than treating existing P06-numbered files as completed prompts. P06-001 is this audit/blueprint. Next is lifecycle and state transition alignment (P06-002), then schema/repository, storage, secure ingestion, frontend upload/library, retrieval, lifecycle operations, audit, authorization/isolation, integration and final validation. A prompt advances only after its acceptance criteria and relevant tests pass.

## 7. Related evidence

- [Implementation audit and security findings](./documenthub-implementation-audit.md)
- [Dependency and integration map](./documenthub-dependencies.md)
- [Phase 03 completion report](../engineering/phase-03-completion-report.md)
- [Phase 05 readiness](../engineering/phase-05-readiness.md)
- [Phase 06 readiness](../engineering/phase-06-readiness.md)
- Phase 01 docs are user-approved; unresolved options inside them remain open, including D-07 and D-10.
- Phase 02 proposal: `docs/design/documenthub-design.md` (product-specific status remains proposed).

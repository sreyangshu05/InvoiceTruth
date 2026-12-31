# InvoiceTruth EvidenceVault Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-030 - EvidenceVault & Audit History Interface  
**Status:** Proposed interface; retention and access-history policy remain subject to approval  
**Date:** 2026-12-01

## 1. Purpose and evidence boundary

EvidenceVault provides authorized users a traceable view from original evidence through processing, related financial records, provenance, document versions and recorded audit actions. It supports review and audit; it does not certify the truth of a document, alter source bytes, or turn a link into proof of delivery, approval or settlement.

The original is immutable. Previews and OCR/extraction results are derivatives; corrections, replacements, processing attempts and decisions are separately versioned and attributable. Business audit events are distinct from operational logs.

## 2. Information architecture and screens

| Screen | Purpose | Primary content and action |
|---|---|---|
| Evidence overview | Surface authorized evidence activity and review status | Document/evidence counts by source/state, recent activity and missing/failed references, with freshness and scoped drill-in |
| Evidence list | Find evidence and audit-linked records | Search/filter by permitted type, source, uploader, date, processing state, related entity/record and version; open detail |
| Evidence detail | Inspect one logical evidence record and provenance | Source metadata, exact versions, checksum when appropriate, processing, relationships, access restrictions and history |
| Original document preview | Inspect a clean exact immutable version | Safe preview/page navigation and version identity; download only if explicitly authorized |
| Related financial records | Follow typed links from evidence to business records | Invoice, PO, delivery/receipt, supplier, payment/bank transaction, reconciliation or discrepancy with relationship state |
| Evidence provenance | Trace source, custody and derivation | Intake channel/actor/time, object version/hash, scan, processing and derivative links, correction/replacement lineage |
| Document version history | Compare original replacements and derived versions | Immutable source versions, extraction/correction versions, run/policy/model references and supersession |
| Audit event timeline | Inspect append-only business/security-relevant events | Actor/system, action, target/version, timestamp, reason and result with permitted evidence links |
| User action history | Inspect attributable user actions on a target | Upload, access, export, correction, decision, assignment, approval and lifecycle events when captured and authorized |
| Evidence export | Request an authorized scoped package | Type/scope/fields, purpose where required, async status, expiry, manifest/checksum and reauthorized download |

These can be consolidated as tabs/panels under evidence detail. The Evidence overview/list and audit timeline may be separate entry points, but the selected tenant and authorized scope must remain clear.

## 3. Evidence overview and list

### Overview

Show:

- Evidence count by authorized evidence type and processing/availability state.
- Recent accepted uploads and evidence with processing/preview failure.
- Recent access/export activity only when the user has permission to inspect it.
- Relevant audit/evidence work queues and links to authorized records.
- `As of`/freshness and explicit partial/unavailable state.

Do not treat missing evidence as zero activity or as proof that no evidence exists. Aggregates, search results and facets must be filtered before computation to the same tenant/entity/resource/field scope as direct reads.

### List

Suggested columns: safe evidence reference, type, logical document, immutable version, source channel, uploaded/received date with date meaning, uploader/source actor when permitted, processing/security state, related entity/record, last updated. Search only fields approved for indexing; do not promise full OCR text search while its policy remains unresolved.

Filters and sorting include evidence type, upload/received date, source, processing state, uploader and related record only where the current user's scope allows. Do not expose hashes or sensitive values as broad search inputs; exact duplicate/hash comparisons must not reveal other tenants' documents.

## 4. Evidence detail and provenance

Use a record header containing safe evidence/document reference, exact version, detected type, current availability/security state and permitted actions. Tabs/sections:

1. **Overview:** original filename only if authorized, byte size/type, source channel, actor, upload/received times, tenant/entity scope and current status.
2. **Preview:** safe renderer for clean, integrity-verified exact version; page controls and source identity.
3. **Related records:** typed links with relationship states such as candidate, confirmed association, accepted receipt or posted allocation.
4. **Provenance:** intake reference, actor/channel, immutable object/version reference, checksum where appropriate, scan result/version/time, processing attempts and derivative/source mapping.
5. **Versions:** source replacement lineage distinct from extraction/correction history; compare versions without mutating either.
6. **History:** processing, corrections, accesses, downloads, exports, retention/archive, permission and administrative events only where policy captures and authorizes them.

Show uploaded, received, processed, corrected and accessed timestamps as separate event types. Include timezone semantics (UTC in event history, localized display where appropriate); never substitute processing time for upload time. Uploader identity may be a user or system/integration actor and should be labeled accurately.

The checksum is a technical integrity reference, not an authenticity/correctness badge. Reveal full SHA-256 only to permitted roles/use cases; do not expose it in public URLs, analytics, broad search, or cross-tenant duplicate responses.

## 5. Original preview and versions

- Preview only clean, integrity-verified versions using the isolated safe renderer. Quarantined, scan-unknown, corrupt, deleted, revoked or integrity-failed content is not previewable/downloadable.
- Display the exact source version and page in the preview header. A derivative preview remains distinct from original bytes.
- Original download is explicit, resource/version-scoped and reauthorized at request/delivery time. Use safe attachment handling or an authenticated gateway; never expose storage keys or public object URLs.
- Re-upload/replacement creates a new immutable source version with actor/reason where required. OCR reruns and corrections create derived extraction versions; no operation overwrites original bytes.
- Version comparison presents changed source facts/metadata without erasing history. Preserve source, extraction, correction and business-record changes as separate event/record classes.
- Archive/deletion/retention actions remain hidden unless the approved lifecycle and capability are implemented. Retention duration is unresolved; archive is not deletion.

## 6. Related financial records

Show typed relationships with the owning record's reference, version/state and relationship evidence. Reauthorize each link and detail independently. Distinguish:

- Evidence linked as a candidate vs. confirmed record association.
- Delivery document vs. authorized accepted quantity/receipt.
- Payment reference/bank row vs. Payment-module posted allocation and settlement.
- OCR/extracted field vs. accepted financial record value.
- Approval decision vs. executed command.

Do not assert that a document proves receipt, approval, authenticity, reconciliation or payment. If a link is stale/superseded, show its state and successor reference rather than silently pointing to a different target.

## 7. Audit and access history

The event timeline uses append-only business audit records, not operational logs. Show event type, actor/system, action, target and version, timestamp, reason where captured, result and correlation/reference when appropriate. Respect role/field masking: hide secrets, raw tokens, signed URLs, full bank details and sensitive values not required for this view.

Access history (preview/download/export) is displayed only when captured by the approved audit policy and the viewer is authorized. Do not imply that a missing access event proves no access occurred if history is incomplete/unavailable. Audit read/search/export actions are themselves restricted and audited according to policy.

## 8. Authorized evidence export

Export is a separate asynchronous operation:

1. Select an allowlisted export type and explicit records/date/entity/version scope.
2. Review included fields, purpose/recipient and exclusions/masking before submission.
3. Check current `export.create` capability and source-row/field authorization; bind job to requester/grant, tenant and scope.
4. Show queued/running/ready/failed/expired states, manifest/checksum and retention/availability deadline from approved policy.
5. Reauthorize membership/grant and every included resource at download time; revoke/expire access when scope is revoked.
6. Record request, generation, manifest, access and outcome in audit. Verify export checksums against source manifest as designed.

Do not claim exports are available permanently. Export retention/lifetime must come from an approved policy; object retention and legal holds still apply. Unknown submit outcomes are checked by job/idempotency status before retry.

## 9. Authorization, privacy and accessibility

- Every list, preview, link, metadata field, hash, event, download and export is tenant/entity/resource/field scoped and freshly authorized where required.
- Auditor access is time-bound, explicitly shared, read-only and revocable. Receiver-specific masking applies before data reaches the client.
- Clear cached previews, search results and signed capabilities on tenant switch, permission revocation or session end.
- Use semantic headings/tables/timelines, text labels, keyboard-operable preview controls and links, visible focus, screen-reader announcements and accessible status/error descriptions.
- Mobile uses source/details sections and labeled record cards; retain version, date meaning, actor, status and provenance. Do not make checksum or color the only way to distinguish a record.

## 10. Related specifications

- [Audit Timeline](./audit-timeline.md)
- [Evidence Provenance Components](./evidence-provenance-components.md)
- [DocumentHub Design](./documenthub-design.md)
- [Document Viewer Specification](./document-viewer-specification.md)
- [Screen Specifications](./screen-specifications.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Document Storage Architecture](../architecture/document-storage-architecture.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Privacy Architecture](../architecture/privacy-architecture.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)

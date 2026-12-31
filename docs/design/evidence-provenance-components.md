# InvoiceTruth Evidence Provenance Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-030 - EvidenceVault & Audit History Interface  
**Status:** Proposed component specification  
**Date:** 2026-12-01

## 1. Component boundaries

Provenance components present source identity, custody, transformations and recorded relationships. They do not authenticate a document, authorize access, prove a financial outcome, or mutate the source. Components receive already-authorized data; every linked resource is reauthorized when opened.

## 2. Component inventory

| Component | Purpose and content | States/interaction | Accessibility and responsive behavior |
|---|---|---|---|
| `EvidenceIdentityHeader` | Show safe evidence/document reference, type, exact version and current availability | Clean, processing, quarantined, unavailable, integrity failed, archived where implemented | Visible state text; don't expose raw storage key; wrap safely on mobile |
| `SourceOriginCard` | Show intake channel and origin details | Web/mobile/import/integration/system, unknown/withheld, loading | Label user vs system/integration actor; display original filename only if allowed |
| `EvidenceTimestampGroup` | Distinguish upload, received, processing, correction and access instants | Known, unavailable, partial | Name timestamp meaning and timezone; semantic `time` values and readable local display |
| `UploaderIdentity` | Identify who or what submitted evidence | Active user, removed/inactive user, system actor, integration, restricted | Preserve historical attribution; no stale role implying current authority |
| `ChecksumReference` | Display exact source integrity digest when appropriate | Verified, mismatch, pending, hidden/not permitted, unavailable | Explain digest verifies byte identity only, not authenticity/correctness; copy action is explicit and accessible |
| `EvidenceRelationshipList` | Show linked financial/entity/evidence records | Candidate, confirmed association, accepted receipt, posted allocation, superseded, restricted, missing | Relationship labels always textual; open links reauthorize target |
| `ProvenanceChain` | Trace original to processing derivatives/corrections and decisions | Complete, partial, source unavailable, history unavailable | Chronological or parent-child semantic structure; keyboard navigable |
| `DocumentVersionSelector` | Select immutable source version or extraction/correction version | Current, historical, superseded, unavailable | Keep source-byte and derived-data version types distinct; version label announced |
| `EvidencePreviewFrame` | Render safe preview of exact clean version | Loading, clean, quarantined, scan unknown, preview failed, deleted/denied | Isolated renderer; labeled page controls; never render unsafe source inline |
| `AuditEventReference` | Link provenance item to its audit event | Available, restricted, missing event/history unavailable | Event ID is not a data-access token; preserve context and return focus |
| `AccessHistorySummary` | Summarize authorized access/download/export events when policy captures them | Available, no captured events, not captured, unavailable, denied | Never imply absence when capture is incomplete; avoid exposing other user's sensitive detail |
| `EvidenceExportSummary` | Explain scope, included records, manifest, status and expiry | Queued, generating, ready, failed, expired, revoked | Reauthorize at download; don't rely on permanent bearer URL; readable manifest status |

## 3. Provenance data presentation

Present evidence lineage in distinct layers:

1. **Original source:** exact immutable bytes, source version, server-verified media type/size, upload and received time, uploader/source channel, hash/checksum where allowed.
2. **Security and intake:** validation, malware scan outcome/version/time, quarantine/promotion state and safe user-facing reason.
3. **Processing derivatives:** preview version, OCR/extraction run, schema/model/profile reference and source-page mapping where permitted.
4. **Human changes:** extraction correction or metadata update, base version, changed field summary, actor/time/reason and successor version.
5. **Business relationships:** typed record links, candidate/confirmed state and owner module; do not imply a linked document proves the relationship's real-world claim.
6. **Consequential actions:** reconciliation decision, discrepancy disposition, approval and owning-module execution as separate linked events.

An audit event's actor is historical attribution; current membership/role is evaluated separately and must not rewrite past actions.

## 4. Hash/checksum behavior

- Show SHA-256 only when useful for integrity verification and authorized by policy. Mask or omit it in ordinary views if disclosure creates unnecessary privacy/security risk.
- Label it **Source byte checksum**, with exact version and verification state; never call it an authenticity certificate.
- A mismatch blocks preview/download/processing and shows an integrity-failure state with the approved support/recovery path.
- Do not allow arbitrary hash search or cross-tenant hash comparison; duplicate existence must not be disclosed across tenant/entity scope.
- Derivative checksums, if shown, are labeled separately from original-source checksum.

## 5. Version and relationship interactions

Selecting a source version opens that exact immutable object after fresh authorization. Selecting an extraction/correction version opens the corresponding derived result and source reference without replacing the original. Compare views label old/new values and preserve field-level permission.

Relationship components distinguish candidate from confirmed association and from domain events such as accepted receipt or posted allocation. A document connected to an invoice, delivery or payment does not independently establish payment settlement, physical delivery, approval or truth. Superseded links remain in history and point to a successor only where authorized.

## 6. Access history and export

Access history is visible only if the product's approved audit policy captures the event family and the viewer may inspect it. Show event type, target/version, actor/system and time at the minimum necessary level. Provide explicit states for incomplete, not-captured and unavailable history.

Export components display request scope, included field classes, requester/grant, job status, manifest/checksum and expiry based on current policy. At download, re-check current membership/grant and resource/field permissions. Expiry/revocation clears access; an already-created export is not implied to remain available indefinitely.

## 7. Common states, privacy and accessibility

Every component supports loading, partial, stale, unavailable, denied and integrity-failure states explicitly. Do not replace missing metadata with assumed defaults or empty success-shaped values. Keep tenant/entity and field masking enforced before component rendering; never rely on CSS hiding.

Use persistent text labels, semantic lists/tables, keyboard-operable version and source controls, visible focus, screen-reader announcements and non-color state cues. Mobile layouts keep source/version/date/actor/relationship labels associated with each value. Long hashes may wrap or use an explicit copy affordance but must not be the only visual identifier.

## 8. Related specifications

- [EvidenceVault Design](./evidencevault-design.md)
- [Audit Timeline](./audit-timeline.md)
- [Document Viewer Specification](./document-viewer-specification.md)
- [Component Library Architecture](./component-library.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Document Storage Architecture](../architecture/document-storage-architecture.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Privacy Architecture](../architecture/privacy-architecture.md)

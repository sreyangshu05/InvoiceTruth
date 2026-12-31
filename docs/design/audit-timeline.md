# InvoiceTruth Audit Timeline

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-030 - EvidenceVault & Audit History Interface  
**Status:** Proposed read-only audit interface; event availability and retention remain policy-dependent  
**Date:** 2026-12-01

## 1. Purpose

The Audit Timeline lets authorized users trace consequential actions and state changes to their actor, target version, evidence references, policy and outcome. It presents business audit events as recorded; it is not an operational log viewer and does not infer events that were not captured.

## 2. Timeline entry anatomy

Each event card/row includes, where recorded and authorized:

- Event type and concise action description.
- Actor: named user, service/system policy, or integration, with role/context where appropriate.
- Event time (stored as UTC; display in the viewer's selected/tenant timezone with timezone indication).
- Target resource and exact version; typed related resources.
- Before/after state or decision result where relevant.
- Reason/disposition and approval stage for consequential actions.
- Evidence references and source/policy/workflow/rule version.
- Safe correlation/event reference for support where permitted.

Differentiate recorded timestamps: upload/received, processing, correction, approval, command execution, preview/download/export and retention events are not interchangeable. Do not infer identity or completion from a notification.

## 3. Event families and user action history

Timeline filters may include:

- Evidence intake, upload completion, validation/scan status and quarantine release.
- OCR/extraction attempts, classification and review/correction versions.
- Evidence preview, original download, export request/generation/download and access changes, if captured by policy.
- Related-record link/decision and reconciliation run.
- Workflow task assignment/reassignment, escalation and state transition.
- Approval request, reviewer decision/reason and owning-module command result.
- Retention, archive, restore, deletion/tombstone, legal hold and privileged recovery events where implemented.

The **User action history** view is a scoped filter over recorded events on a target or actor, not a complete screen-usage surveillance feed. Only actions covered by the approved business/security audit policy are shown. Display system-generated events as system activity; do not attribute them to the last human who viewed the record.

## 4. Ordering, filtering and pagination

- Default to newest-first, with an explicit ascending/descending control and clear timestamps.
- Group related events by run/request/version while preserving exact event order; expand/collapse must not hide a consequential decision or command failure.
- Filter by event family, actor, date range and target version only within authorized scope.
- Use cursor-based pagination or stable continuation so new events do not reorder already loaded history unexpectedly.
- Search terms and event counts are authorized before results/facets are computed. Do not expose tenant-wide user activity or inaccessible target existence.
- Exporting audit history is a separate permission-gated action with exact scope and an audit record of its own.

## 5. Immutable and incomplete history

- Events are read-only; there are no edit/delete controls. Corrections/addenda are new linked events.
- A resolved or rejected event remains visible when authorized; a later reopen/resubmission appears as a successor rather than overwriting it.
- Distinguish “No events in this selected scope” from “History unavailable,” “Not captured by this audit policy,” and “Access denied.”
- If an evidence reference is missing, retain the event and mark its source unavailable; do not remove the event or show an empty success state.
- Operational logs/traces are not substituted for business audit events. Do not surface raw stack traces, SQL, provider responses, tokens, signed URLs, secrets, or document contents.

## 6. Privacy and authorization

Resolve `audit.read` and current tenant/entity/resource/field scope for each query, event and evidence link. Limit actor identity details to what the viewer is permitted to see. Mask financial values and personal data unless needed for the audit purpose and authorized. Receiver and Auditor policies remain in force; Auditor has time-bound read-only scope.

Audit searches, views and exports may themselves be auditable per the approved policy. Do not use a trace ID or correlation reference as a capability to retrieve data. Clear cached timeline/evidence on permission revocation or tenant switch.

## 7. Responsive and accessible behavior

- Desktop: filterable timeline with a detail panel for full event context.
- Mobile: chronological event cards with expand/collapse; actor, action, timestamp and target remain visible without horizontal scrolling.
- Use semantic ordered lists/tables, heading structure, keyboard-accessible filters and event expansion, visible focus and screen-reader labels.
- Announce new events only when a live-update policy exists; avoid repeated disruptive announcements. Provide text for event type and outcome; color is supplementary.

## 8. Related specifications

- [EvidenceVault Design](./evidencevault-design.md)
- [Evidence Provenance Components](./evidence-provenance-components.md)
- [Workflow Components](./workflow-components.md)
- [Audit and Evidence History Template](./screen-specifications.md)
- [Logging Policy](../architecture/logging-policy.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Privacy Architecture](../architecture/privacy-architecture.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)

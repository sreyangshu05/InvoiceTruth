# InvoiceTruth Discrepancy Detection Engine

**Phase:** 01 - System Architecture  
**Prompt:** P01-014 - Discrepancy Detection & Investigation Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary and principle

The Discrepancy Engine converts rule findings from UERE, document validation, payment/import processing, and duplicate detection into durable, typed, reviewable discrepancy records. Every discrepancy has a category, status, severity, evidence references, owner/queue, and append-only resolution history.

A discrepancy means that records conflict, expected evidence is missing, or a business rule needs review. **It is not proof of fraud, misconduct, or malicious intent.** The system records observable facts and neutral reason codes; it does not infer or label intent. Investigation and any risk/compliance escalation remain human-governed and outside automatic accounting variance logic.

## 2. Bounded responsibility

| Component | Responsibility |
|---|---|
| Detection adapters | Receive typed findings from UERE, OCR/extraction validation, supplier/bank statement processing, duplicate detection, and domain modules. |
| Discrepancy classifier | Assign controlled category/subtype, severity from approved policy, blocking impact, and explanation. |
| Impact estimator | Calculate exact, signed variance or potential exposure from source values when supportable; otherwise mark unknown/estimated. |
| Discrepancy service | Persist tenant-scoped discrepancy, evidence refs, current status/assignment, related records, and idempotency key. |
| Investigation workflow | Assign owner, capture comments/evidence requests, disposition, approval, escalation, reopen and close history. |
| Notification/queue projection | Provide authorized filtering/sorting by severity, category, variance amount, owner and age; send role-appropriate reminders. |
| Audit service | Append actor/system, timestamps, state transitions, before/after details, reason, and correlation references. |

Detection may be automatic; acceptance, waiver, accounting correction, invoice void, allocation, and other financial changes must use the owning module's authorized command. A discrepancy engine does not mutate source documents, original extracted values, bank rows, invoices, or ledger allocations.

## 3. Discrepancy record

Each discrepancy record includes:

- Stable tenant-scoped ID (display reference such as `DSC-xxxx`), tenant/business-entity scope, category/subtype, concise neutral summary, description, status and severity.
- Detection rule/version, source module, trigger, detected/updated timestamps, correlation ID, idempotency key, recurrence/related-discrepancy references.
- Typed source record IDs and immutable source/document/extraction/reconciliation run versions; source page/region/row where relevant.
- Evidence list with role/type, exact reference/version/hash, original observed value, normalized/computed comparison value, and secure access policy.
- Exact quantity and UOM variance and/or signed amount variance with explicit currency; `known`, `estimated`, `potential_exposure`, `not_quantifiable`, or `not_applicable` basis.
- Blocking effects (e.g. hold payment readiness, require receipt proof, or informational only) and the policy version that caused the effect.
- Assigned role/team/user, assignment history, due/escalation policy and age; never assign to a user who lacks current tenant role.
- Investigation comments and evidence requests; resolution/disposition code, reason, actor, timestamps, approvals, reversals/reopen links, and complete immutable history.

Do not store an unsupported “fraud likelihood” or intent field. Do not expose sensitive financial data to unauthorized users; evidence references are resolved through the source module's authorization checks.

## 4. Detection and deduplication

1. A source rule emits a typed finding with tenant/entity, participants, evidence, exact values, severity hints, and source rule/policy version.
2. The engine validates scope and required evidence refs; unauthorized or cross-tenant inputs are rejected and audited.
3. It computes a stable idempotency fingerprint from finding type, tenant/entity scope, rule version, typed source refs/versions, and affected line/period. Re-delivery updates the existing active finding or adds a new event without creating duplicate discrepancies.
4. It groups related findings when they concern the same underlying variance (for example one quantity mismatch surfaced by both invoice-to-PO and invoice-to-GRN checks), retaining each contributing rule/evidence and avoiding double-counted financial impact.
5. It assigns category, severity and blocking policy separately; reviewers can see both the observed variance and why it was routed.
6. It creates/updates the durable discrepancy, review task, audit event and outbox notification atomically.

Changed source data, rules, tolerance policy, entity link, or financial allocation triggers a new UERE run/finding version. A resolved finding is never silently reopened/overwritten; a materially new finding links to its predecessor and explains the changed evidence.

## 5. Severity, priority, and financial impact

Severity is a routing/urgency classification, not a judgment about intent. Use the P00-012 levels `Critical`, `High`, `Medium`, `Low`; calculate from configured factors:

- Whether payment/readiness, tax/reporting, goods acceptance, or customer collection is blocked or imminent.
- Exact or potential financial exposure where calculable; use tenant/currency-specific thresholds that Finance approves.
- Quantity or evidence control implications (e.g. billed above accepted quantity).
- Confidence that the discrepancy itself is real, evidence quality, reversibility, recurrence and age.
- Required action/owner and applicable statutory/contractual deadline.

Do not set a universal monetary severity threshold in architecture. Configure thresholds per tenant/business entity, currency, discrepancy category, and effective policy; keep financial impact and severity as separate fields. A low-confidence issue may still merit urgent review but must display that uncertainty.

### Impact estimation rules

- **Known variance:** exact difference between immutable source/comparison values (for example invoice price minus PO price or statement balance mismatch).
- **Estimated variance:** quantity difference times an approved source unit price, plus tax only where the pinned policy supports the calculation. Store formula, policy and source refs.
- **Potential exposure:** amount at risk but not proven loss (e.g. possible duplicate invoice amount or billed amount without delivery evidence). Label as potential and do not add it to realized loss/paid totals.
- **Unquantifiable:** missing amount, ambiguous currency, unsupported tax/UOM, or insufficient evidence. Record the missing inputs; do not fabricate a numeric zero.
- Maintain independent amounts per currency; never sum/convert currencies without a separately approved FX record.
- Avoid double counting when several discrepancy records share the same underlying line, invoice, or payment. Store the aggregation relationship and use one selected exposure basis in dashboards.

## 6. Blocking and downstream effects

Policies may block payment readiness or final reconciliation for open high-impact discrepancies such as unresolved duplicate invoices, quantity overbilling, material tax/price/currency conflict, missing required delivery evidence, or unexplained payment shortfall. A discrepancy status alone does not set invoice readiness or settlement; the owning module checks current authoritative state.

An accepted waiver/resolution does not erase the discrepancy. It stores disposition, approved reason, approver, policy version, any explicit rounding/adjustment/close-short command, and resulting state. `FR-INT-04` semantic duplicate review must block `Ready to Pay` until an authorized disposition. Exact file-hash intake blocking remains Document Management's responsibility.

## 7. Privacy, security, and audit

- Enforce tenant and business-entity isolation for creation, queue views, comments, assignment, evidence retrieval, and export.
- Keep evidence as typed IDs and secure links, not copied document bytes or unrestricted object URLs.
- Preserve blind-receiving field masking and role-specific financial data visibility.
- Store comments and supplier responses as business records; prohibit secrets, credentials, or unnecessary personal data in free text via UX guidance and retention controls.
- Record every state/assignment/severity/disposition/approval/evidence-link change in append-only audit history with actor, role, UTC timestamp, before/after, reason, source IP where policy permits, and correlation ID.
- Operational logs use opaque identifiers and aggregate metrics; redact PII, bank details, invoice contents, payment references, and signed links.

## 8. Related documents

- [Discrepancy Taxonomy](./discrepancy-taxonomy.md)
- [Investigation Workflow](./investigation-workflow.md)
- [UERE Architecture](./reconciliation-engine-architecture.md)
- [Reconciliation Rules](./reconciliation-rules.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)

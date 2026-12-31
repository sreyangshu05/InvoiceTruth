# InvoiceTruth Entity Resolution & Matching Engine Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-012 - Entity Resolution & Matching Engine Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

Provide explainable, tenant-scoped entity resolution and record matching as two cooperating domain capabilities:

1. **Entity Resolution** identifies whether supplier/customer evidence refers to a canonical tenant-owned business partner and manages confirmed aliases.
2. **Reconciliation matching** identifies candidate relationships among invoices, purchase orders, delivery evidence, payment records, bank transactions, and duplicate documents.

Both use deterministic candidate generation, exact/normalized identifiers, corroborating evidence, typed conflict rules, and a versioned confidence scorecard. Fuzzy name similarity ranks candidates but is never sufficient by itself to link identities or merge business records. Ambiguous/high-impact outcomes require an authorized human decision.

The capability runs within the existing modular monolith and PostgreSQL data boundaries. It does not require a separate graph database or a black-box LLM matching authority. Exact thresholds and display policy remain subject to `FR-INT-02`, `D-08`, `D-09`, and `OQ-03`.

## 2. Definition and match types

**Entity resolution** is the process of determining whether two or more tenant-scoped records, names, aliases, identifiers, or references represent the same real-world party or business record, while preserving source records and the evidence supporting that determination.

These are distinct outcomes:

- **Candidate generation:** identify a bounded set of plausible pairs; no decision has been made.
- **Record link:** create a typed relationship between records, such as invoice-to-PO or bank-row-to-payment.
- **Entity association:** associate a source record with one canonical Supplier/Customer entity.
- **Duplicate classification:** flag records that may represent the same document/transaction and route for a disposition.
- **Entity merge:** administratively consolidate two canonical entity records. This is a separate, consequential action and is never automatic, even at a high score.
- **Reconciliation:** evaluate business rules, amounts, quantities, evidence completeness, discrepancies, approvals, and settlement. A matching candidate alone is not reconciliation.

### Entity and record types in scope

| Match domain | Example source records | Canonical target / outcome |
|---|---|---|
| Supplier identity | Invoice supplier name/tax ID, purchase-order supplier, bank narration, UPI VPA, supplier statement | Tenant Supplier business-partner role and confirmed alias |
| Customer identity | Customer invoice, customer PO, payment counterparty, tax ID, customer alias | Tenant Customer business-partner role and confirmed alias |
| Invoice/document | Supplier/customer invoice, credit/debit note, receipt, image/PDF uploads | Existing invoice/document or semantic-duplicate candidate |
| Purchase order | PO reference in invoice/delivery evidence, imported PO, PO revision | Specific PO and revision, with typed invoice/delivery links |
| Delivery evidence | GRN, goods receipt, delivery challan, POD, return | PO/delivery/receipt and relevant line/quantity relationships |
| Payment/reference | Payment, bank transaction, UTR/UPI/ACH/wire/cheque reference, payment screenshot | Payment/reference/bank-row candidate; not an allocation by itself |

Supplier and customer are roles, not universal global identities. All candidate comparisons are scoped to one authorized tenant and, where access/policy requires, one business entity.

## 3. Component boundaries and ownership

| Capability | Owner | Data owned | Interface/result |
|---|---|---|---|
| Supplier/customer identity resolution | Entity Resolution module | Confirmed aliases, identifier normalization profile, identity candidates/results, confirmation/rejection history | `resolvePartyEvidence(...)` returns ranked tenant-scoped candidates and evidence; `confirmAlias(...)` requires authorized confirmation |
| Invoice/PO/delivery/payment record matching | Reconciliation module | Typed `ReconciliationCandidate`, match evidence/score, versioned `MatchingDecision`, discrepancies and resolution state | Candidate-generation and scoring commands consume module-owned records through public interfaces |
| Exact file/hash duplicate intake | Document Management | Source hash and duplicate upload attempt | Enforce `BR-03` exact active-document duplicate rule during ingestion |
| Semantic invoice/payment duplicate detection | Reconciliation / Duplicate Detection capability | Typed duplicate candidate, comparison evidence, human disposition | `FR-INT-04` alert; blocks Ready to Pay until confirmed `Void Duplicate`, `Not a Duplicate`, or recurring/legitimate disposition |
| Canonical supplier/customer records | Organization / Supplier modules | Business partner, tax identifiers, bank/UPI identifiers, addresses, roles | Entity Resolution receives only authorized read interfaces; it cannot edit another module's internal tables |
| Audit and review workflow | Audit / Workflow modules | Actor, state transition, reason, approvals, immutable event history | Every confirmation, rejection, alias creation, merge, override, and replay has attributable audit history |

The shared matching library owns normalization primitives, score explanation types, and candidate-rule contracts, not cross-module data. Reconciliation may consume a confirmed entity result via a public interface/event; it does not query alias tables directly. Entity Resolution does not own invoices, payment allocations, reconciliation outcomes, or financial adjustments. Use typed candidate records and real foreign keys; do not store arbitrary `(entity_type, entity_id)` pairs without a validated domain reference.

## 4. Matching pipeline

1. **Authorize and scope:** derive tenant and business-entity scope from trusted server context. Check entity type, source access, lifecycle state, currency, and allowed relationship before candidate generation.
2. **Normalize evidence:** retain immutable raw values; derive versioned normalized keys without replacing source values. Record locale, script, normalization profile/version, and source provenance.
3. **Generate candidates:** query exact identifiers and scoped indexes first, then use bounded normalized/fuzzy retrieval within the same tenant/type/time/entity scope. Never perform global/cross-tenant similarity search.
4. **Apply hard constraints:** discard or veto impossible/conflicting pairs (wrong tenant, incompatible entity type, contradictory validated identifiers, prohibited currency/role/scope).
5. **Score evidence:** produce match-type-specific component scores and reason codes. Missing data is unknown, not agreement.
6. **Route by score and ambiguity:** auto-link only for approved match types that satisfy hard guards, calibrated threshold, uniqueness, and top-candidate separation; otherwise suggest or require manual selection.
7. **Persist decision:** store input version references, normalized values, evidence, score/configuration versions, result, actor/automation, and supersession link.
8. **Apply domain action:** only the owning module creates/changes a typed relationship. Consequential entity merges, invoice voids, payment allocations, approvals, and settlements require their own authorized workflows and audit events.
9. **Evaluate and improve:** compare outcomes against adjudicated datasets, monitor false positives and correction rates, and promote new rules/models only through versioned validation and rollout.

## 5. Candidate generation and data structures

Candidate generation is an indexing/ranking step, not a match decision:

- Exact block keys: tenant + entity type + jurisdiction + validated tax ID; tenant + supplier/customer + normalized invoice number; tenant + PO reference/revision; tenant + payment rail + UTR/transaction reference; tenant + bank account/source transaction identity.
- Normalized block keys: confirmed alias, normalized legal/trading name tokens, phone/address tokens where lawfully collected, UPI VPA, product/SKU identifiers, and document text/reference tokens.
- Constrained secondary blocks: compatible currency, amount bands calculated with exact decimal values, relevant date windows, PO status/revision, line item/product overlap, and bank account/statement scope.
- Fuzzy retrieval: token/trigram or edit-distance search over a bounded same-tenant candidate pool. Apply a candidate cap and deterministic sort/tie-break so repeated runs with the same input/config produce the same order.
- Preserve multiple candidates; never make the top-ranked result appear certain just because it is ranked first.

Use PostgreSQL B-tree indexes for exact scoped keys and supported text/trigram indexes only after the benchmark confirms query performance. Start without a separate graph/search service. Maintain tenant-leading indexes and validate all returned records again in the domain service before exposing or linking them.

## 6. Matching modes and safety

| Mode | Purpose | Allowed outcome |
|---|---|---|
| Exact | Same value under a documented, lossless canonical form (e.g. validated tax ID, exact UTR, exact scoped PO reference) | Strong evidence; may qualify for an eligible auto-link when unique and unconflicted. It does not authorize an entity merge or financial settlement. |
| Normalized | Compare derived values after versioned case/Unicode/whitespace and domain-specific normalization | Candidate evidence; requires context and corroboration. Raw source remains intact. |
| Fuzzy | Estimate similarity for names, narrations, invoice numbers, line descriptions, or image/document metadata | Candidate generation/ranking only; never sole proof for an automatic identity link or merge. |
| Composite | Combine independent identifiers, names, amount/date/currency/reference and relationship-specific facts | Primary matching decision path, with hard vetoes, confidence calibration, and evidence explanation. |

Name similarity is not independent evidence when the same name string is repeated in multiple fields or derived from the same document. Avoid double-counting correlated signals. Exact identifiers also require type, tenant, jurisdiction, lifecycle, and conflict checks.

## 7. Confidence and review routing

Each match type has a versioned scorecard. It returns a raw evidence score and, only after calibration, a confidence on `[0,1]` (rendered as `0-100%` if the approved UI model uses percentages). The result includes positive contributions, missing evidence, contradictions, rule/model version, and calibration dataset version.

Use the proposed routing bands from `FR-INT-02`:

- **At least 0.95:** eligible for automatic record/entity association only when all match-type-specific hard guards pass, the top candidate is unique and sufficiently separated, and that action is approved for the type.
- **0.60 to below 0.95:** show ranked suggestions and evidence; require authorized user confirmation.
- **Below 0.60:** do not suggest an automatic link; provide manual search/selection or `unmatched`.

These are proposed requirements, not a final global policy. `D-08` (score display) and `D-09` (95% versus full human confirmation) remain open; `OQ-03` also asks whether thresholds vary per organization or supplier. Thresholds must be configurable by match type and tenant policy, within centrally approved safety bounds.

No score permits an automatic **entity merge**. A merge always requires explicit authorized review, a reason, a conflict-resolution preview, and an append-only redirect/alias history. Semantic duplicate candidates block `Ready to Pay` until a human chooses a disposition, even if the score exceeds 0.95.

## 8. Provenance, reproducibility, and history

Every candidate evaluation/decision retains:

- Tenant and authorized business-entity scope; typed source record IDs and immutable source/document/extraction versions.
- Raw evidence references and normalized values used, with source region/row/column/narration span and provenance.
- Candidate-generation rule/version; normalization locale/profile/version; matching rule/scorecard version; feature values and missingness; raw score, calibrated confidence, calibration version, and reason-code contributions.
- Evaluation timestamp, correlation/run ID, outcome/status, actor or automated policy, user confirmation/rejection/override reason, and idempotency key.
- Superseded/related candidate and decision IDs. Prior decisions are immutable; changed evidence/policy creates a new run/decision rather than editing history.

Persist sensitive identifiers and score evidence in tenant-authorized stores, not plain operational logs. Logs/metrics use opaque IDs and aggregated features only. A replay uses the same pinned config for reproducibility; an intentional new policy/model version creates a distinct evaluation.

## 9. Related documents

- [Matching Rules](./matching-rules.md)
- [Matching Confidence Model](./matching-confidence-model.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

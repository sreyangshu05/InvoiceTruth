# InvoiceTruth Matching Rules

**Phase:** 01 - System Architecture  
**Prompt:** P01-012 - Entity Resolution & Matching Engine Architecture  
**Status:** Proposed rules for review  
**Date:** 2026-11-30

## 1. Global safety rules

1. Every candidate comparison is scoped to an authorized tenant and, where configured, business entity. Cross-tenant candidates are never generated or disclosed.
2. Check entity type, relationship direction, lifecycle state, currency, and other hard constraints before scoring. A contradiction is not cancelled by a high name score.
3. Preserve source values exactly. Normalization produces secondary, versioned search keys and never overwrites source evidence or silently removes leading zeroes.
4. A fuzzy name, invoice-number, narration, or description score alone can never automatically link identities or merge records.
5. Entity association, typed record linkage, duplicate detection, financial reconciliation, payment allocation, approval, and entity merge are distinct actions with separate authorization and audit.
6. An unresolved semantic duplicate blocks `Ready to Pay`; retain both records until an authorized user resolves the candidate.
7. Score contributions must be explainable, reproducible, and stored with the matching rule/configuration version. Missing evidence is unknown, not a positive match.

## 2. Exact and normalized comparisons

### Exact matching

Treat a value as exact only after the field type and safe canonicalization are known:

- **Tax identifiers:** exact within tenant, country/jurisdiction, identifier type, and entity role. Validate syntax and source/verification state. Syntax validity alone does not establish government registry validity. A conflicting validated tax ID is a hard veto.
- **UTR, ACH/wire/cheque, payment gateway references:** exact within payment rail, tenant, account/source scope, and reference type. Preserve leading zeroes and raw narration.
- **UPI VPA, bank account/IFSC or other partner identifiers:** exact only under documented case/format rules and access protections; these remain sensitive identifiers. Never treat a partial/truncated value as exact.
- **Invoice and credit/debit note numbers:** exact only within the relevant tenant and supplier/customer scope. Numbers are not globally unique.
- **Purchase order number/revision:** exact within tenant, supplier/customer relationship, and PO revision history.
- **Amounts and dates:** exact comparison is supporting evidence only and requires same currency and compatible date semantics; it does not identify a party by itself.
- **File hashes:** exact SHA-256 duplicate detection is a separate document-ingestion rule (`BR-03`), limited to active documents in the same entity scope. Do not expose cross-tenant hash matches.

### Normalized matching

Create separate normalized keys using versioned, locale-aware rules:

- Unicode normalization, case folding, whitespace collapse, and carefully defined punctuation treatment.
- Secondary transliteration keys where useful for supported scripts; never translate a business name as a canonical identity.
- Domain-specific formats for tax IDs, UPI VPAs, bank references, invoice numbers, and addresses.
- Legal suffixes (e.g. Ltd, LLC, Pvt Ltd) may be a low-weight comparison feature but are not removed from the preserved legal name or treated as proof of identity.
- Avoid stripping meaningful digits, branch/region codes, leading zeroes, invoice prefixes, or punctuation where they distinguish identifiers.

Each normalized value records its profile/version and references the original raw value. A normalization-profile change causes a new evaluation, not a silent rewrite of old evidence.

## 3. Supplier and customer identity rules

| Evidence | Supplier identity | Customer identity | Rule |
|---|---|---|---|
| Validated tax ID | Strongest stable signal | Strongest stable signal | Exact unique tenant-scoped ID can meet the `>=95%` confidence requirement if there are no contradictory identifiers and no multiple canonical candidates. It may support an association, never an automatic merge. |
| Confirmed alias | Strong | Strong | Exact match to an alias previously confirmed by an authorized user is strong evidence; retain who confirmed it and from which source. |
| UPI VPA / bank identifier | Strong when complete and verified | Strong when complete and verified | Apply identifier type and tenant scope; partial/truncated narration values are weak. Respect sensitive-field visibility. |
| Legal/trading name | Useful corroboration | Useful corroboration | Exact/normalized/fuzzy name is not enough by itself for automatic identity association. Similar names can identify unrelated parties. |
| Address, phone, email, external system ID | Supporting | Supporting | Require scope and provenance; shared accountants, branches, agents, or group addresses can create collisions. |
| Transaction context | PO, invoice, bank narration, payment terms | Customer PO, invoice, remittance, payment | Context supports a party candidate but does not mutate canonical identity or financial state. |

### Auto-association eligibility

An automatic association to a canonical Supplier/Customer is permitted only when:

- The candidate is in the caller's tenant/entity scope and has the correct role.
- A unique, sufficiently strong identifier (for example a validated exact tax identifier or previously confirmed exact alias) is present, or a separately evaluated, calibrated composite rule for that type is approved.
- No conflicting validated identifier, role, legal-name, jurisdiction, or other hard contradiction exists.
- The calibrated confidence threshold and top-candidate margin rule are met; no other candidate is materially ambiguous.
- The identity association itself does not merge or delete canonical records.

Fuzzy-name-only outcomes are suggestions for a reviewer. Creating a new supplier/customer with an identifier already associated to another in-scope entity requires review and conflict resolution, not silent duplication or merge.

## 4. Invoice and semantic duplicate rules

Separate the identity of an invoice record from duplicate suspicion:

- **Invoice-to-counterparty association:** use supplier/customer identity evidence first. An extracted invoice number alone does not establish which supplier issued it.
- **Invoice-to-invoice duplicate candidate:** combine same tenant/entity and supplier/customer candidate, exact/normalized/similar source number, compatible document kind, currency, amount, invoice date, line-item overlap, source hash, and channel provenance.
- Follow `FR-INT-04`'s semantic duplicate window (date within `±14 days`) together with entity, amount, invoice-number similarity, and line overlap. The window is a candidate-generation feature, not a rule that makes every recurring monthly invoice a duplicate.
- Same supplier and amount with a different month/date/number is a recurring-payment candidate, not an automatic duplicate. Offer the explicit `Mark Recurring / Legitimate` disposition required by the PRD.
- Exact source-file SHA-256 dedupe is handled separately during ingestion. Cross-channel near-duplicates (PDF/photo, resend, revised bill) create a side-by-side review candidate.
- A revised invoice, credit note, or debit note is not automatically a duplicate; compare document kind, source number, issuer, revision/date, and explicit adjustment relationships.
- Never auto-void, erase, or merge invoice records. A suspected duplicate blocks `Ready to Pay` until an authorized user chooses `Void Duplicate`, `Not a Duplicate`, or another audited disposition.

### Candidate evidence for invoice links/duplicates

Positive evidence can include canonical supplier/customer association, exact or similar invoice number, exact currency, exact/near amount under a bounded rule, date proximity, tax identifier, PO reference, line/SKU overlap, and exact file hash. Conflicts include different verified supplier tax IDs, incompatible currency, unrelated invoice types, contradictory total, or a clearly different period/number sequence. Amount/date similarity is never sufficient alone.

## 5. Purchase order matching

- Resolve an explicit extracted PO reference to a tenant- and supplier-scoped PO plus exact revision. Preserve amended PO versions; never link to the latest revision merely because it is current.
- When a reference is missing or noisy, generate candidates from the resolved supplier, open/eligible PO status, order/delivery/invoice dates, currency, product/SKU, normalized description, and line quantity/price context.
- Score each invoice line against eligible PO lines using stable item identifiers first, then unit/UOM compatibility and description similarity. A description-only match remains a suggestion.
- Support blanket/standing POs, multiple deliveries/invoices, partial fulfillment, and many-to-many evidence links. Do not require a one-document-to-one-PO assumption.
- Matching identifies candidate relationships; the Procurement/Reconciliation rules separately determine price/quantity variance, tolerances, missing proof, or discrepancy status. Never interpret a candidate link as proof that the PO was approved or fulfilled.

## 6. Delivery record matching

- Match a GRN, delivery challan, or POD to a PO/invoice using explicit PO/delivery/receipt references, supplier/customer, date, location where available, and item/quantity context.
- Treat exact document references and confirmed entity identity as stronger than fuzzy descriptions or handwritten text. Preserve recognized raw values and source page/region.
- Compare accepted quantities and units in the owning Delivery/Reconciliation domain. A photo or candidate link is not proof of physical delivery, acceptance, or condition.
- Allow one PO to have multiple delivery/receipt records and partial quantities; retain separate document/evidence links and source records.
- Missing, conflicting, or low-quality delivery evidence remains `missing proof`/`needs review`; never auto-create a receipt or assert delivery from OCR alone.

## 7. Payment and reference matching

- Normalize reference by rail/type (UPI, UTR, IMPS/NEFT/RTGS, ACH/wire, cheque, gateway) and preserve exact raw narration/reference.
- Candidate generation uses exact reference, tenant/account scope, payment direction, counterparty candidate, currency, amount, date/value date, and invoice remittance context.
- Exact complete UTR/transaction ID in the correct account/rail scope is strong evidence. Truncated UTR, partial VPA, common narration words, or amount-only matches are weak and require corroboration.
- Support partial/combined payment and one-to-many/many-to-one references. Matching a bank row to a payment or invoice is not itself a `PaymentAllocation`; the Payment module validates balance, currency, allocation idempotency, and approval.
- Preserve bank rows on duplicate/overlap detection. Import fingerprint dedupe is separate from semantic payment-to-invoice matching.
- Do not use bank account/UPI evidence as a reason to reveal payment identifiers to a role that cannot view them. Keep masked display and access policy at the owning module.

## 8. Hard conflicts and abstention

The scorer must abstain or force review when any of these apply:

- Tenant mismatch, unauthorized business-entity scope, incompatible record type/role, invalid lifecycle, or missing required source access.
- Different validated tax IDs for a purported same-party association.
- Multiple canonical entities share the apparent identifier or a value is known to be shared/ambiguous.
- Incompatible currency or payment direction; impossible or contradictory dates; unresolved PO revision; amount/quantity conflict beyond domain tolerance.
- Candidate scores are close, the evidence is only fuzzy/name-based, the input locale/script is unsupported, the source is low quality, or one required feature is unavailable.
- A duplicate candidate would require voiding/merging, payment allocation, approval, or settlement.

`No match`, `ambiguous`, `conflicting`, and `needs more evidence` are valid outputs; the engine must not force a winner.

## 9. Human decisions and alias learning

- Reviewers see candidate alternatives side-by-side with source evidence, normalized values, score components, missing evidence, and conflicts.
- They may confirm, reject, choose another candidate, enter a manual link, mark a recurring record legitimate, or flag insufficient evidence. Record actor, role, timestamp, reason, and before/after IDs.
- A confirmed alias is tenant/entity- and entity-type-scoped; store the observed raw variant, normalized form/profile, confirmation actor/source, and active/revoked state. Do not auto-learn an alias from an unreviewed fuzzy match.
- Correcting an alias or merge creates a new history record. A canonical entity merge requires an explicit privileged workflow, conflict preview, audit event, and stable redirect/tombstone preserving all prior entity IDs and record history.
- Feedback may be evaluated for future rule/model improvements, but no online learning may silently change production match behavior. New rule/model versions are shadow-tested and approved before rollout.

## 10. Related documents

- [Entity Resolution & Matching Engine Architecture](./entity-resolution-architecture.md)
- [Matching Confidence Model](./matching-confidence-model.md)
- [Entity Catalogue](./entity-catalogue.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Financial Data Model](./financial-data-model.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

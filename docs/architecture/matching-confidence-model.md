# InvoiceTruth Matching Confidence Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-012 - Entity Resolution & Matching Engine Architecture  
**Status:** Proposed model for review  
**Date:** 2026-11-30

## 1. Purpose and non-goals

The confidence model ranks and routes plausible, tenant-scoped candidate relationships. It makes the evidence and uncertainty inspectable; it does not replace hard business constraints, human authorization, deterministic financial calculations, or reconciliation state.

The model must distinguish:

- **OCR confidence:** certainty in recognizing source text, produced by the OCR engine.
- **Field-extraction confidence:** certainty that a recognized value was mapped/normalized into a particular invoice, party, amount, or reference field.
- **Entity-match confidence:** certainty that supplier/customer evidence identifies one canonical party.
- **Record-match confidence:** certainty that two typed business records (invoice-PO, delivery-PO, payment-invoice, duplicate candidate) refer to a relevant relationship.
- **Reconciliation status:** categorical outcome such as candidate, matched, discrepant, resolved, reconciled, or ready-to-pay. It is not a confidence score.

Never copy one score into another category. A high OCR score does not prove a field was mapped correctly; a high extracted supplier-name score does not prove the name maps to a canonical supplier; a strong entity match does not prove the invoice matches a PO; a reconciled status is not a probability.

## 2. Score contract

Each typed candidate evaluation returns:

| Output | Definition |
|---|---|
| `matchType` | Versioned type such as `supplier_identity`, `customer_identity`, `invoice_duplicate`, `invoice_to_po`, `delivery_to_po`, or `payment_to_invoice`. |
| `candidateId` and typed references | Tenant-scoped source and candidate IDs with valid domain relationships. |
| `rawScore` | Deterministic ranking score from the versioned feature scorecard, before calibration. |
| `confidence` | Calibrated probability-like value in `[0,1]` only when calibration is validated for this match type/population; otherwise null plus an uncalibrated ranking band. |
| `scoreBand` | `auto_eligible`, `suggest`, `manual`, `ambiguous`, `conflict`, or `no_candidate`; eligibility still depends on hard guards. |
| `positiveEvidence[]` | Feature, normalized comparison, contribution, source reference, and explanation. |
| `missingEvidence[]` | Expected but unavailable evidence; never treated as a match. |
| `conflicts[]` | Contradictory/invalidating evidence and veto state. |
| `margin` | Difference between the top candidate and next viable candidate under the same model. |
| `provenance` | Candidate rule, normalization, scorecard, calibration, source versions, evaluation timestamp, and actor/system run. |

Internally store a calibrated value in `[0,1]` and expose `0-100%` only where the product's selected display model requires it (`D-08`). Do not call a raw weighted rank a probability.

## 3. Evidence features

Features are grouped so correlated observations are not counted as independent evidence. Each match type selects a feature profile; not every feature applies to every match.

### Positive evidence families

1. **Stable identifiers:** validated exact tax identifier, confirmed alias, full UTR/transaction reference, UPI VPA, external system ID, exact scoped invoice/PO number.
2. **Party identity:** legal/trading name exact or normalized, locale/script-aware token similarity, address/contact corroboration, known supplier/customer role.
3. **Document reference:** invoice/PO/delivery number and revision, explicit reference links, credit/debit relationship.
4. **Financial context:** exact currency, exact or near exact amount under a type-specific rule, date proximity, payment direction, outstanding/partial amount.
5. **Line/detail context:** SKU/item ID, unit/UOM, line description similarity, quantities, unit prices, tax and line overlap.
6. **Operational/source context:** same authorized business entity, account/source, import batch, approved channel, stable external record key, provenance quality.

### Contradictory or uncertainty features

- Conflicting validated tax IDs or incompatible entity roles.
- Currency/direction conflict; amount/quantity beyond allowed domain tolerance.
- Different invoice/PO revision or incompatible date/period.
- Shared or low-quality identifier, truncated narration, ambiguous name, unsupported script, missing field, poor image/OCR evidence, or close competing candidate.

Some conflicts are hard vetoes, not a small score deduction. A hard veto cannot be outweighed by any number of fuzzy similarities.

## 4. Score construction and calibration

For each `matchType`, use a deterministic, versioned scorecard initially:

```text
rawScore = clamp01(
    sum(weight_i * evidence_i)
    - sum(penalty_j * conflict_j)
)
confidence = calibrator(matchType, rawScore, feature profile, calibration version)
```

`evidence_i` and `conflict_j` have documented definitions and source links. Weights/penalties are learned from adjudicated examples or explicitly approved rule values; they are not guessed in this architecture document. Missing evidence is represented as missing, not as a negative or positive comparison. Correlated features (for example, invoice number and normalized invoice number) must be grouped or de-duplicated to avoid double counting.

Hard constraints run before and after score calculation. Candidate uniqueness, score margin, match type, permitted action, source lifecycle, tenant scope, and policy may still block an otherwise high score. Calibration is match-type-specific and, where needed, segmented by jurisdiction, language/script, source channel, or document quality. Scores without adequate representative calibration can rank suggestions but cannot trigger automated links.

For reproducibility, persist raw feature values/availability, score contributions, raw score, calibrated confidence, calibration/model/version, normalization profile, input record versions, evaluation time, and decision. Re-evaluating the same immutable inputs under the same pinned versions must return the same candidate ordering and score, subject only to documented nondeterministic provider behavior captured in provenance.

## 5. Thresholds and allowed actions

The following ranges implement the proposed `FR-INT-02` routing guidance. `D-08` and `D-09` remain open, so the production display/default must be approved and the threshold is configurable per match type/tenant within safe platform limits.

| Calibrated confidence | Routing | Permitted action |
|---:|---|---|
| `>= 0.95` | High-confidence / potentially automatic | Auto-associate or auto-link only for an explicitly approved match type, after all hard guards, unique-candidate and margin checks pass. Never entity-merge, void a duplicate, allocate payment, approve payment, or settle solely from this score. |
| `0.60 - < 0.95` | Suggested candidate | Present ranked candidates, positive/negative evidence, and conflicts; require authorized human confirmation. |
| `< 0.60` | Manual search / unresolved | Do not auto-link; return `unmatched`/`manual` and allow manual search. |
| Missing or uncalibrated | Not eligible for automation | May rank candidates as uncalibrated suggestions only if policy permits; require review. |

For exact validated tax-ID matching, `FR-INT-01` requires confidence of at least 95%. Conflicts, collisions, or multiple canonical entities still force review. Entity merges always require explicit approval, independent of confidence. `FR-INT-04` semantic duplicate detection always blocks `Ready to Pay` until a human selects an audited disposition. The `BR-06` reconciliation gate also requires extraction, entity, and transaction-match confidence thresholds plus zero blocking discrepancies; `D-09` resolves whether the initial default is 95% or full human confirmation.

## 6. Ambiguity and candidate margin

A confidence threshold is not enough when several candidates are similar. Return `ambiguous` and require review when:

- More than one candidate satisfies hard evidence with close scores.
- Top score minus second-best score is below a match-type-specific `minimum_margin` calibrated on the same validation corpus.
- A shared identifier maps to multiple canonical records, or evidence is insufficient to disambiguate branches/related businesses.
- An otherwise high-ranked candidate has a material conflict or depends only on fuzzy similarity.

No universal numeric margin is prescribed before labeled corpus evaluation. Record the margin, candidate set/order, and reason so reviewers can understand why the engine abstained.

## 7. Human review and feedback

The review surface presents:

- Source document/bank row/PO/delivery record and exact highlighted evidence.
- Candidate identity/record, match type, calibrated confidence or uncalibrated rank, score band, and top-candidate margin.
- Positive evidence, missing fields, normalization applied, contradictions, and rule/model versions.
- Actions to confirm, reject, choose another candidate, mark recurring/legitimate, or report insufficient evidence.

Every decision records actor membership/role, tenant/entity scope, UTC time, prior and selected candidate, decision reason, evidence versions, score snapshot, and optimistic concurrency version. Corrections/overrides create a new decision version and leave prior choices visible. User-confirmed aliases are promoted only through the entity registry command and remain attributable; a rejected candidate must not reappear as an automatic match without a new rule/version or changed evidence.

Feedback is a labeled example only after authorized review and may enter a curated evaluation/training set subject to privacy and retention policy. Do not silently online-train or alter production weights based on an unreviewed click.

## 8. Evaluation datasets and metrics

### Dataset design

Build separate labeled sets for supplier identity, customer identity, invoice duplicates, invoice-to-PO, delivery-to-PO/invoice, payment-reference-to-payment/invoice, and entity merge proposals. Each pair is adjudicated as `match`, `non_match`, or `ambiguous`, with evidence and reason codes. Include:

- Same/similar legal and trading names, abbreviations, legal suffixes, transliterations, multilingual scripts, shared addresses, branches, parent/subsidiary suppliers, and conflicting tax identifiers.
- Exact/near invoice numbers, repeated monthly retainers with equal amounts but different periods, revised invoices, credit/debit notes, PDF/photo cross-channel duplicates, exact file duplicates, and legitimate similar documents.
- PO revisions/blanket POs, partial deliveries, split invoices, same SKU with different descriptions, unit/UOM changes, and quantity/price differences.
- Exact/truncated/malformed UTR/UPI/ACH references, common bank narration, partial/combined payments, same amounts on different dates, currencies and directions, imported overlap rows.
- Missing/low-confidence extraction, handwritten/rotated images, source-specific formats, and intentionally ambiguous cases that must abstain.

Use lawfully collected, tenant-approved or safely de-identified examples; synthetic cases can supplement but not replace real distribution. Split train/calibration/test by tenant and party group (and by time where possible) to prevent the same supplier/alias or near-duplicate document leaking across partitions. Keep a locked holdout for release evaluation.

### Metrics and release gates

Measure by match type, locale/script, source channel, identifier availability, and quality bucket:

- Candidate recall at `k`, top-1 precision, top-k precision/recall, false positive and false negative rates.
- Auto-link precision and false-link rate at each candidate threshold; entity-merge false positive is prohibited by design because merge is never automatic.
- Confidence calibration (reliability curve, Brier score or equivalent), coverage versus review rate, top-candidate margin effectiveness, and abstention quality.
- Duplicate false alerts versus missed duplicates, recurring-invoice false positives, and percent of duplicates correctly resolved before Ready to Pay.
- Human confirmation/rejection, override, alias correction, time-to-resolution, and downstream reconciliation correction rates.
- Latency/cost per candidate set and per confirmed useful match; cross-tenant isolation and audit provenance tests.

Set numeric model-specific release targets from business risk and pilot data before enabling automation. A high candidate recall does not justify automatic actions if false-positive precision or calibration is inadequate. A threshold/model change requires a new version, holdout evaluation, shadow comparison, approval, and monitored staged rollout.

## 9. Related documents

- [Entity Resolution & Matching Engine Architecture](./entity-resolution-architecture.md)
- [Matching Rules](./matching-rules.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Entity Catalogue](./entity-catalogue.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

# InvoiceTruth Content Taxonomy

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-003 - Information Architecture  
**Status:** Proposed; stakeholder review pending  
**Date:** 2026-12-01

## 1. Purpose

This taxonomy names and groups user-visible InvoiceTruth content so navigation, search, filters, breadcrumbs and evidence links use consistent mental models. It is a presentation taxonomy over the documented product domains, not a replacement for the canonical domain model, API resources or authorization policy.

## 2. Top-level taxonomy

| Category | User-facing concept | Includes | Not the same as |
|---|---|---|---|
| Workspace | One authorized organization and its active business context | Organization identity, membership context, supported profile | A multi-entity accounting practice; deferred from V1 |
| Overview | Current operational state and next work | Reconciliation-health summaries, aging, actionable task links | A ledger, a balance sheet or a source of financial truth |
| Documents | Original files and their processing/review versions | Invoices, POs, delivery challans/photos, bank CSV/OFX, statements, credit-note evidence | Extracted records or proof that an event occurred |
| Purchasing | Supplier-side obligations and purchase evidence | Suppliers, POs, supplier invoices, line items and purchasing review | Payment execution or general-ledger posting |
| Deliveries | Recorded delivery and goods-receipt evidence | Delivery observations, challans/POD, permitted receipt quantities, links to PO | Proof that a file upload alone means goods were physically received |
| Payments | Imported payment/bank evidence | Bank imports, normalized bank rows, payment references and allocations when authorized | Bank account balance, payment initiation or settlement certainty |
| Reconciliation | Comparisons and evidence relationships | Candidates, match decisions, linked records, allocations and reconciliation state | OCR verification, approval, physical delivery or cash settlement |
| Exceptions | Cases requiring investigation or a policy decision | Duplicates, quantity/price/tax differences, missing/conflicting evidence | Fraud findings or proof of malicious intent |
| Tasks and approvals | Work assigned to an actor and authorized decisions | Review tasks, approval requests, decisions, reasons, SoD and history | The underlying exception/evidence record itself |
| Reports and audit | Summarized authorized views and immutable activity | Core reports, audit events, export jobs and evidence packages | An editable source record or a replacement for source evidence |
| Settings | Organization and membership configuration | Profile, members, role assignments, supported preferences and enabled integrations | User's own profile/session or platform staff controls |
| Notifications | User-facing awareness of work/status | Durable task notifications and relevant processing outcomes | Business audit event or authorization grant |

## 3. Core business content types

### 3.1 Evidence and records

| Canonical display term | Definition / use | Common entry point | Key relationships |
|---|---|---|---|
| Document | Immutable original binary plus attributed derived/metadata versions | Documents, upload, global search | May contain extraction; may support one or more business records |
| Extraction | Machine-read or human-corrected structured interpretation of a document version | Document detail/review | Has confidence/provenance and links to source locations |
| Supplier | Business party supplying goods/services to the organization | Purchasing / Suppliers | Owns supplier identifiers/aliases and links to POs/invoices/payments |
| Purchase order (PO) | Buyer's authorization/record of requested items and terms | Purchasing / POs | May relate to supplier, delivery evidence and invoices |
| Supplier invoice | Supplier's request/record of amount billed | Purchasing / Invoices; Documents | Links to source document, PO, delivery evidence, payment and discrepancies |
| Delivery evidence | Document or observation supporting a reported delivery | Deliveries; Documents | May reference PO/invoice; is distinct from a goods receipt |
| Goods receipt | Recorded quantity accepted/received by an authorized actor | Delivery detail | Separate recorded event; does not by itself prove supplier invoice was paid |
| Bank transaction | Imported source row describing a bank-side debit/credit | Payments / Bank imports | Immutable source row; may generate a payment event or reconciliation candidate |
| Payment | Normalized record of a payment event/reference | Payments / Reconciliation | May be allocated to invoice(s) only through an authorized action |
| Credit note / adjustment | Supplier-issued or buyer-recorded adjustment related to an invoice | Purchasing / Documents | Separate evidence/financial adjustment; source and direction are explicit |
| Evidence link | Audited relationship between records/documents | Record detail / evidence chain | Describes what is linked; does not assert the real-world event is proven |

### 3.2 Work and decision content

| Content type | Definition | User-facing state that must remain distinct |
|---|---|---|
| Candidate | System-proposed relationship between records/evidence | Suggested, exact/probable, ambiguous or conflicting; not yet a user decision |
| Matching decision | Attributed decision to accept/reject/defer a candidate under policy | Decision recorded; does not automatically mean reconciliation verified or settled |
| Reconciliation | Versioned evaluation of relevant records/evidence | Exact, probable, partial, unmatched, conflicting, review-required or verified, as defined by domain policy |
| Discrepancy / exception | A categorized difference, gap or conflict requiring attention | Open, assigned, investigating, awaiting evidence, proposed resolution, approved/rejected/resolved/reopened |
| Workflow task | An authorized action assigned or available to a user | Ready, in progress, waiting, completed, cancelled/expired as applicable |
| Approval request | Request for an authorized human decision on a specific versioned target/action | Pending, approved, rejected, expired/withdrawn; decision is separate from execution |
| Audit event | Append-only record of a material action/state change | Actor, time, target, action and relevant versions; cannot be edited as ordinary content |
| Export job | Asynchronous request to package authorized records/evidence | Requested, queued, processing, ready, failed, expired/revoked; download reauthorizes access |
| Notification | User-facing pointer to a task or status | Read/unread/acknowledged presentation does not alter business state |

## 4. Status vocabulary and semantic separation

Use status labels from the owning domain and explain them in context. A combined record may show several independent statuses rather than one ambiguous “complete” badge.

| Status dimension | Example label | Answers | Must not be presented as |
|---|---|---|---|
| Intake/processing | Upload received / Processing / Needs review / Processing failed | What happened to the submitted file/job? | File verified or business record reconciled |
| Extraction | Extracted / Low confidence / Corrected / Missing field | What data was read or reviewed? | A confirmed supplier transaction |
| Evidence verification | Evidence recorded / Evidence reviewed / Evidence verified | What evidence was inspected under policy? | Universal proof of delivery or payment |
| Entity resolution | Suggested supplier / Confirmed supplier / Ambiguous | Which party may this record refer to? | Automatic entity merge |
| Matching | Candidate / Matched by rule / Decision recorded / Conflicting | What records are related according to evidence/rules? | Approved, delivered or settled |
| Delivery/receipt | Delivery evidence pending / Receipt recorded / Partial receipt | What delivery/receipt record exists? | Invoice paid |
| Approval | Approval requested / Pending / Approved / Rejected | Was a specific action approved under policy? | Action executed or payment settled |
| Reconciliation | Unmatched / Partial / Review required / Verified | How complete/consistent is the comparison? | Bank settlement or real-world certainty |
| Payment/allocation | Unallocated / Partially allocated / Allocated / Reversal recorded | How much imported payment value was applied? | Payment initiated by InvoiceTruth |
| Settlement | Pending / Partially settled / Settled / Unknown | What settlement evidence/status is recorded? | Delivery verification |
| Export | Queued / Ready / Failed / Expired / Revoked | Can the requested package be retrieved now? | Access entitlement that survives revocation |

Avoid a generic “Complete” state when users need to know which dimension completed. Use “Ready for review” rather than “Verified” when no verification policy has been satisfied.

## 5. Category, filter and label vocabulary

### Document categories

- Purchase order
- Supplier invoice
- Delivery challan / delivery photo
- Goods receipt
- Bank statement import
- Supplier statement
- Credit note / adjustment
- Other / unclassified

The category is a classification of submitted evidence, not proof that its contents are correct. Preserve “unclassified” and “needs review” rather than guessing.

### Exception categories

- Possible duplicate
- Quantity variance
- Price variance
- Tax variance
- Currency/reference mismatch (only where supported by V1 policy)
- Missing delivery evidence
- Partial evidence / partial amount (label according to actual V1 handling)
- Unmatched bank transaction
- Conflicting document information
- Other / needs categorization

Use neutral wording. Avoid labels such as “fraud,” “fraudster” or “theft” unless a separate, approved legal workflow makes such a finding.

### Common queue facets

Use only facets that the underlying query and permission model support:

- Status/state
- Exception or document category
- Supplier
- PO/invoice/reference
- Assigned to / unassigned
- Created or relevant date range
- Source channel/type
- Age/overdue bucket where a valid due-date policy exists
- Processing state

Do not expose financial facets or hidden record counts to a role that cannot read the underlying data.

## 6. Naming and content rules

- Prefer **Documents**, **Purchasing**, **Deliveries**, **Payments**, **Reconciliation**, **Exceptions**, **Tasks**, **Reports & Audit**, and **Settings** as consistent navigation labels.
- Use “supplier” for the V1 seller party; use “vendor” only where required by user language or an imported source field, with a consistent mapping.
- Use “delivery evidence” for uploaded proof and “goods receipt” for an authorized recorded acceptance; do not use them interchangeably.
- Use “bank transaction” for an imported statement row and “payment” for a normalized business record/event; preserve raw bank description as source data.
- Use “matched” only for the defined relationship state and show whether the match is proposed, automatic, user-confirmed or verified.
- Use “approval” only for a policy decision; use “execute/post/allocate” for the separate domain command where applicable.
- Preserve source terminology in quotations/preview where needed; normalize labels only in the application presentation and retain provenance.
- Make empty states explain what belongs in that area and provide one authorized next action.
- If an item is outside V1, explain availability only through roadmap/support content; do not mix it into live filters as a selectable feature.

## 7. Related documents

- [Information Architecture](./information-architecture.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [UX Research Synthesis](./ux-research.md)
- [Usability Strategy](./usability-strategy.md)
- [Financial Business Rules](../architecture/financial-business-rules.md)
- [Reconciliation State Machine](../architecture/reconciliation-state-machine.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)


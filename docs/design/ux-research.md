# InvoiceTruth UX Research Synthesis

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-002 - User-Centred UX Research & Usability Strategy  
**Status:** Desk-research synthesis; primary research pending  
**Date:** 2026-12-01

## 1. Purpose and evidence limits

This synthesis converts the documented personas and V1 scope into testable UX needs. It reviews all ten personas in [P00-010](../P00-010-User-Persona-Development.md), the V1 role/task scope in [P00-014](../P00-014-MVP-Definition-Feature-Prioritization.md), and the [InvoiceTruth PRD](../InvoiceTruth_PRD_v1.0.md), with the [frontend architecture](../architecture/frontend-architecture.md), [financial business rules](../architecture/financial-business-rules.md), and [UERE architecture](../architecture/reconciliation-engine-architecture.md) as product constraints.

**Evidence status:** P00-010 is marked draft and pending stakeholder review. Several personas are labeled research-supported based on secondary research; others are provisional hypotheses. No direct user interviews, usability sessions, or measured baseline tasks are provided in the source materials. The personas use fictional composite names. The observations below are therefore product hypotheses to validate, not claims about every real user.

P02-001 recommends the **Evidence-first Ledger** design direction. This document informs its interaction strategy; it does not change product scope, domain rules, roles, data access, or architecture.

## 2. Persona goals and usability needs

| Persona | Status in P00-010 | Main goal | Likely friction / design need | V1 design treatment |
|---|---|---|---|---|
| PER-01 Small retail owner | Research-supported (secondary evidence) | Quickly capture purchase/delivery evidence; catch duplicate or price variance before payout | Interruptions, mobile-first use, little accounting vocabulary, short review windows | Camera-first capture, clear progress, actionable exception summary, plain-language financial terms |
| PER-02 Wholesale owner | Research-supported (secondary evidence) | Know ordered, documented-delivered, invoiced and recorded-paid amounts; avoid full invoice for partial evidence | Bulk POs, multiple partial challans, credit notes arriving later, reliance on existing accounting tools | Cumulative evidence chain, explicit partial status, source links and familiar CSV/PDF fallback |
| PER-03 Manufacturing finance manager | Provisional hypothesis | Review control exceptions, enforce maker-checker approval and provide audit evidence | Dense multi-stage documents, policy/tolerance complexity, approver/maker conflict | Keyboard-capable exception table, policy explanation, immutable approval timeline and scoped export |
| PER-04 Restaurant operator | Provisional hypothesis | Capture frequent low-value delivery evidence with minimal interruption | No formal PO, wet/handwritten slips, busy shift, low tolerance for form entry | Record as an out-of-scope/validation case initially; test capture concept only, do not imply V1 supports every workflow |
| PER-05 E-commerce operator | Research-supported (secondary evidence) | Understand net marketplace/gateway settlements and verify vendor/3PL bills | High-volume deductions, returns, statement formats and blended AR/AP work | Mark as future-scope; do not make current V1 AP interface imply full marketplace/O2C reconciliation |
| PER-06 Procurement manager | Provisional hypothesis | Identify quantity/price deviations against negotiated PO terms before finance approval | Site context, blind receiving, missing proof and need to act without bank/GL data | Role-scoped variance context and source evidence; test scoped views while enforcing API field omission |
| PER-07 Accountant/bookkeeper | Research-supported (secondary evidence) | Review many documents and suggestions accurately; resolve exceptions and export clean records | Month-end throughput, multiple client contexts, fuzzy narrations, tax/rounding details, distrust of opaque automation | High-density queue, keyboard operation, source-to-field comparison, explainable candidates, undo/revision history |
| PER-08 Supplier / external counterparty | Provisional hypothesis | Understand a buyer's specific dispute and provide missing evidence without a paid account | No portal appetite, limited context, privacy boundaries | V1 internal user research only; external supplier portal is not assumed. Test a safe, self-contained message as a future concept |
| PER-09 Accounts receivable manager | Provisional hypothesis | Apply grouped customer cash and resolve deductions/POD disputes | Lump-sum payments, remittance ambiguity, AR and O2C requirements outside V1 | Keep out of V1 success criteria; test only as roadmap discovery |
| PER-10 Platform administrator | Provisional hypothesis | Provision/revoke access, understand integration failures, preserve audit history | Security-critical settings, role complexity, opaque sync errors | Test minimum V1 organization-admin tasks; distinguish customer admin from platform operations |

### Priority interpretation

V1 usability validation prioritizes PER-07 (daily bookkeeper), PER-01/PER-02 (owner/buyer), receiver/capture-only interactions, and minimum V1 administration/auditor access. PER-03 and PER-06 should be included for approval and procurement flows that are already in V1 scope. PER-04/PER-05/PER-08/PER-09 are roadmap or boundary-validation participants; do not let their hypothetical needs silently expand MVP.

## 3. Cross-cutting user goals and barriers

### User goals

- Get a document into the correct organization/entity and see that it was accepted.
- Understand which values came from the source, which were extracted or normalized, and what remains uncertain.
- Find the relevant PO, delivery evidence, invoice, bank row or credit note without manually searching unrelated material.
- Decide whether a record is merely a candidate, matched, reconciled, verified, approval-ready or settled.
- Correct an extraction without changing the original, losing prior decisions or introducing a financial posting.
- Route a discrepancy to the right authorized person with enough context to act.
- Export a complete, permission-appropriate evidence trail.

### Usability challenges and common errors to design against

| Risk / mistake | Why it is plausible | Prevention and recovery |
|---|---|---|
| Treating a matched candidate as proof of delivery or payment | Everyday language often uses “matched” as shorthand for “done” | Label the relationship and evidence class; show settlement and delivery as separate states; use contextual explanation |
| Accepting an OCR value despite a critical-field mismatch | Automation output can look authoritative, especially under time pressure | Keep source and extracted field adjacent; highlight disagreement and evidence location; require review according to configured policy |
| Missing sign, currency, decimal, tax basis or unit differences | Locale conventions and mixed formats are common across statements and invoices | Display currency/UOM and direction explicitly; align decimals; state incompatible or unsupported values as review-required |
| Overlooking a partial delivery or later credit note | Related records arrive at different times | Show cumulative ordered/delivered/invoiced/paid evidence separately and flag missing/partial context without implying physical receipt |
| Applying a payment or adjustment twice after retry | Network and provider retries are not visible to users | Show durable operation state and idempotent outcome; prevent duplicate actions; explain when an outcome is still being confirmed |
| Confusing statement debit/credit perspective | Supplier statements and bank statements can use different perspectives | State whose perspective is shown; preserve raw source labels; validate balance continuity and explain direction |
| Approving one's own work or changing a role accidentally | Familiarity with a single-user accounting workflow can conceal SoD constraints | Explain why action is unavailable; show maker/approver identities and current permission; offer a compliant next step |
| Uploading evidence to the wrong entity or re-uploading a duplicate | Fast mobile capture and multiple workspaces create context errors | Keep active entity visible; show destination before finalization; identify same-tenant duplicate candidates without leaking other tenants |
| Treating a discrepancy as fraud | Financial variance can be interpreted as intent | Use neutral labels such as “Possible duplicate” and “Evidence missing”; never assign malicious intent automatically |
| Losing work after a timeout or switching tenants | Users move quickly between queues and workspaces | Preserve safe drafts, show durable save/queue state, cancel tenant-specific requests and clear prior tenant data on switch |

## 4. Financial terminology barriers

Use the user's familiar words first, then introduce the formal term where necessary. Explain terms at the point of decision rather than requiring users to learn an accounting glossary before completing a task.

| Term / concept | Plain-language support | Avoid implying |
|---|---|---|
| Reconciliation | “Compare records and evidence to find what agrees or needs review.” | That all records are complete or cash is settled |
| Allocation | “Apply part or all of this payment to one or more invoices.” | That a bank transaction is automatically an approved allocation |
| Credit note / debit note | Explain who issued it, what it changes, and which original invoice it references | That “credit” always means cash received or “debit” always reduces payable |
| Goods receipt / delivery evidence | “Record of quantities accepted/received” versus “document submitted as delivery evidence,” based on the source | That an uploaded photo proves physical receipt |
| Tax / withholding / TDS | Show source amount, rate/basis where known, effective deduction and impact separately | That an unexplained short payment is an accepted deduction |
| Unapplied payment / advance | “Payment not yet linked to an invoice” | That the payment is lost or the invoice is settled |
| Variance / discrepancy | State exactly which values differ and by how much | Fraud, error certainty, or realized loss without evidence |
| Confidence | “How strongly this candidate/field is supported, and why” | A probability that can replace review, verification or business policy |
| Settled / overdue | Explain amount applied and outstanding balance, with date basis | That verification and reconciliation are complete |

Labels, helper text and examples must follow the approved tenant locale and currency policy. When a jurisdiction, currency, date convention or tax term is unresolved, preserve source values and avoid guessing.

## 5. Interaction pattern investigation

This is a pattern synthesis, not a usability benchmark of authenticated competitor products. Public references are recorded in the [P02-001 Design Reference Board](./design-reference-board.md); source requirements and existing business workflows remain the main evidence.

### Accounting and reconciliation patterns to validate

- A work queue with filters, stable references, explicit aging and batch-safe review supports month-end throughput better than a dashboard made only of large summary cards.
- Import flows need mapping preview, row-level errors, balance continuity and resumable progress before users can trust a bulk result.
- Comparable records should align by field/line, with amount direction, currency, dates and source reference visible; fuzzy narration candidates need reason codes and alternatives.
- A proposed match should be distinguishable from a confirmed link, an approved allocation, a verified evidence chain and a settled balance.
- Reversals/corrections should preserve history and communicate what changed rather than silently editing prior decisions.

### Document review patterns to validate

- Source and extracted fields should be visible together, with page/region/line provenance and keyboard-accessible navigation.
- Users need zoom/rotate/page navigation without losing the field they are reviewing.
- Field correction should preserve the original document, expose uncertainty or missing values, and provide explicit save/version confirmation.
- Low-confidence or conflicting critical fields should be reviewed before a consequential action; users must not be forced to accept or overwrite a machine suggestion.
- “Next item” review should preserve the queue position and provide a safe way to return to the source after saving.

### Reconciliation workspace patterns to validate

- Organize evidence by relationship and role: PO ↔ delivery/receipt ↔ invoice ↔ bank/payment, with each source independently accessible.
- Put exceptions and missing evidence before routine informational detail, but explain the routing rule and impact.
- Provide alternatives, conflicts, reason codes and “why suggested” evidence; do not present a single fuzzy candidate as certainty.
- Keep review decisions, payment allocations, approvals and source corrections as separate commands with distinct confirmations.
- Provide an authorized, read-only history view for auditing and investigation.

These patterns align with the UERE and financial-state definitions; prototype testing should determine their usability and not alter the underlying domain meanings.

## 6. Accessibility and inclusion needs

The PRD specifies WCAG 2.1 AA for core workflows; personas also identify large touch targets, high contrast, keyboard use, mobile camera capture, plain language and screen-reader access. Apply:

- Keyboard access to upload, queue filters, table navigation, document zoom, comparison fields, approval and export; visible focus and no keyboard traps.
- Semantic headings, labels, table headers, status announcements and accessible names for icon-only controls.
- Status conveyed by words and structure as well as color; sufficient contrast for text, icons, focus and control boundaries.
- Zoom/reflow without loss of primary actions; mobile capture targets with adequate size and spacing; do not rely on hover.
- Plain-language errors linked to the affected field/row, with safe recovery steps.
- Respect reduced motion and avoid time-limited tasks without extension or recovery.
- Keyboard and screen-reader testing of the actual source-document comparison and dense exception queue, not only marketing/onboarding pages.

Accessibility verification must include manual assistive-technology review; automated scans alone are insufficient.

## 7. Learnability and user assistance requirements

- Use progressive onboarding: first document, first reviewed extraction, first comparison, first resolved exception. Do not front-load configuration the user does not need for the next task.
- Use consistent labels and interaction behavior across list, detail, source viewer and approval views.
- Explain the difference between “suggested,” “confirmed,” “verified,” “approved” and “settled” with short, task-specific help.
- Provide contextual glossary/tooltips that can be opened by keyboard and screen reader; do not put critical instructions only in hover popovers.
- Offer empty-state next steps, import templates/sample data using synthetic documents, and a visible progress/processing explanation.
- Provide safe cancellation/retry for uploads and imports. Explain limits and rejection reasons before retry.
- Keep help examples synthetic and clearly illustrative; never include a real tenant's document, bank narration or identifier.
- Enable human support/report-a-problem routes with correlation IDs and sanitized details; do not ask users to email sensitive files to support by default.

## 8. Related documents

- [Usability Strategy](./usability-strategy.md)
- [Usability Test Scenarios](./usability-test-scenarios.md)
- [Design Direction](./design-direction.md)
- [Design Reference Board](./design-reference-board.md)
- [P00-010 User Persona Development](../P00-010-User-Persona-Development.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
- [Frontend Architecture](../architecture/frontend-architecture.md)
- [UERE Architecture](../architecture/reconciliation-engine-architecture.md)
- [Financial Business Rules](../architecture/financial-business-rules.md)


# InvoiceTruth Usability Test Scenarios

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-002 - User-Centred UX Research & Usability Strategy  
**Status:** Proposed formative scenarios; not yet tested  
**Date:** 2026-12-01

## 1. How to use these scenarios

These are moderated, task-based usability scenarios for prototype or staging environments. They assess comprehension and interaction, not accounting knowledge or real financial outcomes. Use synthetic organizations, suppliers, invoices, statements and amounts. Do not connect a participant's real bank/accounting account or process production documents.

Give the participant the **scenario** and **task**, not the success criteria or expected system state. Ask them to think aloud, but do not coach. Record time, completion, wrong turns, assistance, critical errors, state comprehension and recovery. The usability strategy defines recruiting, accessibility testing and severity.

## 2. Shared synthetic test setup

Use a fictional wholesale tenant and synthetic examples with distinct records:

- One purchase order for 100 units at an agreed unit price.
- One delivery record showing evidence for 60 units; a second delivery record is not yet received.
- An invoice billing 100 units at a higher price than the PO, with a source PDF page showing the printed quantity and price.
- One potential duplicate invoice received through a second channel.
- A bank CSV with an unmatched supplier debit and a separate transaction that can be linked to the invoice.
- One credit note document linked to the supplier/invoice.
- Roles for owner, bookkeeper, procurement, receiver, finance manager and time-bound read-only auditor.

All amounts/currency and locale should be configured consistently for the test. The facilitator checks that all participant-visible values are synthetic and that permission-specific views contain no forbidden fields.

## 3. Scenario A — First-time business owner

**Target participant:** Retail or wholesale owner unfamiliar with InvoiceTruth; preferably a participant who has not used the prototype.

**Context to read:** “Your bookkeeper asked you to review a supplier invoice before the next payment run. A delivery photo was submitted by store staff. You have a few minutes between other work.”

**Tasks:**

1. Find the document that needs your attention and identify why it has not moved to the next step.
2. Open the source invoice and determine whether the system's extracted supplier, invoice number, quantity and amount agree with the source.
3. Explain whether the delivery record proves that all billed goods were received.
4. Decide the next permitted action and describe what will happen if you take it.

**Observe:** Can they locate work without understanding accounting jargon? Do they confuse a linked document with proof of physical delivery, or a match with approval/payment? Can they explain the displayed variance and its source?

**Success criteria:**

- Finds the review item and its source without facilitator direction.
- Correctly identifies the price/quantity discrepancy and partial delivery evidence.
- States that the invoice is not thereby approved or settled.
- Selects a safe review/hold/escalation action rather than approving unsupported facts.
- Can identify how to return to the item after interruption.

**Critical failures:** Approves payment believing all goods were received; cannot distinguish source value from extracted value; sees unsupported “fraud” or delivery certainty.

## 4. Scenario B — Experienced accountant/bookkeeper

**Target participant:** Bookkeeper/accountant who performs recurring invoice and bank reconciliation; ideally familiar with Tally, Zoho Books, Xero or QuickBooks.

**Context to read:** “It is close week. A supplier sent an invoice PDF and the same invoice appears to have arrived as a phone photo. Several bank rows are unmatched. Review the correct invoice, fix one extraction error, and resolve what can be resolved.”

**Tasks:**

1. Filter the queue to find this supplier's invoice and inspect the possible duplicate evidence.
2. Locate a deliberately incorrect extracted tax/amount field in the source document and correct it without altering the original.
3. Explain why the bank transaction is or is not a suitable candidate; inspect available match reasons and conflicting evidence.
4. Import or review a synthetic bank CSV that contains one malformed row and valid rows; identify how the user can recover without importing accepted rows twice.
5. Export the audit/evidence package for the selected transaction.

**Observe:** Keyboard navigation, queue density, whether field-to-source navigation is clear, whether they trust score without explanation, and whether retries/import progress are understood.

**Success criteria:**

- Finds the likely duplicate and chooses an explicit disposition; does not silently delete a record.
- Corrects the field as a new version and confirms the original remains unchanged.
- Distinguishes candidate suggestion from posted allocation/settlement.
- Identifies the rejected row and can continue/retry safely without duplicate accepted rows.
- Finds the export and can explain its scope and access limits.

**Critical failures:** Overwrites immutable source; posts allocation from ambiguous candidate without confirmation; assumes partial import means all rows failed or succeeded; loses the place in the queue.

## 5. Scenario C — Procurement employee/manager

**Target participant:** Procurement employee or manager who verifies purchase orders and delivery records; test actual scoped access with a procurement role.

**Context to read:** “A supplier invoice says 100 units were billed, but the receiving record currently shows only 60. The invoice also has a different unit price than the PO. Finance has asked you to review the records.”

**Tasks:**

1. Open the relevant PO and compare the billed quantity and price to the PO and submitted delivery evidence.
2. Identify which quantity is ordered, documented as delivered, accepted (if known) and invoiced.
3. Add a neutral investigation note or request missing evidence from the appropriate team.
4. Explain which decision belongs to procurement and which action requires finance approval.

**Observe:** Whether terms like “received,” “accepted” and “delivered evidence” are distinguishable; whether user assumes source photo proves physical delivery; whether restricted bank or finance data appears.

**Success criteria:**

- Correctly identifies the exact quantity and price differences with UOM/currency.
- Does not represent the upload as proof of accepted/physical delivery beyond recorded evidence.
- Records a neutral reason/request rather than asserting misconduct.
- Understands their scope and routes financial approval to an authorized finance role.
- No price/bank fields outside the procurement permission policy are exposed to a restricted role.

**Critical failures:** Overwrites PO/invoice source values; treats an evidence link as delivery proof; accesses a disallowed bank balance; approves a payment outside authority.

## 6. Scenario D — Finance manager/approver

**Target participant:** Finance manager responsible for approval controls and maker-checker separation.

**Context to read:** “A bookkeeper has reviewed an invoice with a quantity/price variance and requested an exception waiver. You are responsible for deciding whether the exception can be resolved under policy.”

**Tasks:**

1. Review the proposed action, source evidence, exact variance, reason, policy and current reconciliation state.
2. Determine whether you can approve the request and whether the same person prepared it.
3. If permitted, approve or reject with a reason; otherwise explain what must happen next.
4. Inspect the history and explain whether approval means the invoice is settled or the goods were verified as received.

**Observe:** Ability to identify maker/checker identities, policy conditions, scope of waiver, irreversible consequences, state separation and history.

**Success criteria:**

- Correctly identifies whether separation-of-duties requirements are satisfied.
- Can see source values, comparison values, evidence, rule/policy version and exact action effect before deciding.
- Gives a reason for approval/rejection where required; action outcome is explicit.
- Correctly states that approval is not payment settlement or proof of delivery.
- Can locate prior decisions and actor/time history.

**Critical failures:** Self-approves despite policy; approves without understanding amount/currency/evidence; interprets approval as cash settlement or physical receipt.

## 7. Scenario E — Read-only auditor

**Target participant:** Auditor or audit-preparation user with a scoped, time-bound, read-only grant.

**Context to read:** “You are reviewing a sample AP transaction for a defined period. You must trace the source document, any correction, the reconciliation result and the approval history, but must not change records.”

**Tasks:**

1. Open the assigned audit scope and locate the transaction by a supplied internal reference.
2. Trace the source document/version, extraction correction history, reconciliation result, evidence links and approval/waiver event.
3. Determine what is supported by evidence and what remains a recorded claim or unresolved limitation.
4. Download the authorized evidence package if available and explain whether your link is still valid.

**Observe:** Scope comprehension, chronology/provenance, read-only affordances, source navigation, and whether the participant can mistakenly find edit/approval controls.

**Success criteria:**

- Finds the requested transaction and confirms the active tenant/period scope.
- Traces original document and later correction/decision without confusion.
- Correctly distinguishes recorded evidence from real-world certainty and reconciliation from settlement.
- Cannot edit, approve, allocate, or access records outside the grant.
- Understands export/link expiry and where to request renewed access.

**Critical failures:** Cross-scope data visible; auditor can mutate a record; source/correction history is missing or misleading; audit export hides material state changes.

## 8. Cross-scenario probes

Use these neutral probes after the task, not as leading instructions:

- “What do you think this status means?”
- “What would you expect to happen if you clicked this?”
- “Which value came from the source and which one was calculated?”
- “What information is missing before you would make this decision?”
- “How would you recover if the upload/import timed out?”
- “Who should be allowed to take this action?”
- “Does this tell you that goods were physically received or money was paid? Why?”

## 9. Scoring and reporting

For every task, record:

- Completion: completed unaided / completed with assistance / not completed.
- Time-on-task and number of wrong turns.
- Critical and noncritical errors; whether participant recovered.
- Status/terminology comprehension.
- Source evidence retrieval and value-comparison accuracy.
- Permission/SoD expectation and observed access result.
- Confidence rating and participant explanation.
- Accessibility barriers, including keyboard focus, screen-reader announcements, zoom and touch target issues.

A single critical financial-state misunderstanding, unauthorized disclosure, or bypassable SoD control blocks acceptance of that flow until resolved. Do not average it away with fast completion elsewhere. Findings should name affected persona/task, evidence, severity, recommendation and retest status.

## 10. Related documents

- [UX Research Synthesis](./ux-research.md)
- [Usability Strategy](./usability-strategy.md)
- [Design Direction](./design-direction.md)
- [P00-010 User Persona Development](../P00-010-User-Persona-Development.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
- [Frontend Architecture](../architecture/frontend-architecture.md)
- [UERE Architecture](../architecture/reconciliation-engine-architecture.md)


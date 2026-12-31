# InvoiceTruth DiscrepancyIQ Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-028 - DiscrepancyIQ Investigation Interface  
**Status:** Proposed interface; severity, SLA and approval policies remain subject to approval  
**Date:** 2026-12-01

## 1. Purpose and principles

DiscrepancyIQ is the exception overview and investigation area for understanding mismatches, missing evidence, and policy findings across InvoiceTruth. It helps authorized staff prioritize work, inspect source facts, assign an owner, document investigation, and propose or complete an approved disposition.

A discrepancy describes an observable evidence or business-rule condition. It is not a conclusion about intent or wrongdoing. Financial impact, severity, confidence, blocking effect and resolution are separate attributes. A resolved case does not itself mean that an invoice was paid, goods were delivered, or reconciliation was verified.

## 2. Information architecture and screens

| Screen | Purpose | Primary content and action |
|---|---|---|
| Discrepancy overview | Summarize authorized investigation workload | Counts by status/category/severity, overdue only when configured, exposure basis/currency, work assigned to me/team, and freshness; open a scoped queue |
| Discrepancy list | Find and prioritize individual cases | Search/filter/sort by category, status, severity, assignee, due/age, related record and impact basis; open detail |
| Discrepancy detail | Understand one case and its state | Category/rule, severity/blocking effect, impact, records/evidence, assignment, comparisons, comments, actions and timeline |
| Investigation assignment | Assign or reassign a valid owner/team | Eligible role queue, active tenant member, optional due date from policy, assignment reason; confirm assignment |
| Evidence comparison | Inspect conflicting or missing facts | Side-by-side source values, immutable versions, rule/tolerance, source locations and impact calculation |
| Internal comments | Collaborate with append-only notes | Add internal comment, link authorized evidence, distinguish external request/reply; view immutable thread |
| Resolution entry | Propose a categorized disposition | Disposition, reason, evidence, exact effect, required owning-module command and approval routing |
| Approval | Decide an eligible approval request | Exact target/version/effect, evidence, policy, requester, SoD, required reason; approve/reject only if eligible |
| Escalation | Route aging/high-priority work | Configured policy target, escalation reason, due/age and history; no invented SLA or unrestricted role elevation |
| Reopened investigation | Reassess a previously resolved/cancelled case after new evidence/event | Prior disposition, reopening trigger, successor run/evidence, recalculated severity/impact, new owner and next step |

Screens may be sections/tabs of the same case workspace rather than separate routes, while retaining direct links and browser history where appropriate.

## 3. Overview and list

### Overview

Prioritize actionable workload without presenting unsupported financial totals:

- Open and pending-review counts, separated by state.
- Severity/category distribution and assignment queue.
- Due/overdue views only when an effective business-calendar/SLA policy exists.
- Impact summaries grouped by currency and impact basis; keep potential exposure separate from known variance and never sum unlike currencies.
- Recently updated and reopened cases.
- “Data current through” timestamp and a distinct unavailable/partial state.

No value, amount, or record count outside the viewer's authorized scope may influence visible totals, filters, facets, or search snippets. A missing impact is not zero. Related findings sharing one exposure must not be double-counted.

### List

Suggested columns: discrepancy reference, category, neutral summary, severity, status, blocking effect, impact amount/currency/basis, related record references, assignee/team, age/due date, last update. Configure visible columns only from authorized fields.

Filters include category, status, severity, blocking/non-blocking, assignment, date/age and impact kind/currency. Search is tenant-scoped and permission-filtered. Bulk actions are limited to safe assignment/queue operations if explicitly supported; no bulk waiver, resolution, approval, cancellation or financial mutation.

## 4. Detail workspace

The detail view uses an evidence-first layout:

1. **Case header:** safe case reference, category/subtype, status, severity, blocking effect, detected/updated time, current owner and due date if configured.
2. **Impact summary:** exact signed variance, unit/currency, impact kind (`known_variance`, `estimated_variance`, `potential_exposure`, `not_quantifiable`, `not_applicable`), calculation basis and policy version.
3. **Associated records:** invoice, PO/revision, supplier, delivery/receipt, payment/bank row, reconciliation run and related discrepancies; each link is separately authorized and labeled with relationship state.
4. **Evidence comparison:** observed and normalized values, source versions/pages/rows, rule explanation, confidence dimensions, missing/conflicting signals, tolerance and exact variance.
5. **Supporting evidence:** safe preview and evidence references; source access is rechecked and immutable originals remain unchanged.
6. **Investigation activity:** internal comments, evidence requests/replies, assignment/escalation, resolution proposals, approval decisions and append-only history.
7. **Action panel:** only actions valid for this actor, status, target version, policy and owning-module capability.

Show partial/unavailable data explicitly. Do not display stale comparison as current or an empty timeline as proof that no activity exists.

## 5. Assignment, collaboration and escalation

- Assign to a configured role/team queue or active member who currently has the required tenant role/capability. Validate membership at submit and display assignment history.
- Reassignment requires a reason when policy mandates it; an administrator may route work but does not gain financial approval rights by reassignment.
- Due dates and escalation timers come from configured category/severity policy and tenant business calendar/timezone. If none exists, show age without inventing a deadline.
- Internal notes are append-only and labeled with author, role where permitted, timestamp and visibility. Do not provide edit/delete controls for prior comments; corrections are new addenda.
- Separate internal comments from supplier-facing requests. External requests include only explicitly selected, authorized information. Supplier replies are unverified evidence until reviewed by staff.
- Guide users not to enter credentials, bank secrets, unnecessary PII or accusations. Use neutral language about records and evidence.

## 6. Resolution, approval and reopen boundaries

- Resolution entry requires a supported disposition and a reason for waivers/rejections as defined by policy. Attach supporting evidence and show exact financial/quantity effect, currency, target and policy.
- If resolution requires a Procurement, Delivery, Payment, Tax/Finance, Document, or Entity Registry command, route to that owning workflow and close only after authoritative success or a recorded no-command disposition.
- Approval is a separate, target-version-specific workflow. Show controls only for an assigned, current request when the actor is eligible and segregation of duties (SoD) passes. Approval does not itself execute or settle the action.
- Rejected approval returns the case to investigation with its reason and retained history.
- Reopen as a new event linked to the prior resolution when new evidence, correction, reversal, changed allocation or incomplete command makes the prior disposition insufficient. Recalculate using current sources/policy; preserve the old case history and do not silently erase the resolved state.
- A duplicate/invalid finding may be cancelled only with an authorized disposition, reason and surviving reference where applicable; cancellation is not deletion.

## 7. States and outcomes

Use workflow states `open`, `triaged`, `in_progress`, `awaiting_evidence`, `pending_approval`, `resolved`, `cancelled`, and `reopened` exactly as defined by the investigation state machine. Category and severity are separate. “Resolved” means investigation disposition is complete and required domain action succeeded; it does not mean settled, paid, physically delivered or reconciled.

Use explicit text and icon/shape along with color. Severity communicates urgency, not certainty or blame. Confidence describes evidence/model uncertainty and must not be visually conflated with severity or financial impact.

## 8. Roles, privacy and accessibility

- Resolve permission per resource, action, field, tenant/entity and current state. Do not equate role label/menu visibility with authorization.
- Receiver capture roles may submit assigned evidence but cannot see supplier prices, invoice totals, unit prices or bank balances unless an explicit safe policy permits a specific field.
- Auditor access is explicitly shared, time-bound and read-only; no assignment, comments, resolution or approval.
- Enforce SoD and current eligibility on the server for approval/waiver actions.
- Use semantic tables, persistent labels, keyboard-operable filters/tabs/actions, visible focus, screen-reader status announcements and accessible source links.
- On mobile, use stacked case/evidence panels and labeled record cards; retain amount/currency, impact basis, status, owner and next action.

## 9. Related specifications

- [Investigation Workspace](./investigation-workspace.md)
- [Discrepancy Status Components](./discrepancy-status-components.md)
- [Unified Reconciliation Workspace](./unified-reconciliation-workspace.md)
- [Screen Specifications](./screen-specifications.md)
- [Discrepancy Taxonomy](../architecture/discrepancy-taxonomy.md)
- [Discrepancy Investigation Workflow](../architecture/investigation-workflow.md)
- [Discrepancy Detection Engine](../architecture/discrepancy-engine.md)
- [Approval Model](../architecture/approval-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)

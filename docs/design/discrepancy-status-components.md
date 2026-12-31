# InvoiceTruth Discrepancy Status Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-028 - DiscrepancyIQ Investigation Interface  
**Status:** Proposed component specification  
**Date:** 2026-12-01

## 1. Component boundaries

Status components present server-authoritative discrepancy data; they do not assign severity, calculate impact, authorize actions, or transition case state. All status labels include text. Color, icon and shape are supplementary and follow the shared [Status Colour Map](./status-colour-map.md).

## 2. Components

| Component | Purpose and content | States/interaction | Accessibility and responsive behavior |
|---|---|---|---|
| `DiscrepancyStatusBadge` | Show investigation lifecycle status | Open, triaged, in progress, awaiting evidence, pending approval, resolved, cancelled, reopened | Visible text label; optional non-color icon; screen-reader text states case context |
| `DiscrepancySeverityBadge` | Communicate urgency independently of certainty | Critical, high, medium, low; unavailable if policy result not loaded | Text and optional shape/icon; never use severity color alone or imply intent |
| `ImpactSummary` | Display exact variance/exposure and its basis | Known variance, estimated variance, potential exposure, not quantifiable, not applicable, loading/unavailable | Always include currency/UOM and signed basis; no missing-to-zero fallback; responsive stacked amount and basis |
| `BlockingEffectIndicator` | State which workflow is blocked or unaffected | Payment readiness, final reconciliation, receipt/other policy block, informational, unknown | Explain affected action and policy; do not imply discrepancy status alone changes the owning module |
| `AssignmentChip` | Identify current owner or queue | Team/role queue, active member, unassigned, stale/ineligible owner, loading | Full accessible owner label; click action only if authorized; wrap safely on mobile |
| `AgeAndDueIndicator` | Show age and configured due/escalation state | Age only, due, overdue, escalated, no due policy, unavailable | Use explicit date/time semantics and tenant timezone; do not invent deadlines |
| `EvidenceReferenceList` | Link exact associated records/source versions | Available, restricted, stale, missing, preview unavailable | Resource-specific authorization at open; provide type, reference and version; no raw storage paths |
| `DiscrepancyTimeline` | Show immutable case events | Detected, triaged, assigned, comments/evidence, approval, resolution, reopened, notification result | Chronological semantic list; actor/time/action labels; never expose unauthorized field values |
| `ImpactConfidenceNote` | Separate confidence about the finding from amount/severity | Calibrated, uncalibrated, unavailable, not provided | Describe what confidence measures; never style confidence as a severity level or correctness guarantee |

## 3. Status vocabulary and presentation

Use the established lifecycle values without substituting candidate or approval states:

| Lifecycle value | Label | Meaning |
|---|---|---|
| `open` | Open | Newly detected; triage is pending |
| `triaged` | Triaged | Category, severity, scope and initial owner/routing were reviewed |
| `in_progress` | In progress | An investigator is actively reviewing |
| `awaiting_evidence` | Awaiting evidence | A tracked evidence request or correction is outstanding |
| `pending_approval` | Pending approval | A disposition/action awaits an eligible approver |
| `resolved` | Resolved | Investigation disposition and required owning-module command are complete |
| `cancelled` | Cancelled | Finding was invalid/duplicate/not applicable with an audited reason; it was not deleted |
| `reopened` | Reopened | New evidence, reversal, correction or incomplete resolution requires investigation again |

Status and severity are independent. “Resolved” does not mean paid, settled, delivered or verified; “Critical” does not mean fraud or certainty. A severity change or reopening includes event history and the policy/reason where available.

## 4. Financial impact presentation

Impact summaries show:

- Exact amount or quantity as a decimal/string, currency or UOM, and signed direction/basis.
- Impact kind: known variance, estimated variance, potential exposure, not quantifiable or not applicable.
- Calculation formula/source refs and policy version where applicable.
- Explicit warning when an amount is potential or estimated, not actual loss or payment.
- Separate values for different currencies; no totals combine unlike currencies.

If inputs are incomplete or ambiguous, show `Not quantifiable` and the missing basis. Never present an empty value, unavailable amount or non-applicable amount as zero. Grouped dashboards avoid duplicate exposure counts.

## 5. Confidence, severity and blocking

Keep these distinct:

- **Confidence:** quality/calibration of the evidence or candidate evaluation.
- **Severity:** urgency/routing category under approved policy.
- **Impact:** measured or estimated financial/quantity exposure.
- **Blocking effect:** workflow action withheld by policy.

A high confidence score does not establish correctness or reduce severity automatically. A low-confidence issue may still require urgent review. Blocking behavior names the exact affected workflow and never directly mutates approval/readiness/settlement.

## 6. Component states and behavior

All components support loading, stale, unavailable, permission-denied and server-error states without stale-success presentation. A displayed owner may be inactive; mark this and show a permitted reassignment route rather than implying assignment is valid. Evidence lists should preserve safe references if preview access fails, while avoiding disclosure of restricted records.

Actions are separate from indicators. A status badge is not a dropdown by default. When a status transition control is shown, list only server-eligible next states, require confirmation/reason as policy dictates, and reflect completion only after authoritative response.

## 7. Related specifications

- [DiscrepancyIQ Design](./discrepancyiq-design.md)
- [Investigation Workspace](./investigation-workspace.md)
- [Status Colour Map](./status-colour-map.md)
- [Discrepancy Taxonomy](../architecture/discrepancy-taxonomy.md)
- [Discrepancy Investigation Workflow](../architecture/investigation-workflow.md)
- [Discrepancy Detection Engine](../architecture/discrepancy-engine.md)
- [Approval Model](../architecture/approval-model.md)
- [Financial Data Components](./financial-data-components.md)

# InvoiceTruth Status Colour Map

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-010 - Colour System & Semantic Status Design  
**Status:** Proposed semantic mapping; product approval pending  
**Date:** 2026-12-01

## 1. Mapping principles

The same business state uses the same semantic family in every module. A badge always carries visible status text; colour and optional icon only add scanability. A status does not establish a fact beyond its defined business evidence.

Each table path is a base path; append `.text` for its foreground token or `.surface` for its background token.

| State | Colour family | Light text / surface token paths | Dark text / surface token paths | Meaning and non-colour cue |
|---|---|---|---|---|
| Draft | Neutral | `color.semantic.light.financial-status.draft.text` / `.surface` | `color.semantic.dark.financial-status.draft.text` / `.surface` | Work exists but has not been submitted; label “Draft” and draft/document icon if available. |
| Processing | Information | `color.semantic.light.financial-status.processing.text` / `.surface` | `color.semantic.dark.financial-status.processing.text` / `.surface` | Work is in progress; label “Processing”. Use a determinate progress value only when known, otherwise a non-numeric activity indicator. |
| Matched | Information | `color.semantic.light.financial-status.matched.text` / `.surface` | `color.semantic.dark.financial-status.matched.text` / `.surface` | A record/candidate association exists. Label “Matched”; do not imply human verification, approval or settlement. |
| Partially matched | Warning/review | `color.semantic.light.financial-status.partially-matched.text` / `.surface` | `color.semantic.dark.financial-status.partially-matched.text` / `.surface` | Some records or lines are associated, but coverage is incomplete. Label “Partially matched” and show the outstanding count/scope. |
| Unmatched | Neutral | `color.semantic.light.financial-status.unmatched.text` / `.surface` | `color.semantic.dark.financial-status.unmatched.text` / `.surface` | No candidate/association has been recorded. Label “Unmatched”; do not imply fraud or processing failure. |
| Verified | Verified | `color.semantic.light.financial-status.verified.text` / `.surface` | `color.semantic.dark.financial-status.verified.text` / `.surface` | A named piece of evidence or record was verified under a defined check. State what was verified; never use this to mean paid. |
| Pending review | Warning/review | `color.semantic.light.financial-status.pending-review.text` / `.surface` | `color.semantic.dark.financial-status.pending-review.text` / `.surface` | A human review/decision remains. Label “Pending review” and provide the next step/owner where safe. |
| Disputed | Warning/review | `color.semantic.light.financial-status.disputed.text` / `.surface` | `color.semantic.dark.financial-status.disputed.text` / `.surface` | A party contests a value or relationship. Label “Disputed”; do not assert misconduct or final failure. |
| Failed | Blocking/error | `color.semantic.light.financial-status.failed.text` / `.surface` | `color.semantic.dark.financial-status.failed.text` / `.surface` | A defined operation did not succeed. Label the failed operation, explain impact and give a safe retry/recovery path. |
| Settled | Verified family, explicitly scoped | `color.semantic.light.financial-status.settled.text` / `.surface` | `color.semantic.dark.financial-status.settled.text` / `.surface` | Payment settlement is established by authoritative settlement evidence. Label “Settled” and link the evidence/source. Never infer settlement from a match, approval, payment reference or recorded intent. |

## 2. Business-state guardrails

- **Matched is not verified.** A matcher may suggest or record an association; the source evidence and the review policy determine what is verified.
- **Verified is not approved.** Verification says what evidence passed a check, not that an approver accepted a business action.
- **Approved is not delivered.** Approval does not prove goods arrived.
- **Payment evidence is not payment execution.** V1 records references/imported evidence and does not initiate a payment.
- **Settled requires authoritative settlement.** Until that evidence exists, show “Payment evidence recorded,” “Payment reference added,” or the truthful current state in neutral/information styling—not green “Settled.”
- **Unmatched is not failure.** It may simply have no candidate yet. Use a separate blocking/error state only when a defined workflow operation failed or is blocked.
- **Disputed is not wrongdoing.** Use warning/review; record the source and party statement, not an accusation.

## 3. Common components and accessible labels

| Component | Presentation |
|---|---|
| Compact badge | Text label, optional icon, semantic foreground/surface, visible boundary; no colour-only state |
| Status column | Label plus stable status wording; sort/filter by state value, not presentation colour |
| Processing indicator | “Processing” text; announce meaningful progress changes, avoid announcing every animation frame |
| Failed operation | “Failed” plus operation/reason and recovery action; distinguish retryable from terminal |
| Chart legend | Same state wording, explicit label/value and a non-colour series marker |
| Screen reader | Expose the status as text; decorative icon is hidden from assistive technology or has a concise accessible name |

## 4. Scope and approval

These are design mappings, not a workflow state machine or authorization policy. Product/domain owners must confirm transitions and evidence thresholds. The colour system remains a proposal pending approval.

## 5. Related documents

- [Colour System](./color-system.md)
- [Contrast Validation](./contrast-validation.md)
- [Color Token JSON](./tokens/color-tokens.json)
- [Payment Data Model](../architecture/financial-data-model.md)


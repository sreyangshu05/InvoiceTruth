# InvoiceTruth Reconciliation Interaction Specification

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-027 - Unified Reconciliation Workspace Design  
**Status:** Proposed interaction specification; policy-dependent actions are gated  
**Date:** 2026-12-01

## 1. Interaction contract

The user must be able to inspect source records, comparison rules, missing/conflicting evidence, and alternatives before recording a consequential decision. The screen presents actions as intent; the server rechecks current authorization, participant versions, policy, balance, state and segregation-of-duties constraints before committing.

All decisions are append-only and tied to the exact candidate/run, participant versions, policy version, actor, time, reason where required, and audit event. If source or policy data changes, create a successor run; do not rewrite previous results.

## 2. Opening and inspecting a candidate

1. Open REC-02 from the queue, a record detail, or an assigned task.
2. Resolve tenant/entity/resource permissions before returning any record or preview. Show the run ID/status and source/policy versions.
3. Load participant records, evidence, comparisons, confidence explanations, discrepancies, history and action eligibility independently.
4. Keep unavailable/stale data explicit. Disable decisions that require evidence not loaded or a current version check; never infer a successful match from missing sections.
5. Select a relationship-map node or comparison cell to open its authorized source/version/page. Return focus to the originating row when the reviewer returns.
6. Expand “Why this result?” to inspect rule, exact evidence, missing fields, hard conflicts, calibration, alternatives and tolerance/policy provenance.

## 3. Candidate outcomes and decisions

| Current outcome | Available interaction | Resulting behavior |
|---|---|---|
| Exact match | Inspect evidence; confirm only if policy/user action requires it | Record relationship decision separately from fulfillment, allocation, approval and settlement |
| Probable match | Compare evidence and alternatives; confirm, reject, choose another, or defer | Require current permission and a reason where policy says; retain score snapshot and rationale |
| Partial match | Inspect matched and outstanding parts; confirm only the evidenced portion or defer | Preserve unfulfilled quantity/unpaid amount/unmatched balance explicitly |
| Unmatched | Search/attach an eligible candidate or request missing evidence | Do not create a relationship from name/amount alone; a new candidate set/run is auditable |
| Conflicting evidence | Inspect both sides and rule veto; correct source through its owning workflow or record a permitted disposition | No “force match” that erases the conflict; any override is distinct, reasoned and permission-gated |
| Requires review | Review missing/low-quality/uncalibrated evidence and choose an authorized next step | Keep state unresolved until required review/evidence is completed |
| Verified reconciliation | Inspect verification scope, checks and resolution history | Read-only result; new source/policy changes require a linked successor run |

An exact comparison is a rule result, not a decision to allocate payment or assert delivery. A user confirmation creates an attributable relationship decision and does not modify source records.

## 4. Manual correction and source updates

- Do not make source evidence editable in place inside REC-02.
- For extraction/OCR mistakes, open TruthOCR with the exact source and extraction version. Saving a correction creates a new extraction version; then re-run reconciliation.
- For supplier identity, use the authorized Entity Registry resolution workflow; do not convert a candidate into a canonical supplier merge.
- For PO, delivery/accepted quantity, payment, bank mapping, tax or allocation corrections, route to the owning module's versioned/transactional workflow.
- Allow the reviewer to record an authorized relationship decision or discrepancy disposition in REC-02 without changing the underlying fact.
- When source correction succeeds, display the new version and start/offer a linked reconciliation run. Preserve the previous run read-only.

## 5. Approval and consequential actions

Approval is a separate workflow from candidate confirmation and reconciliation verification. Show an approval control only for an existing, current, assigned request when the current user is eligible and SoD passes.

Before approve/reject, display:

- Exact target and version, requested action and parameters.
- Currency and exact amount/effect, if financial.
- Required evidence, discrepancy gates, policy/version and source freshness.
- Requester, current stage, SoD status and decision reason requirement.
- What approval authorizes and what it does not execute.

Require review of supporting evidence before enabling the decision. Recheck target/version and approver eligibility on submission; a changed target supersedes the request and needs re-evaluation. Approval does not itself post an allocation, execute payment, accept delivery or settle an invoice. Those effects are returned from the owning module as a separate outcome. Never offer payment execution as a side effect of confirming a match.

## 6. History, concurrency and safe retry

- Display ordered runs, candidate decisions, discrepancies, source corrections, approval decisions and owning-module command outcomes.
- On concurrent candidate/run change, preserve the reviewer context, show the newer state and require reload/compare before acting.
- Use idempotency/status lookup for an uncertain decision or command response; do not present an action as successful until the authoritative result is known.
- If an owning command fails after a relationship decision was recorded, show both facts: for example, **Relationship confirmed; allocation not executed**. Offer only an authorized safe next step.
- If permission is revoked, clear cached restricted values and block fresh reads/actions.
- A rerun after changed source/policy is linked to its predecessor and keeps prior decisions visible.

## 7. Error, loading and empty states

| Condition | UI response |
|---|---|
| Run evaluating | Show run progress/freshness; keep previous completed run read-only and labeled as prior |
| No candidate | Explain the searched scope and evidence gap; offer authorized search/import/evidence-request routes |
| Source unavailable | Distinguish deleted/retained/unavailable/permission denied where policy allows; no fabricated evidence |
| Engine failure | Show failed/queued state, safe reason and status-based retry; never synthesize candidate success |
| Stale participant/policy | Block decision; show which source changed and request a new linked run |
| Validation or authorization denied | Preserve review position; explain safe corrective route without exposing restricted data |
| No discrepancies | State which checks ran and scope; do not infer payment/delivery completion |
| Partial service failure | Keep unaffected sections usable and label missing data; disable actions dependent on the failed section |

## 8. Related specifications

- [Unified Reconciliation Workspace](./unified-reconciliation-workspace.md)
- [Reconciliation Comparison Layout](./reconciliation-comparison-layout.md)
- [Screen Specifications](./screen-specifications.md)
- [Screen Role Matrix](./screen-role-matrix.md)
- [Reconciliation State Machine](../architecture/reconciliation-state-machine.md)
- [Approval Model](../architecture/approval-model.md)
- [Discrepancy Investigation Workflow](../architecture/investigation-workflow.md)
- [TruthOCR Review Workspace](./truthocr-review-workspace.md)

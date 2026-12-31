# InvoiceTruth Usability Strategy

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-002 - User-Centred UX Research & Usability Strategy  
**Status:** Proposed validation strategy  
**Date:** 2026-12-01

## 1. UX objective

Help financial operators reach a correct, explainable next action with minimal re-keying, while making uncertainty, source evidence, permission boundaries and business state understandable. Usability improvements must not weaken authorization, immutable evidence, deterministic financial rules, auditability or human approval requirements.

This strategy follows the Evidence-first Ledger direction and existing [frontend architecture](../architecture/frontend-architecture.md). It does not expand V1 beyond the AP evidence loop in [P00-014](../P00-014-MVP-Definition-Feature-Prioritization.md).

## 2. Usability principles

1. **Orient before action:** Keep active organization/entity, workflow, and current record visible.
2. **Evidence beside interpretation:** Show source values and extracted/computed values together for review; enable return to the exact page/row.
3. **Show uncertainty and alternatives:** Explain missing/conflicting evidence and why a candidate was suggested.
4. **Separate states and actions:** A match is not verification, approval, delivery, allocation or settlement. Use a separate command for each domain action.
5. **Prevent consequential mistakes:** Confirm scope, currency, amount, target and actor before an allocation, approval, waiver, reversal or export; require reasons when policy says so.
6. **Keep routine work fast:** Optimize capture, high-volume queue review, keyboard navigation and repeatable imports; avoid unnecessary confirmation for reversible low-risk navigation.
7. **Recover without losing provenance:** Preserve safe drafts and idempotent request state; make retries explicit; corrections create versions.
8. **Use neutral, task-centered language:** Describe observed facts, not intent or fraud.
9. **Respect role and tenant context:** Surface the active context, but never rely on the interface for authorization; do not show restricted fields in Receiver/Auditor data.
10. **Adapt density to task:** Dense desktop workbench for investigation; focused responsive capture for mobile.

## 3. Measurable usability objectives

Targets below are proposed study criteria, not established product performance or contractual commitments. Establish a baseline with representative users and revise thresholds with Product/Research.

| Objective | Initial study criterion | Measurement |
|---|---|---|
| First-time owner orientation | At least 4 of 5 participants can identify where to add the first invoice and how to see its processing status without facilitator help | Task completion, assistance count, time and confidence question |
| Upload comprehension | At least 4 of 5 correctly distinguish upload complete from OCR/review complete | State-comprehension probe after upload |
| Extraction correction | At least 4 of 5 locate a source value, correct a deliberately wrong extracted field and explain whether the original changed | Success, source-location errors, reversals, post-task teach-back |
| Reconciliation comprehension | At least 4 of 5 distinguish “candidate/matched” from “verified,” “approved” and “settled” in a scenario | State-classification accuracy, false certainty |
| Exception resolution | At least 4 of 5 identify the differing line, source evidence and authorized next action | Task completion, wrong-action count, explanation accuracy |
| Import recovery | At least 4 of 5 identify the rejected statement rows and correct mapping without duplicating accepted rows | Recovery success, duplicate records, user confidence |
| Accessible completion | Core tasks can be completed using keyboard-only input; screen-reader users can understand status, validation errors and action results | Manual keyboard/screen-reader sessions; issue severity |
| Restricted information | Zero restricted price, invoice-total or bank-balance values shown to a Receiver in task observation or returned UI state | Authorization/API checks plus interface validation |

Small formative samples identify usability failures; they do not prove population-level success. Report sample size and persona validation status alongside results.

## 4. Error prevention and recovery

### Before action

- Keep tenant/entity and source record context visible at decision time; confirm recipient/scope before inviting, exporting or assigning.
- Use safe defaults and allowlisted choices for dates, currency, document type, import mapping and statuses; never silently infer unknown sign, currency or UOM.
- For payment allocations, show payment unallocated amount, invoice amount due, currency and resulting balance; reject incompatible or excessive values before commit.
- For credit/debit adjustments, identify issuer, direction, target invoice, applied amount and remaining unapplied note amount.
- Enforce separation of duties in the domain/API. Explain an unavailable action without offering a UI bypass.
- Use distinct primary actions and confirmation language for save correction, verify evidence, approve, allocate, waive, reverse and delete.

### During action

- Show field-level and row-level validation alongside the error; preserve entered values when safe.
- Identify each import row's accepted, rejected, duplicate or needs-review state; provide a downloadable/inspectable error summary.
- For async work, show “accepted/queued,” progress when meaningful, last update and an explicit terminal/review state. A `202 Accepted` must not look like processing success.
- Protect repeated submissions with idempotency; disable duplicate clicks only as a usability aid, not as the correctness mechanism.
- Warn before leaving unsaved corrections; retain safe drafts only within the authorized user/session context.

### After action / recovery

- Confirm exactly what changed and what did not (e.g. “Correction saved as a new extraction version; original file unchanged”).
- Provide undo/reversal only where the domain supports an explicit audited compensating action; never imply that immutable events were erased.
- If an external outcome is unknown, show “Checking outcome”/“Needs confirmation,” not failure or success; offer status refresh rather than blind repeat.
- Provide a stable, sanitized correlation ID for support and preserve the user's place in the queue.
- On tenant switch or sign-out, cancel pending tenant-specific requests and clear client-side tenant cache before rendering the next workspace.

## 5. Feedback and assistance

| Feedback moment | Required feedback |
|---|---|
| Upload initiated | File, destination organization/entity, accepted type/size, progress and cancellation state |
| Upload completed | Object/durable intake accepted, exact next processing state, and where to track it |
| OCR/extraction | Per-field review status, source location, clear uncertainty and reprocess/review options |
| Reconciliation | Candidate outcome, rule/evidence summary, conflicts and next allowed action |
| Financial command | Submitted values, target, currency, effect on balance, current actor and final persisted result |
| Approval/SoD | Requester/approver status, why self-approval is blocked, and who can act next |
| Error/rejection | What failed, affected document/row, whether data was retained, safe retry/recovery steps |
| Export | Scope, included/excluded categories where appropriate, generation status, expiry and authorization reminder |

Use contextual help, inline definitions, short onboarding prompts and role-relevant empty states. Avoid modal tutorials, jargon-only errors, unexplained icons and help content that obscures a critical action.

Feedback telemetry must avoid document content, amounts, bank narration, tax identifiers, email, secrets and tokens. Record only approved interaction events and sanitized task outcomes; participation/recording consent is required for research sessions.

## 6. Accessibility strategy

Design and evaluate against the PRD's proposed WCAG 2.1 AA requirement:

- Semantic structure, programmatic labels, accessible names and logical reading order.
- Complete keyboard operation, visible focus, focus management for dialogs/errors, and no keyboard trap in document viewers or data tables.
- Text and non-text contrast, text resize/reflow, status not conveyed by color alone, and no time-sensitive notices without an accessible extension/recovery route.
- Error identification and suggestions that are associated with fields/rows and announced to assistive technology.
- Touch controls large and separated enough for mobile use; camera upload has a file-picker alternative.
- Respect reduced-motion settings and avoid requiring drag/drop, hover, color discrimination, or precision gestures.
- Manual testing with keyboard-only navigation and at least one screen reader on representative desktop and mobile/browser workflows.

Automated axe/Lighthouse checks can flag issues but cannot establish full WCAG conformance or prove a screen-reader user can complete the job.

## 7. Evaluation methods

### Formative research

1. **Contextual interviews (45-60 minutes):** Observe recent invoice, PO, delivery and bank statement handling; ask participants to show synthetic/redacted examples, exceptions and recovery strategies.
2. **Workflow mapping:** Document actors, source artifacts, decision points, handoffs, terminology, error recovery and authority boundaries.
3. **Prototype usability tests:** Moderated task-based sessions with clickable low-/mid-fidelity prototypes before detailed visual polish.
4. **Accessibility testing:** Keyboard-only walkthroughs and assistive-technology sessions for capture, extraction review, queue filtering, approval and export.
5. **Concept comprehension probes:** Ask users to explain what “matched,” “verified,” “ready,” “approved,” “delivered” and “settled” mean using scenario cards.
6. **Unmoderated follow-up:** Use only for stable, lower-risk navigation/comprehension tasks after formative issues are resolved; do not use it to validate financial correctness alone.

### Participants and recruitment

For each formative round, recruit 5-8 participants across the relevant task group where feasible, rather than five generic “SMB users.” Include at minimum:

- Bookkeepers/accountants who perform recurring AP reconciliation.
- Retail/wholesale owners who make or review purchase decisions.
- Procurement employees/managers who work with POs and delivery evidence.
- Finance approvers with maker-checker duties.
- Read-only auditors or audit-preparation users.
- Receivers and assistive-technology users for relevant capture/accessibility checks.

P00-010 marks several participants as provisional hypotheses; sample and report actual job role, business size, region, software experience and language rather than assuming a persona label is a verified segment. Compensate consistently and recruit independently of the product team where possible.

### Session safety and materials

- Use synthetic financial data, fake suppliers and generated documents; use redacted data only with explicit permission and approved handling.
- Never ask participants to share production login credentials or upload private customer documents into research tools.
- Use a facilitator guide, consent script, standardized scenario, neutral prompts and a note-taking template.
- Separate observed behavior, participant quotes, researcher interpretation and design recommendation in the findings.
- Report blockers and critical error risks even if task completion rates look good.

### Measures

Track task completion, time-on-task, critical errors, recoveries, assistance, backtracking, confidence, terminology comprehension, status misclassification, keyboard completion, and source-evidence retrieval errors. For financial actions, weight wrong allocation/approval/settlement interpretation more heavily than raw speed.

Use a severity scale: **Critical** (could cause unauthorized disclosure or consequential financial error), **High** (blocks a core task or causes misleading state), **Moderate** (workaround exists but repeated cost), **Low** (polish/accessibility friction without task failure). Prioritize critical/high findings before visual refinement.

## 8. Research cadence and decision governance

- Before build: Validate mental models, terminology, first upload, evidence review and reconciliation states.
- During implementation: Test realistic interactive prototypes at each major workflow milestone; retest changed critical paths.
- Before pilot: Run end-to-end usability and accessibility evaluations with the MVP golden path.
- After pilot: Review aggregate feedback, support contacts, error recovery, abandonment and task outcomes; avoid exposing individual tenant financial data in analytics.

Each design decision should link to a need, evidence source, affected persona, test method and status. A hypothesis is not “validated” until a documented method and findings support it. Product/legal decisions and engineering constraints remain separate from usability findings.

## 9. Related documents

- [UX Research Synthesis](./ux-research.md)
- [Usability Test Scenarios](./usability-test-scenarios.md)
- [Design Direction](./design-direction.md)
- [Design Decisions](./design-decisions.md)
- [P00-010 User Persona Development](../P00-010-User-Persona-Development.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [Frontend Architecture](../architecture/frontend-architecture.md)


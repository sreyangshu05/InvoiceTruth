# InvoiceTruth Product Design Decisions

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-001 - Product Design Direction & Visual Identity  
**Status:** Proposed decisions; formal approval pending  
**Date:** 2026-12-01

## 1. Decision register

| ID | Decision | Recommendation | Rationale | Status / gate |
|---|---|---|---|---|
| DD-P02-001 | Overall visual direction | Evidence-first Ledger | Balances dense financial review, evidence provenance, calm exception handling and owner orientation | Recommended; approve after stakeholder review and prototype validation |
| DD-P02-002 | Application shell | One responsive, role-aware application shell | Matches frontend architecture and shared tenant/workflow model; avoids duplicated role-specific apps | Aligns with architecture; permission behavior remains server-authoritative |
| DD-P02-003 | Default theme | Light theme | Best starting point for document comparison and long finance-review sessions | Recommended; verify contrast and preview legibility |
| DD-P02-004 | Dark theme | Defer as optional follow-on | Requires a second complete semantic/contrast system and does not outrank V1 workflow validation | Not in initial design acceptance scope |
| DD-P02-005 | Primary accent | Restrained teal over neutral ink/surface palette | Distinctive but quiet; supports actions without turning success/risk into decoration | Proposed token set; test contrast in component states |
| DD-P02-006 | Status presentation | Text label + optional icon + semantic color | Prevents color-only interpretation and keeps domain states explicit | Required design rule; validate with accessibility testing |
| DD-P02-007 | Information density | Desktop operational density with responsive, task-specific mobile layouts | Bookkeepers need scan speed; receivers need fast capture; owners need concise overview | Prototype both; do not finalize dimensions without tests |
| DD-P02-008 | Data hierarchy | Evidence/source and system interpretation shown together for consequential review | Supports explainability and avoids presenting OCR/matching output as fact | Required interaction principle |
| DD-P02-009 | Tone | Neutral, concise, non-accusatory language | A discrepancy is not proof of fraud; uncertainty and evidence limits must be clear | Required copy principle |
| DD-P02-010 | Competitor references | Use only broad transferable patterns, never copied layouts or brand assets | Protects originality and avoids mismatched workflows | Applied in reference board |

## 2. Architectural and product guardrails

These design decisions do not revise the Phase 01 architecture:

- Keep React/TypeScript, one role-aware shell and API-driven capabilities as described in [Frontend Architecture](../architecture/frontend-architecture.md).
- Server-side authorization and response-level field omission remain authoritative. Receiver UI must never receive restricted prices, invoice totals or bank balances.
- Preserve existing distinctions among OCR confidence, field-extraction confidence, entity-match confidence, reconciliation, approval/readiness, delivery evidence and settlement.
- Original documents remain immutable; corrections and decisions remain versioned and attributable.
- Visual status must not suggest real-world delivery or successful cash settlement without the corresponding business evidence.
- Layout may reorganize information but cannot expose a user to actions or data outside their server-authorized role, tenant or entity scope.

## 3. Approval and validation gates

### Product/stakeholder approval

1. Confirm the Phase 00 PRD is approved; it is currently marked pending stakeholder sign-off.
2. Review and approve the consolidated P01-024 architecture blueprint; it was not present during this design task. Until then, the current architecture artifacts are the design baseline.
3. Confirm the V1 beachhead, role scope and applicable geography/locale; keep currency/date/number formats configurable until D-01 and related decisions are resolved.
4. Approve the Evidence-first Ledger direction and initial light-theme token proposal.

### User and accessibility validation

Test the primary workflows with bookkeepers/accountants, owners and receivers:

- Mobile capture and safe retry.
- Side-by-side extraction correction while preserving the original.
- Price/quantity discrepancy review and reasoned disposition.
- Distinguishing a matched record from verified evidence, an approved action and a settled payment.
- Read-only auditor navigation and export.

Acceptance should include successful keyboard-only completion, screen-reader understanding of status and error updates, WCAG 2.1 AA contrast review, realistic table density, and no role-restricted data in Receiver/API views. Do not claim accessibility conformance based only on automated scans.

## 4. Traceability

| Design requirement | Source |
|---|---|
| Primary operators and buyer risks | [P00-010 personas](../P00-010-User-Persona-Development.md); [PRD personas](../InvoiceTruth_PRD_v1.0.md) |
| V1 AP evidence loop and feature limits | [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md) |
| Role-aware shell, mobile workflows and visual accessibility | [Frontend Architecture](../architecture/frontend-architecture.md) |
| Immutable evidence, distinct states and human review | [High-Level System Architecture](../architecture/high-level-architecture.md); Phase 01 document/OCR/reconciliation decisions |
| Competitor inspiration constraints | [Design Reference Board](./design-reference-board.md) |

## 5. Related design artifacts

- [Design Token Architecture](./design-tokens.md)
- [Design Direction](./design-direction.md)
- [Visual Identity](./visual-identity.md)
- [Design Reference Board](./design-reference-board.md)

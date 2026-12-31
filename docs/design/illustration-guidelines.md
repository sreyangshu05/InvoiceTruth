# InvoiceTruth Illustration Guidelines

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-013 - Iconography & Illustration System  
**Status:** Proposed guidelines for approval  
**Date:** 2026-12-01

## 1. Role of illustration

Illustration is optional and subordinate to the task. InvoiceTruth is a financial evidence workbench; illustrations should clarify a workflow, source relationship or recovery action, not decorate a dense ledger or imply a guaranteed financial outcome. Most operational screens should use direct text, table or document evidence instead.

## 2. Visual style

- Use original, simple vector line art with the same restrained outline language as the approved icon set.
- Use a small number of geometric forms, consistent corner treatments and a 2px-equivalent stroke at 24px icon scale.
- Keep imagery calm, low-contrast and secondary to the title, explanation and authorized next action.
- Use neutral surfaces and semantic accent colors sparingly. Never use green to imply payment settlement unless authoritative settlement evidence exists.
- Ensure any important meaning also appears in text. Illustrations are not status indicators.
- Avoid gradients, photorealistic stock imagery, mascots, cartoon finance tropes and decorative backgrounds behind data.

## 3. Appropriate use cases

### Empty states

Use an illustration only if it helps a user understand why the region is empty or what to do next. Examples:

- A simple document tray with an upload action when no documents exist.
- A neutral magnifier/table motif when a search has no results, with query-clear/filter recovery actions.
- A source-to-record connection motif when no reconciliation candidate is available, without drawing a false completed link.
- A clipboard/checklist motif for an empty task list, without implying approvals have been completed.

Every empty state contains a concise heading, truthful explanation, and one authorized next action or a clear reason no action is available. If illustration is redundant or delays the next step, omit it.

### Onboarding

Use step diagrams to explain document intake, extraction review and evidence linking. Show source material, extracted fields and human review as distinct stages; make automated processing an aid, not an infallible agent. Use generic synthetic examples only. Keep the sequence understandable without color or animation.

### Error and exception states

Do not use a playful or celebratory illustration for failed uploads, discrepancies, disputed values, access denial or settlement uncertainty. Explain the current state and safe recovery path in text. A small neutral icon may support the heading but should not soften the seriousness of a financial exception.

## 4. Prohibited or misleading implications

- No generic “paid” or success illustration for a matched invoice, uploaded document, recorded payment reference or approved transaction.
- No delivery truck arriving as proof of goods received; receipt requires evidence.
- No robot/AI head, magic wand, sparkle or neural-network motif that implies extraction/matching is authoritative or error-free.
- No shield/checkmark suggesting a document is secure, genuine, malware-free or legally valid unless the specific claim is supported and precisely labeled.
- No red/green-only diagrams, unlabeled arrows, unexplained dotted lines or color-dependent workflow.
- No fabricated customer, bank, invoice or supplier data. All illustrative content must be clearly synthetic.
- No copied competitor illustration, screenshot, brand mascot or distinctive visual language.

## 5. Layout and responsive behavior

- Keep empty-state artwork modest: generally 48-64px icon-scale elements; onboarding diagrams may occupy a wider panel only when paired with concise text.
- On mobile, reduce or remove decorative art before reducing text size or hiding actions.
- Do not place an illustration inside a dense table row or use it as a substitute for a table, status label, source preview or evidence link.
- Maintain logical reading order: heading, explanation, optional illustration, action. Decorative artwork is hidden from assistive technology.
- Avoid animation by default. If motion clarifies a process, provide a static equivalent and respect reduced-motion preferences.

## 6. Accessibility and review checklist

- Does the illustration add task-relevant information beyond the accompanying text?
- Can users understand the state and next action without seeing the illustration?
- Is every non-decorative image described concisely; are decorative SVGs hidden from assistive technology?
- Does it avoid implying payment, verification, delivery, safety or success that the underlying state does not establish?
- Does it work in monochrome, dark/light themes, high zoom and narrow reflow?
- Is all example data synthetic and free of private/customer information?

## 7. Related documents

- [Iconography System](./iconography-system.md)
- [Icon Inventory](./icon-inventory.md)
- [Visual Identity](./visual-identity.md)
- [High-Fidelity Design Specification](./high-fidelity-design-specification.md)


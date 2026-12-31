# InvoiceTruth Interaction Guidelines

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-033 - Responsive, Accessible & Interaction Design  
**Status:** Proposed interaction standard  
**Date:** 2026-12-01

## 1. Purpose

Define predictable interaction behavior across InvoiceTruth without making reusable components responsible for domain authorization, validation or persistence. Feature modules own business rules and server state; controls communicate user intent and render the authoritative operation result.

Use this document with the [Component State Matrix](./component-state-matrix.md), [Accessibility Specification](./accessibility-specification.md), and [Component Library](./component-library.md).

## 2. Universal interaction rules

- Every actionable control has a persistent visible or programmatic name and a clear result.
- Provide equivalent pointer, touch and keyboard access. Hover can enhance, but never be required.
- Preserve logical reading/focus order through responsive reflow.
- Communicate state with text and structure, not color alone.
- Keep user context across validation, loading, preview, failure and retry. Never silently broaden a query/export or change the selected record.
- A click/submit callback is user intent, not evidence that an operation succeeded. Confirm only after the server reports a known persisted outcome.
- Use disabled only when an action is genuinely unavailable. If disabled, explain the reason in text and do not rely on an inaccessible tooltip.
- Prevent duplicate consequential submission. For ambiguous timeouts, query status/idempotency before offering retry.

## 3. Pointer, hover, focus and active

### Hover

- Optional pointer feedback may include subtle surface, border or underline change.
- Hover content must also be available on focus and touch through an explicit control; critical text/actions cannot exist only in a hover tooltip.
- Hover does not trigger a destructive or financial action.
- If a hover/focus popover appears, keep it dismissible, hoverable where appropriate, and available long enough for users to move into it; avoid obscuring relevant content.

### Focus

- Use a visible, high-contrast focus indicator for keyboard and other focus navigation. Never remove the browser outline without an equivalent.
- Focus order follows the meaningful visual and semantic order; avoid positive `tabindex`.
- Opening a dialog/drawer moves focus into it; closing returns focus to the invoking control unless navigation changes the context.
- On route changes, focus/announce the page heading or main region using the shared navigation pattern.
- Preserve focus when list/table data refreshes; if an item is removed, move focus to a predictable adjacent item or list heading.

### Active and selected

- Pressed/active feedback is immediate, brief and not the only evidence of completion.
- Persistent selection is distinct from focus and hover. Use text/state semantics and programmatic `aria-current`, `aria-selected` or checked state where appropriate.
- Financial direction and status retain explicit labels and signs; never infer from color.

## 4. Disabled and unavailable

- A disabled action is not focusable unless the control pattern requires focus to explain unavailability; provide adjacent reason text or an accessible description.
- Use disabled for unavailable capability/state, not as a substitute for authorization.
- Distinguish: not enabled in release, not configured, permission denied, validation incomplete, stale version, processing, and unavailable due to service failure.
- If the user cannot perform an action, provide a safe alternative or next step where appropriate; do not reveal protected resource existence.
- Read-only fields remain selectable/copyable where safe and are announced as read-only, not silently disabled.

## 5. Loading, success, error and partial outcomes

### Loading

- Keep page/record context stable and show which region is loading.
- Announce meaningful asynchronous loading; avoid repeatedly announcing progress ticks.
- Prevent duplicate submission while the same operation is pending. Keep safe cancel/back options if cancellation is supported.
- Separate accepted/queued/running/complete. Do not invent progress percentages or completion times.

### Success

- Confirm the actual persisted result and the exact changed state.
- For queued jobs say “Queued” or “Processing,” not “Complete.”
- Keep durable results on the page/history when users need to act later; a toast can supplement but not replace this record.
- Distinguish approval from execution, candidate match from verified relationship, allocation from settlement, and document receipt from processing success.

### Error and partial result

- Identify the affected action, safe reason, whether data persisted, whether outcome is known and the next safe recovery step.
- Associate validation messages with fields and provide a summary for multi-error forms.
- Preserve safe input and drafts; clear secrets and sensitive file previews when the session ends or policy requires.
- Partial imports, bulk actions and exports show per-item success/failure and total scope; do not imply all items succeeded.
- Do not expose stack traces, provider response bodies, credentials, protected record values or cross-tenant existence.

## 6. Confirmation dialogs and consequential actions

Use an interruptive confirmation only for consequential or difficult-to-reverse actions, such as approval/rejection, allocation/reallocation, role change, integration disconnect, export of sensitive data, retention/offboarding, or platform configuration. Do not add confirmation to every ordinary click.

A confirmation includes:

1. A title naming the action and target record/organization.
2. Plain-language effect and any irreversible or downstream consequence.
3. Current/proposed state, scope/count/amount where authorized, and any relevant policy/version.
4. Required reason or second approver when policy requires.
5. A specific primary action label (“Disconnect integration,” not “OK”) and a non-destructive cancel/back path.
6. Focus management, Escape behavior and protection against accidental dismissal while a consequential request is in flight.

Recheck permission, target state, policy version and SoD at final submission. A confirmation does not authorize an operation. High-impact or destructive flows may require step-up authentication or typed confirmation, as defined by policy.

## 7. Toasts and durable notifications

- Use a toast for brief, non-blocking confirmation of a non-critical action or as a pointer to a durable result.
- Toasts have a concise text message, appropriate status role, accessible dismissal and enough time to read; do not steal focus or disappear before assistive technology can announce them.
- Do not use a toast as the only way to communicate validation errors, destructive consequences, approval outcomes, async job completion, export availability or important security events.
- Errors requiring action remain visible in context; consequential job outcomes are retained in a status page/history.
- Notifications contain minimal safe content and link to a currently authorized destination; reauthorize the target when opened.

## 8. Micro-interactions and motion

- Use motion only to explain state/relationship (e.g. drawer opening or a value appearing after save), not as decoration or proof of correctness.
- Honor `prefers-reduced-motion`, disable nonessential movement and avoid flashing, parallax or auto-scrolling.
- Keep transitions short and consistent with motion tokens; avoid delaying access to content or action after a state change.
- Focus, selected, hover, success and error states remain understandable with motion removed.
- Do not animate financial values in a way that implies an unverified balance change or causal effect.

## 9. Pattern guidance by control type

| Control/workflow | Interaction contract |
|---|---|
| Button | One clear action; submit state prevents duplicates; label reflects outcome |
| Icon button | Accessible name and visible focus; tooltip optional, not sole label |
| Input/select | Persistent label, help/error association, keyboard selection and preserved valid draft |
| Search/filter | Explicit Apply/clear behavior where needed; announce result changes; preserve authorized scope |
| Tabs | Keyboard navigation and selected state; do not discard unsaved work without warning |
| Dropdown/menu | Keyboard open/navigation/close; Escape and focus return; no hover-only action |
| Dialog/drawer | Accessible name, focus management, explicit cancel/confirm, safe scroll on narrow screens |
| Table | Keyboard-sortable headers, explicit row actions, stable focus during paging/refresh |
| File upload | Picker alternative to drag/drop; per-file feedback; retry uses safe idempotency |
| Document viewer | Labeled page/zoom actions, preserved source context, separate preview/download permissions |
| Chart | Equivalent table/summary; values available without hover; keyboard interaction if needed |
| Toast | Supplementary, non-blocking feedback; durable outcomes remain elsewhere |
| Approval/financial action | Preview target/effect/evidence, confirm specifically, reauthorize at submit, report persisted outcome |

## 10. Related specifications

- [Responsive Design](./responsive-design.md)
- [Accessibility Specification](./accessibility-specification.md)
- [Component State Matrix](./component-state-matrix.md)
- [Component Library](./component-library.md)
- [Screen Specifications](./screen-specifications.md)
- [Data Table Specification](./data-table-specification.md)
- [Unified Reconciliation Workspace](./unified-reconciliation-workspace.md)

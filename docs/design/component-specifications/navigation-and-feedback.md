# Component Specifications: Navigation, Content and Feedback

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-014 - Component Library Architecture  
**Status:** Proposed specifications  
**Date:** 2026-12-01

## 1. Cards

- **Purpose:** Group related content without implying an independent workflow or financial state.
- **Props:** `title`, `description`, `children`, `footer`, `href`/`onClick` only when genuinely interactive, `density`, `selected`.
- **Variants / sizes:** Plain content, metric, actionable link card; compact/comfortable/spacious padding.
- **States:** Default, hover/focus when interactive, selected, loading, empty.
- **Accessibility:** Non-interactive card is not focusable. Interactive card has one semantic link/button, not nested controls.
- **Interaction:** Keep actions explicit; avoid making an entire card clickable when it contains separate actions.
- **Responsive:** Stack grid cards; no fixed width; preserve heading/value association.

## 2. Badges

- **Purpose:** Show a short category or non-authoritative classification.
- **Props:** `label`, `tone`, `icon`, `aria-label` only if needed.
- **Variants / sizes:** Neutral, info, warning, blocking, verified; compact, default. Do not use a generic “success” variant.
- **States:** Static; interactive filter badges additionally have selected/focus states.
- **Accessibility:** Visible text required. Icon is decorative if redundant. Tone never carries the meaning alone.
- **Interaction:** A static badge is not a button; a filter badge is a real button with selected state.
- **Responsive:** Label may wrap in cards; do not truncate unique state text.

## 3. Tooltips

- **Purpose:** Explain a nonessential icon/control or short term.
- **Props:** `content`, `trigger`, `placement`, `delay`, `disabled`.
- **Variants / sizes:** Plain text; short rich content only when needed.
- **States:** Hidden, pointer hover, keyboard focus, touch-open.
- **Accessibility:** Trigger remains named; tooltip is associated and available on focus. Essential instructions and errors must not exist only in a tooltip.
- **Interaction:** Escape dismisses; hover/focus can reveal; no interactive controls inside a tooltip.
- **Responsive:** Position within viewport; on touch use a deliberate disclosure/popover rather than hover-only behavior.

## 4. Dropdown menus

- **Purpose:** Present a small set of related commands or navigation destinations.
- **Props:** `trigger`, `items`, `onSelect`, `placement`, `disabled`, `busy`, `closeOnSelect`.
- **Variants / sizes:** Action menu, navigation menu, select menu (select behavior uses a select/combobox component).
- **States:** Closed, open, focused item, disabled item, busy, empty.
- **Accessibility:** Button trigger exposes expanded/controls state; menu follows menu keyboard pattern, labels each command, and returns focus to trigger on dismissal.
- **Interaction:** Escape/outside dismissal; arrow navigation; destructive actions are separated and confirmed. Do not place authorization-sensitive actions in hidden menus without server checks.
- **Responsive:** Align to trigger and viewport; on narrow screens use a full-width sheet/menu when a popover would clip.

## 5. Tabs

- **Purpose:** Switch among closely related views within one page context.
- **Props:** `items`, `activeKey`, `onActiveKeyChange`, `orientation`, `lazy`, `keepMounted`.
- **Variants / sizes:** Horizontal default; vertical only for larger settings sections.
- **States:** Active, inactive, hover, focus, disabled, loading panel.
- **Accessibility:** Tablist/tab/tabpanel relationships, selected state and roving keyboard focus; choose automatic or manual activation consistently.
- **Interaction:** Tabs change view, not route-level hierarchy; preserve local state where appropriate and avoid unsaved data loss.
- **Responsive:** Scroll tabs with visible affordance or switch to labeled select only when tab semantics and active context remain clear.

## 6. Breadcrumbs

- **Purpose:** Show current location and provide parent navigation in deep record flows.
- **Props:** `items[{label, href}]`, `currentLabel`, `separator`.
- **Variants / sizes:** Standard text breadcrumbs; compact by truncating middle ancestors only.
- **States:** Current item, parent link, focus.
- **Accessibility:** Navigation landmark with accessible name; current page marked; separators hidden from assistive technology.
- **Interaction:** Parent items navigate to stable locations; current item is not a link.
- **Responsive:** Collapse nonessential ancestors to a labeled menu while retaining a clear back/parent affordance.

## 7. Pagination

- **Purpose:** Navigate through a bounded result set.
- **Props:** `page`, `pageSize`, `totalCount` or `hasNextPage`, `onPageChange`, `onPageSizeChange`.
- **Variants / sizes:** Numbered, previous/next, cursor-based.
- **States:** First/last page, loading, disabled controls, empty results.
- **Accessibility:** Navigation landmark and descriptive names (“Page 2”); expose current page; controls announce result range when available.
- **Interaction:** Changing filters resets or reconciles page consistently; preserve sort/filter state. Cursor mode does not imply a known total.
- **Responsive:** Use previous/next and concise range on narrow screens; keep page-size selector usable.

## 8. Toast notifications

- **Purpose:** Briefly acknowledge a noncritical transient event.
- **Props:** `tone`, `title`, `message`, `duration`, `action`, `onDismiss`.
- **Variants / sizes:** Info, warning, error, confirmation; single compact width, stacked queue.
- **States:** Entering, visible, paused, dismissed.
- **Accessibility:** Appropriate polite/assertive live announcement; no focus stealing. Include text, not color alone.
- **Interaction:** Dismissible; pause timeout on hover/focus where applicable. Never use as sole evidence for approval, export availability or financial mutation; durable results belong in the record/task history.
- **Responsive:** Fixed safe-area placement; stack without covering primary controls; actions remain reachable.

## 9. Progress indicators

- **Purpose:** Communicate ongoing or measurable work.
- **Props:** `value`, `max`, `label`, `statusText`, `indeterminate`, `estimatedTime`.
- **Variants / sizes:** Determinate bar, indeterminate bar/spinner, step progress.
- **States:** Idle, active, paused, complete, failed, indeterminate.
- **Accessibility:** Determinate progress exposes current/min/max and label; indeterminate has visible “Processing” text. Do not announce every increment.
- **Interaction:** Completion/failure comes from authoritative job state; do not fabricate percentages or ETA.
- **Responsive:** Bar fills available width; step labels can wrap or compress to current step plus total on mobile.

## 10. Skeletons

- **Purpose:** Reserve layout during initial data loading.
- **Props:** `variant`, `rows`, `columns`, `label`, `active`.
- **Variants / sizes:** Text, table rows, cards, document-preview placeholder.
- **States:** Loading, replaced with data, replaced with empty/error.
- **Accessibility:** Mark skeleton decorative/hidden; parent region exposes busy/loading state and a concise label.
- **Interaction:** Do not make skeletons clickable or announce fake content. On request completion replace with actual data, empty or error state.
- **Responsive:** Match the responsive content shape; avoid layout shifts and never mimic sensitive values.

## 11. Empty states

- **Purpose:** Explain why a collection or panel contains no items and offer the next authorized action.
- **Props:** `title`, `description`, `illustration`, `action`, `reason`, `scope`.
- **Variants / sizes:** First-use, no search results, no assigned tasks, filtered-empty, no eligible candidate.
- **States:** Empty, unavailable, filtered-empty.
- **Accessibility:** Clear heading, explanation and action; artwork decorative unless it conveys nonredundant meaning.
- **Interaction:** Distinguish “no records” from “no matching records” and “not authorized”; do not invent access details. Action is permission-checked.
- **Responsive:** Prioritize text/action; illustration may be removed before content is compressed.

## 12. Error panels

- **Purpose:** Explain a blocking or recoverable failure and safe recovery options.
- **Props:** `title`, `message`, `correlationId`, `retryable`, `onRetry`, `supportLink`, `severity`.
- **Variants / sizes:** Inline field/section error, page error, service unavailable, job failure.
- **States:** Recoverable, retrying, failed again, terminal, partial outcome/unknown outcome.
- **Accessibility:** Error heading and text are associated; focus is moved only when needed; never communicate error by color/icon alone.
- **Interaction:** Explain what succeeded/failed and whether retry is safe. Unknown outcomes require a status check, not an immediate duplicate action. Sanitize technical details.
- **Responsive:** Full width; action remains visible; long recovery guidance wraps and stays readable.

## 13. Status indicators

- **Purpose:** Present a defined business/process state alongside its record.
- **Props:** `status`, `label`, `description`, `timestamp`, `source`, `tone`, `icon`.
- **Variants / sizes:** Inline badge, list row, timeline event, detailed status panel.
- **States:** Use domain-provided states only; component does not infer transitions.
- **Accessibility:** Visible text label is mandatory; icon is supplementary. Expose timestamps/source where they change interpretation.
- **Interaction:** Link to supporting evidence/review only when authorized. Preserve distinctions among Matched, Verified, Approved, Delivered and Settled.
- **Responsive:** Short inline status may wrap in card mode; detailed context moves to record detail without losing the label.


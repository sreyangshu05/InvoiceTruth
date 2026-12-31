# Component Specifications: Actions, Inputs and Upload

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-014 - Component Library Architecture  
**Status:** Proposed specifications  
**Date:** 2026-12-01

Props below describe the conceptual shared API, not a committed framework implementation. All states shown to users must reflect real component and server state.

## 1. Buttons

- **Purpose:** Submit a form or perform a clearly scoped action.
- **Props:** `variant`, `size`, `type`, `disabled`, `loading`, `leadingIcon`, `trailingIcon`, `onClick`, `aria-describedby`.
- **Variants / sizes:** Primary, secondary, quiet, destructive; small/medium/large. Medium is default, 40px visual height; keep hit area at least 44px.
- **States:** Default, hover, pressed, focus-visible, disabled, loading.
- **Accessibility:** Native `<button>`; visible action label; preserve focus outline; loading state exposes “Working…” or task-specific text and prevents duplicate submission.
- **Interaction:** One primary action per decision area. Destructive or financial actions state the exact verb and target, with confirmation where required. `onClick` expresses intent, not success.
- **Responsive:** Keep touch target >=44px; action groups wrap/stack without hiding primary or cancel actions.

## 2. Icon buttons

- **Purpose:** Compact secondary utility action when a visible text label would be redundant.
- **Props:** `icon`, `aria-label`, `size`, `disabled`, `loading`, `onClick`, `aria-describedby`.
- **Variants / sizes:** Neutral, quiet, destructive; 16/20/24px icon in minimum 44px target.
- **States:** Default, hover, pressed, focus-visible, disabled, loading.
- **Accessibility:** Required specific accessible name including object context for repeated row controls; SVG is decorative. Provide visible text fallback if the icon asset is missing.
- **Interaction:** Do not use icon-only controls for consequential approval/reject/delete/export actions unless their effect is unmistakable and confirmed.
- **Responsive:** Maintain 44px target; do not shrink hit area with the glyph.

## 3. Text inputs

- **Purpose:** Collect a single-line text, numeric or date-like value.
- **Props:** `id`, `name`, `type`, `value`, `onValueChange`, `label`, `helpText`, `error`, `required`, `disabled`, `readOnly`, `autoComplete`, `inputMode`, `maxLength`.
- **Variants / sizes:** Text, email, number, password, URL, date-text fallback; default 40px height with 12px inline padding.
- **States:** Empty, filled, focus, invalid, disabled, read-only, submitting.
- **Accessibility:** Persistent associated label, autocomplete/input mode where appropriate, help/error via described-by, invalid state communicated programmatically and in text.
- **Interaction:** Preserve safe user input after validation/server errors. Do not silently coerce identifiers, currency or source text.
- **Responsive:** Full available width; wrap help/error text; do not use placeholder as label.

## 4. Textareas

- **Purpose:** Collect multi-line notes, reasons or long text.
- **Props:** Text-input props plus `rows`, `maxLength`, `resize`, `characterCount`, `autoGrow`.
- **Variants / sizes:** Standard 3-5 rows; long-form 6+ rows; resizable only where layout permits.
- **States:** Empty, filled, focus, invalid, disabled, read-only, character limit reached.
- **Accessibility:** Persistent label; character counts and errors associated and announced when they affect the user.
- **Interaction:** Preserve line breaks; show remaining/maximum count when limits matter. Do not use a textarea for unstructured content that has required fields.
- **Responsive:** Full width; allow vertical growth/scroll; never force horizontal resize on mobile.

## 5. Select controls

- **Purpose:** Choose one value from a short, finite set.
- **Props:** `id`, `name`, `value`, `options`, `onValueChange`, `label`, `placeholder`, `helpText`, `error`, `required`, `disabled`.
- **Variants / sizes:** Native select preferred; default 40px control height. Custom searchable combobox only when option scale justifies it.
- **States:** Unselected, selected, open, focus, invalid, disabled, loading options, no options.
- **Accessibility:** Native semantics preferred. Custom control follows combobox/listbox keyboard and announcement pattern; labels and selected option are exposed.
- **Interaction:** Include an explicit blank/placeholder choice when selection is optional; do not silently select a consequential default.
- **Responsive:** Menu is viewport-bounded and touch-operable; selected value must remain visible.

## 6. Multi-select controls

- **Purpose:** Choose multiple values from a known set.
- **Props:** `value[]`, `options`, `onValueChange`, `label`, `maxSelections`, `searchable`, `helpText`, `error`, `disabled`.
- **Variants / sizes:** Checkbox list for short/visible sets; searchable token/chip combobox for longer lists.
- **States:** Empty, selected, open, searching, limit reached, invalid, disabled, loading.
- **Accessibility:** Use a documented listbox/checkbox-group pattern; announce selection count; each remove-chip action has an accessible name naming the value.
- **Interaction:** Selection/removal is reversible before form submission. Clearly explain selection limits and do not hide selected values in a collapsed count.
- **Responsive:** Popup fits viewport; chips wrap; mobile may use a full-width sheet with Apply/Cancel.

## 7. Checkboxes

- **Purpose:** Toggle independent choices or acknowledge a required condition.
- **Props:** `checked`, `indeterminate`, `onCheckedChange`, `label`, `description`, `disabled`, `required`.
- **Variants / sizes:** Standard checkbox; group uses fieldset/legend. Minimum 44px target around a smaller visual box.
- **States:** Unchecked, checked, indeterminate, focus, disabled, invalid.
- **Accessibility:** Native checkbox preferred; label is clickable and describes the choice. Indeterminate state is exposed programmatically.
- **Interaction:** Do not pre-check material consent, access grants or financial decisions. Group related options; use required errors in text.
- **Responsive:** Keep label wrapping within the hit region; maintain target size.

## 8. Radio buttons

- **Purpose:** Choose exactly one option from a small mutually exclusive set.
- **Props:** `name`, `value`, `options`, `onValueChange`, `label`/`legend`, `disabled`, `required`, `orientation`.
- **Variants / sizes:** Vertical list by default; horizontal only for short options; cards only where extra descriptions are necessary.
- **States:** Unselected, selected, focus, disabled, invalid.
- **Accessibility:** Native radio group semantics; fieldset/legend; arrow keys move selection within the group.
- **Interaction:** Do not allow deselection if business requires one choice; explain any consequential choice before selection.
- **Responsive:** Horizontal layouts wrap or stack at narrow widths; preserve DOM and keyboard order.

## 9. Switches

- **Purpose:** Represent an immediate binary preference/configuration state.
- **Props:** `checked`, `onCheckedChange`, `label`, `description`, `disabled`, `pending`.
- **Variants / sizes:** Standard only; avoid custom sizes that reduce target.
- **States:** Off, on, focus, disabled, pending/saving, save error.
- **Accessibility:** Native checkbox with switch semantics or a well-tested switch pattern; label names the resulting state. Expose pending and failure in text.
- **Interaction:** Use only for a clear on/off setting. For high-impact settings, prefer explicit Save or confirmation instead of an immediate switch. Never use as a substitute for an action button.
- **Responsive:** Label and description wrap; target >=44px.

## 10. Date pickers

- **Purpose:** Enter or select a date or date range using the user's locale.
- **Props:** `value`, `range`, `locale`, `min`, `max`, `onValueChange`, `disabledDates`, `label`, `error`, `clearable`.
- **Variants / sizes:** Single date, range; text entry remains available as a reliable fallback.
- **States:** Empty, selected, calendar open, invalid, out-of-range, disabled, loading constraints.
- **Accessibility:** Calendar grid supports keyboard navigation and announces month/year, selected date and bounds. Inputs remain labeled and parse errors are textual.
- **Interaction:** Preserve the user's typed value until validation; respect timezone and date-only semantics. Do not auto-shift a business date based on local timezone.
- **Responsive:** Desktop popover; narrow full-width sheet or inline calendar with previous/next month controls.

## 11. Search fields

- **Purpose:** Find authorized records by text, identifier or configured fields.
- **Props:** `value`, `onValueChange`, `onSubmit`, `scope`, `debounceMs`, `suggestions`, `clearable`, `label`.
- **Variants / sizes:** Global search, scoped table search, filter search.
- **States:** Empty, typing, suggestions, loading, results, no results, error, cleared.
- **Accessibility:** Labeled search input; suggestions use combobox semantics, keyboard selection and announcement. Search scope is communicated.
- **Interaction:** Debounced suggestions are advisory; submit is explicit where needed. Clear resets query/filters predictably; do not announce each keystroke as a result.
- **Responsive:** Full-width field on narrow screens; suggestions remain viewport-bounded and preserve selected result.

## 12. File uploaders

- **Purpose:** Select and submit allowed documents for secure ingestion.
- **Props:** `accept`, `multiple`, `maxFileCount`, `maxFileSize`, `onFilesSelected`, `uploadState`, `error`, `disabled`.
- **Variants / sizes:** Dropzone with button; compact attachment control; multi-file queue.
- **States:** Idle, dragging, selected, validating, uploading, processing, complete, rejected, retryable failure.
- **Accessibility:** Native file input remains reachable; visible choose-file action; errors name the file/reason; progress and completion are announced without relying on color.
- **Interaction:** Client checks are advisory; server validation and malware scanning are authoritative. Show per-file progress, preserve successful/failed item boundaries, and prevent unsafe duplicate retries. Never imply OCR or security success from extension/icon.
- **Responsive:** Dropzone becomes a full-width choose-file target; support camera capture only when product/platform requirements authorize it; queue and retry controls remain touch-operable.


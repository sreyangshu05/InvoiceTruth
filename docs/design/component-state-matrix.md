# InvoiceTruth Component State Matrix

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-033 - Responsive, Accessible & Interaction Design  
**Status:** Proposed shared component state contract  
**Date:** 2026-12-01

## 1. Purpose

This matrix defines the minimum shared visual, interaction and accessibility states for reusable components. Feature modules supply authorized data and own business meaning; a generic component must not invent status, authorize an operation, or infer success from a click.

Every implemented state is tested for pointer, keyboard, touch, screen-reader name/state, contrast, responsive reflow and reduced motion as applicable. A state may be omitted only when it is semantically inapplicable; do not simulate success or emptiness.

## 2. State vocabulary

| State | Meaning and presentation |
|---|---|
| Rest | Default available presentation; label, value and purpose are clear |
| Hover | Optional pointer affordance; never the only access route or meaning |
| Focus | Keyboard/system focus is clearly visible and not obscured |
| Active/pressed | Immediate action feedback; not evidence of persistence |
| Selected/current | Persistent choice/current location; distinct from hover/focus and exposed programmatically |
| Disabled | Action cannot currently be used; reason is perceivable and not color-only |
| Read-only | Value is available but not editable; remains distinguishable from disabled/empty |
| Loading | Operation/data is pending; scope/context remains and no stale or fabricated value appears |
| Success | Only confirmed persisted result; async “queued” remains a separate status |
| Error | Action/data failure with safe explanation and recovery; no success-shaped fallback |
| Empty | No data exists for the stated scope; distinct from filtered-empty, permission-limited or unavailable |
| Partial/stale | Incomplete or outdated data is explicitly labeled with known scope/freshness |
| Permission-revoked | Clear protected data and provide a safe access/return state |

## 3. Component state matrix

| Component | Hover / focus / active | Disabled / selected | Loading | Success | Error / empty / partial | Accessibility and responsive requirement |
|---|---|---|---|---|---|---|
| Buttons | Pointer hover optional; persistent focus; pressed feedback | Disabled has reason; selected only for toggle/choice semantics | Prevent duplicate submit; announce pending | Outcome reflects persisted action, not click | Inline/context error; retry only when safe | Text label; 44px product target; stack/wrap without clipping |
| Icon buttons | Tooltip on hover and focus where helpful | State exposed for toggle; disabled reason available | Busy state announced | Durable outcome elsewhere if consequential | Error not conveyed only by icon/color | Accessible name required; enlarge hit area if glyph is compact |
| Text input / textarea | Focus border/ring distinct from hover | Read-only distinct from disabled | Async validation announced | Saved state shown by form, not control alone | Field error associated; preserve safe input | Persistent label/help; virtual keyboard; 100% width narrow |
| Select / multi-select | Keyboard focus and popup state visible | Selected options exposed; unavailable option reason clear | Options-loading announced | Selection value and count visible | No options vs. failed load distinct | Native preferred; custom pattern supports arrows/Escape; mobile list |
| Checkbox / radio / switch | Focus and checked state independent | Checked/disabled exposed; no color-only state | Saving preference announced if async | Confirm persisted choice | Error preserves prior known value; not silently toggled | Label and group legend; target includes label |
| Date picker | Keyboard-openable calendar; focus path clear | Selected date/range and disabled dates explained | Calendar data load only if needed | Applied range and date semantics shown | Invalid/unavailable range linked to fields | Text entry alternative; narrow calendar fits viewport |
| Search/filter | Focus and clear control visible | Applied filters persistent; selected filter state exposed | Announce search pending/results | Result count and applied state updated | No matches vs. no permission/service failure distinct | Filter panel usable by keyboard/touch; count not leak hidden data |
| Navigation/menu/tab | Hover optional; focus/current page visible; active feedback | Current/selected semantics programmatic | Route loading announced without stale content | Destination heading/context updated | Forbidden/unavailable safely handled | Keyboard pattern, focus return, responsive drawer/tab overflow |
| Data table/list | Row hover optional; focus on links/actions | Sort/selection/disabled-row reasons exposed | Labeled skeleton and status | Authoritative row state after mutation | Empty, filtered-empty, partial, error, permission-limited differ | Semantic headers; mobile labeled cards or confined accessible scroll |
| Card/badge/status | Hover only if supplementary | Status text remains; selected card explicit | Skeleton shape not mistaken for data | Exact state text | Partial/stale/error meaning explicit | Text and icon supplement color; reflow without clipping |
| Dialog/drawer | Focused controls; no hover dependency | Destructive disabled state explained | Pending state cannot be double-submitted | Close only after known outcome or safe continuation | Error remains in dialog; safe cancel when possible | Accessible name, focus containment/return; mobile body scroll |
| Toast/progress | Dismiss control focusable; no hover required | Progress cannot imply completion | Announced pending state; honest progress only | Brief toast may supplement durable success | Error toast supplements persistent context | Appropriate live/status role; avoid repeated announcements |
| Empty/error panel | Optional links/buttons have hover/focus | Retry disabled with reason if unavailable | Panel may show local retry loading | Clear recovery success state | Distinguish absent data, failed query, no permission | Heading and actionable text; responsive wrap |
| File uploader | Drop-zone hover is optional; picker control focusable | Unsupported file/reason, selected files and remove controls | Per-file stage and transfer status | Durable accepted/queued result | Rejected/quarantined/unknown distinct; safe retry | Browse alternative; camera optional; row cards on mobile |
| Document viewer | Labeled controls; focus remains in meaningful sequence | Page/zoom disabled at limits with state announced | Preview and metadata independently load | Current page/source version clear | Quarantine/integrity/unsupported and no-history distinct | Keyboard page/zoom; responsive Preview/Details switch |
| Chart | Hover tooltip supplementary; focus only if interactive | Selected series/period announced | Chart-specific loading label | Data basis/freshness shown | Empty/unavailable/partial distinct; no fabricated zero | Accessible summary plus equivalent data table |
| Confirmation | Focused dialog controls and clear action | Confirm disabled until valid requirement satisfied | Submission locks duplicate action | Outcome shows exact persisted result | Error retains context; no accidental close | Specific title/action, focus management, mobile-safe layout |

## 4. Consequential operation states

For approval, payment allocation, integration connect/disconnect, role changes, exports, retention/offboarding and platform configuration, use the following operation lifecycle where applicable:

`ready → review required → submitting → queued/running (if async) → succeeded | partial | failed | outcome unknown`

- **Ready:** Target, current state, permission and available action are explicit.
- **Review required:** User sees effect, scope, source/evidence and policy before confirming.
- **Submitting:** Prevent duplicate action; preserve the target identity and request reference.
- **Queued/running:** Report accepted work without implying completion; provide durable status.
- **Succeeded:** Only after authoritative confirmation; show exact changed state and audit/history reference where permitted.
- **Partial:** Show completed vs. rejected items and whether a further action is safe.
- **Failed:** Explain persistence state and safe recovery; do not imply rollback unless verified.
- **Outcome unknown:** Query status/idempotency before resubmission; never reflexively repeat a consequential action.

The server rechecks current authorization, target version, business rules and SoD at execution. Confirmation is not authorization.

## 5. Design and verification checklist

- Every visible state has a text/programmatic equivalent; color is supplementary.
- Hover cannot expose unique essential instructions/actions.
- Focus indicator is visible in each state and not clipped/obscured by sticky or overflow containers.
- Disabled controls provide a perceivable reason where the reason affects the next step.
- Loading does not look like zero, empty or success. Partial/stale is not silently treated as complete.
- Errors have an actionable safe recovery path and identify whether the operation outcome is known.
- Async and consequential results persist beyond a toast.
- State transitions work at narrow widths, 200% zoom, keyboard-only, touch and screen-reader use.
- Financial values preserve exact meaning, currency, sign and unit in all states.
- Permission revocation clears protected content and actions immediately from the rendered view.

## 6. Related specifications

- [Responsive Design](./responsive-design.md)
- [Accessibility Specification](./accessibility-specification.md)
- [Interaction Guidelines](./interaction-guidelines.md)
- [Component Library](./component-library.md)
- [Component Specifications](./component-specifications/actions-and-inputs.md)
- [Design Token Architecture](./design-tokens.md)
- [Screen Specifications](./screen-specifications.md)

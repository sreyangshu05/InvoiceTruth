# InvoiceTruth Screen Specifications

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-006 - Complete Screen Inventory & Design Specification  
**Status:** Proposed interaction specifications; visual prototypes and policy approvals pending  
**Date:** 2026-12-01

## 1. How to use this document

[Screen Inventory](./screen-inventory.md) lists each screen's ID, route, audience, purpose, data, actions and reusable template. This document specifies the common interaction contracts, loading/empty/error/success states, responsive behavior and screen-specific variations for every inventory ID. [Screen Role Matrix](./screen-role-matrix.md) defines role/capability visibility and action boundaries.

Do not implement every route as an independent visual design. Shared templates are listed in the inventory; use the same accessible list, form, system, review, record and export patterns, while preserving domain-specific meaning. All states must be explicit, accessible and tenant-scoped.

## 2. Global shell and state requirements

### Shared authenticated shell

- Display active organization context, page title, authorized primary navigation, global search, notification center, quick actions where permitted, help and profile menu.
- Render navigation from effective capabilities; the API still authorizes each page/action and filters fields before serialization.
- On tenant switch/logout/session expiry, cancel tenant-specific requests and clear prior-tenant data before rendering another context.
- Set page title and a single main heading on navigation; move focus or announce the route change. Preserve a safe return-to-list path.
- Use visible status text plus icon/structure; never convey state using color alone. Persistent operation results are not replaced by transient toasts.
- Financial values use exact server-provided representations, explicit currency/sign and UOM. Unknown values show “Not provided”/“Needs review,” never zero.

### State contract

Every page uses the relevant states below. When a state does not apply (e.g. marketing page with no API), omit it rather than simulate a successful empty result.

| State | Required behavior |
|---|---|
| Loading | Preserve page context; use a labeled skeleton/progress description; never flash another user/tenant's content. Long-running work shows accepted/queued/processing separately. |
| Empty | Explain why there is no content and give one authorized next action. Distinguish genuinely no records from no search results, no assigned work, no permission, or no connection. |
| Error | Explain affected operation, what persisted, whether retry is safe, a recovery action, and a sanitized correlation ID as appropriate. Never show success-shaped fallback or stack/provider details. |
| Success | Confirm the persisted outcome and exact next state. For async operations, “queued” is not “complete”; approval is not execution; a match is not settlement or delivery. |
| Partial / conflict | Preserve safe draft/input; identify accepted vs rejected rows, stale version or unresolved fields; allow compare/reload/retry without duplicate consequential actions. |
| Forbidden / expired | Clear protected cached data, do not reveal cross-tenant/resource existence, explain safe access-request or return path. |

### Responsive and accessibility baseline

- WCAG 2.1 AA is the PRD target; verify with keyboard and assistive technology, not only automated scanning.
- Keyboard access and visible focus are required for forms, menus, filters, tables, dialogs, file selection, source viewers, approval actions and row actions.
- Desktop prioritizes dense review/comparison. Mobile prioritizes capture and short assigned tasks. Tables reflow into explicitly labeled key-value/detail views rather than relying on inaccessible horizontal scrolling.
- Support zoom/reflow, semantic labels/headings, screen-reader status announcements, non-color status, adequate touch targets (PRD target ≥44px for mobile core actions), reduced motion, and file-picker alternatives to camera/drag/drop.

## 3. Reusable template specifications

### T-Public — public informational page

- **Components:** Public header/footer, semantic content sections, approved claims, consent/privacy links, accessible CTA.
- **Loading:** Static content loads directly; any consented third-party content has an explicit pending state.
- **Empty:** Not applicable.
- **Error:** Content/route unavailable page with public-safe contact/return link.
- **Success:** Navigation to requested public page or approved sign-in entry; no claim that account creation succeeded until application confirms.
- **Responsive:** Single-column mobile reading, keyboard-accessible nav, no essential content only in animation.
- **Applies to:** PUB-01–PUB-07. Marketing origin, pricing and claims remain TBD and require approval.

### T-Auth — authentication and verification

- **Components:** Labeled identity fields, approved identity-provider buttons, status/help text, submit control, password visibility if supported, challenge timer/resend when permitted.
- **Loading:** Disable duplicate submit; announce authentication/checking state and preserve safe destination.
- **Empty:** Explain available sign-in options or that no verification challenge is pending.
- **Error:** Generic non-enumerating message; field-level format errors; rate limits and provider outage have a safe retry/recovery path.
- **Success:** Continue only after verified identity/session; redirect to onboarding, workspace chooser or authorized workspace.
- **Responsive:** Focused single-column, mobile keyboard types appropriate to contact/challenge, visible focus and no loss of entered safe data.
- **Applies to:** AUTH-01, AUTH-03–AUTH-06. Each flow may add its own consent/token/capability details.
- Detailed registration, login, reset, MFA, session-expiry and suspension behavior is specified in [Authentication Screens](./authentication-screens.md) and [Authentication Flows](./authentication-flows.md).

### T-System — callback, route boundary and safe failures

- **Components:** Minimal status/redirect surface, one main heading, safe return action; no third-party analytics on grant exchange.
- **Loading:** Explicit identity/grant validation or route resolution; no previous protected screen.
- **Empty:** Not applicable.
- **Error:** Safe generic failure; preserve correlation ID; no token, provider detail or resource-existence disclosure.
- **Success:** Callback routes to the resolved next step; forbidden/not-found/system error routes provide safe recovery without implying a mutation succeeded.
- **Responsive:** Readable single-column status; keyboard/screen-reader announcement.
- **Applies to:** AUTH-02, AUD-01, SYS-01–SYS-03.

### T-Form — onboarding, profile and record forms

- **Components:** Main heading, step/progress indicator where relevant, labeled fields, field and summary validation, save/cancel, dirty-state handling, explanatory helper text.
- **Loading:** Show submit/persisting state; prevent duplicate consequential submissions; preserve draft on transient failure.
- **Empty:** Initial creation form uses explicit required/optional labels; absence of existing record is not an error.
- **Error:** Keep safe input, associate error with field, explain conflict/authorization and whether persistence occurred; allow safe retry/reload.
- **Success:** Confirm persisted version and next page; distinguish saved profile from activated integration or completed onboarding.
- **Responsive:** Stacked fields, touch-friendly controls, no multi-column form at narrow widths; keyboard order follows visual order.
- **Applies to:** ONB-01, ONB-02, ONB-03, PROF-01, SET-02; supplier/customer create forms when capability exists.

### T-Confirmation — durable completion

- **Components:** Outcome summary, persisted setup status, next action, optional checklist.
- **Loading:** Used only while setup status is being authoritatively resolved.
- **Empty:** If nothing was created, return to setup with explanation.
- **Error:** Explicit setup incomplete/unknown state and idempotent retry/support path.
- **Success:** Show organization is usable only after all required provisioning succeeded; offer Overview, upload or invite.
- **Responsive:** Single-column actionable summary.
- **Applies to:** ONB-04.

### T-List — directories, queues and histories

- **Components:** Page heading, local search/filter/sort, accessible table/list, stable row identity, permission-filtered columns/actions, pagination, status legend/help, bulk actions only when safe.
- **Loading:** Table skeleton with announced loading; preserve query/filter state.
- **Empty:** Distinguish no records, no matching results, no assigned tasks, and no authorized results; show an authorized create/import/clear-filter action only.
- **Error:** Keep filters; show safe retry, refresh, return to list or correlation ID. For partial import/queue outcomes identify row-level state.
- **Success:** Show authoritative refreshed row status after mutations; announce task completion without claiming downstream business event occurred.
- **Responsive:** Desktop data table with scannable columns; mobile labeled cards/key-value rows and essential actions visible; filters in an accessible panel.
- **Applies to:** ORG-01, DOC-01, SUP-01, CUS-01, PUR-02, PUR-03, DEL-01, PAY-01, PAY-03, REC-01, EXC-01, TASK-01, NOT-01, SET-03.
- Document list/search and selection behavior is detailed in [DocumentHub Design](./documenthub-design.md).

### T-Upload — document intake

- **Components:** File picker/drag-drop/camera, destination context, accepted formats/limits, per-file progress, result list, duplicate/rejected reasons, remove/retake.
- **Loading:** Per-file transfer and validation stages; announced state; allow cancellation only where safe.
- **Empty:** Explain supported input and offer picker/camera; do not make drag-drop the only path.
- **Error:** Per-file reason and whether source is staged/accepted/quarantined; safe retry uses same upload intent; scan unavailable remains blocked.
- **Success:** Confirm durable intake and exact next processing state (queued/needs review), not OCR success.
- **Responsive:** Mobile camera-first with retake and ≥44px primary controls; desktop multi-file batching and clear per-file results.
- **Applies to:** DOC-02; upload entry from any other page uses the same component/state contract.
- File selection, per-file progress, duplicate/blocked outcomes and retry flows are detailed in [Document Upload Flows](./document-upload-flows.md).

### T-Record — domain record detail

- **Components:** Record identity/status, summary, source/evidence links, related-record navigation, sections/tabs for details/history, capability-gated contextual actions.
- **Loading:** Skeleton without stale prior record data; show safe route back.
- **Empty:** Empty optional section explains absence without using zero as a placeholder.
- **Error:** Record unavailable, version conflict or partial dependent-data failure is explicit; maintain authorized sections only.
- **Success:** Saved action updates authoritative status and history; show what did and did not change.
- **Responsive:** Desktop split/section layout; mobile stacked sections, clear source/back links and no hidden critical action.
- **Applies to:** DOC-03, SUP-02, CUS-02, PUR-04, DEL-03, PAY-04.
- Document preview, metadata, history and download rules are detailed in [Document Viewer Specification](./document-viewer-specification.md).

### T-Review — source-to-extraction review

- **Components:** Source viewer with page/zoom/rotation, extracted field list, per-field confidence/reason, bounding-box jump, version diff, save/cancel.
- **Loading:** Source and field data load with separate states; never show unverified placeholder values as authoritative.
- **Empty:** Explain no extraction exists and offer supported reprocess/manual review.
- **Error:** Source preview/OCR/version conflict failure retains original and safe draft; distinguish failed render from missing source.
- **Success:** New append-only correction version, actor/time and downstream re-evaluation state are visible; do not label it paid/reconciled.
- **Responsive:** Desktop side-by-side; narrow screen uses source/fields switcher or deliberate sequence preserving page/field context; keyboard navigation between fields and source.
- **Applies to:** DOC-04.

### T-ModuleLanding — shallow module entry

- **Components:** One-sentence purpose, capability-filtered subnavigation, current task/count summaries if authorized, direct links.
- **Loading:** Resolve allowed sections before displaying; no empty disabled menu items.
- **Empty:** Explain module has no current records and show authorized import/create path.
- **Error:** Safe module-level error and route back.
- **Success:** Navigation opens selected canonical list; count summaries reflect server-authorized data.
- **Responsive:** Stacked module links on mobile; no nested menu deeper than necessary.
- **Applies to:** PUR-01.

### T-Capture — receiver/mobile delivery capture

- **Components:** Assignment/PO context, camera/file picker, receiver-safe quantity/observation fields, retake, upload progress, submit.
- **Loading:** Assignment and upload states distinct; maintain safe captured draft during transient network failure where supported.
- **Empty:** No assigned work message with safe escalation/contact route; do not reveal finance records.
- **Error:** Permission/scope/closed PO or upload failure explained without price/balance fields; retry safe capture.
- **Success:** Show evidence received and receipt-record status separately; offer next assigned task.
- **Responsive:** Mobile-first portrait, large separated targets, camera/gallery alternative, low-bandwidth resilience; desktop remains simple.
- **Applies to:** DEL-02.

### T-Import — bank statement mapping/import

- **Components:** File selection, detected columns, explicit debit/credit direction/currency, row preview, mapping validation, duplicate/balance warnings, submit.
- **Loading:** Parse/import progress with durable batch ID and no repeated submit.
- **Empty:** No file selected instructions/template.
- **Error:** Row-level rejection, mapping issue, unsupported format, or unknown job outcome; preserve source and safe mapping draft; status lookup before repeat.
- **Success:** Show accepted/duplicate/rejected/review counts and link to batch; explicitly state import is not allocation or settlement.
- **Responsive:** Step-based single-column on mobile; dense preview table adapts into row cards without losing direction or source values.
- **Applies to:** PAY-02.

### T-Comparison — reconciliation/candidate review

- **Components:** Two/three-way evidence comparison, rule/reason explanation, exact source references, confidence dimension labels, alternatives, history, explicit decision controls.
- **Loading:** Candidate and source versions load independently; mark stale/missing references.
- **Empty:** No candidate explains missing evidence and links to import/request path.
- **Error:** Version conflict/engine failure keeps prior run read-only and offers a linked rerun; never manufacture a match.
- **Success:** Record decision/reconciliation result and history; show separate delivery, approval/readiness and settlement states.
- **Responsive:** Desktop aligned comparison; mobile step/accordion with labeled source/normalized values; no clipped amount/currency/UOM.
- **Applies to:** REC-02.

### T-Investigation — discrepancy workbench

- **Components:** Neutral category/severity, compared values and evidence, impact basis, assignment, append-only notes, request/evidence actions, resolution proposal and timeline.
- **Loading:** Show case state and progressive evidence; no fabricated default status.
- **Empty:** No evidence/notes explains how to add or request it.
- **Error:** Stale version, unavailable source, permission or notification failure separated; preserve notes draft and return path.
- **Success:** Confirm note/assignment/request or resolution proposal persisted; case closes only after required approval/domain command.
- **Responsive:** Desktop side-by-side evidence and case; mobile stacked case/evidence; keyboard accessible actions and neutral status text.
- **Applies to:** EXC-02.

### T-Approval — approval decision

- **Components:** Requested action/target version, exact effect/currency, evidence, policy/version, requester, SoD status, reason input, approve/reject buttons.
- **Loading:** Revalidate target/policy/eligibility; disable decision until authoritative state arrives.
- **Empty:** No eligible request message and route to task queue.
- **Error:** Self-approval, expired/stale request, concurrent decision or execution failure distinctly identified; no optimistic “approved.”
- **Success:** Show decision status separately from owning-module command execution; include reason/actor/time and next action.
- **Responsive:** Review evidence first, then decision; confirmation summary for consequential action; accessible modal/focus if used.
- **Applies to:** TASK-02.

### T-Dashboard — operational overview

- **Components:** Role-scoped summary, freshness timestamp, actionable queue links, chart/table equivalents and clear definitions.
- **Loading:** Per-card loading; keep stale data visibly dated or omit it, never display as current without provenance.
- **Empty:** Explain first useful setup/upload action and link to it if authorized.
- **Error:** Isolate failed widget; no zero-valued fallback for unavailable data; offer refresh.
- **Success:** Updated metrics after server-confirmed changes; distinguish counts/readiness from cash movement.
- **Responsive:** Cards stack; table and charts have accessible text/table equivalent; no important action hidden below decorative visuals.
- **Applies to:** DASH-01.

### T-Report — report view

- **Components:** Report title/definition, safe filters, generated time, accessible chart/table, export entry.
- **Loading:** Show query/generation state, preserve filters.
- **Empty:** Distinguish no activity from no matching filter; never imply missing data equals zero.
- **Error:** Filter validation/service error explicit; retain safe filters and correlation ID.
- **Success:** Show data freshness/scope; link to source rows subject to permission.
- **Responsive:** Charts provide table/list equivalents; filters collapse accessibly; numeric columns remain readable.
- **Applies to:** RPT-01.

### T-Audit — immutable audit/evidence history

- **Components:** Chronological timeline, actor/action/time/target/version, filters, source/evidence links, read-only affordances.
- **Loading:** Paginated timeline loading and stable chronological context.
- **Empty:** Explain no events in selected authorized scope.
- **Error:** State if an evidence reference is unavailable; preserve timeline and safe request-access path.
- **Success:** Read-only event/evidence inspection; no edit/delete controls.
- **Responsive:** Timeline rows become labeled event cards; chronology, actor and event details remain available.
- **Applies to:** RPT-02, AUD-02.

### T-Evidence — source/evidence viewer

- **Components:** Exact source version, preview/page navigation, hash/version/provenance, linked business records, authorized download.
- **Loading:** Validate grant/resource and load exact object; clear stale cached content on scope change.
- **Empty:** No source attached state with link to request evidence.
- **Error:** Expired grant, denied access, corrupt preview or missing object are distinct; do not expose object path.
- **Success:** Show source and provenance; viewing does not certify truth or delivery.
- **Responsive:** Desktop preview plus provenance panel; mobile source/metadata switcher; zoom and keyboard/page controls.
- **Applies to:** EV-01.

### T-Export — export request and status

- **Components:** Allowlisted export types/scope, field/privacy explanation, async status, expiry, checksum/manifest instructions.
- **Loading:** Submission/status polling does not duplicate jobs; show queued/processing/ready distinctly.
- **Empty:** No export history; show create action only if authorized.
- **Error:** Job failed/unknown outcome, expired/revoked access or integrity issue clearly distinguished; status check before retry.
- **Success:** Reauthorize current membership/grant at download, show expiration and manifest; no durable bearer-link assumption.
- **Responsive:** Scope review readable on mobile; download and expiry controls explicit.
- **Applies to:** EV-02, EV-03, AUD-03.

### T-Settings — identity/organization configuration

- **Components:** Capability-filtered section navigation, current value/version, save/publish confirmation, history/help.
- **Loading:** Resolve capabilities and data before showing controls.
- **Empty:** No configurable sections or no connections; explain only applicable next action.
- **Error:** Permission, stale version, provider failure or save failure are distinguished; preserve safe drafts.
- **Success:** Confirm persisted version/effective date/audit event; integration “saved” is not “connected.”
- **Responsive:** Shallow section menu, stacked forms, mobile accessible confirmations.
- **Applies to:** PROF-02, SET-01, SET-04, SET-05, SET-06.

### T-Admin — separate staff operations

- **Components:** Staff identity/context, least-privilege actions, tenant support-grant workflow, reason/ticket/time scope, staff audit history.
- **Loading:** Verify staff session, MFA and grant context; never load customer financial data by default.
- **Empty:** No pending operations/grants; do not expose tenant inventory unnecessarily.
- **Error:** Denied/expired grant, policy conflict, or operational failure identified; no bypass.
- **Success:** Confirm only the operational action/grant status; log actor/reason/scope and expiry.
- **Responsive:** Desktop operational console; elevated grant review remains readable and confirmable on mobile, or is explicitly restricted to managed desktop by policy.
- **Applies to:** ADM-01, ADM-02. Separate staff application, not customer shell.

## 4. Screen-specific state variations

| Screen IDs | Additional requirements beyond template |
|---|---|
| PUB-01 | Marketing home is separate-origin/TBD; no V1 route or unapproved public claims. |
| PUB-02, PUB-03 | Use only approved capability descriptions; identify evidence as records and do not claim that a match proves delivery/payment. |
| PUB-04 | Security/privacy statements require legal/security approval and must not imply certification or disclose operational details. |
| PUB-05 | Pricing, plan limits and trial terms require commercial approval before the page is enabled. |
| PUB-06 | Legal text, jurisdiction, effective date and version are Legal-owned; no placeholder policy presented as current terms. |
| PUB-07 | Collect only approved contact information; show purpose/privacy notice, validation, submission outcome and non-enumerating failure state. |
| AUTH-02 | Never render callback query values/tokens; validate state/nonce once; on failure clear callback state and restart sign-in safely. |
| AUTH-06 | Invitation details are limited before recipient authentication; expired invitation provides authorized resend/contact path. |
| AUTH-04 | Recovery proof is single-use; successful recovery revokes affected sessions and returns through normal session/workspace resolution. |
| AUTH-05 | Show masked verified destination and challenge expiry; resend respects rate limits; success does not grant tenant membership by itself. |
| ONB-01–04 | Provisioning is atomic/idempotent; if status is unknown, query existing operation before another create. Intake address shown only after provisioned. |
| DOC-01, DOC-03, DOC-04 | Malware/quarantine state blocks preview; exact duplicate and near-duplicate states differ; original binary and prior extraction remain immutable. |
| SUP-01/SUP-02 | Possible entity duplicates show evidence and alternatives; no merge solely on fuzzy name. |
| CUS-01/CUS-02 | Not rendered in V1; gated behind approved V1.5 AR release. |
| PUR-02/PUR-04 | PO amendments are versioned; closed/cancelled PO requires explicit warning/route. |
| DEL-02/DEL-03 | Receiver payload omits prices, invoice totals and bank balances; uploaded evidence and goods receipt remain distinct. |
| PAY-02/PAY-03/PAY-04 | Imported row is not payment allocation; show debit/credit direction and balance discontinuity; prevent duplicate row processing. |
| REC-02 | Candidate/matched/reconciled states are not approval or settlement; policy/source changes create a new run. |
| EXC-02 | Neutral language only; resolved case stays auditable and may be reopened through new event. |
| TASK-02 | SoD and target-version validation precede decision; approval and execution results are separate. |
| RPT-01 | Only V1 core reports are active; deferred tax-verified, scheduled and commitment reports remain absent until approved. |
| AUD-01–03 | Grant is removed from URL immediately; no tenant switch; access revocation clears cached evidence and blocks downloads. |
| SET-06 | Show provider scopes/status and consent, never secret material; only enabled provider/channel can appear. |
| SYS-01/SYS-02 | Use same presentation for inaccessible resource and nonexistent resource where necessary to prevent enumeration. |

## 5. Acceptance checklist

- Each screen ID in the [Screen Inventory](./screen-inventory.md) maps to a template and has documented loading, empty, error, success and responsive behavior.
- Each screen has a primary purpose, data needs and primary/secondary action inventory.
- Every action is capability-gated and server-authorized; no UI-only permission enforcement.
- A safe next action exists for every terminal error or blocked state.
- No screen conflates match, verification, approval, delivery, allocation and settlement.
- Receiver and auditor restrictions apply to returned payloads, search, notifications, exports and downloads—not only to component visibility.
- V1.5, TBD and staff-only screens do not appear in active V1 navigation.

## 6. Related documents

- [Screen Inventory](./screen-inventory.md)
- [Screen Role Matrix](./screen-role-matrix.md)
- [Usability Strategy](./usability-strategy.md)
- [Navigation Hierarchy](./navigation-hierarchy.md)
- [Frontend Architecture](../architecture/frontend-architecture.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)


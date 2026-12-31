# InvoiceTruth User Flow Diagrams and Journey Specifications

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-005 - Complete User Flow Diagrams  
**Status:** Proposed flows; requirements and release scope remain subject to sign-off  
**Date:** 2026-12-01

## 1. Scope and flow conventions

This specification covers the 24 requested journeys and pairs with the overview diagram in [diagrams/user-flows.mmd](./diagrams/user-flows.mmd) and the reusable recovery patterns in [Exception Flows](./exception-flows.md). The PRD remains pending decision sign-off, so these are design flows, not a claim that the screens or integrations are implemented.

For detailed authentication form states and identity-specific branches, see [Authentication Screens](./authentication-screens.md) and [Authentication Flows](./authentication-flows.md).

- **V1** is the focused AP evidence loop. A file import, match suggestion, approval, delivery record, verification and settlement are separate events.
- **V1.5** flows are described for traceability but must remain unavailable until that scope is approved and implemented.
- “Payment recording” means preserving/importing evidence of a payment event; InvoiceTruth does not initiate a bank/payment transfer.
- “Edit invoice” means an append-only correction or versioned business action. The uploaded source binary is never overwritten.
- Every flow must preserve tenant scope, server-side authorization, audit provenance and an accessible recovery path.
- Actor choices in the flows are capability-based. A user's display role alone does not grant an action.

### Shared completion states

Use explicit outcomes such as **saved**, **queued**, **needs review**, **candidate suggested**, **decision recorded**, **approval pending**, **approved but not executed**, **failed with recovery**, and **export ready/expired**. Do not use a generic “done” message for a queued, matched, approved, delivered or settled operation.

## 2. Journey flows

### UF-01 — Registration and login (V1)

- **Starting point:** Public sign-in/registration entry.
- **User action:** Select approved email/phone verification or OIDC; provide identity proof; authenticate.
- **System response:** Validate OTP or OIDC issuer/audience/state/nonce, enforce rate limits, create or resolve the stable user identity and server-managed session.
- **Decision points / alternatives:** Existing verified identity → continue; new verified identity → offer organization setup; multiple active memberships → workspace chooser; one membership → open authorized workspace; MFA/step-up required → complete it before protected access.
- **Errors and recovery:** Invalid/expired/replayed proof → generic error and safe retry/recovery; provider unavailable → preserve the user's place and show retry/support route; account state ambiguous → do not disclose account existence.
- **Completion / next action:** Authenticated session with a verified membership, organization setup, or workspace selection. See [Exception Flows: identity and membership](./exception-flows.md#1-identity-and-membership).

### UF-02 — Password/account recovery (V1 if local login is enabled)

- **Starting point:** Sign-in help link.
- **User action:** Submit a verified recovery identifier; follow a one-time provider recovery link/code; choose new credentials or complete provider recovery.
- **System response:** Return a generic response, validate proof and expiry, update identity-provider credentials, revoke affected sessions/tokens, record a security event and notify verified contacts when supported.
- **Decision points / alternatives:** Recovery proof valid → complete recovery; expired/invalid proof → request a new proof; high-risk recovery → step-up or provider-managed escalation.
- **Errors and recovery:** Rate limit without confirming account presence; do not email, display, or log old password/OTP/recovery code; if provider is unavailable, preserve request guidance and retry safely.
- **Completion / next action:** User signs in through a new session and returns to workspace resolution. If local password authentication is not selected, the identity provider owns recovery and this route redirects to it.

### UF-03 — Business onboarding (V1)

- **Starting point:** Verified first-time user with no usable organization.
- **User action:** Create organization, enter supported business profile and base currency, review the profile, optionally invite team members, finish setup.
- **System response:** Validate business data and slug, atomically provision isolated tenant, initial Owner membership, audit event and dedicated intake address; start the setup checklist.
- **Decision points / alternatives:** Valid setup → open workspace; optional invite skipped → continue with owner; unsupported/invalid profile or missing required currency → stay on the relevant step.
- **Errors and recovery:** Duplicate slug/contact → offer safe alternative or sign-in path; provisioning failure → state clearly that setup did not complete and allow idempotent retry; partial setup must not appear usable.
- **Completion / next action:** Organization Overview with next actions such as upload/import evidence or invite members. Never imply that unconfigured optional integrations are active.

### UF-04 — Organization/workspace switching (V1 only when multiple memberships exist)

- **Starting point:** Workspace selector in shell/profile menu or `/workspaces`.
- **User action:** Choose an organization the user belongs to; confirm/discard unsaved edits if present.
- **System response:** Revalidate membership and organization state server-side; rotate session/context; cancel tenant-scoped requests, clear prior-tenant cache, then load the selected workspace.
- **Decision points / alternatives:** One membership → no switcher; valid membership → enter; stale/removed membership → deny and return to eligible workspace; in-progress edits → save or discard explicitly.
- **Errors and recovery:** Network/authorization failure → retain no prior tenant data, show safe no-access/retry state and an authorized workspace option.
- **Completion / next action:** Selected tenant Overview; no old-tenant content remains visible. Multi-entity practice switching remains V1.5.

### UF-05 — Team invitation and acceptance (V1)

- **Starting point:** Authorized member-management page or onboarding invitation step.
- **User action:** Enter invitee contact, choose an allowed role/scope and send; invitee opens time-bound link, authenticates/verifies the matching contact, and accepts.
- **System response:** Bind one-time invitation to tenant, contact, exact capabilities/scope and 72-hour expiry; acceptance atomically creates membership and audit event.
- **Decision points / alternatives:** Recipient is new → complete identity setup; existing user → sign in then accept; invite expired → authorized inviter resends, invalidating prior token; optional invite skipped → continue onboarding.
- **Errors and recovery:** Seat/role grant limit → explain and route to authorized admin; recipient mismatch/tampered/reused token → reject without revealing tenant details and offer contact/inviter path.
- **Completion / next action:** Invitee lands on the permitted role-aware workspace; inviter sees pending/accepted/expired status.

### UF-06 — Supplier creation and duplicate handling (V1)

- **Starting point:** Purchasing > Suppliers or a confirmed extraction that references an unknown supplier.
- **User action:** Authorized user chooses Add supplier, enters/validates supported identity data and aliases, reviews possible existing records, then saves.
- **System response:** Normalize/search within the active tenant, check exact identifiers and suggest possible matches; create a canonical supplier only after server validation and authorization.
- **Decision points / alternatives:** Exact identifier already exists → open existing record; ambiguous similar name → compare evidence and select existing or request review; no candidate → create new record.
- **Errors and recovery:** Validation/conflict → retain safe form data and explain field-level issue; stale simultaneous create → re-query candidates; never silently merge.
- **Completion / next action:** Supplier record with audit provenance, or a link to the confirmed existing supplier; return to invoice/PO review.

### UF-07 — Customer creation (V1.5, not active in V1)

- **Starting point:** Future customer/AR workflow only.
- **V1 behavior:** Do not show a live customer-create action or collect an unsupported customer business record. If a user arrives through a stale/deep link, explain that customer AR management is not available in this release and return them to the AP workspace.
- **Future flow:** Authorized user opens Customers > Add, enters the approved customer identity data, checks tenant-scoped exact/possible duplicates, resolves ambiguity with evidence, saves the new canonical customer, then links an authorized receivable/document.
- **Decision points / alternatives:** Existing exact identifier → open record; ambiguous identity → hold for human resolution; duplicate save conflict → reload candidate list.
- **Errors and recovery:** Preserve permitted draft inputs without creating a partial customer; route authorization failures to an organization admin.
- **Completion / next action:** In V1, return to a supported AP task; in V1.5, show the saved customer and next supported AR action. No unapproved supplier/customer portal is implied.

### UF-08 — Document upload (V1)

- **Starting point:** Documents inbox, mobile capture entry or authorized quick action.
- **User action:** Select/drop files or use camera; confirm destination organization/entity and upload; monitor per-file progress.
- **System response:** Create an authorized idempotent upload intent, validate type/size, stage to private quarantine, scan and hash, detect exact same-entity duplicate, promote clean original immutably, register metadata and enqueue processing.
- **Decision points / alternatives:** Clean new file → accepted/queued; near duplicate → keep as review candidate; exact duplicate → link to existing record and do not reprocess; encrypted PDF → ask for password through the secure flow; multi-file batch → show per-file results.
- **Errors and recovery:** Unsupported/large/corrupt/malware/scan unavailable → explicit blocked/rejected/quarantined reason; scanner outage fails closed; interrupted transfer resumes/retries the same intent where safe; accepted original remains available if OCR is down.
- **Completion / next action:** Per-file state is shown: upload accepted and processing queued, needs classification/review, duplicate, or rejected with supported remediation. See [Exception Flows: upload and OCR](./exception-flows.md#2-document-intake-and-extraction).

### UF-09 — OCR/extraction review (V1)

- **Starting point:** Document inbox item marked Needs classification/review or a review notification.
- **User action:** Open source preview, inspect highlighted field evidence and confidence/reason, correct permitted values, reclassify only when supported, save correction.
- **System response:** Preserve original and prior extraction; validate correction, create append-only extraction version with actor/time and evidence provenance; rerun dependent checks where needed.
- **Decision points / alternatives:** Field supported by source → confirm/correct; unsupported or unreadable → leave unresolved and request better evidence/manual follow-up; classification ambiguous → leave Needs classification.
- **Errors and recovery:** Concurrent edit/version conflict → keep draft, reload latest version and compare; preview/OCR failure → offer original download if authorized and manual entry/retry; no success-shaped fallback.
- **Completion / next action:** Corrected version is saved and marked for the next eligible reconciliation or reviewer; correction does not itself verify, approve, or settle the invoice.

### UF-10 — Supplier invoice creation and editing (V1)

- **Starting point:** Upload/classified supplier invoice, an authorized invoice list, or an import.
- **User action:** Review the candidate invoice record and supplier/PO linkage; create the invoice business record from accepted source data; correct extraction through UF-09; make only explicitly supported versioned changes.
- **System response:** Check required source, supplier identity, duplicate candidates, arithmetic and record version; persist source-linked invoice record and audit event. Recompute affected match/exception projections asynchronously or through owning-module commands.
- **Decision points / alternatives:** Duplicate candidate → hold for human confirmation; missing supplier/PO → save to review/incomplete state if policy permits; extraction/source mismatch → needs review; supported edit → append a version/event.
- **Errors and recovery:** Validation/version conflict → preserve user input and explain; mutation unavailable by role → route to authorized reviewer; do not overwrite original document or mark invoice paid by editing a status.
- **Completion / next action:** Invoice appears in Purchasing with a clear processing/review/match state and links to source document, PO, delivery and reconciliation.

### UF-11 — Purchase order creation/import (V1)

- **Starting point:** Purchasing > Purchase orders or intake of PO PDF/CSV.
- **User action:** Upload/import or enter supported PO information; select/resolve supplier; review lines and revisions; save/submit.
- **System response:** Validate tenant/supplier and source, check duplicates/revision conflicts, preserve original/import version, establish ordered-quantity/price reference and audit history.
- **Decision points / alternatives:** Existing PO/revision → open or import as a new version; supplier ambiguous → route to UF-06 review; malformed file/line → show rejected rows and correction path.
- **Errors and recovery:** Import fails → retain accepted rows/status and allow safe retry of failed rows only; stale revision → compare and resolve rather than overwrite.
- **Completion / next action:** PO is visible in Purchasing and can be linked to delivery evidence and supplier invoice; it is not evidence that goods arrived.

### UF-12 — Goods receipt recording (V1)

- **Starting point:** Authorized receiving task or open PO/Delivery detail.
- **User action:** Select PO lines, record observed/accepted quantities and damage/rejection notes, attach supporting evidence and submit.
- **System response:** Recheck open PO, branch/receiver scope and quantity policy; create an attributed receipt event; preserve source evidence and audit history. Blind-receiving omits price/total/bank data.
- **Decision points / alternatives:** Valid complete receipt → record; partial/short or damaged goods → record actual quantity and flag review; closed/cancelled PO → block and route to Procurement; unsupported UOM → hold for review.
- **Errors and recovery:** Concurrent receipt/PO change → reload balances and request confirmation; upload failure → save permitted draft or reattach; never silently adjust accepted quantity.
- **Completion / next action:** Receipt event and evidence are linked; next step is comparison/review. The recorded receipt documents an authorized observation; it is not a payment or proof beyond the recorded evidence.

### UF-13 — Delivery verification (V1)

- **Starting point:** Deliveries list, PO evidence chain, or assigned receiver capture task.
- **User action:** Open challan/photo/POD, compare reported and recorded quantities against PO and invoice, record a receipt or reviewer decision as authorized.
- **System response:** Preserve separate delivery evidence and goods-receipt states; evaluate quantity/UOM rules; create a discrepancy when billed quantity exceeds accepted/ordered quantity or evidence conflicts.
- **Decision points / alternatives:** Evidence supports quantities → mark the configured evidence check verified; partial/missing evidence → keep partial/review state; UOM conflict → require review; price/bank details stay masked for receiver.
- **Errors and recovery:** Blurry/missing document → retain raw photo and request clearer evidence/manual quantities; invalid/closed PO → route to Procurement; never infer delivery solely from uploaded file or match.
- **Completion / next action:** Verified evidence check or open investigation/awaiting-evidence task. Payment status remains separate.

### UF-14 — Payment evidence recording (V1, no payment execution)

- **Starting point:** Authorized bank import, payment evidence document upload, or payment/reconciliation detail.
- **User action:** Import a bank row or submit an authorized receipt/voucher/screenshot; review date, direction, amount, reference and supplier candidate; confirm a supported link if permitted.
- **System response:** Preserve source row/document, normalize a payment event with provenance, deduplicate scoped source identities, and create explainable reconciliation candidates.
- **Decision points / alternatives:** Exact evidence link → show candidate/recorded link; ambiguous counterparty/reference → ask for review; duplicate accounting/bank evidence → link sources without double counting; short/over amount → retain unmatched/unapplied state and flag.
- **Errors and recovery:** Malformed/duplicate source → show import/document result and next step; do not retry an uncertain create with a new key; refresh authoritative outcome.
- **Completion / next action:** Payment evidence is recorded/imported and either linked for review or remains unapplied/unmatched. No bank transfer is initiated and a match does not assert settlement by itself.

### UF-15 — Bank transaction import (V1 CSV/OFX)

- **Starting point:** Payments > Bank imports or quick action.
- **User action:** Select an allowed CSV/OFX file, map columns, preview direction/date/amount/reference and confirm import.
- **System response:** Validate schema/encoding and tenant permission; parse asynchronously; deduplicate overlapping rows; check running-balance continuity if provided; report row-level accepted/duplicate/rejected/review outcomes.
- **Decision points / alternatives:** Mapping valid → import; uncertain columns/sign → ask user to remap; overlap duplicate → preserve prior row and link/skip idempotently; balance break → import with review state if policy allows, never conceal it.
- **Errors and recovery:** Invalid file/row → retain source and show correction/template; job timeout → show queued/unknown status and safe refresh/retry; do not reimport successful rows blindly.
- **Completion / next action:** Import result page links unmatched rows to Reconciliation; no imported row automatically settles an invoice.

### UF-16 — Invoice reconciliation (V1)

- **Starting point:** Reconciliation queue, invoice/PO detail or a completed import.
- **User action:** Open candidate chain; compare supplier, invoice, PO, delivery/receipt and eligible payment/bank evidence; accept/reject/defer candidate where authorized.
- **System response:** Run versioned deterministic and confidence-aware checks; explain evidence/rules; create match decision and audit event; route hard conflicts, low confidence and missing evidence to Exceptions.
- **Decision points / alternatives:** Exact eligible evidence → record match state; probable/partial/conflicting → human review; unmatched → request source/import; missing receipt → no delivery assertion; payment candidate → no allocation/settlement without owning-module action.
- **Errors and recovery:** Stale source/policy or concurrent decision → supersede/re-run with latest versions; engine failure → retain inputs, show failed run and safe retry; no automatic forced reconciliation.
- **Completion / next action:** Clear matched/reconciled state only when required checks pass, or an open exception with owner and next action. See [Exception Flows: reconciliation](./exception-flows.md#3-reconciliation-and-financial-action).

### UF-17 — Partial payment allocation (V1.5; limited V1 handling)

- **Starting point:** Authorized Payment detail linked to an invoice with an outstanding balance.
- **V1 behavior:** Full one-to-one AP matching is the supported path. An apparent short payment remains partially evidenced/unmatched or an exception; do not expose an unsupported split-allocation control.
- **V1.5 future flow:** Select payment and one/more invoices; inspect authoritative available payment and invoice balances/currency; allocate amounts; preview remaining unapplied payment and invoice balances; submit with idempotency key.
- **Decision points / alternatives:** Allocation totals within both bounds and same currency → commit atomically; partial amount → remain partially settled; remainder → explicitly unapplied; stale/concurrent balance or currency mismatch → block and reload.
- **Errors and recovery:** Duplicate submission returns original result; failed transaction leaves no partial allocations and offers safe refresh; over-allocation never clamps silently.
- **Completion / next action:** In V1, open a payment-shortfall exception/request evidence; in V1.5, show the exact allocations and remaining balances. No payment is executed.

### UF-18 — Discrepancy investigation (V1)

- **Starting point:** Exceptions queue, record detail or notification.
- **User action:** Triage category/severity/evidence, assign to authorized role/member, compare source values, add append-only note, request internal/supplier evidence, propose disposition.
- **System response:** Recheck permissions and current evidence; preserve the discrepancy and versioned history; notify only authorized recipients; route approval-required disposition to approval flow.
- **Decision points / alternatives:** OCR/source error → UF-09 correction and rerun; evidence missing → awaiting-evidence with owner/deadline; legitimate variance → propose reasoned resolution; duplicate → confirm or mark not duplicate; external reply → attach as unverified evidence for review.
- **Errors and recovery:** Stale state/concurrent change → reload; recipient/provider delivery failure → preserve request and show retry/status; unauthorized actor → no mutation and safe escalation.
- **Completion / next action:** Resolved only after required disposition/approval/domain command succeeds; otherwise remains assigned, awaiting evidence, or pending approval. New evidence can reopen through an audited event. Do not classify discrepancy as fraud.

### UF-19 — Approval and rejection (V1 basic policy/SoD)

- **Starting point:** Task/approval queue or authorized approval link.
- **User action:** Inspect action, target version, evidence, amount/currency, policy and requester; approve or reject with required reason.
- **System response:** Revalidate current membership, approval slot, policy version, target version, SoD and idempotency; persist one immutable decision.
- **Decision points / alternatives:** Eligible distinct approver and valid target → decision accepted; self-approval/role loss/expired target → block and reassign/recalculate; approval succeeds → owning module separately executes/rechecks command; rejection → return to correction/investigation.
- **Errors and recovery:** Concurrent decision/stale version → show latest decision and history; command execution failure → show approved-but-not-executed/failed state and safe owner action; never imply approval equals payment or delivery.
- **Completion / next action:** Approved action execution outcome or rejected task with reason and a correction/resubmission path. A changed target requires a new request.

### UF-20 — Report generation (V1 core; advanced reports deferred)

- **Starting point:** Reports & Audit or an authorized report link.
- **User action:** Choose the core report and safe filters/date range; inspect the preview; request CSV or audit package if available.
- **System response:** Apply current row/field permissions and approved business definitions; return an authorized summary or create async export job with status/expiry.
- **Decision points / alternatives:** Small report → render authorized view; large export → queued/processing then ready; restricted data → omit or deny before generating.
- **Errors and recovery:** Invalid filter → preserve allowed inputs and explain; job failure/timeout → show failed or outcome-unknown and safe status refresh/retry; authorization revoked → block download and clear cached result.
- **Completion / next action:** View report or download ready export; if unavailable, return to report filters. Tax-verified/scheduled reports are not exposed unless approved and implemented.

### UF-21 — Evidence inspection (V1)

- **Starting point:** Authorized document, reconciliation, discrepancy, audit event or explicit auditor grant.
- **User action:** Open an evidence link, inspect exact source/version/page and related history; download only if authorized.
- **System response:** Reauthorize tenant/resource/version on each request; provide a short-lived exact-object download or authenticated preview; display provenance and linked decisions.
- **Decision points / alternatives:** Member access valid → show permitted evidence; auditor grant valid → show only explicit shared scope; version missing/unavailable → retain metadata and show recovery/request-owner route.
- **Errors and recovery:** Grant expired/revoked or access removed → clear evidence cache, show access-expired state and safe request-access option; storage/preview failure → retry or report issue with correlation ID.
- **Completion / next action:** User returns to originating record/queue or permitted export; viewing a document does not verify its truth.

### UF-22 — Integration setup (conditional; connector-specific release gates)

- **Starting point:** Authorized Settings > Integrations or supported onboarding channel.
- **V1 behavior:** Show only approved, shipped channels (e.g. identity configuration or dedicated forwarding-address information if exposed). Direct upload and CSV/PDF remain the baseline. Do not show accounting OAuth, live bank feeds or payment execution as available.
- **Future connector flow:** Select named approved provider; review purpose/scopes/data handling; authenticate through provider consent; validate callback/state/tenant binding; test connection; show sync status and recovery; allow revoke/disconnect.
- **Decision points / alternatives:** Consent accepted and validated → connection active; partial/expired consent → reauthorize; unsupported provider/region → keep manual fallback; revoke → stop sync and preserve accepted history.
- **Errors and recovery:** Provider unavailable/throttled/schema changed → visible failed/reauth-required state with safe retry; never ask for bank password/OTP or silently broaden scopes.
- **Completion / next action:** Active connection with least privilege and health status, or settings return with PDF/CSV fallback. See [Exception Flows: integration and provider failures](./exception-flows.md#5-integration-and-export-failures).

### UF-23 — Account settings (V1)

- **Starting point:** User profile menu or authorized organization Settings.
- **User action:** Choose own profile/security or organization profile/members/roles/preferences; edit only permitted fields; confirm changes.
- **System response:** Separate identity-level and tenant-level settings; validate capability, expected version, step-up requirements and grant ceiling; audit consequential changes.
- **Decision points / alternatives:** Own contact/security change → verify new factor and revoke/rotate as required; member role change → check grant ceiling and revoke stale sessions; organization profile → save versioned supported fields.
- **Errors and recovery:** Stale version → retain draft and compare/reload; last-owner removal/privilege escalation → block and explain safe transfer path; unauthorized setting → hide or deny without changing data.
- **Completion / next action:** Show persisted setting/version and return to profile/settings; membership changes take effect within the specified revocation window.

### UF-24 — Data export (V1 authorized audit/CSV export)

- **Starting point:** Reports & Audit > Exports or scoped audit record.
- **User action:** Select permitted export type, record set, date range and format; review scope/fields; submit.
- **System response:** Authorize source rows and fields at request time and again at delivery; create idempotent async job; include source/version/audit references and SHA-256 manifest for audit ZIP.
- **Decision points / alternatives:** Within limits → queue job; large but supported → async progress; out-of-scope type/field → reject or omit according to explicit policy; full offboarding archive is separately approved and not an ordinary audit export.
- **Errors and recovery:** Generation failure → show safe reason/status and authorized retry; user/role/grant revoked or export expired → deny download and clear local copy; uncertain submit → query job before creating another.
- **Completion / next action:** Authorized download with expiry and integrity instructions, or status/retry/request-access path. No URL or notification grants durable access.

## 3. Journeys and MVP boundary

| Journey group | Flow IDs | V1 status |
|---|---|---|
| Identity and organization | UF-01–UF-05, UF-23 | V1, subject to identity-provider and MFA policy decisions |
| Supplier/AP evidence | UF-06, UF-08–UF-13, UF-18–UF-21 | V1 core workflows |
| Payments and reports | UF-14–UF-16, UF-20, UF-24 | V1 limited to user-provided evidence, CSV/OFX, AP, core reports and authorized exports |
| Future AR/payment complexity | UF-07, UF-17 | V1.5; no V1 customer-create or partial split allocation controls |
| Integrations | UF-22 | Only approved shipped V1 channels; accounting sync V1.5 and live bank feeds V2 |

## 4. Related documents

- [Flow Diagram Source](./diagrams/user-flows.mmd)
- [Exception and Recovery Flows](./exception-flows.md)
- [Application Sitemap](./sitemap.md)
- [Page Inventory](./page-inventory.md)
- [Financial Business Rules](../architecture/financial-business-rules.md)
- [Document Ingestion Workflow](../architecture/document-ingestion-workflow.md)
- [OCR Architecture](../architecture/ocr-architecture.md)
- [Workflow Engine](../architecture/workflow-engine.md)
- [Approval Model](../architecture/approval-model.md)
- [Discrepancy Investigation Workflow](../architecture/investigation-workflow.md)
- [Integration Architecture](../architecture/integration-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md)


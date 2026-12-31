# InvoiceTruth Organization Management Screens

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-019 - Business Onboarding & Organization Management  
**Status:** Proposed screen specification; organization and regional policy decisions remain open  
**Date:** 2026-12-01

## 1. Scope and access model

These screens cover initial organization setup and subsequent organization profile, membership, supplier and enabled-integration management. The proposed setup routes follow [Page Inventory](./page-inventory.md). Every field and action is server-authorized by current membership, capability and scope; a display role or route does not grant access.

The initial creator becomes Owner only after verified identity and durable provisioning. Organization setup, Owner administration and financial permissions remain separate. Use one organization workspace in the V1 customer UI; multi-entity CA switching and V1.5/V2 capabilities are not presented as available.

## 2. Screen inventory

| Screen ID | Screen | Candidate route / placement | Access | Required vs optional |
|---|---|---|---|---|
| ONB-WELCOME | Welcome | First-run setup entry | Verified user with create/setup capability | Continue; no profile data collected |
| ONB-CREATE | Organization creation | `/setup/organization` | Verified user; server confirms no existing usable organization or allowed creation | Organization name and successful provisioning required |
| ONB-PROFILE | Business profile | `/setup/organization/profile` | Owner or capability-authorized administrator | Base currency and matching configuration required before reconciliation; other details progressive |
| ONB-INDUSTRY | Industry selection | Profile step | Owner/admin with matching-configuration permission | Approved preset required before reconciliation rules initialize |
| ONB-ADDRESS | Business address | Profile step or later Settings | Owner/admin with profile-edit permission | Optional unless an enabled feature/legal policy specifically requires it |
| ONB-TAX | Tax information | Profile step or later Settings | Owner/admin with sensitive profile permission | Optional when not applicable; never a general workspace-entry gate |
| ONB-TEAM | Team invitation | `/setup/organization/members` or Members | Owner/member manager, within grant ceiling | Optional |
| ONB-ROLE | Role assignment | Inline for each invitee | Inviter may grant selected role/scope | Required only to send an invite |
| ONB-SUPPLIERS | Supplier import | Optional checklist action; supplier import flow | Supplier import/create permission | Optional; manual/normal feature path remains available |
| ONB-CUSTOMERS | Customer import | Future optional screen; route is TBD and hidden in V1 | Future customer-import capability only; unavailable in V1 | Optional if a future release approves AR/O2C; never required for onboarding |
| ONB-INTEGRATIONS | Integration setup | Optional checklist action / enabled Settings section | Integration configuration capability | Optional; show only implemented/enabled channels |
| ONB-COMPLETE | Setup completion | `/setup/complete` | Active organization member; content scoped to capabilities | Enter product; no optional task required |

## 3. Individual screen specifications

### ONB-WELCOME — Welcome

- **Purpose:** Set expectations and explain that the user can enter the product after organization creation, then finish optional tasks later.
- **Content:** Short value statement, required information summary, privacy link if approved, time-neutral progress overview. Do not state a completion-time guarantee.
- **Primary action:** Create organization / Continue.
- **Failure/recovery:** If identity is not verified or creation is not permitted, route to the relevant verification/sign-in/help state without collecting organization data.
- **Responsive/accessibility:** Single-column; one H1; visible skip/exit only where safe; keyboard focus on heading.

### ONB-CREATE — Organization creation

- **Purpose:** Provision the isolated tenant and first Owner membership.
- **Fields:** Required organization legal/display name according to product policy; generated slug suggestion (editable where supported). The dedicated intake-forwarding address is generated, not manually entered. Do not collect address, tax identifier, team list or integration credentials on this gate.
- **Actions:** Create organization; cancel before submit. Show a clear organization summary before committing if a preview changes identity/slug.
- **States:** Initial, field validation, duplicate slug, creating, success only after durable tenant/Owner/intake-address provisioning, failed/unknown outcome with status re-check and idempotent retry.
- **Failure/recovery:** A duplicate slug offers alternatives without disclosing another tenant. Partial provisioning is never shown as a usable organization.

### ONB-PROFILE — Business profile

- **Purpose:** Add the settings needed to personalize matching and financial workflows.
- **Fields:** Supported jurisdiction, base currency (explicit ISO code), fiscal year and approved business/trade name details. Distinguish legal from display name.
- **Actions:** Save and continue; save and return to app; defer items that do not block the selected next task.
- **States:** Missing/unsupported jurisdiction, invalid currency, incomplete profile, saved, stale version conflict and retry.
- **Gate:** A missing base currency blocks reconciliation-rule initialization, not basic document upload/review. Show this consequence next to reconciliation entry points.

### ONB-INDUSTRY — Industry selection

- **Purpose:** Select an approved preset that supplies matching defaults.
- **Choices:** Only product-approved V1 presets; current target segments are wholesale/distribution and multi-supplier retail. Do not expose unapproved vertical presets as live.
- **Interaction:** Explain proposed two-way/three-way match behavior and tolerances before confirmation. Defaults are visible, versioned and reviewable; no silent matching, approval or settlement occurs.
- **States:** No selection, selection pending, saved, unsupported preset, changed setting requiring review.
- **Gate:** May be deferred while the user uploads/reviews documents; required before reconciliation rules initialize.

### ONB-ADDRESS — Business address

- **Purpose:** Capture business address only when needed by an enabled product feature or approved legal requirement.
- **Fields:** Country-aware address fields; specify which fields are actually required. Avoid unnecessary personal/home address collection.
- **Actions:** Save, skip, edit later.
- **States:** Optional/empty, invalid country-specific format, saved, service failure.
- **Copy:** Explain purpose and link to approved privacy information. Do not claim address verification unless an actual verification process exists.

### ONB-TAX — Applicable tax information

- **Purpose:** Record a business tax identifier when relevant to the selected jurisdiction and workflows.
- **Fields:** Jurisdiction-specific label and format (e.g. GSTIN/VAT/EIN only where supported), optional status where applicable.
- **Actions:** Add, save, mark not applicable where allowed, edit later.
- **Validation:** Validate format/checksum against supported country rules; communicate “format looks valid,” not government registration/standing verification.
- **States:** Not provided, not applicable, format invalid, saved, pending verification only if real verification is implemented.
- **Security:** Mask sensitive values for viewers without permission; audit changes; never display tax values in global search or notification previews.

### ONB-TEAM — Team invitation

- **Purpose:** Invite an internal colleague or authorized advisor after the owner can already use the product.
- **Fields:** Invitee email/phone, assigned role/scope, optional branch scope only if supported.
- **Actions:** Add invite, send, remove draft invite, skip for now, manage later.
- **States:** Draft, sending, pending, accepted, expired, revoked, failed; show recipient-safe message.
- **Rules:** 72-hour single-use invitation per requirement; acceptance authenticates and verifies matching recipient. Resend invalidates prior token.
- **Failure/recovery:** Seat/role limit, invalid contact, network/unknown outcome, inviter loses permission. Recheck status before retry to prevent duplicate invitations.

### ONB-ROLE — Role assignment

- **Purpose:** Let an authorized inviter grant the minimum required access.
- **Display:** Role name, plain-language capabilities, restricted data/actions, scope and effective access summary. Distinguish Owner, Finance Manager, Bookkeeper, Accountant/CA, Procurement, Receiver and read-only Auditor only where approved.
- **Defaults:** No privileged role preselected; no implicit approval/finance access from organization administration.
- **Controls:** Server returns only assignable roles/scopes within the inviter's grant ceiling; enforce SoD. Show confirmation before sending.
- **States:** Selection, validation, forbidden grant, stale policy, saved with invitation pending.

### ONB-SUPPLIERS — Supplier import

- **Purpose:** Optionally seed supplier records from an approved structured file.
- **Steps:** Download template; select file; validate type/size; map fields; preview rows/duplicates; confirm import; show row totals and failures.
- **Data:** Collect only fields in the current supplier schema. Never infer payment details or merge records solely on similar names.
- **States:** Empty/template, uploading, mapping, preview, import in progress, partial/full result only if supported, failure/retry.
- **Recovery:** Preserve source file and error report as allowed; offer row corrections and a safe retry that cannot duplicate successful rows. Skip remains available.

### ONB-CUSTOMERS — Customer import (not shipped in V1)

- **V1 availability:** Hidden and unavailable: no route, upload control, import job or onboarding checklist item. Customer AR/O2C import is outside V1. Do not accept a file and later discard it.
- **Future entry/access:** Candidate optional Customers > Import entry; route remains TBD. Show only after Product approves AR/O2C, the feature is implemented/enabled, and the actor has a server-resolved customer-import capability within the organization scope. A future design must state which customer information is imported and how it is used.
- **Flow when enabled:** Choose the approved template/format → select file → validate type/size and parse → map supported columns → preview normalized rows and duplicate candidates → review field/row errors → explicitly confirm → create an import job → show authoritative completion summary. Never import on file selection or silently merge records.
- **Validation:** Enforce the future schema, required columns, jurisdiction rules where applicable, size/row limits and field permissions. Minimize customer PII; identify invalid rows and duplicates without exposing another tenant's data. Do not claim a tax identifier is verified merely because its format passes.
- **Loading and outcomes:** Show upload/validation/import progress, cancellation boundary, completed counts and row-level failures. Partial success is allowed only if the future import contract defines it and the preview clearly shows which rows will be written.
- **Skip behavior:** Always optional; dismissing or skipping returns to onboarding completion and must not block organization creation, basic AP document access or supplier import.
- **Failure/recovery:** On parse/validation failure, preserve a safe error report and offer template correction/reselection. On network timeout or unknown job outcome, query the existing job by its idempotency key before retrying; do not create duplicates. If permission is revoked, stop the job where safe, clear protected previews and show a non-sensitive access error.
- **Future approval gate:** Before activation, define purpose, data model, permission matrix, accepted formats, duplicate policy, retention/deletion, audit events, AR/O2C behavior, privacy review and recovery tests. Keep the screen explicitly labeled unavailable until those gates pass.

### ONB-INTEGRATIONS — Integration setup

- **Purpose:** Configure an intake path only when the integration is enabled and authorized.
- **V1 baseline:** Direct document upload and supported CSV/PDF fallback. Show inbound forwarding address only if provisioned and active.
- **Deferred:** Live accounting OAuth connectors are V1.5; consented bank feeds are V2. Do not list these as connected or offer credentials in onboarding.
- **States:** Available/not configured, setup instructions, connecting only for an implemented connector, connected with tested status, failed/re-auth-needed, not available.
- **Actions:** Configure, test, disconnect where supported, or skip. Never display success until a live test confirms it.

### ONB-COMPLETE — Onboarding completion

- **Purpose:** Confirm usable organization state and provide a clear first action.
- **Content:** Active organization name, setup checklist with incomplete prerequisites, whether reconciliation is enabled, active intake-forwarding address and role-aware next actions.
- **Primary action:** Open workspace or upload first supplier document if authorized.
- **Secondary actions:** Complete profile/matching settings, invite team, import supplier list.
- **States:** Ready, ready with matching configuration incomplete, provisioning still resolving, failure with retry/help.
- **No blocking:** Optional profile detail, team invite, supplier import or integration setup does not prevent product entry.

## 4. Organization management after onboarding

| Screen | Purpose | Access and safeguards |
|---|---|---|
| Organization overview | View current organization identity, setup checklist, enabled capabilities and safe membership summary | Membership-scoped; no unrelated tenant discovery |
| Organization profile | Edit legal/display name, jurisdiction, base currency and fiscal year | Explicit profile-edit capability; version conflict resolution; base-currency changes require impact review |
| Industry/matching settings | Review approved preset and matching defaults/tolerances | Dedicated capability; explain effect; changes are versioned/audited and may require review before use |
| Address/tax details | Add/update approved business address and tax identifiers | Field-level visibility; masked sensitive values; audit changes; optional where policy permits |
| Members and invitations | Search members, invite/resend/revoke, review status and scope | Membership permissions per operation; cannot remove last required Owner/Admin; historical attribution retained |
| Role/scope assignment | Grant roles within inviter's authority and SoD policy | No self-escalation; no implicit financial/approval powers |
| Supplier directory/import | Browse suppliers and start approved structured import | Supplier permissions; duplicate resolution requires user decision |
| Integrations | View/configure enabled channels and operational status | Capability-gated; no unsupported or future connectors |

Settings sections should remain hidden when no relevant capability is available. The onboarding checklist is not a substitute for these canonical settings pages.

## 5. Common form, error and accessibility standards

- Persistent labels, required/optional markers in text, inline validation, error summary, accessible descriptions and visible focus.
- Use progressive disclosure; explain why a field is requested immediately next to it.
- Do not use placeholders as labels, imply format validation equals external verification, or rely on color for status.
- Preserve safe drafts on network interruption; clear secrets and sensitive file previews on sign-out/session expiry.
- Prevent duplicate create/import/invite submits and query authoritative status before retry after unknown outcomes.
- Mobile forms are single-column, work with virtual keyboards and autofill, support 200% zoom, and provide touch targets of at least 44px where practical.
- Loading, success, failure and retry are explicitly announced. Never show a generic success state for a queued or unconfirmed operation.

## 6. Related specifications

- [Business Onboarding](./business-onboarding.md)
- [Page Inventory](./page-inventory.md)
- [Screen Inventory](./screen-inventory.md)
- [Screen Specifications](./screen-specifications.md)
- [User Flows](./user-flows.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Product Decisions](../InvoiceTruth_Open_Decisions.md)


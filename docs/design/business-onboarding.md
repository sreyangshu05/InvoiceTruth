# InvoiceTruth Business Onboarding

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-019 - Business Onboarding & Organization Management  
**Status:** Proposed progressive journey; product and regional decisions remain subject to approval  
**Date:** 2026-12-01

## 1. Goals and guardrails

Let a verified user create a usable organization, enter the application, and complete the remaining profile at the point it becomes useful. Keep identity proof, organization provisioning and optional enrichment as distinct operations. A skipped optional step must not masquerade as completed configuration.

The current PRD requires organization registration and a business profile, including legal/trade name, jurisdiction-aware Tax ID when applicable, base currency, fiscal year, industry preset and matching tolerances. It specifically states that missing base currency blocks reconciliation-rule initialization. Therefore, allow basic workspace access before all profile details are entered, but do not enable reconciliation until the required currency and matching configuration are valid.

Country/launch geography remains an open decision. Present only supported jurisdictions and formats; do not assume India, a default Tax ID, currency, address format or tax regime. V1 targets wholesalers/distributors and multi-supplier retailers. Multi-entity switching, broad industry packs, live accounting connectors, AR/customer workflows and customer data import are not V1 onboarding capabilities.

## 2. Progressive journey

```text
Verified identity
    ↓
Welcome → Create organization (minimum required data)
    ↓
Workspace and dedicated intake address provisioned → enter InvoiceTruth immediately
    ↓
Setup checklist (complete now or later)
  ├─ Business profile: jurisdiction, base currency, fiscal year, industry
  ├─ Optional: address and applicable tax identifier
  ├─ Optional: invite team + assign least-privilege roles
  ├─ Optional: import supplier list
  └─ Optional/conditional: configure an enabled intake channel
    ↓
Onboarding complete → upload first document / open authorized work
```

### Progress model

- Show a short, named progress indicator for organization creation/profile setup; make required and optional items visually and textually distinct.
- After successful organization creation, replace the blocking wizard with a dismissible setup checklist in the authenticated workspace.
- Show checklist items as **Required before reconciliation**, **Recommended**, **Optional**, or **Not available in V1**. A skipped item stays incomplete, with a truthful status and a safe resume link.
- “Skip for now” appears only on optional items and always states the consequence. It never skips verification, mandatory identity/security policy, required role checks or durable organization provisioning.
- Do not use a 0-100% completion score that counts optional imports/connectors as failures. Preserve progress across session expiry using server-authoritative state.

## 3. Journey steps

| Step | User-facing experience | Required now? | Skip behavior |
|---|---|---|---|
| 1. Welcome | Explain what information is needed, why, and what the user can do immediately after creation. Link to privacy/terms only when approved. | No form fields | Continue or exit; do not imply product configuration is complete |
| 2. Organization creation | Ask for the minimum organization display/legal name and a generated, editable workspace slug where supported. Show the resulting organization context before final confirmation. | Yes, for a new organization | No skip; cancel safely before provisioning |
| 3. Business profile | Collect supported country/jurisdiction, base currency, fiscal year and approved industry preset. Explain that currency and matching settings are needed before reconciliation. | Profile is required for full reconciliation; not a prerequisite to basic document access | Defer only where product can safely leave reconciliation disabled; checklist explains how to complete |
| 4. Industry selection | Show enabled presets with plain-language examples and proposed default match mode/tolerance consequences. Do not silently enable a financial automation rule. | Required before reconciliation rules initialize | May defer while uploads/review are available; show “Matching setup incomplete” |
| 5. Business address | Ask only for fields required by a supported feature or applicable policy. Mark optional fields and explain their use. | Not a V1 workspace-creation prerequisite unless policy confirms otherwise | Skip and continue; collect later at the relevant feature |
| 6. Tax information | Country-specific tax identifier, such as GSTIN/VAT/EIN only when applicable and supported. State whether it is optional; validate format/checksum using the selected jurisdiction rules. | Not a general access prerequisite; may be needed for tax-aware matching/reporting | Skip if not applicable or user does not have it; never block basic document capture |
| 7. Team invitation | Add invitee contact, assign approved least-privilege role and optional authorized scope. Show 72-hour expiry and pending state. | No; owner may start alone | Skip or invite later from Members |
| 8. Role assignment | Choose a role for each invitee from roles the inviter may grant; explain access summary and SoD limits. No role is preselected if that could grant excess rights. | Required only when sending an invitation | Back/edit before send; cannot grant beyond inviter's ceiling |
| 9. Supplier import | Offer an approved CSV template, preview/mapping, duplicate handling and import report. Explain source data use. | No; user can start with one document or add suppliers later | Skip and import later; never create hidden/partial supplier records |
| 10. Customer import | Not displayed in the V1 onboarding checklist. AR/O2C and customer import are deferred/out of V1 scope. | No V1 implementation | If future scope is approved, make a distinct optional workflow with its own data/privacy and permissions review |
| 11. Integration setup | Show only currently enabled methods, such as a supported intake address or file-based workflow. Never present a future connector as connected. | No | Skip; upload/import through the supported baseline |
| 12. Onboarding completion | Confirm the organization is ready, summarize incomplete setup prerequisites and offer one next action. | Shown after durable creation | No blocking checklist; enter app or open an optional task |

## 4. Basic profile rules

### Organization and region

- Collect the minimum name needed to create the workspace; generate a slug suggestion and validate uniqueness without exposing another tenant's identity.
- The country/jurisdiction selector lists only launch-supported options. If geography is not configured, do not infer tax format from locale/IP; ask the user to select when they begin a jurisdiction-dependent step.
- Use a supported base currency as an explicit ISO-coded selection; do not infer it from IP, phone country or a sample document.
- Base currency is required before enabling reconciliation rules. A workspace missing it may still support permitted uploads/document review, but its checklist and reconciliation entry point must clearly state the blocker.
- Do not offer multiple legal entities or a CA practice switcher in V1; the multi-entity decision remains unresolved/deferred.

### Industry and reconciliation setup

- Offer only approved, shipped presets. V1 focus is wholesale/distribution and multi-supplier retail; do not activate Construction, Services or an Industry Pack unless that preset is approved and implemented.
- Explain the practical effects of each preset (e.g., whether delivery evidence participates in matching). Keep default tolerances visible and editable only by authorized users.
- Choosing a preset configures proposed defaults; it does not mark a document delivered, matched, approved or paid.
- If the user skips, allow basic product access but keep reconciliation configuration disabled until required settings are confirmed.

### Address and tax data

- Ask only fields required by active functionality or approved legal requirements. Avoid collecting personal home addresses when a business address suffices.
- Tax identifiers are optional where not applicable. Show country-specific label, example and validation; do not make a local format validation look like government registration verification.
- Use role-based field access and mask sensitive values where appropriate. Show a short purpose statement and approved privacy link before collection.
- Never infer tax obligations or offer tax filing advice through onboarding.

## 5. Invitations and roles

- The initial creator becomes the first Owner only after successful verification and organization provisioning.
- Invitations are optional during setup and can be sent later by an authorized membership manager.
- Invite flow shows recipient, role, capabilities/scope summary and expiry before sending; role templates follow [Role and Permission Model](../architecture/role-permission-model.md).
- Invite tokens are single-use, time-bound (72 hours), bound to intended recipient and exact scope. Acceptance requires authentication and contact verification; resend invalidates the previous link.
- Show pending/sent/accepted/expired/revoked states distinctly. Do not claim an invitee has access until acceptance and membership activation succeed.
- Never imply that Owner or organization-admin status grants financial read, approval or payment-execution rights by itself.

## 6. Supplier data and integrations

### Supplier import

- Import only from approved structured formats. Provide a downloadable template and mapping preview; identify required vs optional columns.
- Validate the whole file before final write where possible. Show row-level errors, duplicate candidates, skipped rows and a clear final count.
- Require user confirmation before creating/updating records. Preserve source evidence and auditability; do not silently merge similarly named suppliers.
- If a supplier file is unsupported or invalid, retain the original upload/preview status and provide a correction template or skip path.

### Customer import

Customer import is explicitly hidden from V1 onboarding because AR/O2C is outside the V1 MVP. Do not create a disabled tease or accept customer files. If a later release approves it, treat it as a new scoped feature, not a side effect of supplier import.

### Integration setup

- Baseline is user-initiated upload and supported CSV/PDF fallbacks; expose only channels that are both implemented and enabled.
- An intake forwarding address may be shown only once provisioned and active, with clear instructions and access controls.
- Live accounting OAuth connectors are V1.5 and open-banking/payment feeds are V2; exclude them from V1 setup.
- A “Skip” action does not represent a disconnected integration as connected. A later integration page must show an explicit status and recovery state.

## 7. Validation, loading and recovery

- Validate fields in context and on submit; server validation is authoritative. Keep safe inputs on retry, clear sensitive challenge data.
- Organization creation displays a provisioning state. If it fails, explain that the workspace was not created/usable and provide idempotent retry or support; never create duplicate tenants on double-submit.
- Duplicate name/slug errors explain how to choose a different slug without revealing another organization's name.
- Network interruption saves only a safe draft and rechecks server state before retrying creation/import/invitation.
- Invitation failure identifies the safe next step (correct contact, request resend); role/scope failures route to an authorized administrator.
- Import errors identify row/column and correction path; no partial success unless explicitly supported and summarized.
- Session expiry returns to authentication with a validated safe return path; after sign-in, reload authoritative checklist and never replay a pending mutation.
- Every error has a clear next action. Do not use a success toast for queued or unconfirmed work.

## 8. Completion and first action

Completion should answer:

1. Is the organization durably created and which workspace is active?
2. Which required settings remain before reconciliation can be used?
3. What is the simplest safe first action?

Offer a primary action such as **Upload a supplier document** when upload is authorized. Secondary actions may be **Set up matching** (if blocked), **Invite a teammate**, or **Import suppliers**. Do not require supplier/customer data or a live integration before entry. Once inside, show remaining steps in a role-aware, dismissible checklist.

## 9. Related specifications

- [Organization Management Screens](./organization-management-screens.md)
- [Authentication Screens](./authentication-screens.md)
- [Authentication Flows](./authentication-flows.md)
- [Page Inventory](./page-inventory.md)
- [User Flows](./user-flows.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Product Decisions](../InvoiceTruth_Open_Decisions.md)


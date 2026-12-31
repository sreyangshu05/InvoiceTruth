# InvoiceTruth Organization Onboarding

**Prompt:** P04-010 â€” Organization Creation & Business Onboarding  
**Status:** Candidate workflow; foundation implementation added 2026-12-03, production policy ratification remains
**Date:** 2026-12-03

## Scope and current implementation status

This remains a candidate product workflow, with a limited foundation path implemented. `POST /api/v1/organizations` requires a verified authenticated account and CSRF, atomically creates the organization, fixed Owner/member permission records (including the reserved Owner-transfer capability), the creator's Owner membership and audit event, then rotates the session into the new tenant. The response explicitly returns the `owner` membership. Team administration can transfer this limited Owner role through the separate owner-only workflow. The frontend has onboarding and team pages. This code is SQLite-tested; live PostgreSQL behavior, abuse limits and production policy ratification remain. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

The Phase 01 organization/tenant, authentication and database designs remain proposed contracts. P00-012 FR-ORG-01 and FR-ORG-02 are draft requirements. Geography, deployment, data residency, industry, supported currencies, provider, stack and public API direction remain open. The business onboarding screens are a Phase 02 design proposal; the user confirmed Phase 02 design-system approval, while onboarding requirements remain subject to their own approval.

## Goals and boundaries

- Create one Organization as the independent tenant root under the proposed V1 model.
- Establish the initiating authenticated userâ€™s initial Owner membership only through trusted backend logic and an explicit approved rule.
- Keep account identity, tenant provisioning, business-profile completion and authorization as distinct states.
- Prevent client-supplied organization IDs, tenant IDs, roles or permissions from granting access.
- Make retries safe and ensure partial provisioning is not represented as a usable tenant.
- Collect only the minimum approved data and progressively disclose remaining profile setup.

An authenticated user is necessary but may not be sufficient if self-service organization creation is not approved or a registration eligibility policy applies. The endpoint must verify current account status, authentication assurance, any required MFA, and the product policy that allows this actor to create an organization.

## Proposed onboarding workflow

### 1. Entry and eligibility

1. Enter onboarding only after the normal authentication flow establishes a valid server-side session and account state.
2. Apply approved creation eligibility, organization quota/seat policy and abuse controls. Those limits are not specified here.
3. Require verified identity/contact and MFA/step-up only as required by the approved registration policy; do not infer eligibility from email domain, slug, client role or provider group.
4. If the account already has organizations, offer the approved workspace selector or a separate create-another flow. Do not treat creation as an organization switch until the new membership is committed and authorized.

### 2. Minimum creation data

Ask for only the minimum approved organization display/legal name and a generated, editable workspace slug if the product decision supports it. The UI should explain that legal-name requirements depend on jurisdiction and must not imply that a typed name, tax ID or format check proves legal registration.

The following are candidate profile fields gathered progressively, not unconditional required fields:

| Field | Candidate rule | Gate / validation |
|---|---|---|
| Business name | Minimum display name for workspace; legal name separately only when needed | Requiredness and length policy require Product approval; display and legal names are distinct |
| Slug | Generated suggestion, editable where supported | Server-side canonicalization and concurrency-safe uniqueness; conflict must not reveal another tenantâ€™s name |
| Business type / industry | Select only a supported, approved preset | D-04 remains open; never create industry-specific database schema from this selection |
| Country / jurisdiction | Explicit user selection where needed | D-01 remains open; do not infer from IP, browser locale, email or phone |
| Time zone | Optional organization preference if supported | Candidate IANA zone; no silent geolocation default unless a product policy is approved |
| Default/base currency | Explicit ISO-coded choice | Must be set before reconciliation is enabled according to onboarding design; do not infer from country or sample documents |
| Business contact | Collect only where an active workflow or approved legal requirement needs it | Avoid personal/home data; define access, verification and retention separately |
| Fiscal year / tax details | Defer until relevant and required | Jurisdiction-specific rules and privacy policy must be approved |

Do not hard-code unsupported countries, industries, currencies, tax formats, business types or â€œsensibleâ€ defaults. Defaults must be versioned, visible and approved. If a required profile setting is incomplete, represent it as incomplete and disable dependent business operations server-side; do not silently substitute a default.

### 3. Trusted organization and initial Owner creation

The backend derives the acting `user_id` from the authenticated session. It ignores/rejects any caller-supplied `owner_id`, `role`, `permissions`, `tenant_id`, `organization_id`, status, internal ID or provisioning state.

If Product/Security approve the first-creator rule, the organization service atomically creates:

- A new immutable internal Organization/tenant ID.
- Organization row with initial lifecycle state `provisioning` (candidate; status enum requires approval).
- A membership linking the authenticated creator to that Organization with the exact approved initial Owner grant.
- Required membership-role/capability records and applicable authorization version.
- A durable organization-created/Owner-granted audit event or transactional outbox record.
- Idempotency/provisioning state needed to complete external setup safely.

The first Owner grant is privileged. It is allowed only by a named server-side business rule following successful identity verification and authorized onboarding. Never expose role selection to the create-organization request. Enforce uniqueness/race controls so concurrent requests cannot create two initial Owners or attach an Owner grant to an organization created by a different actor.

This implementation uses an explicit first-creator rule: a verified creator receives `organization.read`, `organization.configure`, `membership.read`, `membership.invite`, `membership.manage` and the reserved `membership.transfer_owner` capability. The last capability is usable only by the sole active Owner through the dedicated transfer workflow; it cannot be granted through custom roles or invitations. No financial permissions are provisioned. This limited foundation policy must be ratified by Product/Security before production; remove or change it if that ratification is declined. Never infer additional administrator privileges.

### 4. Transaction and provisioning behavior

Database work that can share one approved transactional database should commit Organization, initial membership, Owner grant and audit/outbox record together. This prevents an organization without its authorized initial owner, or a membership pointing at a nonexistent tenant.

External resources (for example, an intake forwarding address or provider-managed resource) cannot be assumed to participate in that database transaction. If required and approved, use a durable idempotent provisioning workflow/outbox:

1. Commit core rows in a non-usable `provisioning` state with a unique idempotency/correlation reference and durable pending work.
2. Provision each external dependency with a stable idempotency key; persist success/failure state and safe provider reference.
3. Validate the complete required setup and atomically transition the Organization to `active` only after prerequisites succeed.
4. On retry, resume missing steps without duplicate tenant, Owner, intake address or audit event. On terminal failure, keep the tenant non-usable and expose safe remediation; compensate external resources only through explicit idempotent cleanup.
5. Audit every state transition and do not return a success-shaped active workspace before the organization can meet its approved minimum usable contract.

If no external provisioning is part of the approved minimal V1 contract, do not create a placeholder service or fake â€œreadyâ€ resource. FR-ORG-01â€™s under-five-second target and dedicated intake-address requirement are draft and require feasibility validation against the selected architecture.

## Duplicate submissions, slug conflicts and safe errors

Use an approved idempotency contract for create requests. The server binds an idempotency key to the authenticated actor and canonical request intent, stores the final/in-progress outcome, and rejects reuse with materially different input. Do not rely on a frontend disabled button to prevent duplicates.

Enforce slug uniqueness atomically in the database when a database is approved. Validate syntax and supported words server-side. A conflict may tell the caller to choose a different slug, but must not reveal the conflicting organizationâ€™s name, owner, status or profile. Do not make organization name globally unique without a product/legal reason.

Errors should distinguish safe input-format issues from provider/service failure according to the ratified API contract. They must not expose SQL, provider payloads, internal IDs, secrets, another tenantâ€™s existence or partial administrative state. A retry after uncertain network outcome must resolve to the same operation result, not create a duplicate.

## Default settings and profile completion

Do not create silent or unreviewed business defaults. Any default organization settings must be:

- Explicitly approved for the target market and use case.
- Versioned so later policy changes do not rewrite a tenantâ€™s prior configuration.
- Visible to an authorized Owner with clear consequences.
- Applied atomically with organization creation or through an audited configuration operation.
- Revalidated when used by business operations.

The onboarding design allows basic workspace access before profile completion, while requiring base currency and matching configuration before reconciliation. If that behavior is ratified, the tenant may become `active` for allowed basic features while a separate `profile_readiness`/capability state blocks reconciliation. Do not overload Organization lifecycle status to mean every setup checklist item is complete; exact fields and behavior require product approval.

## Authorization and tenant isolation

Before returning or operating on a created Organization, the server must resolve the canonical Organization ID from trusted persisted state and verify the callerâ€™s active membership and effective capability. The create operation itself is not permission to access arbitrary organizations.

All tenant work thereafter uses a server-created, immutable TenantContext. Organization ID/slug in a path or body is only a selector and must be checked on every request. Tenant-owned rows use non-null tenant identity and tenant-consistent relationships; PostgreSQL RLS is only a conditional proposal until ADR-P01-007 and runtime-role behavior are approved. Object storage, exports, jobs, search, cache and integrations need equivalent tenant binding.

No organization administrator can access another organization through a changed slug/ID. No platform operator receives tenant-data access by virtue of the organization being created. Every protected backend resource must enforce authorization, regardless of frontend route/UI state.

## Onboarding UI (design only)

The proposed UI should use progressive disclosure:

1. Confirm the authenticated person and show only approved creation eligibility.
2. Collect the minimum workspace name and slug; summarize the workspace identity before submission.
3. Show a provisioning state while durable setup runs. Prevent duplicate interaction for usability but rely on server idempotency for correctness.
4. After usable organization creation, open a dismissible setup checklist for country, currency, fiscal year, industry and contact fields as approved.
5. Explain that base currency/matching setup is required before reconciliation; preserve safe progress if the user leaves.
6. Show failure/retry state honestly. Do not show the workspace as active or display an intake address until its provisioning is verified.
7. Do not provide a role picker for initial membership. Clearly show that the verified creator receives the approved initial Owner authority only after successful provisioning.

No UI is created because there is no frontend source tree or approved route/API contract.

## Audit and sensitive data

Record onboarding initiated, eligibility decision, organization creation, initial Owner grant, idempotency/retry, slug conflict, provisioning step outcome, activation/failure, profile completion and administrative lifecycle changes. Include actor, tenant once created, timestamp, correlation, outcome/reason and policy version. Do not log authentication/session secrets, provider tokens, full personal/business contact details, raw request bodies or provider payloads. Keep audit data alteration-resistant and apply approved retention/access controls.

## Required integration and negative tests after approval

No runnable application, database or test runner exists. These are required acceptance cases, not test results.

### Successful paths

- Eligible authenticated and verified user creates exactly one organization and receives exactly one approved initial Owner membership.
- Organization, membership, Owner grant and audit/outbox record are transactionally consistent.
- Profile can be completed progressively; allowed basic features work while reconciliation remains unavailable until required configuration is valid, if that behavior is approved.
- Idempotent retry after timeout returns/resumes the original operation without duplicating tenant or external resource.
- External provisioning completion is verified before the organization enters active/usable state.

### Negative and concurrency cases

- Unauthenticated, suspended, unverified or ineligible actor cannot create an organization under the approved policy.
- Forged `owner_id`, role, permissions, tenant ID, status, internal ID or `profile_readiness` fields are rejected and never applied.
- Actor A cannot cause actor Bâ€™s identity to receive Owner membership through request fields or a race.
- Concurrent duplicate requests with the same idempotency key create one organization; conflicting key reuse is rejected.
- Concurrent slug collisions create at most one canonical slug assignment without disclosing the other organizationâ€™s name.
- Failure between organization/member/audit creation leaves no active partial tenant and follows approved rollback/recovery behavior.
- External provider timeout/retry cannot create duplicate intake addresses or return false success.
- Organization creation does not automatically authorize a later request to another tenant; changed ID/slug without matching membership is denied.
- Missing or invalid tenant context denies all tenant-owned resource operations; cross-tenant child references fail constraints/policy.
- Invalid country/currency/time zone/business type is rejected against approved catalogs; no inference from IP/locale/document.
- Audit and logs contain no auth secrets, raw payloads, or unnecessary contact data.
- Organization A Owner/Admin cannot read, update, suspend or export Organization B.

## Approval prerequisites

1. Close P00-018 strategic and pilot gates; approve Phase 03 foundation, runtime, database and migration strategy.
2. Approve organization creation eligibility and whether self-service or invite-only onboarding is allowed.
3. Approve the first Owner bootstrap rule, initial capability bundle, eligibility/verification/MFA requirements and last-owner workflow.
4. Resolve D-01/D-02/D-04/D-07 and approve profile fields/catalogs, currencies, locales, defaults and readiness behavior.
5. Approve organization lifecycle, slug/idempotency semantics, audit behavior and any external provisioning requirements.
6. Ratify endpoint and UI contracts; implement transaction/outbox/recovery and execute race, rollback, authorization and cross-tenant tests in an isolated approved environment.

## Related documents

- [Organization Data Model](./organization-data-model.md)
- [Identity Architecture](./identity-architecture.md)
- [Registration Flow](./registration-flow.md)
- [Business Onboarding Design](../design/business-onboarding.md)
- [Multi-Tenancy Architecture](../architecture/multi-tenancy-architecture.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [API Conventions](../api/api-conventions.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)

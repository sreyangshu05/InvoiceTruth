# InvoiceTruth Organization Data Model

**Prompt:** P04-009 â€” Organization & Business Tenant Data Model  
**Status:** Proposed logical model only; schema and implementation are blocked pending approvals  
**Date:** 2026-12-01

## Decision and current implementation status

This remains a logical organization model and does not approve an onboarding workflow. Organization models, migrations, repositories and scoped read APIs now exist; creation/onboarding remains unavailable. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

| Prerequisite | Current evidence | Consequence |
|---|---|---|
| Phase 01 tenancy model | Shared application/shared tables with mandatory tenant identity and defense-in-depth authorization/RLS is **proposed** | Not an approved deployed isolation boundary |
| Database decision | ADR-P01-007 proposes PostgreSQL; status is **Proposed for approval** | Do not create PostgreSQL-specific DDL or dependencies yet |
| Identifier strategy | Entity catalog/ER model use UUIDs, but are logical proposals | UUID is the recommended candidate, not an implementation approval |
| Product profile | Draft requirements/design propose legal/trade name, geography, currency, fiscal year and industry preset | Exact required fields and supported values depend on D-01/D-04 and product approval |
| Phase 03 foundation | **BLOCKED**; no database or migrations exist | No executable implementation or tests can run |

## Domain boundary

An **Organization** is the customer workspace and root of one independent tenant security boundary in the proposed V1 model. The logical architecture maps one organization to one tenant; `Organization.id` is also the canonical `tenant_id`. Do not create a duplicate one-to-one Tenant table unless a later approved design introduces multiple independently isolated workspaces per organization.

The Organization record owns its tenant-level business profile and lifecycle. It is separate from:

- **User:** A global identity that may have memberships in multiple organizations.
- **Membership:** A tenant-scoped relationship that grants specific access to an organization; it is not implied by knowing the Organization ID or slug.
- **BusinessEntity:** A subordinate legal entity, branch or ledger scope inside an organization. It is not another tenant in the proposed V1 model.
- **Tenant-owned business records:** Documents, invoices, suppliers, payments, reconciliations, jobs, integrations and audit events, all constrained to the canonical Organization ID.

Every request/job must resolve an organization selector to a canonical Organization server-side, verify its status and the actorâ€™s current membership/capability/scope, then establish trusted tenant context. A public ID, UUID, slug, object prefix or client field is never authorization.

## Proposed logical entity

The following field set is a proposal, not frozen SQL. Nullability, types, indexes, generation, value catalogs and exact schema require the selected database and approved product contract.

### `Organization`

| Attribute | Proposed meaning | Notes / constraints |
|---|---|---|
| `id` | Immutable internal organization/tenant identifier | UUID candidate consistent with Phase 01 logical model. Server-generated. This is the canonical tenant key; never editable or reused. |
| `slug` | Human-readable workspace locator | Candidate public route identifier; unique under an approved normalization/case policy. Mutable locator, not a security boundary. Do not reveal another tenantâ€™s name on conflicts. Define rename, reservation and reuse policy. |
| `legal_name` | Registered/legal business name when applicable | Requiredness varies by jurisdiction/use case; avoid forcing a legal name for an informal business where not required. Not proof of legal registration. |
| `display_name` | Workspace/trading name shown in product | Minimum onboarding name candidate; separate from legal name so users do not have to misuse one field for both. |
| `business_type` | Optional business classification/profile value | Use a controlled, extensible catalog or code only after Product approves it. Do not hard-code a narrow industry-specific table or make the tenant schema vary by industry. |
| `country_code` / jurisdiction | Organization-selected country or supported jurisdiction | Use an approved standard code/catalog. Geography D-01 remains open; do not infer from IP, email, phone or browser locale. Tax validation depends on the approved jurisdiction. |
| `time_zone` | Organizationâ€™s preferred time-zone identifier | Candidate IANA zone identifier. Exact default/fallback and supported values require product approval; do not infer silently from network location. Store event instants separately in a consistent UTC representation. |
| `base_currency` | Explicit organization currency for financial/reconciliation defaults | Candidate ISO 4217 code. Required before enabling reconciliation according to onboarding design, but may be absent during partial setup. Never infer it from country, IP, locale or documents. Changing it must not reinterpret historical values. |
| `business_contact_reference` or contact fields | Approved business contact details | Minimize personal data. A contact may be better represented by a related contact record if multiplicity/privacy/lifecycle requires it. Do not use business contact as user authentication identity without explicit approval. |
| `fiscal_year` / profile configuration | Organization-level financial calendar where product-approved | Exact representation and defaults require geography and product decisions. Keep optional/incomplete setup explicit; do not treat an unconfigured profile as fully ready for reconciliation. |
| `status` | Tenant lifecycle state | Proposed states below; transitions must be server-owned, authorized and audited. |
| `created_at` | Server-recorded creation instant | Immutable to callers. |
| `created_by_user_id` | User responsible for initial provisioning | Nullable only for an explicitly designed system-created organization; preserve attribution. Does not itself prove continuing Owner authority. |
| `updated_at` | Server-recorded last update | Updated by trusted domain operation, not supplied by caller. |
| `updated_by_user_id` | Actor responsible for last accepted change | Optional if audit log is authoritative; ensure system changes have explicit actor/service identity. |
| `profile_version` or equivalent | Optimistic version for profile edits if needed | Optional persistence detail. Prevent lost updates; exact mechanism depends on approved stack. |
| `suspended_at`, `offboarding_started_at`, `closed_at` | Lifecycle timestamps when applicable | Keep only fields needed by the approved lifecycle; authoritative history belongs in audit/lifecycle events as well. Do not silently overwrite history on resume. |

Do not put users, roles, memberships, credentials, session state, IdP secrets, tenant-wide authorization decisions, or financial records into Organization columns/JSON as a shortcut. Store business profile fields as typed attributes; use a separate profile/configuration table only if independent lifecycle/version requirements justify it. Do not use unvalidated arbitrary JSON as a substitute for the approved business data contract.

## Lifecycle proposal

The source documents explicitly describe provisioning behavior, active tenant use, suspension and `offboarding`. A terminal `closed` state is a candidate requiring Product/Privacy/Legal approval.

| State | Candidate meaning | Access behavior |
|---|---|---|
| `provisioning` | Durable creation workflow is in progress | No normal workspace access until required creation steps are complete |
| `active` | Organization is usable | Members may access only according to current membership/capability and configuration readiness |
| `suspended` | Temporarily blocked due to authorized security/operations/product action | Tenant operations fail closed; state change is audited; reactivation requires an authorized explicit transition |
| `offboarding` | Controlled shutdown/deletion workflow has started | Block new work/invitations/integrations as policy requires; track export, retention, legal hold and cleanup steps |
| `closed` | Lifecycle is closed after required offboarding work | No sign-in/workspace access; retain or anonymize records only as approved legal/retention policy requires |

These values and transitions are not approved enums. Define allowed transitions, who can initiate/approve them, last-owner/ownership-transfer behavior, pending-job handling, recovery, legal hold, retention and deletion semantics before encoding constraints. Do not treat a failed or partial provisioning operation as an active tenant. Do not perform immediate cascading deletion on suspension/offboarding; the proposed tenant lifecycle is controlled and audited.

## Candidate uniqueness and integrity constraints

After database approval, evaluate these constraints:

1. Primary key on immutable `id`.
2. Unique `slug` under the explicitly approved canonicalization and lifecycle policy. Slug conflicts return no other tenantâ€™s name or profile data. Decide whether closed tenants reserve a slug and when a slug may be reused.
3. Allowed-value constraint for approved lifecycle states and valid transition enforcement in the owning domain service/audit workflow.
4. Foreign key from `created_by_user_id` and `updated_by_user_id` to global user identity with historical attribution preserved according to retention policy.
5. Typed and bounded profile values. Validate country, currency, time zone, business type, fiscal year and optional contacts against approved catalogs; do not let profile format validation imply government/business verification.
6. Tenant-owned child references use the organization ID and, where appropriate, composite tenant-inclusive keys/FKs to prevent cross-tenant parent-child references.
7. Concurrency-safe, idempotent organization provisioning and slug reservation so retries/double submits cannot create duplicate organizations or Owner memberships.

Global uniqueness vs. tenant-scoped uniqueness must be chosen per field. A workspace slug may need global uniqueness for routing; business names, legal identifiers and contact values generally require separate jurisdiction/tenant-aware policies. Do not invent a globally unique legal name or tax ID rule.

## Profile readiness and extensibility

Do not force every business into an industry-specific schema. Keep core organization identity and lifecycle fields stable, and store approved industry behavior as a profile/configuration value referencing supported presets. Domain modules own their own typed records and behavior; a business-type change must not rewrite or reinterpret historical financial records.

The onboarding design says legal/display name and a generated/editable slug are used for creation; supported country, base currency, fiscal year and industry preset are collected as approved profile requirements. Base currency is needed before reconciliation rules activate; incomplete profile state must be visible and disable dependent actions server-side as well as in the UI. Tax identifiers and addresses are collected only where required and follow a separate sensitive-data policy.

Because D-01 (geography), D-04 (beachhead industry), D-07 (residency) and other product choices remain open, do not freeze supported countries, business-type enum, tax schema, currency defaults, timezone defaults, or locale-specific validation.

## Tenant isolation and authorization controls

The Organization row is the root tenant record; its ID is canonical for tenant-owned data. It is not itself a grant. Before any tenant-owned read/write:

1. Authenticate the actor through an approved session/identity mechanism.
2. Resolve the supplied slug/ID as a selector and confirm Organization status permits the requested operation.
3. Verify active membership, action capability and entity/branch scope from trusted state.
4. Construct a server-only immutable TenantContext and pass it to the use case/repository/transaction.
5. Constrain repositories and all child references by that context; set transaction-local RLS context only after validation if PostgreSQL is approved.
6. Apply equivalent tenant scoping to object storage, search, cache, exports, integrations and async jobs.

The Organization root itself requires a controlled lookup path because the locator must be resolved before tenant context exists. That lookup may return only the minimum safe selector/status information; it must not leak business profile or tenant existence to unauthorized callers. No generic cross-tenant bypass or browser-supplied `tenant_id` is allowed.

## Repository and migration contract (future implementation)

The Organization module should own Organization writes and lifecycle transitions. Other modules consume a narrow application interface and do not directly mutate private ORM models. Candidate operations include create/provision idempotently, resolve a public selector to a canonical ID, get a tenant under authorized context, update allowlisted profile fields with optimistic concurrency, suspend/reactivate through explicit audited transitions, and begin/advance offboarding under its dedicated policy.

No repository method that exposes tenant profile data should accept only a raw ID without the required authorization/context. Public schemas reject `id`, `tenant_id`, status, provisioning state, lifecycle timestamps, creator/updater, audit fields, region/database routing and internal profile readiness flags as writable fields. A caller cannot self-assign membership or Owner role through Organization creation.

Migration strategy, if approved, must introduce the root and tenant-owned references in a reviewed sequence, use a restricted migration identity distinct from runtime, and test RLS with the actual least-privilege runtime role. Do not create an unapproved destructive downgrade or application-startup auto-migration.

## Required tests after approval

These are acceptance cases, not test results. There is no runnable database or test runner today.

### Entity and lifecycle

- Organization ID is generated server-side, immutable and unique.
- Valid slug uniqueness is concurrency-safe; conflicts do not disclose another tenantâ€™s details.
- Invalid business-type/country/currency/time-zone/status values are rejected according to the approved catalogs.
- A non-active or partially provisioned tenant cannot use normal workspace APIs.
- Invalid lifecycle transition, unauthorized suspension/reactivation or offboarding attempt is denied and audited.
- Provisioning retry/double submit creates at most one organization and one first membership/Owner grant.
- Updating business profile never changes tenant ID or historical financial interpretation.

### Tenant isolation and authorization

- User in Organization A supplies Organization Bâ€™s slug/ID in path, header and body: no B profile or child data is disclosed and no operation succeeds absent B membership.
- Tenant admin in A cannot read/update/suspend/offboard B.
- Missing or forged TenantContext fails closed for tenant-owned rows.
- Child records cannot reference a parent in a different tenant, including via composite foreign keys/RLS where approved.
- Object, export, search and async job references cannot use a guessed organization ID to cross boundaries.
- Organization locator resolution reveals no unauthorized tenant name, status detail, legal profile or existence beyond the approved public response contract.
- Platform-level service identity does not receive implicit tenant-data access.

## Approval prerequisites

1. Close P00-018 strategic/pilot gates and approve Phase 03 foundation, stack, database and migration strategy.
2. Ratify the organization-as-tenant logical model, immutable identifier format and public slug lifecycle.
3. Resolve geography/residency/industry decisions and approve supported profile fields/catalogs and required-onboarding behavior.
4. Approve lifecycle states/transitions, Owner provisioning, suspension/offboarding/deletion, privacy and retention semantics.
5. Approve tenant lookup/API contract, RLS/runtime-role model and repository ownership boundaries.
6. Implement the model, repository and migrations only on the approved stack, then run schema, concurrency, lifecycle and negative cross-tenant tests.

## Related documents

- [Multi-Tenancy Architecture](../architecture/multi-tenancy-architecture.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Database Architecture](../architecture/database-architecture.md)
- [Database Technology Decision](../architecture/database-technology-decision.md)
- [Entity Relationship Model](../architecture/entity-relationship-model.md)
- [Entity Catalogue](../architecture/entity-catalogue.md)
- [Business Onboarding](../design/business-onboarding.md)
- [Identity Architecture](./identity-architecture.md)
- [User Data Model](./user-data-model.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

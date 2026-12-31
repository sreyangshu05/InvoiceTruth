# InvoiceTruth Organization Membership

**Prompt:** P04-011 â€” Organization Membership & Multi-Organization User Relationships  
**Status:** Proposed logical model only; schema and implementation are blocked pending approvals  
**Date:** 2026-12-01

## Decision and current status

This remains a proposed membership contract. The repository now contains user/organization/membership models, migrations, repositories and authenticated membership/switch APIs, but invitations are domain-service only and tenant isolation has SQLite-only evidence. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

Phase 01's ER model proposes `Membership` as the authorization boundary, with one unique `(tenant_id, user_id)` pair, separate membership-role assignments, optional entity scope and tenant-consistent foreign keys. These are logical architecture proposals, not approved database implementation decisions. PostgreSQL/RLS, ORM and migration tooling remain unapproved.

## Relationship and invariants

- A User is global and may have memberships in zero or more Organizations.
- An Organization is one independent tenant in the proposed V1 logical model and may have memberships for zero or more Users.
- A Membership is the explicit, tenant-scoped relationship between exactly one user and one organization. Knowing a user ID, organization ID, slug, invitation token or role name never substitutes for a current active membership check.
- Membership status is evaluated with organization status, user/account status, authentication/session assurance, active organization context, role/capabilities, resource scope and business policy.
- A user's membership and role in Organization A must not grant or imply any membership, role or resource access in Organization B.
- Memberships do not store passwords, provider tokens, session secrets or global account verification as authorization.

## Proposed entity

The fields below are a logical proposal. Exact types, constraints and lifecycle require approval with the selected database and product contract.

### `Membership`

| Attribute | Proposed meaning | Security / lifecycle rule |
|---|---|---|
| `id` | Immutable internal membership ID | Server-generated; never accepted as a client-selected authorization target by itself. UUID is a Phase 01 candidate, not a database approval. |
| `tenant_id` / `organization_id` | Canonical Organization ID | Required and immutable. It is tenant scope, not proof that the actor belongs to the tenant. |
| `user_id` | Global internal User ID | Required. Set from the trusted identity/invitation acceptance process, not arbitrary registration input. |
| `status` | Membership lifecycle | Candidate values: `pending`, `active`, `suspended`, `revoked`. Only `active` is eligible for ordinary tenant authorization, and still requires capability/scope checks. |
| `created_at`, `created_by_user_id` | Initial relationship timestamp and actor | Server-managed. For an invitation-origin membership, record inviter/source; for bootstrap, record trusted initiating user/system actor. |
| `updated_at` | Last current-state update | Server-managed; not a security audit substitute. |
| `activated_at`, `activated_by_user_id` | First/most recent activation details, if retained | Prefer append-only lifecycle events as authoritative history; do not overwrite the only record of prior activation. |
| `suspended_at`, `revoked_at` | Current lifecycle timestamps where applicable | Set only by authorized transition. Preserve prior transitions in audit/history. |
| `invitation_id` / `invitation_source` | Invitation that initiated membership, when relevant | Optional reference to a separate invitation record; enforce tenant consistency. Never store the raw invitation token here. |
| `removed_by_user_id`, `removal_reason_code` | Actor and safe reason for revocation/offboarding | Optional and privacy-minimized; detailed sensitive narrative belongs only in protected audit if required. |
| `authorization_version` or equivalent | Version marker for effective access if needed | Optional implementation mechanism; role/policy change must invalidate or re-evaluate cached/session authorization. |

Membership role and entity/branch scope are modeled separately by membership-role/scope assignment records in the proposed ER design. Do not add a writable `role` field that clients can set during registration or invitation acceptance.

## Membership states and transitions

| State | Meaning | Authorization result |
|---|---|---|
| `pending` | Invitation or approved provisioning is awaiting authenticated acceptance/activation | No ordinary tenant resource access |
| `active` | Relationship is currently enabled | Eligible for server-side role/capability and resource-scope evaluation |
| `suspended` | Temporarily disabled by an authorized tenant/security workflow | Deny tenant access until an explicit authorized reactivation; preserve the relationship/history |
| `revoked` | Relationship ended | Deny access; retain historical attribution and membership record per approved retention policy |

Allowed transitions, reinvitation behavior, member self-exit, suspension authority, reactivation authority, last-Owner constraints and retention semantics require Product/Security approval. Candidate transitions include `pending â†’ active/revoked`, `active â†’ suspended/revoked`, and `suspended â†’ active/revoked`. Do not silently reactivate a revoked membership or grant the prior role without a fresh approved invitation/authorization action.

## Uniqueness, invitations and historical membership

The Phase 01 ER model recommends one unique `(tenant_id, user_id)` membership pair. Preserve a single canonical current membership row per user and organization, regardless of state, and record lifecycle transitions separately in append-only membership/audit events. This prevents concurrent invitations or retries from creating duplicate active memberships while preserving removal history.

An invitation is a separate tenant-bound, recipient-bound, single-use object with its own token hash, expiry, exact proposed role/capability and optional entity scope. On acceptance, the server authenticates the invitee, verifies the contact matches the intended recipient and atomically activates or creates the correct membership with exactly the invited scope. Acceptance never lets the caller choose a different organization, user, role or scope. Existing active membership is handled as an explicit safe conflict/idempotent result, not duplicated.

If a revoked user is invited again, the system must apply an explicitly approved reinstatement policy: either transition the existing canonical row through a new audited pending/active lifecycle with fresh role approval, or introduce a separately approved membership-episode/history model. Never delete and recreate history silently. Reused invitation IDs or replayed tokens cannot reactivate membership.

## Candidate integrity constraints

Subject to database approval:

1. Primary key on immutable membership ID.
2. Foreign keys to Organization and User, with tenant-consistent composite references where needed.
3. Unique `(tenant_id, user_id)` for one canonical relationship, consistent with the Phase 01 ER proposal.
4. Check/enum constraint for approved lifecycle states.
5. Tenant-inclusive FK from role/scope assignments and invitation references so a membership cannot receive another tenant's role, invite or business-entity scope.
6. `tenant_id` and `user_id` are immutable after creation. Moving a user or membership between organizations is not an update; create a separate authorized relationship with audit.
7. No cascading delete that erases membership/role/audit attribution when a user or organization is deactivated. Retention/privacy policy determines eventual deletion or anonymization.
8. Concurrency-safe invitation acceptance and membership creation; one-time challenge consumption and uniqueness are enforced transactionally, not only in application checks.

If the final product needs multiple membership episodes for the same user/organization, revise the unique-key proposal before migrations; do not bolt on duplicate rows without defining which row grants access.

## Membership creation and removal metadata

Creation comes only from an approved trusted path: organization bootstrap, authenticated invitation acceptance, or an authorized membership-management operation. In each case the service determines the target user, tenant, status and exact initial role/scope from trusted state and policy. The caller cannot set `active`, Owner, permission bundles or tenant fields directly.

Revocation/suspension requires server-side `membership.manage` or a more specific approved capability in the active organization, authority/grant-ceiling checks, SoD/last-Owner protection and step-up where policy requires. Record who made the change, target membership, tenant, previous/new state, reason category, timestamp, correlation and resulting session/access revocation state. Preserve records and actor attribution for financial documents and approvals authored by that user.

Membership removal is tenant-local. It blocks the user in the affected organization within the approved revocation objective (PRD specifies under 60 seconds for user deactivation) without automatically globally suspending the account or removing unrelated memberships. All protected requests re-resolve membership; a stale session or tenant claim cannot preserve access.

## Repository and query contract (future implementation)

The User Management module should own membership writes and expose narrow application operations. Tenant resource repositories require a server-created `TenantContext` after membership authorization. Candidate membership queries include:

- Resolve one actor's membership for a canonical organization, including status and effective version.
- List membership summaries for the active authorized organization with `membership.read`.
- Create/accept an invitation atomically and return the resulting membership summary.
- Suspend/reactivate/revoke a member under the current tenant's `membership.manage` ceiling.
- Resolve a user's eligible organizations for a workspace switch without returning unrelated tenant profile data.

No repository or endpoint should authorize from `get_membership_by_id(id)` without checking actor, tenant, current status and capability. List queries must derive tenant from trusted context, not an unfiltered client tenant parameter. Missing context, unknown status, stale authorization version or organization suspension fails closed. Avoid account/tenant enumeration in public or unauthorized paths.

## Multi-organization selection and tenant propagation

After authentication, the server lists only organizations with currently active memberships and acceptable organization state. A submitted org ID/slug is only a selector. On switch, resolve the canonical Organization, revalidate the membership and permitted entity scope, rotate the session where required, and create a fresh request TenantContext. Every subsequent request independently authorizes its resource/action; the UI's active-organization state is not an authorization grant.

Set database tenant context only after membership validation and only within a transaction if the approved database supports RLS. Tenant-leading foreign keys, repository scopes, object/cache/search/export/worker context provide defense in depth. A platform operator or background job must use a separate explicitly authorized identity and audited path; no generic cross-tenant membership bypass exists.

## Required tests after approval

No executable application/database/test runner exists. These are acceptance cases, not test results.

### Relationship and query behavior

- One user may have active memberships in Organizations A and B; each resolves independently with separate roles/scopes.
- One organization may have multiple users; listing requires authorized tenant context and capability.
- Duplicate `(tenant_id, user_id)` creation, concurrent invite acceptance and retry cannot create duplicate canonical memberships.
- Pending, suspended and revoked memberships never authorize ordinary tenant resource access.
- Invitation acceptance binds authenticated user/contact, organization, role and scope exactly; wrong recipient, expired, revoked, tampered or replayed invite is denied.
- Revoked membership reinvitation follows the approved audited lifecycle and does not silently restore old privileges.

### Negative authorization and isolation

- User A selects Organization B by changing path/header/body even when they have only an active membership in A: deny and disclose no B data.
- User with active A and revoked B membership can access A only; stale B session/context fails within the approved revocation target.
- Organization Admin in A cannot list, read, modify, suspend, invite in, or revoke members of B.
- Client-supplied `role=owner`, `status=active`, `permissions`, `tenant_id`, `user_id` or scope fields are rejected/ignored under the approved schema; no authority derives from them.
- Membership cannot be joined to a role, invitation or entity belonging to another tenant.
- Missing TenantContext, inactive organization, globally suspended user, or absent membership denies the request.
- Membership revocation does not erase historical document/approval actor attribution and does not silently remove unrelated memberships.
- Last active Owner cannot be revoked without the approved ownership-transfer flow; concurrent operations cannot create an ownerless organization.
- Unauthorized lookup does not reveal whether another tenant/user/membership exists through IDs, counts, errors or response timing beyond approved limits.

## Approval prerequisites

1. Close P00-018 strategic and pilot gates; approve Phase 03 foundation, database, ORM and migration strategy.
2. Ratify membership states/transitions, unique-key/history/reinvitation policy and membership removal semantics.
3. Approve invitation acceptance, role/capability grants, entity scope, last-Owner/SoD controls and step-up policy.
4. Approve the tenant context, repository, RLS/runtime-role and revocation architecture.
5. Implement migrations/repository only on the approved stack and run schema, invitation-race and negative cross-tenant integration tests.

## Related documents

- [User Data Model](./user-data-model.md)
- [Organization Data Model](./organization-data-model.md)
- [Organization Onboarding](./organization-onboarding.md)
- [Identity Architecture](./identity-architecture.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Entity Relationship Model](../architecture/entity-relationship-model.md)
- [Entity Catalogue](../architecture/entity-catalogue.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Multi-Tenancy Architecture](../architecture/multi-tenancy-architecture.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Database Migration Strategy](../database/migration-strategy.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)

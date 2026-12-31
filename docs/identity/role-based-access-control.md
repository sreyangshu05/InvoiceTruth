# InvoiceTruth Role-Based Access Control

**Prompt:** P04-012 â€” Role-Based Access Control Architecture & Role Model  
**Status:** Proposed authorization architecture only; role catalog and implementation are unapproved  
**Date:** 2026-12-01

## Current state and approval boundary

This remains a candidate RBAC design. Role/membership/permission models and a fail-closed evaluator exist. Tenant role creation and assignment now work only within the authenticated grantor's current permission ceiling; a reserved Owner-transfer capability cannot be delegated. This bounded mechanism does not approve the proposed business-role catalog or provision grants the actor does not already hold. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

Phase 01 [Role and Permission Model](../architecture/role-permission-model.md), [Authorization Matrix](../architecture/authorization-matrix.md), and [ER model](../architecture/entity-relationship-model.md) are explicitly proposed for review. The role catalog below reflects those proposals and draft PRD requirements; it is not an approved permission grant or implementation contract.

## Authorization model

Use tenant-scoped role-based access control (RBAC) for stable responsibilities, combined with attributes and explicit policy checks for resource ownership, entity/branch scope, workflow state, field visibility, financial thresholds, MFA/step-up, separation of duties (SoD) and approval requirements.

An allow decision requires all applicable checks to pass:

```text
allow = authenticated_actor
     AND valid_account_and_session
     AND active_organization
     AND active_membership_in_that_organization
     AND capability_from_current_role_assignment
     AND resource_and_entity_scope
     AND workflow_and_field_policy
     AND MFA/step-up_if_required
     AND SoD_and_approval_policy
```

Default is deny. A role only contributes capabilities; it does not bypass tenant isolation, domain invariants, audit, legal holds or SoD. The server resolves current grants and applies authorization on every protected operation: API/use case, repository/database, object storage, search/cache, export, notification and background job. Hiding a route/control is not security.

## Scope and entity boundaries

1. **Global identity:** User/account authentication state. No tenant role is stored as a global user privilege.
2. **Organization membership:** Required authorization boundary between one user and one tenant. A user may have separate memberships in several organizations.
3. **Tenant role assignment:** Roles are scoped to one organization and are granted to a membership, not directly to a global user.
4. **Entity/branch scope:** A role assignment may be limited to selected business entities/branches. Effective access is the intersection of tenant capability and resource scope; entity scope never substitutes for tenant membership.
5. **Resource/policy scope:** Record ownership, explicit sharing (for a time-bound Auditor), business state, field masking, amount thresholds, SoD and step-up rules further restrict an operation.
6. **Platform staff:** A separate identity, role and authorization boundary. Platform roles cannot be assigned through an organization membership and provide no default tenant-data capability.
7. **Workload identity:** Named service/domain actions only; never use an interactive user's role or a message-provided tenant ID as service authorization.

The client may request an organization context by ID/slug, but the backend resolves it and verifies active membership and organization state before creating trusted tenant context. Roles, permission codes, scope and tenant IDs from browser state, URL claims or external IdP role/group claims are never authority.

## Proposed organization role catalog

The source design recommends six default job templates plus a time-bound Auditor. It also separates Organization Admin from business-finance access. These templates are candidates to be copied/configured within each tenant; they are not global grants. Product and Security must ratify exact capability bundles and V1 scope.

| Role/template | Proposed responsibility | Key limits |
|---|---|---|
| **Owner** | Organization configuration, membership/role administration, financial oversight and approved policy decisions | Not a tenant-isolation bypass; remains subject to SoD, required approvals, field policy and audit. Ownership transfer is explicit. |
| **Organization Admin** | Narrow administration of invitations, membership lifecycle, session revocation and permitted non-financial settings | Not a financial superuser; no broad financial read, approval, export or platform authority by implication. Can grant only within explicit grant ceiling. |
| **Finance Manager** | Assigned financial operations, payment/reconciliation/discrepancy work and approved finance decisions | Cannot approve covered work they created/edited where SoD applies; no platform policy authority. |
| **Bookkeeper** | Assigned document processing, invoice/extraction, bank import and reconciliation work | Create/edit does not imply approval; financial scope remains explicit and SoD applies. |
| **Accountant/CA** | Assigned review of financial evidence/reconciliation, audit history and approved accounting exports; selected corrections | Multi-client practice access is separate tenant membership, not a cross-tenant role. Read-only Auditor restrictions are distinct. |
| **Procurement** | Supplier and purchase-order records, procurement review and assigned delivery/discrepancy tasks | No bank balances or broad financial approval by default; price/rate visibility requires explicit capability. |
| **Receiver** | Narrow branch-scoped delivery/return evidence capture and permitted quantities | No bank transactions, unit prices, supplier rates, invoice totals or broad document discovery. |
| **Auditor (Read-Only)** | Time-limited access to explicitly shared evidence, audit timeline and approved reports | Not a general membership role or public bearer link; no mutation, approval, assignment, role management or tenant-wide discovery. Grant is individually scoped, revocable and expires. |

Prompt candidate labels such as Administrator, Procurement Manager, Operations Manager, Technician and Viewer do not automatically become additional templates. Map a job title to an approved capability bundle and scope; create another template only for a demonstrably distinct product responsibility. In particular, â€œViewerâ€ or â€œAuditorâ€ must not imply unrestricted tenant-wide read access.

## Platform and system roles

Platform Administrator, support operator, security operator and other operational roles are **not organization roles**. Their identities/sessions and grant lifecycle are separate, named and least-privileged, with MFA and audited administration. Platform health/feature/quota operations do not imply customer record access. Support access is denied by default; any approved exception is just-in-time, reason/ticket-bound, tenant/action-scoped, time-limited and preferably read-only, with separate platform and tenant audit. No hidden impersonation or standing cross-tenant access.

Service/workload roles are also separate. Grant only a named action such as `service.<domain>.execute`, scoped to required queues/data and validated persisted job context. Never reuse a human Owner/Admin role for automation.

## Permission catalog and role assignment

The Phase 01 design proposes a global, versioned permission-code catalog and tenant-scoped role definitions/assignments. Capabilities should name actions and domains, not broad authority. Candidate codes include:

- Identity/membership: `identity.manage_own`, `membership.read`, `membership.invite`, `membership.accept_invitation`, `membership.manage`, `membership.transfer_owner`.
- Organization: `organization.read`, `organization.configure`, `organization.create`.
- Evidence/business domains: `document.upload`, `document.read`, `document.manage`, `extraction.correct`, `partner.read`, `partner.manage`, `procurement.manage`, `delivery.capture`, `delivery.manage`.
- Finance/workflow: `financial.read`, `payment.read_sensitive`, `payment.manage`, `allocation.manage`, `financial.adjust`, `reconciliation.run`, `reconciliation.decide`, `discrepancy.investigate`, `discrepancy.resolve`, `discrepancy.waive`, `approval.request`, `approval.decide`, `approval.delegate`.
- Operations/reporting: `workflow.configure`, `policy.configure`, `report.read`, `export.create`, `export.read`, `audit.read`, `integration.manage`, `retention.manage`, `tenant.offboard`.
- Platform-only: `platform.policy.manage`, `platform.tenant.manage`, `platform.support.grant`.

This list is a starting vocabulary, not an approved complete catalog. For each permission, ratify owning module, operation, resource type, data sensitivity, tenant/entity scope, allowed role ceiling, step-up requirement, SoD/approval policy, audit event and negative tests. Avoid generic `admin.*`, wildcards, â€œall accessâ€ flags, and authorization inferred from display names.

### Assignment and escalation safeguards

- Only trusted backend workflows assign roles: initial owner bootstrap under an approved rule, authenticated invitation acceptance with exact pre-authorized scope, or authorized membership management.
- Never accept caller-supplied role, capability, tenant, target user or entity scope as proof of authority.
- Require active membership and `membership.manage` (or narrower approved permission) in the same tenant; enforce a grant ceiling so an actor cannot grant authority they are not permitted to delegate.
- A user cannot grant themselves elevation, bypass SoD, become platform admin, cross tenant boundaries, or change their own security assurance through a role update.
- Invitation tokens bind tenant, recipient, exact role/capability/scope, inviter, expiry and state; acceptance is authenticated, recipient-matched, single-use and atomic.
- Protect the last active Owner and use a distinct ownership-transfer operation with explicit confirmation, step-up, audit and concurrency checks.
- Sensitive role changes require recent authentication/MFA where policy dictates, show before/after effective access, and take effect only after durable commit/audit.
- Unknown, retired or malformed role/permission codes fail closed. No schema or API mass-assignment of grants.

## Inheritance and multiple roles

Do not implement implicit role inheritance in the initial model. It makes the effective grant harder to review and can create hidden elevation paths. Role templates can be copied into a tenant, but copying a template is not assigning it.

The proposed ER model permits multiple role assignments to a membership. If product approval retains this design, effective capabilities are the union of explicit active grants **after** intersecting tenant/entity/resource scope and applying policy denies, field masks, SoD and approval rules. No grant can override a mandatory deny or isolation boundary. Conflicting assignment combinations and least-privilege ceilings must be reviewed; the union must be displayed and audited. Alternatives such as exactly one composite role per membership remain an open product/schema choice.

Permission definitions and role assignment changes need versioning. A change that removes or adds a capability must cause current authorization to be re-evaluated and cached/session context invalidated within the approved revocation objective. Do not store long-lived IdP role claims or rely on stale session role snapshots.

## Role and assignment lifecycle

Candidate role lifecycle: `draft` (not assignable), `active` (assignable by authorized grantors), `retired` (no new assignments; existing assignments handled by a reviewed migration). Candidate membership-role lifecycle: `pending`, `active`, `suspended`, `revoked`, with grantor, creation/effective/expiry timestamps, scope and audit provenance.

Exact values, role customization limits, retirement semantics, expiry behavior and whether tenants can create custom roles are not approved. Custom-role authoring must not let a tenant weaken system-level boundaries, field masking, mandatory MFA, SoD, platform separation or required audit. Removing a role/permission must not silently widen access; review and migrate affected assignments explicitly.

Role grant, change, suspension, expiration and revocation are tenant-scoped, audited security events. Membership removal, role downgrade, account suspension and organization suspension must invalidate affected access and sessions according to the approved revocation target (the draft PRD says under 60 seconds for deactivated-user sessions). Historical actor attribution is preserved.

## Authorization evaluation sequence

For each protected operation, the backend should:

1. Authenticate the request and validate session/account status and required authentication assurance.
2. Resolve the requested organization locator to a canonical organization and verify it is in a state that permits the operation.
3. Resolve the actor's current active membership in that organization. A membership in another organization is irrelevant.
4. Load current active role assignments and permission policy from trusted state; reject stale authorization versions.
5. Check the explicit action capability and actor's grant ceiling.
6. Intersect entity/branch scope and resource ownership/sharing with tenant scope.
7. Evaluate field visibility, workflow state, financial threshold, SoD, approval and step-up requirements.
8. Establish a server-created TenantContext and use tenant-scoped repositories and storage interfaces; apply database RLS as defense in depth where approved.
9. Return only authorized fields and record required security/domain audit events.

Do not provide a route-level â€œauthenticatedâ€ check as a substitute for action/resource authorization. Search, counts, aggregate results, filenames, exports, async status, signed URLs and notifications must not leak unauthorized existence or values.

## Approval and implementation prerequisites

Before roles/configuration become permanent:

1. Close P00-018 strategic and pilot gates and approve Phase 03, database, runtime and API foundation.
2. Product/Security ratify V1 role templates, capability catalog, multiple-role behavior, custom-role scope, role lifecycle and grant ceiling.
3. Approve SoD/approval rules, field masking, entity/branch scope, MFA/step-up triggers and revocation timing.
4. Approve separate platform-staff/workload role catalog and time-bound support-grant process.
5. Implement authorization in server/use-case/repository boundaries, then verify every role/endpoint pair plus tenant A/B substitution and escalation negatives in an isolated test environment.

## Required tests after approval

No runnable test suite exists. These are acceptance cases, not test results.

- Each approved role receives only its approved capability set and entity scope.
- Unknown, draft, retired, expired, suspended or revoked roles/grants deny by default.
- An organization administrator in Tenant A cannot read or administer Tenant B or obtain platform privileges.
- A user cannot grant self-elevation, grant outside their ceiling, change their own role via profile, or submit role/capability fields through generic update APIs.
- Role union (if approved) is explicitly calculated and still respects field masks, SoD, deny rules and tenant scope.
- Cross-tenant role, membership, invitation, entity scope and parent/resource references fail closed and violate DB constraints where applicable.
- Invitation grant matches exact approved role/scope; tampered, expired, replayed, wrong-recipient or wrong-tenant invite is denied.
- Last active Owner cannot be removed without a successful authorized transfer, including under concurrent requests.
- Role/capability downgrade, membership revocation and organization suspension invalidate existing access within the approved target.
- Receiver cannot obtain restricted finance fields through detail, search, aggregate, export, notification or async-result paths.
- Auditor grant sees only explicitly shared resources until expiry/revocation and cannot mutate or enumerate tenant data.
- Platform staff without a valid support grant has no tenant-data access; expired/wrong-tenant/wrong-action support grants are denied and audited.
- Missing TenantContext and stale/forged role claims deny requests; user-controlled organization IDs never set database context.
- Audit/log output records grant changes without credentials, session secrets or unnecessary sensitive data.

## Related documents

- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Organization Membership](./organization-membership.md)
- [Identity Architecture](./identity-architecture.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [Phase 03 Validation Results](../engineering/phase-03-validation-results.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

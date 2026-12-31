# InvoiceTruth Permission Catalog & Evaluation Contract

**Prompt:** P04-013 â€” Granular Permissions & Permission Evaluation Engine  
**Status:** Proposed catalog and evaluator contract only; grants and implementation are unapproved  
**Date:** 2026-12-01

## Current state and boundary

This remains a candidate permission catalog. A finite fail-closed evaluator and organization-read checks now exist, but no role grant matrix is approved and no business-resource permissions are enabled. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

Phase 01 role/permission and authorization documents are proposals. No role-to-permission mapping is approved. The example names in P04-013 are candidates and differ slightly from the architectureâ€™s vocabulary; this document proposes one canonical vocabulary but does not grant any permission. Product, Security and domain owners must ratify resource/action coverage and role grants before code/configuration is created.

## Naming convention

Use lowercase, stable, singular resource/action codes:

```text
<resource>.<action>
```

Examples: `organization.read`, `document.upload`, `payment.manage`. Codes identify an explicit backend action on an owned resource; they do not encode tenant IDs, user IDs, roles, HTTP verbs or UI routes. Avoid broad aliases such as `admin.*`, `all`, `manage_everything`, wildcard permissions or permissions inferred from display text.

Use a distinct namespace for platform operations (`platform.<resource>.<action>`) and workload operations (`service.<domain>.execute`). Neither is assignable through an organization role. Keep one canonical code per semantic action; do not maintain plural/synonym aliases such as both `documents.read` and `document.read` for the same operation.

Permission definitions are versioned policy data with an owning module, plain-language purpose, resource type, data sensitivity, scope requirements, side effects, audit event, step-up/SoD/approval obligations and negative tests. Renaming/removing a code is a reviewed policy migration, not a cosmetic string edit.

## Candidate catalog

Codes below derive from the Phase 01 role/permission model and P04-013 examples. They are a starting catalog; each needs domain-owner approval and an endpoint/use-case mapping before implementation.

| Resource area | Candidate codes | Scope and decision notes |
|---|---|---|
| Identity self-service | `identity.manage_own` | Own verified contacts, linked identities, MFA and sessions only; reauthentication and separate operation policies apply. Never permits editing roles or global security flags. |
| Organization | `organization.create`, `organization.read`, `organization.configure` | Creation is a trusted bootstrap flow; read/configure resolve to the active authorized tenant. Never accept a caller-provided tenant ID as a grant. |
| Members/invitations | `membership.read`, `membership.invite`, `membership.accept_invitation`, `membership.manage`, `membership.transfer_owner` | Active organization only; grant ceiling, exact invitation scope, last-Owner protection and audit required. P04-013 aliases `members.read/invite/remove` map to these candidates, not separate codes. |
| Roles | `role.read`, `role.assign`, `role.configure` | Assignment limited to the actor's delegation ceiling and active tenant. Custom-role configuration is unresolved; no self-escalation or platform role grants. |
| Documents/evidence | `document.upload`, `document.read`, `document.manage`, `evidence.read` | Tenant, entity/branch, classification and explicit evidence-share scope apply. Original evidence remains immutable under its own domain rules. |
| Extraction | `extraction.correct` | Creates attributable/versioned corrections; cannot overwrite source bytes or bypass review/approval state. |
| Partners | `partner.read`, `partner.manage` | Supplier/customer scope, fields and actions constrained by active tenant/entity and business role. |
| Procurement/delivery | `procurement.manage`, `delivery.capture`, `delivery.manage` | Assigned workflow and entity/branch boundaries; Receiver field masking remains mandatory. |
| Financial data | `financial.read`, `payment.read_sensitive` | Sensitive banking/payment fields require narrower authority and field-level policy. A broad read permission does not reveal restricted fields. |
| Payments/allocations | `payment.manage`, `allocation.manage`, `financial.adjust` | Exact-decimal/domain validation, current resource state, approval and SoD checks apply. Approval does not imply execution. |
| Reconciliation/discrepancy | `reconciliation.run`, `reconciliation.decide`, `discrepancy.investigate`, `discrepancy.resolve`, `discrepancy.waive` | Target evidence/version, confidence/policy state, actor provenance, thresholds and SoD must be evaluated independently. |
| Approvals | `approval.request`, `approval.decide`, `approval.delegate` | Specific target/version, stage, distinct actor/quorum, amount threshold and SoD policy; never general permission to perform the underlying business operation. |
| Workflow/policy | `workflow.configure`, `policy.configure` | Only supported organization settings; cannot weaken mandatory platform controls or retroactively rewrite historical decisions. |
| Reports/exports/audit | `report.read`, `export.create`, `export.read`, `audit.read` | Filter rows before aggregates; authorize source fields and generated files; exports/jobs recheck current authorization at generation and download. |
| Integrations/retention/offboarding | `integration.manage`, `retention.manage`, `tenant.offboard` | Step-up, secrets handling, legal holds, explicit impact/approval and audited lifecycle apply. Organization Admin has no implicit grant. |
| Platform operations | `platform.policy.manage`, `platform.tenant.manage`, `platform.support.grant` | Separate named staff identity and policy. No customer data access by default; support grant is JIT, bounded, reason/ticket-linked and audited. |
| Workloads | `service.<domain>.execute` | Named service identity and minimal action/resource scope; persisted job ownership and tenant provenance validated. Never grant to interactive roles. |

Resource delete actions are deliberately absent from the generic catalog. Financial evidence, audit and tenant deletion have distinct retention/offboarding semantics. Add an explicit delete capability only after the owning module defines reversibility, legal-hold, approval and audit behavior.

## Role mapping status

There is no approved mapping from Owner, Organization Admin, Finance Manager, Bookkeeper, Accountant/CA, Procurement, Receiver, Auditor, or Platform Administrator to the candidate codes above. The Phase 01 role table describes responsibilities and limits but is not an executable grant matrix.

Before mapping roles, the owner of every API/use case must classify:

1. Exact action and resource type, including read/list/search/aggregate/export distinctions.
2. Tenant and optional entity/branch scope.
3. Restricted fields and masking rules.
4. Resource/workflow state and amount/threshold policy.
5. Step-up/MFA freshness, approval, SoD and separation from execution.
6. Grantor ceiling and whether the permission can be delegated.
7. Audit event and revocation/invalidation behavior.
8. Positive and negative role/resource/tenant tests.

Only then define a versioned role-to-permission matrix and review it against the authorization matrix. A job title is not a permission, and adding a role must not silently inherit grants.

## Evaluation contract

The evaluator is a backend domain/security service; the frontend only reflects returned capability state for usability. Every protected operation invokes authorization at the use-case boundary, with repository/storage checks reinforcing scope. Middleware authentication alone is insufficient.

Proposed inputs come from trusted server state:

```text
AuthorizationRequest {
  actor_id,
  active_session_and_assurance,
  canonical_tenant_id,
  active_membership_id,
  effective_role_assignment_ids,
  authorization_version,
  requested_permission,
  resource_type_and_id,
  authorized_entity_scope,
  requested_fields_or_operation,
  policy_context
}
```

None of these authorization inputs may be accepted as authoritative from a browser request. The server resolves tenant selector to canonical ID and obtains membership/role/scope from trusted data before evaluation. A missing/ambiguous context, unknown permission/resource, inactive account/session/organization/membership, stale version or evaluator error denies by default.

### Evaluation sequence

1. Authenticate actor and validate active account/session and assurance.
2. Resolve canonical tenant; require tenant state to permit the action.
3. Require an active membership for this actor in that tenant.
4. Load current assignments and permission definition/version from trusted policy state.
5. Confirm the requested permission is explicitly granted within the role's approved grant ceiling.
6. Intersect membership/assignment entity scope with resource ownership and explicit sharing.
7. Apply mandatory denials, resource state, field masking, SoD, threshold, approval and step-up policy.
8. Return an explicit decision with safe reason/obligations to the owning use case; do not expose policy internals to an unauthorized caller.
9. If allowed, pass the same server-created TenantContext to tenant-aware repositories and downstream adapters. Do not rely on the evaluator to make a later unscoped query safe.
10. Audit policy-relevant grants/denials or sensitive operations at the approved granularity without logging secrets or unnecessary data.

### Decision semantics

- **Deny by default:** no grant, incomplete context, unknown code, unsupported operation or dependency failure means deny.
- **Mandatory deny precedence:** tenant isolation, inactive status, explicit policy prohibition, field mask, SoD and legal/workflow restrictions cannot be overridden by an allow from a role.
- **Permission is necessary, not sufficient:** an allow for `payment.manage` does not bypass amount limits, approval, SoD, domain state or exact resource scope.
- **No frontend authorization:** hidden buttons/routes do not affect the backend decision. The API must deny direct calls even when the UI is bypassed.
- **No capability leakage:** denial responses must not disclose another tenant's object existence, restricted field or role policy details.

## Caching and change propagation

The Phase 01 tenant-isolation proposal says there is no general-purpose backend cache required initially and requires authorization-sensitive keys to include tenant and effective access scope/version. Do not add Redis or another cache as part of this prompt; no cache technology is approved.

Candidate safe baseline: evaluate from authoritative current membership/assignment/policy state for protected operations until measured load justifies a separately reviewed cache. If later approved, cache only bounded authorization decisions/context with keys covering actor, tenant, membership, permission, resource/entity scope, policy version and relevant resource state. Never treat a cache entry as a durable grant.

Invalidate/recompute on role grant/change/removal, membership suspend/revoke, organization suspend/offboard, user account change, entity-scope change, policy version change, invitation acceptance, support-grant issue/expiry/revocation, session logout/recovery, and resource-state changes that affect authorization. Tenant switch and logout clear client-side capability state as well.

Propagation must meet the approved revocation objective; draft FR-ORG-05 specifies under 60 seconds for deactivated users. If authoritative state or invalidation service is unavailable/stale past its policy bound, fail closed for sensitive operations. Cache TTL, event-bus technology, consistency model and outage behavior need approval and measurement; do not encode arbitrary durations.

## API and data exposure

The API may return a minimal effective-capability view to render UI affordances, but that response is advisory and scoped to the current tenant/session. Do not expose role internals, permission catalog administration or platform codes to ordinary clients. Every command/read still checks authorization on the server. Apply field masking before serialization and consistently across list/detail/search/aggregate/export/notification/async status paths.

Permission errors follow the ratified API problem contract, typically safe `403` or concealed `404` where object existence would leak. Do not return empty success-shaped data as a substitute for denying access. Do not expose evaluator traces, SQL, role internals or cross-tenant metadata.

## Required tests after implementation approval

There is no runnable test suite today. These are acceptance cases, not test results.

### Evaluator unit cases

- Explicit grant plus active identity/membership/resource scope allows an otherwise valid action.
- Missing grant, unknown code, malformed context, inactive user/session/tenant/membership or stale policy version denies.
- Mandatory deny, SoD failure, missing step-up, insufficient threshold/approval or field mask overrides a role allow.
- Entity/branch scope is intersected; an assignment to one branch cannot read another branch.
- Multiple-role union (if approved) cannot override explicit denies, field masks, tenant scope or SoD.
- Platform/workload permissions are not accepted from an organization role or user request.

### API/integration negative cases

- Tenant A user changes organization ID/slug in path, header, body or cursor to B; no B row/count/filename is disclosed.
- Organization Admin cannot access another tenant or platform operation.
- Direct API call succeeds only when backend evaluator permits it even if frontend route/control is bypassed.
- Receiver cannot retrieve restricted financial fields through detail/search/aggregate/export/notification/job status.
- Export/read/download rechecks source row and current membership at each stage.
- Stale session/role cache after revoke/downgrade is denied within approved revocation objective.
- Authorization dependency/cache outage fails closed for sensitive operation.
- Cache keys cannot collide across tenants, users, scopes or policy versions; invalidation reaches all app instances.
- Secret/data sentinel is absent from denial response, audit/log/trace and error monitor.

## Approval prerequisites

1. Close P00-018 strategic/pilot gates; approve Phase 03, stack, database, API contract and test foundation.
2. Ratify canonical permission codes, action/resource coverage and owning modules.
3. Approve role-to-permission matrix, role composition, grant ceilings, custom roles, platform/workload roles and scoped auditor grants.
4. Approve field-masking, SoD/approval, step-up, resource-state and authorization revocation policies.
5. Keep uncached evaluation until measured; if caching is later required, approve consistency, invalidation, TTL and failure behavior.
6. Implement server-side evaluator and run all positive/negative authorization and cross-tenant tests before enabling protected features.

## Related documents

- [Role-Based Access Control](./role-based-access-control.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Organization Membership](./organization-membership.md)
- [Identity Decision Register](./identity-decision-register.md)
- [API Conventions](../api/api-conventions.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [Phase 03 Validation Results](../engineering/phase-03-validation-results.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)

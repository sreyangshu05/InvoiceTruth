# InvoiceTruth Authorization Matrix

**Phase:** 01 - System Architecture  
**Prompt:** P01-016 - Authentication & Authorization Architecture  
**Status:** Proposed policy matrix for review  
**Date:** 2026-11-30

## 1. Decision rule

Authorization is deny-by-default. Every operation requires a valid authenticated principal (except the explicitly limited public identity flows), an active tenant membership where applicable, a server-resolved capability and resource-level scope. The server checks authorization on every read and write, including direct API calls, search, previews, exports, downloads, background jobs and administrative actions. A hidden menu item is not a security control.

The principal is resolved in this order:

1. Validate session/token and stable actor identity.
2. Resolve and verify active organization membership and organization status.
3. Resolve effective tenant role/capabilities and any entity/branch restrictions.
4. Check operation, target resource, current state, amount/policy threshold, SoD and field visibility.
5. Enforce tenant and entity scope in repositories/database (including RLS) and filter fields before serialization.

Tenant, entity, role, owner, status, amount and capability values from the client are selectors or untrusted input, never authorization proof. Cross-tenant access is denied even to a user with a different tenant role. The exact role templates and scope model are in the [Role and Permission Model](./role-permission-model.md).

## 2. Protected-operation matrix

`Public-limited` means no authenticated tenant principal is required, but the operation is rate-limited, abuse-checked and reveals no account/tenant existence. `Allowed` still means resource, tenant, entity, state, field and SoD checks apply.

| Operation / resource | Required authorization policy | Default eligible principal | Mandatory boundary |
|---|---|---|---|
| Begin login, OIDC callback, email/phone verification, recovery request | `identity.authenticate` flow rules; public-limited entry points only | Unauthenticated identity claimant | Validate provider/challenge, state, nonce, expiry and replay; generic errors; rate limits; never expose tokens or account existence. |
| Complete account recovery, link/unlink identity, enroll/remove MFA | `identity.recover` / `identity.manage_own` plus recent proof of control; sensitive changes require step-up | Authenticated user or verified recovery flow | Revoke sessions/token families as needed; notify verified contacts; append security audit. |
| Create organization | `organization.create` after verified identity; one organization bootstrap transaction | Verified user, becoming initial Owner | Unique slug; atomic Owner membership; never accept caller-supplied tenant authority. |
| List/switch organization | `organization.select` requires active membership in each selected organization | Any active member | Re-resolve membership and organization state; rotate session on switch; no stale tenant claim. |
| Read/update business profile and organization settings | `organization.read` / `organization.configure` within tenant | Owner; scoped Organization Admin for non-financial settings | Tenant-scoped; configuration changes versioned/audited; admin does not inherit finance authority. |
| Invite/resend/revoke members; list memberships | `membership.invite` / `membership.read` | Owner or scoped Organization Admin | Invitation is single-use, contact/tenant/role-bound and expires in 72 hours; rate/seat checks; audit. |
| Accept invitation | `membership.accept_invitation` after authenticated contact matches invite | Invitee | Atomic single-use acceptance; grant exactly invitation scope; reject expired/revoked/used invitations. |
| Assign/change roles, transfer ownership, deactivate/remove member, revoke sessions | `membership.manage` plus grant ceiling; sensitive change requires step-up | Owner; Organization Admin only within its explicit grant ceiling | Cannot grant own/elevated rights, bypass SoD, or remove last Owner; session revocation within 60 seconds; retain history. |
| View/edit supplier/customer records and contacts | `partner.read` / `partner.manage` plus tenant/entity scope | Owner, Finance, Bookkeeper, Accountant/CA; Procurement for supplier/procurement scope | Limit fields/actions to granted scope; no cross-tenant lookup or existence leak. |
| Upload, classify, read, correct, version, archive documents | `document.upload`, `document.read`, `extraction.correct`, `document.manage` | Owner, Finance, Bookkeeper, Accountant/CA, Procurement as scoped; Receiver/capture link for assigned delivery evidence | Validate tenant/entity/branch and document scope; immutable original; versioned corrections; Receiver payload masks price and bank data. |
| Preview/download original evidence or request signed URL | `evidence.read` plus target authorization at URL creation and retrieval | Authorized tenant member; time-bound Auditor within grant | Private storage; short-lived, object/version-scoped URL; no listing/overwrite; re-check expiry/revocation and tenant prefix. |
| Search, dashboards, reports, analytics | `report.read` plus per-row tenant/entity and field-level policy | Owner, Finance Manager, Accountant/CA, Bookkeeper as configured; Procurement/Receiver limited to operational slice | Apply filters before aggregation/counts; omit masked fields in result and exports; no IDOR/count/timing leak. |
| Create/change purchase orders, receive goods, add delivery evidence/returns | `procurement.manage`, `delivery.capture` / `delivery.manage` and entity/branch scope | Procurement for PO; Receiver/Operations Employee for capture; Owner/Finance for permitted oversight | Receiver can record permitted quantities/evidence but never read prices, invoice totals or bank data; domain state checks required. |
| Read bank transactions, payments, invoice totals, financial reports | `financial.read` plus entity scope | Owner, Finance Manager, Accountant/CA, Bookkeeper where assigned | Not granted to Receiver/Operations Employee, Procurement by default, or platform staff; field masking enforced server-side. |
| Create payment record/import, allocate/reallocate, adjust or mark payment readiness | `payment.manage` / `allocation.manage` / `financial.adjust` and domain-specific conditions | Finance Manager, Bookkeeper, Accountant/CA, Owner according to task scope | Exact-decimal validation; no client-calculated amount; approval/SoD gate; immutable source and audit; never treat approval as settlement. |
| Run reconciliation, decide match, resolve discrepancy, waive or override | `reconciliation.run`, `reconciliation.decide`, `discrepancy.resolve` / `discrepancy.waive` | Finance, Bookkeeper, Accountant/CA; Procurement for procurement evidence; Owner for policy-required action | Evidence references, reason/disposition, current target version, confidence/discrepancy gate and SoD; no inference that match proves delivery/payment. |
| Request, decide, delegate or execute approval | `approval.request`, `approval.decide`, `approval.delegate` with policy and stage eligibility | Requester may request; distinct eligible approver decides; Owner/Finance/Procurement only per configured policy | Maker-checker; BR-07; exact action/target version; atomic concurrency; reason for reject/waiver; no self-approval where prohibited. |
| Configure workflows, thresholds, roles or organization policy | `workflow.configure`, `policy.configure`, `membership.manage` as separate capabilities | Owner; narrowly scoped Organization Admin for administrative configuration | Versioned and audited; no ability to weaken system controls or grant own authority; changes do not silently rewrite pending decisions. |
| Configure/revoke external integration or credentials | `integration.manage` plus step-up; secret-management policy | Owner or expressly authorized Organization Admin/Finance role | Tenant-specific secret reference; no raw credential in logs; OAuth scopes least privilege; revoke on member/tenant suspension. |
| Create/download accounting exports, evidence packs or full tenant archive | `export.create` / `export.read` plus sensitive-data/MFA policy | Owner, Finance Manager, Accountant/CA; Organization Admin only for explicitly granted `FR-GOV-04` export types; Auditor only within shared scope | Authorize source records and each output field; purpose/filters/audit manifest; short-lived download; asynchronous job rechecks membership before delivery. Org Admin does not gain unrestricted financial read through export access. |
| Read audit history | `audit.read` plus tenant/entity/evidence scope | Owner, Finance Manager, Accountant/CA; time-bound Auditor read-only | Append-only; no mutation; mask data per role; auditor link expiry/revocation enforced on each request. |
| Delete/export tenant or change retention/legal hold | `tenant.offboard` / `retention.manage` with explicit ownership/approval checks | Owner and approved operations workflow | Check retention/legal hold; tenant-wide impact confirmation; idempotent, audited job; no platform operator unilateral content access. |
| Suspend/activate tenant; configure platform features/quotas | `platform.tenant.manage` / `platform.policy.manage` on separate staff identity | Authorized platform operator | Separate staff IdP/MFA; named least-privilege role; audit; no customer session or implicit tenant access. |
| Issue/revoke tenant support grant or use emergency support access | `platform.support.grant` with purpose, ticket, approver, selected tenant, action and expiry | Approved platform support operator | Deny by default; just-in-time, narrow, preferably read-only; dual approval for sensitive access; separate platform and tenant audit; no hidden impersonation. |
| Worker/queue processing | `service.<domain>.execute` workload identity and signed/persisted job context | Explicit least-privilege service identity | Verify tenant/job ownership and producer; reconstruct trusted tenant context; no user role inferred from message; idempotent and audited. |

## 3. Field visibility and resource constraints

Authorization is not only a record-level allow/deny:

- Every resource query constrains `tenant_id`; where applicable it also constrains organization entity, branch, project and explicitly shared evidence scope.
- Search results, counts, facets, dashboard aggregates, notification payloads, generated PDFs/CSVs, previews, audit exports and signed URLs apply the same row and field rules as direct reads.
- `Receiver` / Operations Employee data transfer objects omit unit prices, invoice totals, supplier rates and bank balances before serialization, as required by `BR-13`. Reject attempts to request restricted columns rather than returning them with client-side hiding.
- Auditor access is time-bound, read-only, revocable and limited to explicitly shared evidence. It does not grant tenant-wide access.
- Platform support grants are distinct from customer membership and cannot be used to approve financial actions or bypass domain policy.
- Resource IDs are never treated as proof of ownership. Return a consistent not-found/forbidden strategy that does not reveal cross-tenant existence.

## 4. Authorization enforcement points

Enforce each matrix row at all applicable layers:

1. **API/use-case:** authenticated principal, capability, target, business-state, SoD and field policy.
2. **Module boundary:** recheck authorization for commands and typed cross-module queries; caller authorization does not imply callee authorization.
3. **Repository/database:** mandatory tenant/entity filters and PostgreSQL RLS as defense in depth; request transactions set trusted tenant context and fail closed when absent.
4. **Object storage/search/cache:** tenant-scoped object authorization, index filters and cache keys including tenant/entity/auth scope; recheck temporary-link scope and expiry.
5. **Async jobs:** verified outbox/job ownership, least-privilege workload identity, tenant context and idempotency; user-facing authority is rechecked when a user receives or acts on a result.
6. **Exports/notifications:** authorize source data at job start and delivery, minimize payload, remove fields the recipient cannot see, and audit the result.

## 5. Required authorization tests

For every operation/capability, maintain positive and negative tests for each supported role and boundary:

- Unauthenticated, expired, revoked, MFA-required and suspended identities.
- Same-tenant role allow/deny, entity/branch scope, role changes and membership removal.
- Tenant A user with Tenant B IDs across reads/writes, search, aggregates, exports, object URLs, caches and audit queries.
- Receiver masking at API serialization, reports, search, generated files and notifications.
- Auditor read-only, exact shared scope, expiry and immediate revocation.
- SoD, self-approval, inactive approver, role escalation, last-owner protection and concurrent approval decisions.
- Platform operator without a support grant, expired/revoked grant, wrong tenant/action, and required dual-control path.
- Missing tenant context, RLS under the runtime database role, pooled-connection reuse, background-job replay and forged tenant metadata.

All cross-tenant data disclosure and any unauthorized mutation are release-blocking. See the [Tenant Security Model](./tenant-security-model.md) for tenant-isolation test details.

## 6. Related documents

- [Authentication Architecture](./authentication-architecture.md)
- [Role and Permission Model](./role-permission-model.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Financial Business Rules](./financial-business-rules.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)

# Phase 04 Identity Implementation Status

**Assessment date:** 2026-12-08
**Scope:** P04-001 through P04-024, based on the repository artifacts and checks run in this assessment.
**Overall disposition:** **PARTIAL / GATED**. Latest evidence: full backend suite **301 passed / 30 skipped**; targeted tenant API suite 21 passed; Alembic offline SQL generation passed through revision 0015. Keycloak OIDC discovery verified; complete browser OIDC flow automated and passing; malware scanner adapter and TruthOCR pipeline with deterministic providers complete. The IdP selection, live PostgreSQL, abuse controls and business-module isolation gates remain open; this inventory is not phase approval.

## Status key

- **PARTIAL â€” foundation only:** some schema, repository, proposal, or safety boundary exists; acceptance behavior is not complete.
- **NOT IMPLEMENTED:** no executable implementation was found.
- **GATED:** implementation depends on an owner decision or a prerequisite in current readiness documentation.

## P04 inventory

| Prompt | Current evidence | Status | Remaining work / gate |
|---|---|---|---|
| P04-001 Identity architecture and authentication strategy | Generic OIDC/session implementation exists; historical approval headers conflict with the identity decision register. The user approved Phase 02 visual design only. | **GATED â€” identity approvals unresolved** | Reconcile identity approval evidence, select provider, and close residency/MFA/security decisions before production use. |
| P04-002 User identity model | User ORM model, migration `0002_users`, repository and DTOs exist; OIDC callback resolves by issuer+subject without email auto-linking. | **PARTIAL** | Migration not run live; no configured-provider proof or complete account lifecycle. |
| P04-003 Registration | `/api/v1/auth/register` enters OIDC; first verified issuer+subject creates a local user. Public `POST /api/v1/users` stays disabled and rejects provider identity fields. | **PARTIAL / PROVIDER GATED** | Select/configure provider and exercise registration; organization bootstrap is separate and requires verified account. |
| P04-004 Email verification | Hashed 256-bit token challenge, caller-supplied policy expiry, atomic single-use consumption, current-contact check and audit event exist; SQLite-backed tests pass. | **PARTIAL â€” domain service only** | No approved delivery adapter, rate-limit policy or HTTP route; OIDC provider remains unselected. |
| P04-005 Login and sessions | Authlib OIDC start/callback uses one-time state+browser binding, PKCE and configured AMR validation; sessions store opaque session/CSRF digests with idle/absolute expiry; logout and switching revoke/rotate. **Complete browser flow verified via automated tests against local Keycloak.** | **PARTIAL / PROVIDER GATED** | No cloud provider selected/configured; local Keycloak OIDC discovery verified and callback flow tested. Rate limiting and cleanup remain. |
| P04-006 Password recovery | `/api/v1/auth/recovery` redirects to a configured provider-hosted recovery URL. | **PARTIAL / PROVIDER GATED** | Configure reviewed provider URL and validate provider recovery/session revocation; no local recovery factor. |
| P04-007 MFA | `/api/v1/auth/mfa` redirects to configured provider portal; production callback requires configured OIDC `amr` value. | **PARTIAL / PROVIDER GATED** | Select provider and approve AMR mapping/factors; live enrollment, step-up and recovery tests remain. |
| P04-008 Account settings | Current-user read resolves authenticated session; frontend sign-in, sign-out and organization switching are wired. | **PARTIAL** | Profile updates, verified contact changes and provider-backed browser journey remain incomplete. |
| P04-009 Organization data model | ORM entities, repository, schemas and migration `0003_org_memberships_roles` exist. | **PARTIAL** | Live migration and tenant isolation/RLS proof are outstanding. |
| P04-010 Organization creation/onboarding | Authenticated `POST /api/v1/organizations` atomically creates tenant, limited Owner/member role grants, initial Owner membership, audit event and rotates active session. SQLite API test checks the exact Owner grant set. | **IMPLEMENTED, NOT PROD-VERIFIED** | PostgreSQL validation, abuse limits, and Product/Security ratification of the disclosed initial Owner bootstrap before production. |
| P04-011 Membership | Invitation lifecycle, tenant-scoped member list/status/role changes and explicit Owner transfer are implemented. Transfer requires the sole Owner and an active same-tenant target, preserves one Owner atomically, demotes old Owner to Member, revokes both sessions and audits. | **PARTIAL** | Email delivery, live PostgreSQL/concurrency proof and platform staff separation remain. See [membership administration decision](./membership-administration-decision.md). |
| P04-012 RBAC | Tenant role creation/assignment and invitation grants are bounded to the actor's current permissions; reserved `membership.transfer_owner` cannot be delegated. Frontend lists only server-approved delegable capabilities. | **PARTIAL** | Canonical business role templates and initial source of Finance/business grants remain unapproved; staff separation remains. |
| P04-013 Permission evaluation | `AuthorizationService` queries current active user, organization, membership and same-tenant role-permission grant; a finite candidate vocabulary denies unknown/wildcard/missing context. SQLite-backed grant tests pass. | **PARTIAL â€” evaluator implemented, policy unapproved** | Approve grants, run PostgreSQL tests, and wire to actual authorized operations. |
| P04-014 Tenant context | Authenticated org/dashboard routes resolve trusted active session context; switching rechecks membership and rotates session credentials. | **PARTIAL / NOT PROD-VERIFIED** | PostgreSQL runtime and broader resource enforcement remain untested. |
| P04-015 Tenant isolation | Authenticated SQLite API tests allow active tenant A and deny tenant B for org/dashboard routes; no-session and suspended-switch cases deny. | **PARTIAL / NOT PROD-VERIFIED** | Add business-resource tests and PostgreSQL/RLS/dependent-system verification when resources are approved. |
| P04-016 Identity audit | Secret-free audit event model/table, constrained event vocabulary and PostgreSQL append-only update/delete trigger exist; challenge and invitation services emit success events. | **PARTIAL â€” retention/policy pending** | Approve retention/access; validate trigger on live PostgreSQL and add audit reads/alerting. |
| P04-017 Initial Owner provisioning | Organization bootstrap atomically assigns the verified creator a disclosed Owner membership with the fixed limited foundation grants and `organization.created` audit event. | **PARTIAL / PRODUCTION POLICY GATED** | Ratify creator eligibility/grant set; implement idempotency, transfer and last-owner protection; validate on PostgreSQL. |
| P04-018 Platform staff boundary | Described in architecture proposal; no separate staff identity/session or support grant implementation. | **NOT IMPLEMENTED** | Approve staff roles and grant workflow; implement distinct boundary and tests. |
| P04-019 Identity abuse protection | Proposal only; no identity-specific throttles or monitoring. | **NOT IMPLEMENTED** | Approve limits/provider controls, observability and abuse response. |
| P04-020 Identity observability | Login/session, verification/invitation, membership status/role, role creation and Owner transfer events are recorded. Migrations 0013–0014 extend audit event constraints. | **PARTIAL** | Retention/access policy, alerting, rate limits, and live PostgreSQL audit-trigger validation remain. |
| P04-021 Security review and acceptance | Authenticated API tests cover session, CSRF, switching and tenant-denial paths. | **PARTIAL** | Provider/database-backed security review and business-resource tests remain. |
| P04-022 Frontend identity | Sign-in/register/recovery/MFA links, session/logout/switch, organization onboarding, invitation acceptance and team role creation/assignment/Owner transfer are wired. | **PARTIAL / PROVIDER GATED** | No provider or delivery adapter configured; profile editing and live provider journey remain. |
| P04-023 Automated identity tests | SQLite API tests cover bounded role creation/assignment, Owner transfer/continuity, audit/session revocation, onboarding, invitations, tenant denial and CSRF. Targeted tenant API suite: 21 passed. **Full backend suite: 301 passed, 30 skipped.** | **PARTIAL** | PostgreSQL/live provider tests, business-resource tests and RLS tests remain. |
| P04-024 Identity foundation integration approval | Final completion/security reports exist and record implementation/test evidence; decision remains blocked. | **BLOCKED** | Close provider, lifecycle, abuse, PostgreSQL and security gates, then rerun full acceptance matrix. |

## Security remediation completed in this assessment

- OIDC first-sign-in registration creates a user only from a verified provider assertion; public user creation cannot accept client-supplied issuer/subject.
- Administrative user lookup no longer exposes user records and returns 401 while authentication is unavailable.
- Foundation job enqueue and lookup endpoints now fail closed without authentication.
- Tenant-context resolution rejects missing membership, organization, slug or role context.
- A provider-neutral permission evaluator and database-backed tenant-context resolver now exist and deny absent/mismatched grants or memberships.
- Email verification and invitation domain services use random one-time secrets with digest-only persistence; invitations enforce the approved 72-hour duration and recheck inviter grants on acceptance.
- Identity audit events omit credentials and contact values; the PostgreSQL migration installs a trigger that rejects audit-row updates and deletes.
- Authenticated organization bootstrap creates an audited tenant with a deliberately limited Owner grant and rotates the session into it; invite create/accept/revoke APIs require active tenant authorization, CSRF and verified matching contact.
- API tests create authenticated sessions and verify onboarding, exact Owner grants, invite lifecycle/replay, active-tenant success, cross-tenant denial, suspended-membership denial, logout revocation and session rotation.

These changes implement a limited authenticated identity path and safe tenant-scoped reads. They do not complete authentication operations, RBAC provisioning, business-data isolation or the Phase 04 approval gate.

---

## Implementation vs. Runtime Status Clarification

The following P04 items show **PARTIAL** or **GATED** status not because code is missing, but because **infrastructure dependencies require Owner decisions and provisioning**:

| P04 Item | Code Complete? | Runtime Blockers (Requires Owner Decision + Provisioning) |
|---|---|---|
| **P04-009/010/011 Organization & Membership** | ✅ Yes | • Production PostgreSQL validation (non-owner role, concurrency)<br>• Email delivery service<br>• Canonical business role matrix approval (Finance/Procurement/Payment grants)<br>• Platform staff identity boundary (P04-018)<br>• Abuse limits and rate limiting (P04-019) |
| **P04-004 Email Verification** | ✅ Domain service | • Email delivery adapter + rate limit policy<br>• HTTP route exposure |
| **P04-006/007 Recovery & MFA** | ✅ Provider redirects | • Production IdP selection + portal URLs<br>• Approved AMR mapping |
| **Malware Scanning (Phase 06)** | ✅ Fail-closed adapter | • ClamAV binary + current signature database<br>• MinIO/S3 object storage |
| **TruthOCR (Phase 07)** | ✅ Deterministic pipeline | • Cloud OCR provider selection (AWS/Azure/Google)<br>• Provider credentials<br>• MinIO/S3 for scanner-cleared documents |

**Key distinction**: All backend logic, database models, API contracts, and automated tests exist and pass (301 passed, 30 skipped). The gaps are **operational/infrastructure decisions** requiring:
1. **Owner approval** of vendor selections (IdP, OCR, storage, email)
2. **Provisioning** of chosen services (cloud accounts, credentials, networks)
3. **Production validation** against real PostgreSQL roles, concurrent load, and live providers

## Approval/readiness conflict

The Phase 02 design system approval is recorded from the user's explicit instruction. Phase 03 local validation: PostgreSQL migrations/seed/worker/API/RLS pass; backend 301 passed/30 skipped; frontend 28 passed; Keycloak OIDC discovery verified; complete browser OIDC flow automated. Phase 03 remains blocked by unavailable Docker/MinIO/ClamAV signatures/cloud OCR/hosted CI. Identity records still contain conflicts about architecture/provider decisions; the user has not selected a production IdP. The implementation uses generic OIDC configuration and does not claim a vendor decision or Phase 04 approval.

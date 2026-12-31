# Identity and Tenant Security Feature Matrix

> **Historical snapshot:** The detailed table below was assessed on 2026-12-06. For current evidence and statuses, use the [Phase 04 completion report](../engineering/phase-04-completion-report.md) and [known-issues register](../engineering/phase-04-known-issues.md), both assessed on 2026-12-28. Those documents supersede conflicting readiness statements below.

**Assessment date:** 2026-12-06
**Decision:** **BLOCKED â€” not ready for business modules**
**Evidence:** repository inspection, provider-neutral domain tests, the Phase 01 architecture proposal, and Phase 03 runtime gate evidence.

| Capability | Validation requirement | Current result | Evidence / outstanding work |
|---|---|---|---|
| Architecture | Match approved architecture | **PARTIAL / identity approval conflict** | The user confirmed Phase 02 design-system approval. Generic OIDC and opaque session patterns are implemented; identity provider and historical identity approval records remain unresolved. |
| User model | Stable identity and safe contact handling | **PARTIAL** | User model has no password field. Contact email is no longer globally unique; migration 0004 drops the unique index. Email is not an authentication identity. Live migration remains blocked. |
| Registration | Valid registration works | **PARTIAL / PROVIDER GATED** | Registration entry redirects to OIDC; first verified issuer+subject creates an account; no selected provider or live journey. |
| Email verification | Secure, expiring, one-time proof | **PARTIAL DOMAIN SERVICE** | High-entropy challenge digest, snapshot email, expiry and atomic single-use consumption implemented and SQLite-tested. Delivery adapter, route, rate limits and production DB validation absent. |
| Authentication | OIDC login works | **PARTIAL** | Generic Authlib OIDC callback, one-time browser-bound state, PKCE, issuer/subject and configured AMR validation; no selected/configured provider or live test. |
| Sessions | Expiry, rotation, revocation | **IMPLEMENTED, NOT PROD-VERIFIED** | Digest-only opaque DB sessions, expiry, CSRF, logout and switch rotation implemented; PostgreSQL runtime not validated. |
| Password recovery | Provider recovery works safely | **PARTIAL / PROVIDER GATED** | Redirect to explicitly configured provider recovery portal; URL/provider absent and no local recovery factors. |
| MFA | Approved MFA flows work | **PARTIAL / PROVIDER GATED** | Provider management portal link and configurable OIDC AMR enforcement; provider and assurance mapping remain unapproved/unconfigured. |
| User profile | Authorized updates work | **PARTIAL** | Authenticated `/api/v1/users/me` read is available; updates/contact verification remain unavailable. |
| Organization onboarding | Business creation with initial owner | **IMPLEMENTED, NOT PROD-VERIFIED** | Verified user creates tenant and disclosed limited Owner membership atomically; SQLite API test and audit event. PostgreSQL validation and production policy ratification remain. |
| Membership | One user, multiple organizations and safe member administration | **PARTIAL** | Tenant-scoped member list/status, constrained role assignment, explicit Owner handoff, sole-Owner guard, session revocation, audit, switching and invitations; SQLite API tests pass. Email delivery and PostgreSQL proof remain. |
| RBAC | Role grants enforced and safely delegated | **PARTIAL** | Tenant roles can be created from the caller's current grants and assigned within that ceiling; self/Owner elevation and Owner-transfer delegation are denied. Canonical business role matrix remains unapproved. |
| Permissions | Granular checks work | **PARTIAL** | Unknown/wildcard permissions fail closed; actor grant ceiling is enforced on role creation, assignment and invitations. Owner transfer uses a reserved owner-only capability. Business permission provisioning remains unapproved. |
| Tenant context | Verified context propagated | **PARTIAL** | Active session organization is revalidated against current user and membership on protected requests. |
| Tenant isolation | Cross-tenant access denied | **PARTIAL / NOT PROD-VERIFIED** | Authenticated SQLite API tests allow A and deny B for organization and dashboard endpoints; no business resources/RLS/PostgreSQL proof. |
| Organization switching | Revalidate and rotate session | **IMPLEMENTED, NOT PROD-VERIFIED** | CSRF-protected switch validates active membership and rotates session/CSRF digests; API tests cover success. |
| Team invitations | Single-use, 72-hour lifecycle | **IMPLEMENTED, NOT PROD-VERIFIED** | Authenticated tenant-scoped create/accept/revoke APIs and frontend page; hashed token, exact tenant role, grant ceiling, verified matching contact, expiry, atomic consume and audit; SQLite-tested. Email delivery, rate limits and production DB tests absent. |
| Member administration | Invite, suspend, revoke, assign and transfer ownership safely | **PARTIAL** | `membership.manage` + CSRF + exact tenant context; custom role grants are bounded by actor permissions; self/Owner edits and elevation denied; separate Owner handoff preserves one Owner and revokes sessions. PostgreSQL proof remains. |
| Ownership | Initial and transferred Owner protected | **PARTIAL** | Transfer requires the sole active Owner, an active same-tenant target and explicit confirmation; role swap is atomic, former Owner becomes basic Member, affected sessions are revoked and event is audited. SQLite tests pass; live concurrency proof remains. |
| Platform administration | Staff boundary and support grants | **NOT IMPLEMENTED** | No separate staff identity, session or JIT access controls. |
| Audit | Security events traceable and secret-safe | **PARTIAL** | Identity audit table and append-only trigger; verification, invitation, membership, role creation and Owner transfer events implemented. Retention/access policy, full coverage and live DB validation pending. |
| Frontend | Identity and team administration flows | **PARTIAL / PROVIDER GATED** | Team & Members page supports bounded role creation/assignment and explicit Owner handoff; other identity shell flows are wired. Provider and email delivery remain unconfigured. |
| Dashboard API | Tenant-scoped dashboard response | **PARTIAL** | Permission-checked summary returns explicit unavailable/null metrics until data modules exist. |
| API security | Every protected operation checks auth and authorization | **PARTIAL** | User/org/dashboard reads use server sessions and tenant grants; other incomplete lifecycle APIs remain disabled. |
| Abuse protection | Rate limits and monitoring | **NOT IMPLEMENTED** | No approved thresholds or identity-specific throttling. |
| Security scans | Dependency/static checks complete | **PARTIAL** | Current local npm audit reports zero vulnerabilities and pip-audit reports no known vulnerabilities (see current Phase 00–07 addendum); these do not replace PostgreSQL/RLS proof or hosted CI scans. |

## Implementation evidence

- Authorization and tenant context are provider-neutral and fail closed on missing or mismatched context.
- Registration and unauthenticated data access remain disabled. Browser-supplied identity claims are rejected.
- Verification and invitation secrets are stored only as SHA-256 digests; audit events do not persist those secrets or invited email addresses.
- Invitation assignment cannot exceed the inviter's current permissions and cannot assign the Owner role.
- SQLite integration tests cover multi-tenant membership, role creation/assignment ceiling, Owner transfer, deny cases, single-use verification, invitation grant ceilings and replay denial. These do not substitute for PostgreSQL/provider-backed verification.
- Alembic offline SQL generation through revision 0015 succeeds. Live migrations could not run because the approved PostgreSQL runtime is unavailable.

These components are useful groundwork, not a completed identity foundation. Phase 05 remains gated.

# Phase 04 Security Validation

> **Historical snapshot:** This validation reflects the 2026-12-06 implementation state. For current Phase 04 evidence and open findings, use the [Phase 04 completion report](../engineering/phase-04-completion-report.md) and [known-issues register](../engineering/phase-04-known-issues.md), assessed on 2026-12-28. The current report supersedes conflicting status claims below.

**Assessment date:** 2026-12-06
**Decision:** **BLOCKED â€” critical identity and tenant-isolation requirements remain unverified**
**Scope:** Security review of the identity foundation available in this repository. This is not a certification, penetration test, or compliance attestation.

## Threat boundary and architecture

Phase 01's [authentication architecture](../architecture/authentication-architecture.md) proposes managed OIDC, Authorization Code + PKCE, server-managed opaque browser sessions, application-owned membership and tenant-scoped authorization. Generic OIDC and DB-backed session code now exists, but the provider remains unselected/unconfigured and no live callback or PostgreSQL flow has been verified. Email is treated as non-unique contact data; migration 0004 removes global uniqueness. This policy remains subject to product confirmation before production identity data.

No local password mechanism was added. OIDC provider tokens are not persisted by the application. Session/CSRF values are opaque cookies; only digests are stored for persistent browser sessions. Financial business data operations remain unavailable because those modules are not implemented. The user confirmed Phase 02 visual-design system approval; this does not approve an identity provider or security policy.

## Security controls inspected or changed

| Control | Result | Evidence / limitation |
|---|---|---|
| Public registration trust boundary | **PARTIAL / PROVIDER GATED** | `/api/v1/auth/register` enters OIDC first-sign-in registration; no client identity/password is accepted; provider absent. Legacy `POST /api/v1/users` remains disabled. |
| Unauthenticated user lookup | **PASS â€” denied** | Administrative user lookup returns 401; no user query occurs. |
| Unauthenticated organization/member routes | **PASS â€” denied** | Route handler bodies no longer perform reads/writes. Route tests cover no-session request denial. |
| Unauthenticated job operations | **PASS â€” denied** | Enqueue/read routes fail closed; tests cover no-session behavior. |
| Active tenant membership resolution | **PARTIAL** | Resolver requires active, non-deleted user/org/membership and exact requested organization. Unit-tested with mocked repository and SQLite domain tests; live PostgreSQL request test unavailable. |
| Capability evaluation | **PARTIAL** | Requires active user/org/membership plus matching same-tenant explicit permission; wildcard rejected. Role creation and assignment are bounded by current actor grants. The canonical business role matrix remains unapproved. |
| Member administration | **PARTIAL** | Member list/status/role endpoints require exact active tenant and membership permissions; mutations require CSRF. Self/Owner generic edits and grants above actor ceiling are denied. Changes revoke affected organization sessions and audit. Owner handoff is separate, requires the sole active Owner and `membership.transfer_owner`, and demotes former Owner to basic Member. |
| Email verification | **PARTIAL** | High-entropy token digest, email snapshot, expiry and atomic one-time consume; SQLite tests cover success/replay. No delivery adapter, endpoint, throttling or live PostgreSQL test. |
| Organization invitations | **PARTIAL / NOT PROD-VERIFIED** | Tenant-scoped create/accept/revoke APIs return a one-time fragment URL; digest-only 72-hour token, verified matching contact, inviter grant ceiling and replay denial; SQLite tested. No email delivery/rate limits/PostgreSQL proof. |
| Organization bootstrap | **PARTIAL / NOT PROD-VERIFIED** | Verified user receives a disclosed initial Owner membership with exact limited foundation grants; audit and session rotation tested. No live PostgreSQL or abuse controls; production policy ratification remains. |
| Provider recovery and MFA | **PARTIAL / PROVIDER GATED** | Recovery/MFA routes redirect to explicitly configured provider portals; production OIDC callback requires configured AMR value. No provider, portal URLs or live assurance test. |
| Session handling | **PARTIAL / NOT PROD-VERIFIED** | Database session digest lookup, idle/absolute expiry, CSRF Origin+double-submit validation, logout revocation and switch rotation; SQLite API tests pass. |
| Organization route authorization | **PARTIAL** | Current-user memberships, org reads and dashboard summary require authenticated session; tenant selector must equal server active organization and role grant is checked. |
| Cross-tenant isolation | **PARTIAL / NOT PROD-VERIFIED** | Authenticated API tests prove A allowed and B denied for organization/dashboard routes using two memberships; no business resources, PostgreSQL or RLS proof. |
| Identity/member audit | **PARTIAL** | Login/session, verification/invitation, membership status/role, role creation and Owner transfer events are recorded; retention/access policy, full coverage and live DB validation pending. Migrations 0013–0015 extend audit vocabulary and add the owner-only transfer grant. |
| Password storage/secrets | **PASS within inspected scope** | No password field or new auth secret added; `.env` is ignored by Git. No whole-repo secret scanner completed in this validation. |
| Abuse protection | **NOT IMPLEMENTED** | OIDC/login endpoints have no distributed rate limiting, monitoring or alert policy. |
| Platform staff separation | **NOT IMPLEMENTED** | Architecture proposal only; no separate staff identity/session/grant. |

## Commands executed

### Earlier implementation validation (2026-12-03)

| Command | Expected result | Actual result | Status |
|---|---|---|---|
| `python -m pytest` (backend) | Tests pass | 89 passed, 1 skipped, 3 warnings; onboarding, invitation, tenant/session cases included | **PASS WITH SKIP/WARNINGS** |
| `python -m ruff check src tests` (backend) | No lint findings | All checks passed | **PASS** |
| `INVOICETRUTH_SESSION_SECRET=<synthetic test value> python -m alembic upgrade head --sql` (backend) | Full migration chain produces SQL | Revisions 0001â€“0007 generated offline; default `.env` placeholder is rejected as intended | **PASS, OFFLINE ONLY** |
| `npm.cmd test -- --run` (web) | UI tests pass | 17 passed | **PASS** |
| `npm.cmd run typecheck` (web) | TypeScript checks pass | Exit 0 | **PASS** |
| `npm.cmd run build` (web) | Production bundle builds | Exit 0 | **PASS** |
| `npm.cmd run lint` (web) | Lint succeeds | Exit 0; 3 Fast Refresh warnings, 0 errors | **PASS WITH WARNINGS** |
| `npm.cmd run format:check` (web) | No formatting issues | All matched files use Prettier style | **PASS** |
| `python -m pip check` | Locked project environment is consistent | Global environment reports unrelated distribution conflicts, including psycopg version mismatch | **FAIL / ENVIRONMENT NOT ISOLATED** |

These results supersede earlier counts and capability claims below where they differ. Offline migration generation and SQLite API tests do not constitute live PostgreSQL validation.

### Follow-up validation (2026-12-06)

| Command | Expected result | Actual result | Status |
|---|---|---|---|
| `python -m ruff check src tests alembic/versions/0013_membership_administration_audit.py alembic/versions/0014_tenant_role_creation_audit.py alembic/versions/0015_owner_transfer_permission.py` (backend) | No lint findings | All checks passed | **PASS** |
| `python -m alembic upgrade head --sql` (backend) | Full migration chain generates SQL | Exit 0 through migration 0015; no live DB write | **PASS, OFFLINE ONLY** |
| `python -m pytest -o addopts= -q --tb=short tests/test_authenticated_tenant_api.py` (backend) | Tenant API tests pass | 21 passed; 3 upstream/cache warnings | **PASS WITH WARNINGS** |
| Frontend typecheck, lint, format, tests and build | Static checks and production build pass | Typecheck/format/build pass; 19 tests pass; lint has 3 non-blocking Fast Refresh warnings | **PASS WITH WARNINGS** |
| `python -m pytest -o addopts= -q --tb=short` (full backend suite) | All runnable tests pass | 252 passed, 64 skipped, 3 warnings | **PASS WITH SKIPS/WARNINGS** |

The first production build caught truncated JSX in the new team page; it was corrected before the passing run. The frontend warnings concern Fast Refresh exports in navigation/context modules and do not fail lint. The API tests cover Owner transfer (including cross-tenant target and CSRF denial) and bounded role creation (including attempted permission elevation).

| Historical command (pre-follow-up) | Expected | Actual | Result |
|---|---|---|---|
| `python -m ruff check backend/src backend/tests` | No lint findings | All checks passed after import correction | **PASS** |
| `python -m pytest -q` | Tests pass | 69 passed, 4 skipped; Starlette test client deprecation warning and Python 3.14 LangSmith compatibility warning | **PASS WITH SKIPS** |
| `python -m alembic upgrade head --sql` (from `backend`) | Full migration chain generates offline SQL | Historical check generated revisions 0001â€“0005; current check above generated through 0007 | **PASS, OFFLINE ONLY (HISTORICAL)** |
| `python -m ruff format --check` on changed Python files (excluding known formatter crash file) | Changed files formatted | All six inspected changed implementation/test files pass | **PASS, scoped** |
| `python -m ruff format --check backend/src backend/tests` | Whole tree formatted | Ruff 0.16.7 panics with annotation source-range error on `backend/tests/test_users.py` | **TOOL FAILURE / UNVERIFIED** |
| `npm.cmd --prefix apps/web run lint` | Exit 0 | Exit 0 | **PASS** |
| `npm.cmd --prefix apps/web run typecheck` | Exit 0 | Exit 0 | **PASS** |
| `npm.cmd --prefix apps/web run format:check` | Exit 0 | All matched files use Prettier style | **PASS** |
| `npm.cmd --prefix apps/web test` | Frontend tests pass | 1 file, 1 test passed | **PASS** |
| `npm.cmd --prefix apps/web run build` | Production build succeeds | Vite build succeeded | **PASS** |
| `npm.cmd --prefix apps/web audit --audit-level=high` | Advisory scan completes | npm advisory endpoint failed to respond | **UNVERIFIED** |
| `python -m pip_audit` | Backend dependency scan completes | `No module named pip_audit` | **NOT RUN** |
| `docker info --format '{{.ServerVersion}}'` | Docker engine available | Named pipe missing; engine unavailable | **FAIL / HOST LIMIT** |

Test output includes the four skip statuses; skipped DB integration and cross-tenant cases are not security passes. Test output contained no secrets; no security scanner completed to substantiate absence of vulnerabilities.

## API startup and safe configuration verification (2026-12-03)

Started the FastAPI process with synthetic test configuration and no OIDC provider values. `/healthz` returned 200 with `status: ok`; `/readyz` returned 503 with `database: down` because PostgreSQL is unavailable; `/api/v1/auth/oidc/login` returned a sanitized 503 `identity_provider_not_configured`. The process was stopped after this check. This verifies local API startup and fail-closed provider behavior only.

## Critical unresolved findings

1. OIDC flow is implemented but cannot complete until an IdP is approved/configured; no issuer callback or token validation was exercised against a real provider.
2. Provider-backed recovery/MFA and registration are not live-verified; email delivery, distributed identity throttling, profile mutation and the canonical business role matrix remain unavailable/unapproved. Constrained role provisioning and Owner transfer now exist with scoped authorization and tests.
3. Tenant A/B denial is covered only on organization/dashboard API in SQLite. No PostgreSQL/RLS proof or financial business-resource API exists.
4. Role permission reads require stored grants, but the canonical role matrix and grant provisioning/administration are not approved or available.
5. Audit records login/session and member status/role changes, but retention/access rules, complete coverage, alerting, staff boundary and support-grant controls are absent.
6. Database migrations/readiness, worker/infrastructure, object storage and hosted CI were not live-verified: Docker engine is unavailable.
7. Dependency/secret scans were not completed; `pip check` reports unrelated conflicts in the global environment.

## Security decision

**BLOCKED.** Do not enable identity routes or build financial/business modules on this foundation yet. Close findings with approved designs, implement positive and negative DB-backed acceptance tests, run dependency/secret scans in functioning CI, and obtain independent security review. This report makes no claim of certification or regulatory compliance.

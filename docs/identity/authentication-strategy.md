# InvoiceTruth Authentication Strategy

**Document:** P04-001 / Authentication Strategy  
**Status:** Approved as logical strategy (provider selection deferred)  
**Date:** 2026-12-02  
**Approver:** Product Owner (Phase 3 foundation approval)

## Decision requested

Approve a provider-neutral strategy of managed OIDC authentication with server-managed opaque browser sessions, while deferring provider selection and implementation until governance, geography, deployment and security decisions are resolved. This strategy does not approve a vendor, credential method, policy threshold or production configuration.

## Current-state inventory (updated 2026-12-03)

| Area | Finding |
|---|---|
| Application/auth technology | FastAPI with Authlib OIDC client; provider-neutral configuration |
| Identity provider or local credential store | No provider selected/configured; no local password store |
| User/membership schema and migrations | User, organization, membership and role models; migrations through 0006 |
| Web sessions, tokens and secret store | Opaque DB session digests, CSRF digests, expiration, logout and rotation; no provider tokens persisted |
| Frontend routes/API authorization | Session probe, current-user/membership APIs, switch/logout, scoped org/dashboard reads integrated |
| Phase 01 | OIDC and opaque browser session are proposed in P01-016; provider is deliberately unselected |
| Phase 03 | BLOCKED; Docker/PostgreSQL/services/hosted CI/security evidence incomplete |
| Governance | Phase 02 design-system approval is user-confirmed; identity provider and other strategic gates remain open |

## Strategy decisions

| Topic | Proposed strategy | Approval still required |
|---|---|---|
| Identity provider | Managed OIDC provider behind an InvoiceTruth-owned identity boundary; no vendor named | Vendor, region, subprocessors, data processing, availability, contractual and exit review |
| Browser sign-in | OIDC Authorization Code + PKCE; validate issuer, audience, signature, state, nonce, exact redirect and expiry; reject replay | Approved provider configuration and callback deployment model |
| Application session | Random opaque ID, server-side revocable session; Secure, HttpOnly, host-only cookie where practical; SameSite and CSRF policy compatible with reviewed callback | Store technology, cookie domain/flags, CSRF profile and exact expiry policy |
| Browser tokens | No access/refresh tokens in browser storage or JavaScript; provider tokens stay server-side only if needed | Encryption/key management and token retention if a provider integration needs them |
| Refresh tokens | Not issued to browser. Provider-side refresh tokens, if needed by server, are encrypted, rotated, reuse-detected and revocable | Provider capabilities and client-specific policy |
| API/native clients | Not part of the approved initial scope. Future clients require short-lived, audience-restricted tokens and separate refresh review | Public API/client decision D-16 and client threat model |
| Passwords | No application-managed password database or parallel password fallback proposed | Any future password option needs separate ADR covering hashing, breach controls, reset and operations |
| Email verification | Provider-verified contact or short-lived, single-use purpose-bound challenge; generic responses and rate limits | Provider capability, accepted factors, delivery channel and abuse thresholds |
| Recovery | Provider-managed verified recovery; revoke sessions/tokens, notify existing verified contacts and audit high-risk recovery | Provider recovery assurance, exception policy and support escalation process |
| MFA | FR-ORG-05 requires MFA. Proposed organization-user MFA and mandatory staff MFA; step-up for high-impact actions | Acceptable factors, enrollment/grace/rollout, lost-factor recovery and step-up freshness |
| Abuse defense | Layered per-IP/account/contact/provider throttles, adaptive controls, monitoring and generic responses; avoid permanent lockout | Thresholds, challenge/CAPTCHA policy, alert owners and provider-side control mapping |
| Session lifetime | Idle and absolute expiry; P01-016 example values remain illustrative | Security/product approval of member and staff values and reauthentication rules |
| Revocation | Revoke server session on logout, recovery, account/member/organization suspension and privilege change; propagate deactivation in under 60 seconds per PRD | Store/event design and measurable revocation SLO validation |
| Audit | Append-only events for auth, session, identity, MFA, recovery and membership/privilege changes; never log secrets | Audit retention, access, alerting and tamper-resistance design |

## Authentication flow

1. The user starts sign-in at the InvoiceTruth application. The backend creates one-time state and nonce and initiates Authorization Code + PKCE with the configured issuer and exact callback URI.
2. The provider authenticates the user and returns a code. The backend validates state, exchanges the code server-side and validates issuer, audience, signature, nonce, expiry and verified-contact assertions as required.
3. The backend resolves `(issuer, subject)` to a stable internal user. It does not auto-link on matching email. If the user has multiple organizations, the application presents eligible memberships; selecting an organization is only a request to establish context.
4. The backend verifies account, organization and membership status, then creates a fresh opaque session. The session stores references and security state, not a long-lived authorization grant.
5. Each protected request revalidates session and authorization for the action/resource. Requested tenant IDs are selectors only. The server constructs TenantContext after membership and scope checks.
6. Logout/recovery/revocation invalidates server state; deleting the browser cookie alone is insufficient.

## Operational and security trade-offs

### Managed OIDC

This reduces the amount of credential and protocol machinery InvoiceTruth must operate, and can provide verification, MFA and recovery features. It introduces a critical external dependency and requires careful review of provider outage, data location, support access, configuration, key rotation, audit export, account migration and tenant binding. A provider compromise can affect many tenants, so provider administration must use named staff accounts, MFA, least privilege and audited changes.

### Server-side browser session

This supports prompt revocation and current membership checks without exposing bearer credentials to browser scripts. It requires a shared, protected session store, CSRF defenses, secure cookies, session rotation, expiry, and invalidation across application instances. A stolen session cookie remains a bearer secret until revoked or expired; use TLS, short policy-approved expiry and anomaly response.

### Application-managed credentials

This can reduce provider dependence but would make InvoiceTruth responsible for password storage and the entire credential lifecycle. No existing code or approved operational capability justifies that additional attack surface. Therefore it is not proposed for the initial strategy.

## Required provider and operational review

Before choosing a provider, document: supported geography and data residency; subprocessors and data-processing terms; sign-in/MFA/recovery capabilities; assurance evidence and its scope; availability and incident commitments; rate limits and abuse controls; audit export and retention; tenant/provider connection isolation; administrative MFA and role separation; key rotation and callback configuration; account export/deletion; migration/exit route; pricing; and behavior during provider outage or compromise. Review concrete claims against evidence; do not infer InvoiceTruth compliance or certification.

## Required decisions before implementation

1. Close P00-018 strategic and pilot gates, including deployment and residency decisions that constrain provider selection.
2. Approve logical identity architecture and ownership boundaries; select the provider only after due diligence.
3. Approve supported clients and sign-in methods, MFA factors/enrollment/recovery policy, abuse thresholds, session expiry and reauthentication policy.
4. Approve identity, organization, membership, role/capability, staff/support-access, audit and tenant-isolation schemas/policies.
5. Approve stack, session store, secret/key management, database role/RLS approach, environment contract and operational ownership.
6. Establish acceptance tests for invalid/replayed callbacks, account enumeration, session fixation/revocation, privilege changes, cross-tenant reads/writes and abuse limits before calling the foundation complete.

Until these conditions are met, implementation and provisioning remain blocked under the repository's governing readiness documents.

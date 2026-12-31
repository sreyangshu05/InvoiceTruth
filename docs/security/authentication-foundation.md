# InvoiceTruth Authentication Foundation

**Prompt:** P03-019 — Authentication Infrastructure Preparation  
**Status:** **Proposed preparation guidance — no authentication infrastructure implemented**

## 1. Strategy and approval status

Phase 01 recommends a managed OpenID Connect (OIDC) identity provider, Authorization Code with PKCE for interactive sign-in, and a server-managed opaque browser session in a `Secure`, `HttpOnly`, suitably `SameSite` cookie. Provider access/refresh tokens remain server-side; browser local storage is not the token store. The identity provider authenticates a person; InvoiceTruth owns organization membership and authorization.

This is a **proposed strategy**, not an approved provider or implementation. No OIDC vendor, client registration, secret manager, session store, password implementation, runtime, application, or authentication configuration is selected. [P00-018](../P00-018-Risk-Feasibility-Assessment.md) still prohibits coding and provisioning pending its six strategic decisions (`D-01`, `D-02`, `D-04`, `D-05`, `D-07`, and `D-16`) and two pilot validation gates. Therefore this prompt does not create authentication/authorization source structures, environment variables, provider clients, cookies, tokens, or secrets.

The authentication choice must not be silently treated as approved merely because Phase 01 calls it a recommendation. Any change to password/OTP/SSO, session architecture, MFA, public API clients or provider must be reviewed and recorded by Product, Architecture, Security, Privacy/Legal and Operations as applicable.

## 2. Boundaries and ownership

Keep identity proof, product accounts and tenant authorization distinct:

| Boundary | Ownership and responsibility |
|---|---|
| External identity provider | Verifies user authentication and performs its approved factor/recovery flows. Provider issuer, subject, verified contact and authentication result are validated server-side. No provider is selected. |
| Authentication module | Validates OIDC/challenge responses, establishes/revokes InvoiceTruth sessions, links external identities, applies login/recovery rate limits and emits security-safe authentication events. |
| User/account management | Owns stable InvoiceTruth user identity, verified contact lifecycle and identity links. Email is mutable contact information, not the primary identity key; do not auto-merge accounts by matching email text. |
| Organization/membership | Owns organizations, membership state, role/capability assignments, tenant status and entity/branch scope. Membership is re-resolved for protected operations. |
| Authorization/policy | Performs deny-by-default capability, resource, tenant/entity, field-visibility, business-state and separation-of-duties checks on every protected operation. |
| Session and token storage | Server-side store for opaque sessions/provider tokens; client receives only the approved opaque session cookie for browser use. Store must support rotation/revocation across application instances. |
| Platform operations identity | Separate staff IdP/session and privileged operational boundary; no default tenant-data access or hidden impersonation. Any support grant is explicit, time-bound, scoped and audited. |

Do not treat OIDC group/role claims, a verified email, URL tenant ID, client-supplied organization ID, hidden UI element or queue field as authorization. Resolve active organization membership and capabilities from trusted persisted state. See [Authorization Matrix](../architecture/authorization-matrix.md).

## 3. Session, cookie and token conventions

These are proposed controls from [Authentication Architecture](../architecture/authentication-architecture.md), not configured settings:

- Use Authorization Code + PKCE, one-time `state` and `nonce`, strict issuer/audience/redirect URI validation, replay protection, CSRF protection for state-changing requests, and generic safe errors.
- Exchange provider authorization codes on the server. Keep access/refresh tokens server-side; never serialize them to browser storage, HTML, URLs, logs, analytics or queue messages.
- Issue a random opaque, host-only session identifier in a `Secure`, `HttpOnly`, appropriate `SameSite` cookie, over HTTPS in production. Apply CSRF protection to cookie-authenticated state-changing requests.
- Rotate session identifiers on authentication, step-up/MFA completion, privilege change and organization switch. Invalidate server-side session state on logout, recovery, membership deactivation, role downgrade, organization suspension, suspected compromise and administrator-directed revocation.
- Recheck session validity, organization status, current membership, effective capability, entity/branch scope, resource state and field visibility for each protected operation. A session/JWT is not a durable authorization grant.
- Enforce both idle and absolute expiry. Phase 01's sample idle/absolute durations are explicitly **proposals**, not approved values; do not encode them until Security/Product approve policy by client/risk class.
- The architecture proposes revocation of a deactivated user's active sessions within the P00-012 60-second limit. Verify and test the actual shared revocation mechanism before claiming this behavior.
- If short-lived bearer tokens are approved for native/API clients, validate issuer, audience, expiry and narrow scopes; recheck current membership/authorization. They are not the browser default.
- Do not add a local password table, plaintext password storage, custom password reset, or parallel password fallback. If password credentials are separately approved, store only a vetted password hash using an approved algorithm/parameters and recovery design; never store or log plaintext passwords.

## 4. Organization and authorization handling

- Treat a tenant selector as a candidate only. Before establishing tenant context, verify authenticated actor, active membership, organization status and allowed entity/branch scope.
- On organization switch, revalidate membership and rotate the application session identifier; do not trust a stale tenant claim in a session or token.
- Resolve effective capabilities server-side and enforce at API/use-case, module, repository/database, object-storage, search, export and asynchronous-worker boundaries.
- Apply field-level masking before serialization, including collections, search, aggregates, exports, notifications and operation-status results.
- Platform operators use a separate staff identity/session and least-privilege role. Support access is denied by default; any approved grant must name tenant, purpose/ticket, actions, approver, expiry and audit record.
- Membership removal/deactivation differs from global account suspension. Preserve historical actor attribution and audit events rather than deleting identity history.
- Do not return distinct responses that reveal whether an unverified email or another tenant's account/resource exists.

These controls align with the proposed [Authorization Matrix](../architecture/authorization-matrix.md) and [Security Architecture](../architecture/security-architecture.md); neither constitutes an implemented authorization policy.

## 5. Configuration and secret requirements

No authentication-related environment variable names are approved. Do not create guessed OIDC/session settings or a provider `.env` template. After the identity, session store and runtime are approved, define a typed, role-specific configuration inventory that may cover:

- Approved issuer and client registration references, audience, exact callback/logout URLs and allowed origins.
- Client credential **secret references** or workload identity configuration; never raw client secrets in tracked files.
- Session-store endpoint/reference, session-signing/encryption key reference if required by the selected design, cookie name/flags, CSRF configuration and approved idle/absolute policy.
- Approved MFA/recovery provider and policy settings, rate limits, callback validation and replay protection.
- Production HTTPS/trusted proxy behavior and secure-cookie enforcement.
- Development/test identity issuer/client values and isolated test session/database resources.

The exact names, requiredness, types, allowed URLs, defaults and rotation cadence must be approved and validated at startup. The configuration loader must reject missing, malformed, contradictory or unknown values, fail non-zero with a sanitized key-level error, and never print a configuration object or secret.

Store secrets in an approved secret manager/KMS or short-lived workload identity; keep access token/refresh token data server-side with least privilege, encryption and rotation/revocation support. Do not put credentials in source, environment templates, browser bundles, cookies beyond the opaque session identifier, CLI arguments, logs, telemetry, source maps or test artifacts. See [Secrets Management](./secrets-management.md) and [Environment Configuration](../engineering/environment-configuration.md).

## 6. Identity-provider integration requirements

Before creating a real provider integration:

1. Approve geography, deployment/residency and identity vendor/federation, privacy terms, MFA capabilities and support model.
2. Register only exact HTTPS redirect/logout URIs and approved origins; no wildcard production redirects.
3. Validate issuer, audience, signature/key rotation, authorized party as applicable, `state`, `nonce`, expiry, verified-contact claims and replay behavior.
4. Bind external identity by `(issuer, subject)` to a stable internal user ID. Never auto-link based only on equal email addresses; linking requires recent authentication and proof of control of both identities.
5. Apply provider rate limits, timeout/error handling, generic account-enumeration-safe UX and secure callback logging.
6. Define provider outage behavior without bypassing authentication or returning a success-shaped session.
7. Test signing-key rotation, revoked/expired sessions, provider outage, callback replay, redirect mismatch and account recovery.
8. Use a test tenant/provider app and synthetic identities for development/CI; never use production users or credentials.

If OTP or a local password-based flow is later approved, document its factor strength, expiry, attempt throttling, delivery provider/data processing, recovery, replay protection, account enumeration behavior, audit and session revocation separately. The current Phase 01 source mentions verified email/phone OTP or OIDC but does not choose the provider or authorize bespoke password infrastructure.

## 7. Authentication and authorization test requirements

After implementation is authorized, include isolated automated tests for:

- OIDC happy path and rejects for bad signature/issuer/audience, missing or reused `state`/`nonce`, expired/replayed callback, invalid redirect and unverified contact.
- Session cookie flags (`Secure`, `HttpOnly`, `SameSite`, host-only where practical), CSRF defenses, fixation prevention, rotation after login/MFA/privilege/tenant switch, idle and absolute expiry.
- Token handling: no access/refresh token in browser storage, HTML, response body, logs, traces, URLs or browser analytics; provider refresh rotation/reuse detection where supported.
- Logout/recovery/membership removal/role downgrade/org suspension/session admin revocation, with deactivation revocation meeting the 60-second target if approved.
- Account-linking attacks, email changes, duplicate registration/slug races, generic account-enumeration behavior and rate limiting.
- MFA enrollment/step-up/recovery, single-use recovery codes and no privilege downgrade through recovery, where approved.
- Tenant A/B ID substitution on reads, writes, search, aggregates, exports and async status; entity/branch scope; role/capability changes and revoked membership.
- Receiver field masking before serialization, Auditor read-only/time-bound access, platform staff separation and support-grant expiry/scope.
- Missing trusted tenant context and RLS/repository denial using the production-like runtime role once the database exists.
- Configuration failures for missing/malformed issuer/client/redirect/session settings; synthetic secret sentinels must not appear in startup errors or logs.

Use synthetic identities and a test IdP/local fixture approved for integration tests. Mocks may test module boundaries but do not replace OIDC protocol validation, cookie behavior, tenant authorization or session revocation tests.

No auth tests are currently possible: there is no app, test runner, provider registration, session store or approved test identity.

## 8. Current repository and acceptance status

| Requirement | Status |
|---|---|
| Authentication strategy identified | **Proposed:** managed OIDC + server-side opaque browser session; no vendor selected or approved. |
| Authentication/authorization module boundaries | **Documented as proposals** in this document and Phase 01 architecture. |
| Environment variables/provider integration | **Not configured** — no approved identity provider, runtime, app or variable inventory. |
| Secure sessions/cookies/token handling | **Documented requirements only** — no application or session store. |
| Authentication testing requirements | **Documented** — no tests or identity test environment exist. |
| Source structures and provider configuration | **Not created** — coding/provisioning hold remains active. |
| Startup, cookie, OIDC, authorization or revocation tests | **Not run** — no executable application. |

The acceptance criterion “authentication infrastructure is prepared” is **not met as an implementation**. This document prepares the design/review requirements only; it does not introduce an unapproved authentication strategy.

## 9. Conditions to proceed

1. Close and record the P00-018 strategic decisions and pilot validation gates.
2. Approve the application stack/runtime and OIDC provider/federation, MFA/recovery policy, supported clients and identity data-processing terms.
3. Approve session-store, cookie, CSRF, session lifetime/rotation/revocation and secret-manager designs.
4. Ratify user/account/membership/role ownership and authorization contracts, including tenant/entity field masking and platform staff boundary.
5. Define startup configuration schema and isolated identity test environment; then implement authentication/authorization foundations and run the test matrix.

## Related documents

- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Security Architecture](../architecture/security-architecture.md)
- [Secrets Management](./secrets-management.md)
- [Environment Configuration](../engineering/environment-configuration.md)
- [Backend Foundation](../engineering/backend-foundation.md)
- [Shared Contracts](../engineering/shared-contracts.md)
- [Testing Strategy](../engineering/testing-strategy.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)

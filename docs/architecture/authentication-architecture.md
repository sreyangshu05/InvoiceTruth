# InvoiceTruth Authentication Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-016 - Authentication & Authorization Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

Use a managed OpenID Connect (OIDC) identity provider behind the Authentication module. Use Authorization Code with PKCE for interactive sign-in, and a server-managed opaque session in a `Secure`, `HttpOnly`, appropriately `SameSite` cookie for the browser application. Keep provider access/refresh tokens server-side; do not persist bearer or refresh tokens in browser local storage.

The identity provider proves who the user is. InvoiceTruth's User Management and Organization modules own product users, memberships, roles and tenant status. Never treat an OIDC role/group claim, email address, URL tenant ID, or client-supplied organization ID as authorization.

No identity-provider vendor or password-storage implementation is selected in this document. P00-012 permits verified email/phone OTP or SSO (Google/Microsoft) for organization registration.

## 2. Identity and account model

- **User:** Stable InvoiceTruth user ID with lifecycle state, profile and verified contact points. A person can have memberships in multiple organizations.
- **External identity:** `(issuer, subject)` from the validated OIDC provider, linked to the stable user ID. Email is mutable contact data, not the primary identity key. Do not silently merge accounts because email strings match.
- **Membership:** A tenant-scoped relationship between user and organization, with active/pending/suspended/removed status, assigned role/capabilities and optional entity/branch scope.
- **Session:** Server-side authenticated context associated with an identity and current membership selection. It contains no authoritative permission decisions that cannot be revalidated.
- **Organization owner:** First eligible creator of a new organization becomes its initial Owner only after successful verification and atomic provisioning. Provision tenant, initial membership, intake address and audit event as one recoverable operation; duplicate email/slug races must not create partial organizations.

An organization context is selected after sign-in. The server verifies current membership and organization status before creating a tenant context. Switching organizations revalidates membership and rotates the application session identifier.

## 3. Registration, login, and verification

### Registration

1. Begin through a rate-limited registration flow using verified email/phone OTP or an approved OIDC provider.
2. Validate OTP/provider issuer, audience, state, nonce, redirect URI and verified-contact claim. Do not expose whether an unverified email already has an account.
3. Collect the minimum user and organization data. Reserve the organization slug with a uniqueness constraint.
4. Create the organization, initial Owner membership, verified identity link and required audit records atomically or through an idempotent provisioning workflow that clearly reports failure and cleans up incomplete state.
5. Apply the P00-012 target of tenant provisioning within five seconds; an incomplete downstream step must not return success as if the tenant were usable.

### Login and identity linking

- OIDC Authorization Code + PKCE, one-time `state` and `nonce`, strict issuer/audience/redirect validation, replay protection, and CSRF protection for state-changing requests.
- Require verified email from the provider before linking an email identity. Linking a second provider requires the user to reauthenticate and prove control of both identities; never auto-link solely on matching email.
- Reject invalid, expired or replayed callbacks and fail closed when identity validation is unavailable. Use generic user-facing errors to reduce account enumeration.
- If an email/phone OTP option is enabled, use provider-generated short-lived, single-use codes with attempt limits, expiry and rate limiting. Do not implement custom password storage as a parallel fallback without a separately reviewed design.

### Email verification

Email/phone verification is an identity-provider assertion or a completed one-time challenge. A pending contact cannot receive password recovery or change account authority. Changing a verified contact requires recent reauthentication, proof of the new contact and a security notification to the old contact when available.

## 4. Browser sessions and token-based access

| Option | Benefits | Risks/costs | Decision |
|---|---|---|---|
| Server-managed session cookie | Immediate server-side revocation; current membership/capability lookup; tokens not exposed to browser scripts; suitable for the single web application | Requires session storage, CSRF defenses, secure cookie configuration and reliable invalidation across app instances | **Use for interactive browser sessions.** |
| Browser-held bearer access/refresh tokens | Stateless access-token validation and natural fit for some native/API clients | XSS token theft, stale role/tenant claims, refresh-token protection and revocation complexity | **Do not use as the browser default.** Do not store long-lived tokens in local storage. |
| Short-lived bearer access token | Fits mobile, approved API clients and service-to-service calls | Requires strict issuer/audience/scope validation and short lifetime; role or tenant claims can become stale | Use only for clients that require it, with narrow audience/scopes and current membership authorization at the service. |

For browser login, the OIDC callback exchanges provider tokens on the server and establishes a random, opaque session ID. Rotate the ID on authentication, step-up/MFA completion, privilege change and organization switch. Cookies are host-only where practical, `Secure`, `HttpOnly`, and use `SameSite=Lax` or stricter where the OIDC callback flow permits. State-changing endpoints require CSRF protection; logout invalidates server state and clears the cookie.

Do not treat an application session or a JWT as a durable authorization grant. Before each protected operation, recheck session validity, organization status, membership status, effective capability, resource scope and relevant policy state.

### Expiration and rotation

- Enforce both idle and absolute session expiry; activity may extend only the idle deadline, never the absolute deadline.
- Proposed initial policy for security review (not a P00-approved value): normal member sessions expire after 30 minutes idle or 12 hours absolute; privileged staff sessions use a shorter 15-minute idle and 8-hour absolute ceiling. Make policy configurable by client/risk class and revise after security review.
- Require step-up MFA/recent authentication for high-impact actions such as role grants, financial approvals, sensitive exports, integration credential changes and support access.
- Rotate session IDs after sign-in and privilege/context changes; revoke sessions on logout, account recovery, membership deactivation, role downgrade, organization suspension, suspected compromise and administrator-directed revocation.
- Revoke a deactivated user's active sessions within the P00-012 limit of **60 seconds**. Use shared revocation state/event propagation; do not rely solely on browser cookie deletion.

### Refresh tokens

Browser refresh tokens remain server-side and are provider-managed. Where OAuth refresh tokens are issued, require rotation on use, secure storage, reuse detection and revocation of the affected token family. Do not issue a long-lived refresh token to browser JavaScript. For native/API clients, use the provider's recommended protected storage and least-privilege scopes. Service identities use short-lived workload credentials rather than copied user refresh tokens.

## 5. MFA, recovery, suspension, and revocation

- Enforce MFA as required by P00-012 `FR-ORG-05`; the proposed V1 baseline is enrollment for all interactive organization users, with no sensitive action available before enrollment. Require step-up MFA for privileged role changes, platform staff, sensitive exports and approvals. Because the PRD does not specify rollout/grace behavior or acceptable factors, record those as explicit security-policy settings rather than silently bypassing MFA.
- Prefer phishing-resistant factors for platform operators and administrators where supported. Recovery codes are single-use, securely generated and shown only once; recovery must not downgrade MFA silently.
- Password reset, if enabled by the selected provider, is initiated and completed by that provider. InvoiceTruth never emails an existing password or accepts a support operator's identity assertion as recovery proof.
- Account recovery requires control of an already verified factor or the provider's independently verified recovery process. High-risk recovery revokes sessions and refresh tokens, notifies existing verified contacts, and creates an audit/security event.
- Deactivating a membership blocks that user's access to that organization without deleting user identity, documents, approvals or attribution. Organization membership removal is distinct from global account suspension.
- Global account suspension is reserved for provider/security action or authorized platform operations. Organization suspension blocks all memberships in that organization. Both fail closed and retain history.
- Prevent deactivation/removal of the last active Owner (and the last required organization administrator if that role is configured); use an explicit ownership-transfer flow.

## 6. Invitations and constrained links

P00-012 `FR-ORG-04` defines single-use email/SMS invitation tokens that expire after **72 hours**. Bind each invitation to tenant, recipient contact, exact role/capabilities, optional entity/branch scope, inviter, expiry and state. Store only a token hash; compare safely, enforce single use atomically, and prevent token leakage in logs/referrers. Acceptance requires authentication and verification of the invited contact; the invitee receives exactly the granted scope. Resend invalidates the prior token and preserves an audit event.

Optional warehouse/store capture links are narrowly scoped, branch-bound, time-limited, revocable and restricted to capture-only actions. They do not create a general member session or expose finance data. Do not infer a supplier/customer portal from this flow; external access scope remains governed by PRD decision `D-13`.

## 7. Administrative identity boundaries

Organization administration is a tenant capability managed by User Management, not a global identity-provider administrator role. Tenant administrators cannot read financial data or approve financial actions unless separately granted those capabilities.

Platform operators use a separate staff identity provider and separate sessions, mandatory MFA, named accounts and least-privilege operational roles. Platform administration can manage service health, feature gates and quotas but grants no default tenant-data access. Tenant support access is denied by default; when necessary it requires an approved, reason/ticket-bound, time-limited and tenant-scoped support grant, preferably read-only. No hidden impersonation or standing cross-tenant access. Record access in separate platform audit and, where tenant data is accessed, tenant audit.

## 8. Authentication audit events

Append an immutable event for successful/failed authentication at appropriate security-safe granularity, identity linking/unlinking, registration, verification, session creation/rotation/revocation/expiry, MFA enrollment/removal/recovery, invitation creation/resend/accept/reject/expiry, account/member suspension/reactivation, recovery, step-up result, and administrative/support grant lifecycle.

Include actor/subject, tenant where known, event type/result, timestamp, source/correlation, provider issuer (not tokens), reason and relevant policy/session reference. Never log passwords, OTPs, raw invitation tokens, access/refresh tokens, full document content or recovery codes. Protect logs from unauthorized modification and avoid account-enumeration response differences.

## 9. Related documents

- [Authorization Matrix](./authorization-matrix.md)
- [Role and Permission Model](./role-permission-model.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

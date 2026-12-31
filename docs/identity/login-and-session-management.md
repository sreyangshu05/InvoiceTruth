# InvoiceTruth Login & Session Management

**Prompt:** P04-005 â€” Secure Login & Authentication Session Management  
**Status:** Generic OIDC/session implementation exists; provider selection and production validation remain blocked  
**Date:** 2026-12-03

## Scope and current implementation status

This document records the implemented generic OIDC and server-session behavior plus remaining contract gaps. Authlib authorization-code/PKCE routes, browser-bound one-time transactions, opaque DB sessions, CSRF protection, logout and organization-switch rotation now exist. Automated SQLite API tests cover session and tenant paths. No provider is selected/configured, so sign-in is not operable and protocol behavior has not been tested against a real issuer. Phase 03 remains **BLOCKED**; no production readiness is implied.

The Phase 01 authentication architecture recommends managed OIDC with Authorization Code + PKCE and a server-managed opaque browser session cookie, but selects no provider or session-store technology. The 30-minute/12-hour member and 15-minute/8-hour privileged idle/absolute durations listed there are examples for review, not approved policy. The user confirmed Phase 02 visual design approval; that does not select an identity vendor or production security policy. No bearer-token architecture is approved for browser use.

## Authentication boundaries

- The identity provider proves a personâ€™s identity. InvoiceTruth resolves the validated external identity `(issuer, subject)` to its stable internal user record.
- Email is mutable contact data, not a user identifier or authorization grant. Do not auto-link accounts because email strings match.
- User/account status, verified-contact state, MFA status, organization state and membership are separate checks.
- A valid login does not automatically grant access to any organization. Resolve current active memberships and require the user to select only an eligible organization when needed.
- The client-supplied organization ID/slug is only a selector. Revalidate membership, tenant status, capability and scope server-side before establishing tenant context and on every protected operation.
- Do not trust provider role/group claims as InvoiceTruth roles. Do not grant Owner/admin from login input or infer privileges from first login.

## Proposed browser login flow

1. **Entry:** The user opens the proposed `/login` route. The route is not an approved implementation contract. Display only authentication methods that are later approved and configured.
2. **Start:** The backend creates one-time `state` and `nonce`, uses PKCE, and redirects to an exact registered provider authorization endpoint. Validate any return path as same-origin and non-sensitive; never accept an arbitrary redirect.
3. **Provider authentication:** The user authenticates at the selected provider. InvoiceTruth does not collect the providerâ€™s password. No application-managed password fallback is proposed.
4. **Callback validation:** The backend validates state, nonce, issuer, audience, signature/key, expiry, exact redirect configuration and replay status. Exchange the authorization code server-side. Fail closed on malformed callbacks, unavailable required validation or provider failure.
5. **Identity resolution:** Resolve only by a validated external identity link. Do not silently create or link a user from an email match. Use generic public responses for unknown, duplicate, suspended or otherwise ineligible identities so login cannot be used to enumerate accounts.
6. **Account/contact policy:** Check global account status and applicable verification policy from trusted state. Handling of suspended, closed or unverified users follows an approved policy; no client claim may override it. Do not create an active session for a blocked account.
7. **MFA:** Evaluate the approved MFA requirement before issuing a full session or resuming a protected action. FR-ORG-05 requires MFA for user management, but exact factor, enrollment, grace and recovery policy remains unresolved. Never bypass a required MFA check because a provider claim or UI says it is complete; validate assurance from the selected provider or approved factor flow.
8. **Session establishment:** After authentication and required MFA, generate a fresh unpredictable opaque session identifier and persist server-side session state. Never reuse a pre-authentication/session identifier; rotate at authentication to prevent fixation.
9. **Organization resolution:** Resolve current eligible memberships. With no membership, offer only approved onboarding/invitation guidance. With one, establish context only after the server checks it. With multiple, show only eligible choices. Switching organization revalidates membership and rotates the session ID.
10. **Completion:** Return a generic, safe success and send the browser only the opaque session cookie. Provider access/refresh tokens remain server-side only if the approved implementation needs them; never expose them to browser JavaScript, local storage, URLs or analytics.

## Session architecture and cookie controls

The proposed browser session is stateful and revocable. The session record should reference the stable user, authentication time/assurance, lifecycle/authorization version as required, creation/last-activity times, idle expiry, absolute expiry, and revocation state. It must not act as a durable authorization grant: validate user/account status, organization state, current membership, capabilities and resource scope for protected requests.

Candidate cookie controls, to be confirmed against the deployed architecture:

- `Secure` in production and HTTPS-only transport.
- `HttpOnly` so browser scripts cannot read the session credential.
- Host-only cookie where practical; narrow path and domain scope.
- `SameSite=Lax` or stricter if compatible with the reviewed OIDC callback. Do not weaken CSRF protection solely to make a callback work.
- Opaque random value only; no user ID, role, tenant, provider token or authorization decision encoded in a client-readable value.
- No session credential in response JSON, HTML, URLs, client logs, analytics or browser storage.

Cookie name, domain/path, key/session storage, exact flags by environment, proxy/TLS trust, idle/absolute lifetime, renewal semantics and revocation propagation are not approved. Configure them only after the session store and deployment model are selected.

For cookie-authenticated state-changing requests, require an approved CSRF defense (such as a synchronizer token) and validate Origin/Referer where appropriate. SameSite is defense in depth, not the only CSRF control. Apply an appropriate content-security policy and XSS defenses because script execution can still act through an HttpOnly session.

## Expiration, renewal and revocation

- Enforce both idle and absolute expiry. Activity may extend only an approved idle window and never the absolute limit.
- Exact values are unresolved. P01-016â€™s sample durations are not defaults to copy into code.
- Renewal must not silently extend an absolute lifetime or preserve privileges after account, role, membership or organization state changes.
- Rotate session IDs after sign-in, MFA/step-up, organization switch and privilege changes. Revoke sessions on logout, recovery, user suspension/closure, membership revocation where applicable, role downgrade, organization suspension, suspected compromise and authorized administrator revocation.
- PRD FR-ORG-05 says deactivated usersâ€™ active sessions terminate within 60 seconds. The implementation must provide shared invalidation/version checks across instances and demonstrate this target in a test before claiming it.
- A stale cookie is not proof of a valid session. Missing, expired, malformed, unknown or revoked session state fails closed.

If the selected IdP issues provider access/refresh tokens and the application needs them, keep them server-side with least privilege, encryption and explicit retention. For refresh tokens, require rotation, reuse detection and family revocation when supported. Do not issue browser-held refresh tokens. Logout from InvoiceTruth does not automatically mean IdP single logout; decide and document that behavior with the provider without leaving the application session valid.

## Logout and logout-all-sessions

### Current session logout

Use an authenticated, CSRF-protected state-changing operation. Revoke the server-side session first, then expire the browser cookie with matching attributes. A repeated logout should be safe and idempotent. Clear protected client state and never log the cookie value. If provider logout is supported and approved, redirect only to a strict allowlisted endpoint; local session revocation must not depend on provider availability.

### All sessions

If the session architecture supports enumeration/revocation, provide a user-authorized logout-all-sessions action that revokes every application session for that internal user, including other devices, and rotates/revokes relevant session version state. Require recent authentication/MFA if the approved risk policy says so. Notify the user where approved. Provider sessions are separate and may require a provider-specific logout/revocation path.

Organization membership deactivation and global logout-all have different scopes. Deactivating membership in Organization A must deny A access within the approved revocation interval without revoking the user's unrelated Organization B membership. If sessions are user-global, authorization must still re-resolve membership on every protected request; a session's selected organization cannot preserve removed access.

## Abuse protection and safe failures

Protect login start, callback, credential/factor attempts and logout-all with layered, configurable controls. Candidate signals include source network, provider, account/contact identifier and operation cost. Use provider protections, bounded attempts, backoff/temporary throttling, anomaly monitoring and alerting. Avoid permanent attacker-triggered lockout. Thresholds, bot controls, CAPTCHA use and alert response are not approved policy values.

Use a generic authentication failure shape for invalid credentials/identity, unknown account, disabled account and unverified account where disclosure could expose status. Do not claim credentials are invalid when the actual provider is unavailable; provide safe retry guidance without provider response details. Do not distinguish existing accounts in registration-linked login messages. Return safe `401`/`429`/`503` semantics only after the API error contract is approved.

Never log passwords, OTP/MFA codes, OIDC authorization codes, state/nonce values, session cookies/IDs, access/refresh tokens, recovery secrets or full callback URLs. Record safe event categories and correlation IDs only.

## Audit events

Record login success/failure category, callback validation failure category, MFA/step-up result, session created/rotated/renewed/expired/revoked, logout, logout-all, blocked account attempt and provider availability failure at an appropriate safe granularity. Include actor/user reference when known, event time, outcome, provider issuer identifier, safe reason, correlation and session reference that cannot be used as a credential. Do not log authentication secrets, full contact values unless required and protected, or raw provider payloads. Define retention, integrity and access controls before implementation.

## UI states (design only)

The proposed interface should include:

- Sign-in method selection limited to approved methods and an external provider handoff.
- Pending/loading state without double submission.
- Generic authentication failure and throttling state; safe retry/help path on provider outage.
- MFA/step-up state where required, with recovery according to approved policy.
- Disabled/suspended/unverified account handling that does not leak account state to unauthenticated parties.
- Session expiry state that clears protected client data and requires a fresh authorization check.
- Logout and logout-all confirmation/result.
- Organization resolution after authentication, limited to server-authorized memberships.

The frontend now wires sign-in redirect, session probe, logout, organization switching and dashboard summary. Registration, MFA, recovery, profile editing and a live provider-backed browser journey remain unavailable.

## Required automated test matrix after approval

The proposed cases below are not all verified. Current automated evidence is summarized in the Phase 04 completion report and consists of SQLite-backed API/domain tests; real-provider and PostgreSQL acceptance remains outstanding.

### Authentication and session positives

- Valid provider flow with correct issuer/audience/signature/state/nonce creates one authenticated session after required MFA.
- Session cookie has approved flags; session ID is fresh and differs from any pre-authentication ID.
- A protected request succeeds only when the current session, account, organization and membership are valid.
- Logout revokes the server session and clears the cookie; replayed cookie is denied.
- Logout-all revokes every application session for that user where supported.

### Negative and abuse cases

- Invalid/replayed callback, bad signature/issuer/audience/nonce/state, expired code or redirect mismatch creates no session.
- Provider outage fails closed; no local bypass or success-shaped session is created.
- Unknown identity, invalid credentials, disabled/closed account and policy-blocked unverified account do not leak account existence/status.
- Missing, expired, malformed, revoked or fixation-attempt session is rejected.
- Missing/invalid CSRF token on state-changing cookie-authenticated requests is rejected.
- Session rotation occurs on login, MFA/step-up, organization switch and privilege change; old identifier stops working.
- Idle expiry and absolute expiry are enforced independently; renewal never exceeds absolute expiry.
- Membership removal/role downgrade/organization suspension invalidates access within approved bounds; cross-tenant selection never grants another membership.
- Organization A administrator cannot access Organization B by changing path/header/body/session selection.
- Login and factor abuse thresholds throttle attacks without permanent victim lockout.
- Log/trace/error/browser-storage secret-sentinel scan finds no credentials, callback secrets, session ID or tokens.
- Logout-all from one authorized account cannot revoke another user's sessions; membership-only deactivation does not silently alter unrelated tenant membership.

## Approval and implementation prerequisites

1. Close P00-018 strategic and pilot gates; approve Phase 03 foundation and an executable stack.
2. Select and assess the identity provider and supported authentication methods; approve provider configuration, region, MFA and recovery policy.
3. Approve the session store, cookie/CSRF profile, idle/absolute lifetimes, renewal, logout-all and revocation propagation design.
4. Approve login route/API contracts and safe error mapping; define unverified/disabled account behavior.
5. Implement on the approved application foundation and execute protocol, session-fixation, CSRF, revocation, rate-limit and cross-tenant negative tests using isolated synthetic identities.

## Related documents

- [Identity Architecture](./identity-architecture.md)
- [Authentication Strategy](./authentication-strategy.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Authentication Foundation](../security/authentication-foundation.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Authentication Flows](../design/authentication-flows.md)
- [Authentication Screens](../design/authentication-screens.md)
- [API Conventions](../api/api-conventions.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [Phase 03 Validation Results](../engineering/phase-03-validation-results.md)

# InvoiceTruth Authentication Flows

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-018 - Authentication & Account Screens  
**Status:** Proposed flows; provider and MFA policy decisions remain open  
**Date:** 2026-12-01

## 1. Flow boundaries

These are user-facing flows over the server-managed identity/session design in [Authentication Architecture](../architecture/authentication-architecture.md). The selected identity provider owns credential proof; InvoiceTruth resolves verified identity, organization membership, role/capabilities and session status. A browser route, email address, invitation, or provider group claim is not authorization by itself.

The `/register` route is a candidate only; open self-service registration is not approved by the existing route inventory. `/login`, `/verify`, `/recover`, `/recover/confirm` and `/invite/:inviteCode` are proposed application routes. MFA challenges and session-expiry states may be inline/system boundaries rather than separate URL routes.

## 2. Shared flow rules

1. Show neutral loading until session, identity and membership state are resolved; never flash prior tenant data.
2. Keep user-facing responses generic whenever a different result would disclose account or tenant existence.
3. Use server-validated, expiring, single-use proofs for verification, recovery and invitation acceptance.
4. Require the current MFA policy before granting a session or resuming a protected action. PRD-required roles cannot bypass MFA; all-user enrollment remains a policy decision.
5. On recovery, suspension, membership revocation or session expiry, revoke or invalidate affected sessions as defined by policy and clear protected browser state.
6. Route to organization setup, authorized workspace selection or the intended workspace only after successful identity and membership checks.
7. Never automatically repeat a consequential action after reauthentication. Refresh authoritative status first.

## 3. Primary flows

### AF-01 — Registration and first organization

**Entry:** Public site registration CTA only if self-service registration is approved; otherwise a valid invitation or an approved request-access path.

1. User chooses an enabled provider/verified-contact method and submits minimum identity information.
2. System applies rate limits and provider validation; response does not confirm whether the contact already belongs to an account.
3. User completes OTP/contact verification or OIDC callback. Invalid, expired or replayed proof returns to a safe retry/recovery state.
4. If the identity already resolves to a user, route to sign-in or workspace resolution; never auto-link identities just because email strings match.
5. If new, require MFA when current policy applies, then create the account and organization setup workflow.
6. User enters required organization profile and chooses the approved base currency; optional member invitation follows permission/role limits.
7. Organization, first Owner membership and required audit/provisioning records complete atomically or through an idempotent recoverable workflow.
8. Success opens the setup-complete state only when the organization is usable. If provisioning fails, state clearly that setup did not complete and offer safe retry; do not issue a success-shaped workspace.

**Recovery:** Provider outage, duplicate slug/contact, expired challenge or partial provisioning preserves only safe form data and routes to retry/sign-in/help. No tenant is left apparently active after failed provisioning.

**Availability gate:** If open registration is not approved, do not expose this flow to anonymous public users.

### AF-02 — Sign-in and membership resolution

1. User opens `/login`, chooses an approved SSO or local method (local password only if selected), and submits.
2. Provider verifies the identity; OIDC callback validates issuer, audience, redirect, state, nonce and replay protection server-side.
3. System resolves the stable user identity and current session. Failure uses a generic credential/account response; provider/network failures offer retry.
4. If MFA is required for the account or action, user completes the approved factor before protected access.
5. Server checks user/account status, organization status and active memberships.
6. No usable membership routes to permitted onboarding/invitation guidance; one membership enters its authorized workspace; multiple memberships show only eligible workspaces.
7. Session is server-managed; rotate its identifier after authentication and context changes. Do not store provider tokens in browser local storage.

**Recovery:** Return path is validated, same-origin and non-sensitive. After sign-in, reauthorize it; otherwise use the safe workspace resolver. Never blindly replay the form action that led to sign-in.

### AF-03 — Contact verification

1. User arrives from registration, an invitation or a required verification checkpoint.
2. Show the masked destination only after server validation and present the correct provider challenge.
3. User enters/pastes the one-time code or completes the provider assertion.
4. Valid, unexpired, unused proof marks the contact verified; route to the appropriate next step.
5. Invalid proof gives a generic field-level error; expiry offers a rate-limited resend. Replayed proofs are rejected.

**Recovery:** Changing the verified destination requires recent authentication and proof of control of the new contact. Notify the old contact when supported. Verification never grants organization permissions by itself.

### AF-04 — Forgot password and reset

**Precondition:** Local-password login and provider reset flow are enabled. Otherwise the application redirects to the provider's own recovery UX and does not collect a password.

1. User selects “Forgot password?” and submits an email/phone at `/recover`.
2. System responds identically whether an account is found, unknown, suspended or not resettable; rate limits and provider status still have safe messaging.
3. Provider issues a one-time reset proof through a verified channel.
4. User opens `/recover/confirm` or the provider's recovery page; system validates proof before displaying credential fields.
5. User enters and confirms a new password against the selected provider's published policy.
6. Provider updates credentials; system revokes affected sessions/tokens and records a security event; verified contacts are notified when supported.
7. Show confirmation only after authoritative completion; user signs in again and resolves current memberships.

**Failure/recovery:** Invalid/expired/reused proof restarts recovery; provider failure says the reset was not confirmed and offers retry. Never reveal account existence, store old passwords, auto-login after reset, or use support as proof.

### AF-05 — Account recovery and lost factor

Account recovery addresses lost access to identity or MFA, not simply a forgotten password.

1. User opens recovery from sign-in/MFA and selects an approved recovery method.
2. Prove control of an already verified factor, a single-use recovery code, or the identity provider's independent recovery process.
3. Apply risk/step-up rules; never silently remove MFA or lower account assurance.
4. For high-risk recovery, revoke sessions and refresh tokens, notify existing verified contacts and create an audit/security event.
5. Re-enroll an approved factor where required, rotate the session, and return through normal membership resolution.

**Failure/recovery:** If no approved proof is available, show the official provider/security contact path. Do not accept an emailed assertion from support or disclose whether the account exists.

### AF-06 — Invitation acceptance

1. Invitee opens the single-use link `/invite/:inviteCode`. Exchange/validate the raw token server-side and prevent token leakage through logs, analytics and referrer headers.
2. If token is invalid, expired, revoked or already used, show a generic safe state with an inviter/contact path; do not expose organization or role.
3. For a valid token, show safe organization context, intended recipient hint, exact role/capability scope and expiry.
4. Existing user signs in; new user completes approved registration. The authenticated verified contact must match the invitation recipient.
5. Invitee reviews scope and accepts or declines. Accept is atomic and single-use; membership receives exactly the invited grant.
6. On success, resolve MFA policy and route to the permitted workspace. On decline, record the result and clear invitation state.

**Recovery:** Invitation lifetime is 72 hours per FR-ORG-04. Authorized inviter may resend; resend invalidates the prior token. Recipient mismatch, tampering or replay is rejected without disclosing tenant data.

### AF-07 — MFA enrollment, challenge and step-up

1. At sign-in, evaluate current MFA requirement. PRD requires MFA for Owner, Organization Administrator and Finance Manager; architecture proposes broader enrollment, but rollout and factors beyond the specified TOTP fallback need policy approval.
2. If required but not enrolled, prevent protected access and show the approved enrollment flow. Generate setup material only for the authenticated user over a protected channel.
3. User confirms enrollment with a fresh valid challenge; show recovery codes once only if supported and instruct safe storage.
4. On subsequent sign-in, user completes the configured challenge; on sensitive action, require step-up or sufficiently recent authentication.
5. Validate challenge server-side, bound attempts and rotate session after step-up completion.

**Failure/recovery:** Invalid/replayed code gives a retry without exposing internals; throttling is explicit. Lost factor routes to AF-05; no silent MFA bypass or fallback to weaker assurance.

### AF-08 — Session expiration

1. Server detects idle/absolute timeout, remote revocation or invalid session; stop protected requests and actions.
2. Clear protected client cache and previews; show a neutral session-ended screen with Sign in again.
3. Preserve only a safe return intent, not credentials or unsaved sensitive data.
4. After reauthentication, re-resolve identity, membership, policy and target authorization.
5. For any prior uncertain submission, query durable operation status before presenting retry; never replay it automatically.

**Failure/recovery:** If sign-in cannot complete, keep the user outside protected content and offer retry. Session expiry is not evidence that the underlying business operation failed.

### AF-09 — Suspension or revoked membership

1. Server detects global account suspension, organization suspension or a single membership status change.
2. Revoke the affected session/context and clear protected data. Keep unrelated memberships only if policy explicitly permits and resolves them anew.
3. Show a safe access-unavailable page. For organization membership, direct the user to the authorized organization administrator; for provider/global suspension, use the approved identity-provider/security support route.
4. Do not reveal enforcement reasons, security investigation details, other organizations, or provide a self-service bypass.
5. If access is restored, require fresh authentication and membership/capability resolution.

### AF-10 — Sign-out

1. User selects Sign out.
2. Server invalidates session; browser clears session cookie and user/tenant-scoped caches, previews, search and pending private UI state.
3. Show the public sign-in page. Browser Back must not restore protected data; protected requests return an unauthenticated result.

## 4. State and recovery matrix

| State | User-facing response | Safe next action |
|---|---|---|
| Invalid credentials or ambiguous account status | Generic sign-in failure | Retry, approved recovery or sign-in provider |
| Rate limited | Explain that attempts are temporarily limited without account-status detail | Wait/retry or use approved recovery |
| Provider unavailable | Authentication could not be completed | Retry provider flow; do not imply account creation |
| Verification expired/replayed | Challenge is no longer valid | Request a new challenge within policy |
| Reset request accepted | Generic confirmation regardless of account existence | Check approved channel; return to sign-in |
| Reset proof invalid/expired | Recovery could not be completed | Start a new recovery flow |
| Invitation invalid/expired | Invitation cannot be accepted | Contact inviter for a new invitation |
| MFA challenge failed | Code/factor was not accepted | Retry within limits or approved recovery |
| Session expired/revoked | Session ended | Sign in again; re-check uncertain work |
| Suspended/removed | Access unavailable | Contact authorized administrator/provider support |
| Network or provisioning outcome unknown | Operation status could not be confirmed | Refresh authoritative status before retrying |

## 5. Accessibility and usability acceptance

- Each screen has a named heading, persistent labels, accessible errors, visible focus and keyboard-operable controls.
- Verification and MFA codes support paste/autofill and a single accessible field pattern.
- Loading, success, failure and retry are explicitly announced; errors do not rely on color or disappear before users can respond.
- Mobile viewport, virtual keyboard, safe areas, zoom and 44px touch targets are supported.
- Session expiry, invite rejection and suspension explain the next safe action without exposing protected information.
- Normal, failure and recovery states are specified for all ten requested screen families in [Authentication Screens](./authentication-screens.md).

## 6. Related specifications

- [Authentication Screens](./authentication-screens.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [User Flows](./user-flows.md)
- [Exception Flows](./exception-flows.md)
- [Screen Inventory](./screen-inventory.md)
- [Screen Specifications](./screen-specifications.md)


# InvoiceTruth Authentication Screens

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-018 - Authentication & Account Screens  
**Status:** Proposed screen specification; identity-provider and policy decisions remain open  
**Date:** 2026-12-01

## 1. Scope and policy boundary

This specification covers registration, sign-in, contact verification, recovery, invitation acceptance, MFA, expired sessions and suspended access. Routes and states follow the [Authentication Architecture](../architecture/authentication-architecture.md), [Page Inventory](./page-inventory.md) and [Route Hierarchy](./route-hierarchy.md).

The identity-provider vendor, password-storage implementation, allowed factors and MFA rollout/grace behavior are not fully selected. Local password screens are conditional on local-password authentication being enabled; otherwise authentication, password reset and provider recovery are handled by the selected identity provider. The PRD requires MFA for Owners, Organization Administrators and Finance Managers. Enrollment for all interactive users and exact factor/recovery policy remain architecture proposals and need security-policy approval.

## 2. Shared layout and form behavior

### Form frame

- Use a focused single-column card, approximately 400-480px wide on desktop, with brand, one H1, short task-specific guidance, form, primary action and secondary navigation.
- On mobile, use the available width with 16px minimum page gutters, safe-area padding, a visible back/sign-in link and no horizontal scrolling.
- Keep the page in the public/authentication frame until the server confirms the session and next destination. Never render tenant content behind an auth form.
- Do not add analytics, ads or third-party scripts that can access credentials, OTPs, invitation tokens or recovery data.

### Fields, validation and feedback

- Every input has a persistent visible label; placeholder text is supplementary only.
- Validate format and required fields inline, then validate policy/provider results on submit. Server-side checks remain authoritative.
- On submit, prevent duplicate activation and announce progress. Preserve safe non-secret entries after recoverable errors; clear passwords, OTPs and recovery codes when no longer needed or when the flow is abandoned.
- Show a concise error summary when multiple fields fail; associate field errors with inputs using accessible descriptions and move focus to the summary or first invalid field.
- Provide explicit success states. A verification request is not account activation; a submitted reset is not proof of success until confirmed; approval or invite acceptance is not access until server state resolves.
- Use generic messages where different backend outcomes could disclose account, tenant, invitation or security status.

### Password visibility and entry

- If a password field is supported by the selected provider, offer a keyboard-operable toggle with changing accessible names “Show password” / “Hide password.”
- Keep the field label and entered value stable when toggled. Do not copy passwords to clipboard or log them.
- Support password managers and appropriate browser autocomplete values. Allow paste into password and one-time-code inputs; do not require a specific character-class recipe not selected by policy.
- Password requirements, if local-password login is selected, must come from the provider's approved policy and be explained before submission.

## 3. Screen specifications

### AUTH-REG — Registration entry

**Route:** Candidate `/register`; not approved as open self-service. If the product remains invitation-only, link users to sign-in/invitation acceptance or an approved request-access path instead.

**Layout and fields:** “Create your InvoiceTruth account” heading; approved choices for email/phone challenge or OIDC; minimal identity/contact fields; organization setup follows verification and is a separate step. Link privacy notice and terms only when approved. Do not request organization or financial details before the appropriate setup step.

**Normal:** User selects an enabled method and submits; show pending state; success says a verification step was sent or a provider sign-in is in progress. Do not say the account or organization exists until provisioning succeeds.

**Validation/failure:** Invalid contact format is field-specific. Duplicate, already-used, blocked or unverified identities receive a generic outcome that does not confirm account existence. Rate limits and provider outage give safe wait/retry guidance without exposing internal risk signals.

**Recovery:** Return to sign-in, resend verification subject to policy, or request an invitation/access through an approved path. Abandoned or failed provisioning can be retried idempotently; never show a usable workspace if setup failed.

### AUTH-LOGIN — Login

**Route:** `/login`.

**Layout and fields:** Approved provider buttons; email/phone and password only if local login is enabled; “Forgot password?” only when provider recovery is supported; invitation link; optional “Create account” only under approved registration policy. No default “remember me” control that weakens server session policy.

**Normal:** Validate credentials/provider callback; complete any required MFA; resolve organization membership; then route to organization setup, a workspace chooser for multiple memberships, or the authorized workspace.

**Validation/failure:** Generic “We could not sign you in with those details” for credential/account-state ambiguity; field formatting may be specific. Distinguish provider/network interruption and rate limit from bad credentials without revealing whether the identifier exists. Validate OIDC state/nonce/callback on the server.

**Recovery:** Offer approved recovery, restart provider sign-in, invitation acceptance, or safe support/contact. Never create an authenticated-looking state after a failed provider exchange.

### AUTH-VERIFY — Email/phone verification

**Route:** `/verify` (or provider-owned verification page, depending on selected identity flow).

**Layout and fields:** Explain the task and show a masked destination only after the server authorizes revealing it. Prefer one labeled code input that supports paste/autofill; do not make six independent fields that break assistive tech or paste.

**Normal:** Accept only a valid, unexpired, single-use challenge; announce verified status and route to the next authorized setup/workspace step.

**Validation/failure:** Invalid/expired/replayed code shows a generic code error; expired challenge provides a resend action only after cooldown and rate-limit checks. Provider unavailability preserves the next step and offers retry.

**Recovery:** Change destination only through reauthentication and proof of the new contact; notify the previous verified contact when policy supports it. A pending/unverified contact cannot reset credentials or change account authority.

### AUTH-RECOVER — Forgot password / recovery request

**Route:** `/recover`; show only when local-password or provider recovery is available.

**Layout and fields:** One labeled verified-contact field; concise explanation that the response will be the same whether or not a recoverable account is associated with that contact.

**Normal:** Submit and display a generic “If an account can be recovered, instructions will be sent” confirmation. Do not confirm delivery or reveal which methods are registered.

**Validation/failure:** Invalid contact format can be corrected; rate limit/provider outage gives a safe retry-later or provider route. Keep response content and timing sufficiently consistent to resist enumeration.

**Recovery:** Return to sign-in or use the identity provider's recovery path. If local password reset is not enabled, do not collect credentials; redirect to the provider.

### AUTH-RESET — Password reset confirmation

**Route:** `/recover/confirm` or provider-owned route; only enabled if local-password reset is selected.

**Layout and fields:** New password and confirmation fields with independent show/hide controls, approved policy hint, and a single save action. Never ask for the old password on a one-time reset link.

**Normal:** Validate the single-use proof and password policy, update credentials through the responsible identity provider, revoke affected sessions/tokens, create the security event and notify verified contacts when supported. Show “Password updated” only after confirmed completion and return to sign-in.

**Validation/failure:** Password mismatch/policy failure is field-specific. Invalid, expired or reused proof returns a safe restart-recovery action without revealing account state. Provider outage reports that the change was not confirmed and offers status-safe retry.

**Recovery:** Restart the recovery request. Never email or display an existing password; never let support bypass proof.

### AUTH-ACCOUNT-RECOVERY — Account or lost-factor recovery

**Entry:** “Can’t access your account or verification factor?” from sign-in/MFA. This is distinct from a forgotten-password reset; use the approved provider/security recovery flow. No separate application route is approved.

**Layout and options:** Explain that recovery verifies identity and may revoke sessions. Offer only configured proof methods: an existing verified factor, a single-use recovery code, or the identity provider's independent recovery process. Do not offer security questions or support-agent identity assertion unless separately approved.

**Normal:** Validate proof, apply risk/step-up policy, recover or restore the identity/factor, revoke affected sessions and notify existing verified contacts when supported. If factor reset is allowed, require re-enrollment before protected access. Return through normal sign-in and membership resolution.

**Validation/failure:** Invalid, expired or reused recovery proof gives a generic response and bounded retry; do not reveal which factors are enrolled or whether an account exists. Provider/security review pending state gives an explicit status without implying success.

**Recovery:** If no approved proof is available, direct the user to the operational identity-provider/security support process. Never silently downgrade or remove required MFA, and do not provide a tenant-admin bypass for global identity recovery.

### AUTH-INVITE — Invitation acceptance

**Route:** `/invite/:inviteCode`.

**Layout and fields:** Validate the invitation server-side before revealing tenant/role details. Once safe, show organization name, invited contact hint, exact role/capability scope summary and expiry; provide sign-in for existing users or identity setup for new users. Accept and decline are distinct actions.

**Normal:** Require authentication and verification of the invited contact; acceptance is single-use and grants exactly the token-bound scope. Show success only after membership state is active, then route to the authorized workspace.

**Validation/failure:** Expired, revoked, used, malformed, tampered or recipient-mismatched invitations do not reveal protected organization details. A valid invitation is bound to the tenant, recipient, role/capabilities and optional scope; expiry is 72 hours per the functional requirement.

**Recovery:** Contact the inviter or use an authorized resend flow; resending invalidates the previous token. Preserve no raw token in analytics, logs or referrer URLs. If sign-in is required, retain only a safe, validated return intent.

### AUTH-SESSION — Session expiration

**Entry:** Inline/system boundary after idle or absolute timeout, revocation, sign-out elsewhere or invalid session; not a separate public route.

**Layout:** A neutral “Your session has ended” page/dialog with Sign in again and a safe return action. Do not display protected content or technical revocation cause. For consequential in-progress actions, show their last known state only after reauthentication and an authoritative status refresh.

**Normal/recovery:** After successful reauthentication, resolve membership and route from current authorization. Resume only a validated, non-sensitive destination; never replay a mutation automatically.

**Failure:** If sign-in or status refresh fails, show explicit retry and clear protected client data. Do not silently leave a blank page or assume an uncertain submission failed/succeeded.

### AUTH-MFA — MFA enrollment, challenge and step-up

**Entry:** Required MFA gate in sign-in/enrollment for roles requiring it; step-up before high-impact actions. Exact factor enrollment UX depends on approved security policy.

**Requirement:** PRD SEC-02 requires MFA for Owner, Organization Administrator and Finance Manager. Auth architecture proposes enrollment for all interactive organization users, but policy/grace behavior and acceptable factors are unresolved. Do not make optional enrollment appear mandatory or permit a required role to bypass enrollment. The PRD names TOTP as a fallback sign-in factor; any additional factor requires approval.

**Layout:** Explain why the challenge appears; provide one labeled code field, “Use another approved method” only if configured, resend only for supported factors, and a recovery path. Enrollment displays a QR/setup secret only to the authenticated user over a protected channel, requires confirmation with a fresh code, then shows recovery codes once if supported.

**Normal:** Verify challenge/enrollment server-side; rotate session after completion; grant access or resume the initiating step-up action only after the current policy check.

**Validation/failure:** Invalid/reused code, clock drift or expired challenge gives neutral retry guidance and bounded attempts. Rate limits lock the challenge path without exposing sensitive policy internals. Factor unavailable does not silently downgrade MFA.

**Recovery:** Use a single-use recovery code or the independently verified identity-provider recovery flow, if configured. Revoke sessions and notify verified contacts as required; never expose or reuse recovery codes. Do not offer a support-agent identity assertion as proof.

### AUTH-SUSPENDED — Account or access suspension

**Entry:** Identity provider/global account suspension, organization suspension, or one membership becoming suspended/removed. These are distinct server states.

**Layout:** Safe access-unavailable state; brief message and approved next step such as contact the organization administrator or support. Do not show investigation details, internal risk signals, other tenant names or sensitive account state.

**Normal:** No protected workspace content or action is available. Revoke affected sessions according to policy; preserve records and audit attribution.

**Failure/recovery:** Do not provide a self-service bypass. Organization membership status can be reviewed only through an authorized administrator path; global suspension/recovery is handled by the identity provider or authorized security process. If access resumes, reauthenticate and re-resolve all permissions.

## 4. Accessibility and mobile requirements

- One H1 per screen; semantic form labels, hints and errors. Place focus on the heading after route changes and on the error summary after a failed submit.
- Announce loading, success and failure using a polite live region without repeating the full form.
- Keep focus order predictable; password visibility, resend, provider buttons and challenge recovery are keyboard accessible with visible focus.
- Use touch targets of at least 44px where practical; account for mobile keyboard, safe-area insets and autofill.
- Keep forms usable at 200% zoom and narrow widths. Do not rely on color, countdown animation, icon alone, or a QR code as the only enrollment route.
- Preserve accessible error text after screen-reader navigation; do not erase an error before a user can act on it.

## 5. Cross-screen security checklist

- No account enumeration through content, status code, timing, resend, reset, invitation or suspension state.
- Never display/log passwords, OTPs, raw invitation tokens, provider tokens or recovery codes.
- Rate-limit sensitive endpoints and make challenge proofs short-lived, single-use and server-validated.
- Protect return paths against open redirects; clear secret query values after server-side exchange.
- Use provider/OIDC state and nonce validation; CSRF protections for state-changing requests.
- Clear protected browser data on sign-out, expiry, suspension, recovery and tenant/session changes.
- Show success only after authoritative completion; provide safe status recovery for uncertain operations.

## 6. Related specifications

- [Authentication Flows](./authentication-flows.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Page Inventory](./page-inventory.md)
- [Screen Inventory](./screen-inventory.md)
- [User Flows](./user-flows.md)
- [Privacy Architecture](../architecture/privacy-architecture.md)


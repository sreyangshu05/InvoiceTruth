# InvoiceTruth Password Recovery & Credential Security

**Prompt:** P04-006 â€” Password Recovery, Reset & Credential Security  
**Status:** Proposed recovery contract only; provider and implementation are unapproved  
**Date:** 2026-12-01

## Scope and current state

This remains a safe candidate for account recovery. Recovery service, endpoint and UI are unavailable; there is no selected identity provider or approved recovery policy. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

Phase 01 proposes managed OIDC and explicitly selects no provider or password implementation. The security foundation says not to add an application-managed password table or custom reset flow under the current proposal. The Phase 02 reset screen is conditional: if local passwords are not enabled, InvoiceTruth redirects to the selected IdP's recovery experience and does not collect a password. No credentials, reset tokens, templates, routes or UI are implemented.

## Recovery boundaries

Recovery can mean several different actions; keep them distinct:

- **Password reset:** Change a password managed by an approved identity provider. Under the current strategy, the provider owns credential proof, reset challenge, policy and credential update.
- **Account recovery:** Restore access to an identity using an already verified independent factor or the provider's independently verified process.
- **MFA lost-factor recovery:** Restore assurance without silently removing or downgrading MFA. Requires the approved recovery policy and may require re-enrollment.
- **Contact change:** Prove control of the new contact and, when possible, notify the old verified contact. A new email string is not by itself proof of account ownership.
- **Organization access recovery:** Re-evaluate current memberships after authentication. Support staff cannot assert identity or grant tenant membership as a substitute for recovery.

Successful recovery does not automatically grant organization access, restore a removed membership, create an Owner role, bypass MFA policy, or authorize a financial action. Resolve current user/account status and membership after recovery.

## Preferred candidate: provider-managed recovery

1. The user starts from the public recovery entry only when the approved provider exposes a recovery flow. The application sends the user to a strictly configured provider recovery URL/flow; it does not collect the existing password or reset secret.
2. The application returns the same safe acknowledgement whether the contact maps to a recoverable account, an unknown account, a suspended account or an account whose recovery is unavailable. Do not reveal registered contacts, provider connections, MFA factors or account status.
3. The selected provider performs identity proof and reset using its verified-channel and anti-abuse controls. InvoiceTruth must verify the provider completion result through the approved protocol rather than trusting a browser success parameter or client-submitted claim.
4. Validate any return URL against a same-origin allowlist. Do not put reset secrets in InvoiceTruth query strings, logs, analytics, referrers or client storage. If the provider returns a callback, validate state, nonce, issuer, audience, signature and expiry as appropriate.
5. After authoritative completion, revoke relevant InvoiceTruth sessions and provider token families where supported, record a security event, notify existing verified contacts when supported and required, and route the user to a fresh sign-in.
6. Do not automatically sign the user in after reset. Resolve account status, MFA and current memberships through the ordinary authentication flow.

Provider-owned reset means InvoiceTruth must still handle its own sessions, authorization and audit state. A provider credential change does not automatically invalidate an InvoiceTruth opaque session unless the architecture receives a trusted event or performs a sufficiently current session/version check.

## If local-password authentication is separately approved

Local-password authentication is **not selected**. Before adding it, approve a separate credential architecture covering password hashing algorithm and parameters, credential stuffing/breach controls, password policy, verification, reset proof, email processor, MFA interaction, operations and incident response.

If later approved, the reset flow must be owned by the credential authority and follow these constraints:

1. Accept only a verified contact through a generic, enumeration-resistant recovery request.
2. Generate a cryptographically unpredictable, purpose-bound, short-lived, single-use reset proof, bound server-side to the intended account and credential version. Store only a one-way verifier/hash, never the raw token. Expiry and attempt/resend limits require explicit policy approval.
3. Deliver the proof only to an approved verified channel. Do not include an existing password, session credential, MFA/recovery code, or unrelated tenant information.
4. Do not consume a reset merely on GET; link scanners/prefetchers must not invalidate it. Require an explicit POST after validation, protect the flow against CSRF and replay, and avoid query-string or referrer leakage. Any fragment-based design still requires XSS/CSP review.
5. Validate new password and confirmation server-side under the approved policy. Hash with the approved modern password-hashing scheme and parameters; never log, email, persist or return plaintext credentials. Do not silently truncate or transform passwords.
6. Atomically update the credential version, consume the reset proof, revoke all other outstanding reset proofs, persist required audit/outbox events, and revoke sessions/tokens according to policy. Concurrent or replayed submissions cannot produce multiple successful resets.
7. Notify existing verified contacts after authoritative credential change. Notification must not contain the new password or reset secret.

Do not implement a local password reset merely by adding fields to a UI or calling an unapproved email service.

## Lost factor and high-risk recovery

Use only recovery methods approved by Security and the selected identity provider: an independent verified factor, provider-controlled recovery, or single-use recovery codes supported by the approved MFA design. Recovery codes must be generated and stored safely by the responsible authority, shown once, protected from logs and consumed atomically. Do not treat email possession as sufficient to remove MFA unless the risk policy explicitly approves it.

For high-risk recovery, require step-up/stronger proof where policy provides it; revoke active sessions and refresh-token families, notify existing verified contacts, record the event, and require MFA re-enrollment if assurance has changed. If proof is insufficient, fail closed and direct the user to the provider's official recovery/support route. Support personnel must not reset credentials, ask for passwords/codes, impersonate users, or override tenant permissions through an informal process.

## Abuse resistance and response behavior

Protect recovery initiation, provider callbacks, factor verification and reset confirmation with layered, configurable controls. Candidate dimensions include source network, account/contact, provider, challenge and operation cost. Use provider-side controls, attempt limits, backoff/temporary throttling, replay protection and monitoring. Do not introduce permanent attacker-triggerable account lockout. Exact thresholds, CAPTCHA/bot policy, cooldowns, challenge expiry and alert response are unresolved and must be approved rather than guessed.

Public initiation responses should be materially consistent for known/unknown, suspended and non-recoverable contacts. Safe field-format errors may be specific, but must not echo secrets. Provider/network outage can be explained as a temporary service issue without revealing account existence or raw provider diagnostics. Rate-limit responses must follow the approved API error contract and avoid disclosing the internal account state.

## Session and token revocation

On completed recovery/reset, revoke all InvoiceTruth sessions for the affected user unless an approved risk policy defines a narrower safe scope. Revoke server-side provider refresh-token families or linked sessions where the selected provider supports it. The user must authenticate again; do not preserve an existing browser session as proof of reset completion.

Implement revocation through shared server-side state/versioning so it applies across app instances, not just by clearing the current browser cookie. Ensure membership and tenant authorization are still evaluated from current server state. Do not claim immediate or 60-second revocation until the implementation is tested against the approved SLO.

## Audit and secret handling

Record recovery requested, throttled, proof result category, recovery completed/failed, session/token revocation, notification outcome at safe granularity, factor reset/re-enrollment and contact change. Include actor/subject where known, timestamp, reason/outcome, provider identifier, safe correlation and audit/session reference. Do not include passwords, reset tokens, verification codes, MFA/recovery codes, cookies, authorization headers, full recovery URLs or raw provider payloads.

Redact sensitive query parameters and callback paths at reverse proxy, application, error monitoring, traces and analytics. Do not send secrets in email delivery logs or general-purpose queue messages. Use synthetic secret sentinels in later tests to verify log/error redaction. Define audit retention, access and tamper resistance before implementation.

## UI states (design only)

The proposed UI should:

- Show recovery only when the selected provider supports it.
- Explain that instructions will be sent if the account can be recovered, without confirming account existence or registered factor.
- Redirect to provider-owned recovery when local-password authentication is not enabled; do not collect or confirm a password locally.
- Provide safe retry guidance for rate limits/provider outages and generic invalid/expired/replayed proof states.
- Show reset success only after authoritative provider/application confirmation; then require fresh sign-in.
- Clear password and recovery material when the flow ends; do not log or instrument credential fields.
- Offer only approved lost-MFA-factor recovery options. No support-based bypass or tenant access grant.

No reset interface is implemented because no frontend or provider contract is approved.

## Required test matrix after approval

These acceptance cases are not all verified. Current automated evidence is summarized in the Phase 04 completion report; provider-backed and PostgreSQL behavior remains outstanding.

| Scenario | Expected result |
|---|---|
| Recovery initiated for known vs. unknown contact | Same public response shape and no material existence signal |
| Suspended/closed/non-recoverable account | No credential change; no account-state disclosure |
| Invalid, expired, revoked or replayed proof | Rejected; no credential/session state change beyond safe failure audit |
| Reset link prefetched by email scanner | No proof consumption or credential update on GET |
| Concurrent reset submissions | At most one successful consume/update; other proof use rejected |
| Provider callback with bad issuer/audience/signature/state/nonce or replay | Rejected; no success state or session |
| Provider outage/ambiguous completion | No false success; safe retry; no local bypass |
| Successful recovery | Old InvoiceTruth sessions and approved provider token families revoked; fresh sign-in required |
| MFA recovery | No silent factor removal or assurance downgrade; required re-enrollment enforced |
| Contact change | New address unverified until proved; previous verified contact remains authoritative until transition completes |
| Support request to reset or impersonate | Denied absent a separately approved, audited recovery authority; never treated as user proof |
| Secret sentinel through all logs/traces/errors/queues | No password, reset secret, code, cookie, token or full secret URL appears |
| Recovery followed by tenant request | Current membership and tenant authorization rechecked; no privilege restoration from recovery alone |
| Abuse flood | Approved throttles apply without permanent attacker-triggered lockout or account enumeration |

## Approval prerequisites

1. Close P00-018 strategic/pilot gates and approve Phase 03 implementation foundation.
2. Select the identity provider and verify its password reset, MFA recovery, session revocation, audit, region and data-processing capabilities.
3. Ratify local-password use or explicitly retain provider-owned credentials; if local credentials are reconsidered, approve the separate credential design.
4. Approve recovery factors, challenge expiry/limits, session/token revocation scope, notification behavior, audit retention and support boundary.
5. Approve provider callback/API/routes and isolated synthetic test environment; then implement and run replay, expiry, enumeration, outage, revocation, abuse and secret-redaction tests.

## Related documents

- [Authentication Strategy](./authentication-strategy.md)
- [Identity Architecture](./identity-architecture.md)
- [Login & Session Management](./login-and-session-management.md)
- [Email Verification](./email-verification.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Authentication Foundation](../security/authentication-foundation.md)
- [Authentication Flows](../design/authentication-flows.md)
- [Authentication Screens](../design/authentication-screens.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)

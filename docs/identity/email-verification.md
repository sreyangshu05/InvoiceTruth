# InvoiceTruth Email Verification

**Prompt:** P04-004 â€” Email Verification & Account Activation  
**Status:** Proposed lifecycle and security contract only; provider and implementation are unapproved  
**Date:** 2026-12-01

## Scope and current implementation status

This remains a candidate email-verification lifecycle, not an approved complete flow. As of 2026-12-03, a hashed one-time challenge domain service and tests exist, but delivery, HTTP routes and rate limits do not. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

Phase 01 proposes managed OIDC and allows provider-asserted verified contact or an approved one-time challenge. P00-012 FR-ORG-01 is a draft and mentions email/phone OTP or SSO; it does not select an email delivery service or define email-challenge expiry, resend thresholds or token format. P00-012 FR-ORG-05 also treats MFA as a separate security requirement. Email verification must not be treated as MFA.

## Security and authorization boundary

Email verification proves control of a specific email address at a point in time. It does not by itself:

- Authenticate a session or satisfy MFA.
- Prove legal identity or organizational authority.
- Activate a tenant or grant a role, membership, Owner status or access to financial data.
- Link two existing accounts solely because their email strings match.

The verified state belongs to a particular contact record, not globally to a user if the user may have multiple contacts. Account lifecycle and organization membership remain independent. The backend must resolve the verified contact to the correct account using the approved identity-link policy.

## Verification lifecycle proposal

### States

| State | Meaning | Permitted behavior |
|---|---|---|
| `unverified` | Contact exists but control has not been proved | May request/re-request proof within policy; no flow requiring verified contact may treat it as verified |
| `pending` | A challenge exists and may still be used | Challenge can be submitted only before expiry, with correct purpose/contact and while not consumed or superseded |
| `verified` | A valid proof was consumed or an approved provider assertion was validated | Contact can satisfy requirements that explicitly accept this verification; it grants no tenant permission by itself |
| `expired` | Challenge expired without successful consumption | Contact remains unverified; user may request another challenge within policy |
| `revoked` | Challenge invalidated by resend, contact change, account lifecycle event or security action | Challenge cannot be consumed; contact remains in its prior verified/unverified state as policy dictates |

Challenge state and contact verification state are separate. A user can have an unverified contact and no active challenge, or a previously verified contact while a later change to a new address is pending. Do not replace a previously verified address until the new address is proved and the contact-change operation is authorized.

### Start and send

1. The client requests verification for the authenticated account's own pending contact, or for a contact established by an approved registration flow. Do not let an arbitrary request body select another user's account/contact.
2. The service validates account/contact state, applies rate limits and asks the approved provider to deliver the message. Responses must not disclose whether an account exists or whether a different contact is registered.
3. Generate challenge material with a cryptographically secure random source. Bind it server-side to one contact, one purpose (`email_verification`), one account/contact lifecycle version, an expiry, creation time and consumption/revocation state.
4. Store only a one-way verifier/hash of the secret when the challenge is application-managed. Never store the raw reusable secret in the database, logs, analytics or general queues. If the selected provider owns the challenge, do not duplicate its secret; validate provider results according to the provider contract.
5. The delivery message contains only the minimum context and the verification action. Do not include passwords, session credentials, provider access/refresh tokens, MFA codes, recovery codes or unrelated personal/financial data.

### Email link versus entered code

The exact challenge method is not approved. Both options need review against delivery provider capabilities, usability, phishing, automated link scanners and data residency:

- **One-time link:** If selected, use a high-entropy, purpose-bound, short-lived, single-use secret. Avoid putting it in query strings that commonly enter access logs, analytics and referrer headers. A candidate browser pattern places the secret in the URL fragment and has the page exchange it via a same-origin POST; fragment handling and page scripts still require XSS/CSP review. Do not consume verification on a GET request: mail security scanners and link previews may prefetch links. Display a confirmation action and consume only on an explicit POST after server validation. Set a restrictive referrer policy and exclude the page from third-party analytics/scripts.
- **Entered code:** If selected, use a short-lived, single-use code bound to the intended contact and purpose. Because codes have lower entropy and can be guessed, enforce strict attempt limits and throttling, avoid logging or echoing the code, and invalidate it on success, expiry, resend or relevant contact change.

These are design options, not a selection. Do not create an email containing a reusable account/session credential.

### Consume and activate contact

1. Accept challenge material only over HTTPS on the approved same-origin endpoint and only for the verification purpose.
2. Resolve the challenge by its opaque public handle, compare the submitted secret to the stored verifier using a constant-time comparison where applicable, and validate expiry, use state, contact/account binding, purpose, and lifecycle version.
3. Consume the challenge and mark the exact contact verified atomically so concurrent replay attempts cannot both succeed. A retry after success returns a safe already-completed/generic outcome without granting any additional authority.
4. Emit a security audit event in the same transaction or through a reliable transactional outbox. If audit persistence fails, do not report successful verification unless the approved architecture provides a durable equivalent.
5. Notify the verified address or prior address after sensitive contact changes when supported and required by policy. Notification is not itself proof or a recovery factor.
6. Continue only to the next approved step. Account creation/activation, MFA enrollment, organization creation, first Owner grant, and session issuance each follow their own approved lifecycle and authorization checks.

## Expiry, resend and revocation policy

The challenge expiry, resend interval, maximum attempts, maximum sends per contact/network window and provider delivery timeout are **unresolved policy values**. They must be approved by Security, Product and Operations with provider-specific risk and usability evidence; no threshold is invented here.

Required semantics once policy is approved:

- Expired challenges cannot be extended or consumed. The contact remains unverified until a new valid proof succeeds.
- Resend is rate-limited. Issuing a replacement invalidates prior outstanding challenges for the same contact and purpose, unless an explicitly approved provider flow has different safe semantics.
- Contact change, account suspension/closure, suspected compromise and security-directed revocation invalidate affected challenges.
- Challenge use is single-use and atomic under concurrency. Replayed, revoked, superseded, malformed or wrong-purpose proof fails closed.
- A provider timeout or ambiguous delivery result must not mark the contact verified. Safe retry must not accidentally issue unbounded messages or create multiple simultaneously valid challenges.
- Prevent permanent attacker-triggered lockout. Throttling and recovery must not let an unauthenticated party change another user's address or consume their challenge.

## Provider and data handling

No email delivery provider is selected. Selection depends on D-01/D-02/D-07 (launch geography, deployment and data residency) and the notification channel decision D-14. Due diligence should cover region and subprocessors, encryption and access controls, retention and suppression handling, delivery/authentication controls (SPF/DKIM/DMARC support), abuse protections, bounce/complaint webhooks, audit logs, availability, incident response, pricing, data deletion/export and migration/exit.

If the selected identity provider performs email verification, validate the assertion against the correct issuer, audience, signature, nonce/state and verified-contact claim. Do not trust a client boolean, unvalidated JWT, arbitrary email header, or provider claim from an unapproved issuer. Define claim freshness and behavior for changed contacts. If InvoiceTruth sends its own challenge, treat the email provider only as a delivery processor, not as the authority that sets verification state.

Never log challenge secrets, codes, full verification URLs, provider credentials, session cookies or raw provider responses. Redact challenge parameters at reverse proxy, application, error reporting and analytics layers. Avoid placing the secret in a queue payload; enqueue a narrowly scoped delivery reference and retrieve protected message material only in the authorized delivery worker when necessary. Define encryption, access and deletion for queued/rendered message content.

## API and UI contract (proposed only)

The API conventions and routes are not approved or implemented. Candidate operations are:

- Start or resend verification for the authenticated user's eligible pending contact.
- Submit/confirm a one-time challenge.
- Read the caller's own verification state without exposing challenge material.

Exact path, method, status code, response schema, CSRF behavior and idempotency contract must be ratified with the API. Public responses should be generic and non-enumerating. A successful response means only that the bound contact was verified; it must not imply organization access.

Candidate UI states: pending instructions with masked destination; success confirmation; expired/invalid link with safe restart; rate-limited resend with retry guidance; provider unavailable with safe retry; and already verified. The UI must not display a challenge secret after submission or put it into analytics. The route itself does not authorize access.

No UI, template or endpoint is added because there is no approved route/provider contract or application foundation.

## Audit events

Record challenge requested, delivery queued/succeeded/failed at safe granularity, verification succeeded/failed category, challenge expired/revoked, resend throttled, and contact changed. Include event ID, timestamp, account/contact reference, outcome/reason, provider identifier and correlation ID as appropriate. Limit contact exposure and never record raw challenge, full URL, OTP, credential or session material. Define audit retention/access/integrity before implementation.

## Required test matrix after approval

These acceptance cases are not all verified. Current automated evidence is summarized in the Phase 04 completion report; provider-backed and PostgreSQL behavior remains outstanding.

| Scenario | Expected result |
|---|---|
| Valid challenge, correct contact and purpose | Contact becomes verified exactly once; safe success response and audit event |
| Invalid, malformed, wrong-purpose or wrong-contact challenge | Rejected; no state change and no sensitive response detail |
| Expired challenge | Rejected; contact remains unverified; safe restart offered |
| Reused challenge after success | Rejected/idempotent safe outcome; no second state transition or privilege grant |
| Two concurrent submissions of one challenge | At most one consumes it; consistent final verified state and audit |
| Resend followed by use of old and new challenges | Old challenge rejected; only current challenge may verify |
| Mail scanner performs GET/link preview | No challenge is consumed and no contact is verified |
| Excess sends or code guesses | Rate-limited according to approved policy; no permanent attacker-triggerable lockout |
| Provider outage/timeout/bounce | No false verification; safe retry and operational event |
| Client submits another user's contact/account ID | Denied; no contact existence or state disclosure |
| Verified contact alone attempts tenant access | Denied without authenticated session and active authorized membership |
| Contact replacement flow fails to prove new address | Existing verified contact remains intact; replacement not activated |
| Secret-sentinel scan of logs/traces/errors/queues | No raw challenge, OTP, full URL or provider secret appears |
| Suspended/closed account challenge use | Denied and challenge invalidated according to approved lifecycle |

## Approval prerequisites

Before implementing the email service, endpoint, challenge store, template or UI:

1. Close P00-018 strategic and pilot gates and approve Phase 03 implementation foundation.
2. Approve whether email verification is provider-managed or application-challenged, and select the email/identity provider after D-01, D-02, D-07 and D-14 review.
3. Approve challenge type, expiry, attempt/resend limits, delivery content, contact uniqueness/change semantics and account lifecycle transitions.
4. Approve API/route, session/CSRF, audit, secret storage/redaction, data retention and operational alerting contracts.
5. Implement against the selected stack and execute this positive/negative test matrix with synthetic identities, including concurrency, replay, scanner-prefetch and provider-failure cases.

## Related documents

- [Identity Architecture](./identity-architecture.md)
- [Authentication Strategy](./authentication-strategy.md)
- [Registration Flow](./registration-flow.md)
- [User Data Model](./user-data-model.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Authentication Foundation](../security/authentication-foundation.md)
- [Authentication Flows](../design/authentication-flows.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)

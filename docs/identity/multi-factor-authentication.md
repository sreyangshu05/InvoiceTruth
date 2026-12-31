# InvoiceTruth Multi-Factor Authentication

**Prompt:** P04-007 â€” Multi-Factor Authentication & Additional Account Protection  
**Status:** Proposed policy and lifecycle only; factors and implementation are unapproved  
**Date:** 2026-12-01

## Scope and current status

This remains a candidate MFA control model. MFA service, enrollment, secret storage, recovery codes and UI are not implemented; no provider or MFA policy is approved. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

The requirements are not a fully approved factor policy:

- P00-013 NFR-SEC-02 is labeled **proposed baseline**. It mentions Argon2id/bcrypt passwords and TOTP/passkeys, with MFA mandatory for Owner, Org Admin and Finance Manager roles.
- P00-012 FR-ORG-05 is draft and says to enforce MFA, but does not define enrollment, factors, recovery or grace behavior.
- Phase 01 proposes managed OIDC, no provider selection, MFA for privileged actions/staff, and single-use recovery codes if supported. It explicitly leaves factor and rollout policy open.
- Phase 02 design mentions a TOTP fallback and says additional factors need approval. The provider, supported factors, assurance mapping and policy are not approved.

Do not treat a draft/proposed requirement as permission to select a provider, create local credentials or implement a factor. Password handling is a separate decision: under the current managed-IdP proposal InvoiceTruth stores no password or password hash.

## Policy goals and authorization boundary

MFA establishes stronger authentication assurance; it does not assign product roles or authorize resources. For each protected operation, the backend must still validate the authenticated principal, current account/session, active organization, membership, capability, resource ownership and scope. The active organizationâ€™s effective role may determine whether stronger authentication is required, but role claims from the browser or IdP are not authoritative.

Proposed minimum policy direction, subject to formal approval:

- Require MFA for Owner, Organization Administrator and Finance Manager, as specified by the proposed NFR-SEC-02 baseline.
- Require phishing-resistant authentication for platform staff and privileged operational accounts where the selected provider supports it.
- Require step-up authentication or sufficiently recent authentication for high-impact actions such as role grants, financial approvals, sensitive exports, integration credential changes, MFA disable/recovery and support access.
- Do not silently exempt a required role, permit a grace-period bypass, or grant an administrative role while MFA enrollment is incomplete.
- Whether to require enrollment for every organization user is unresolved; Phase 01 suggests this broader baseline but it is not a locked requirement.

Security/Product must approve factor strength, role coverage, step-up actions, assurance/freshness rules, enrollment timing, grace behavior, lost-factor handling and support exceptions before implementation.

## Factor options (not selected)

| Factor | Potential fit | Risks and controls to assess | Current status |
|---|---|---|---|
| Provider-managed passkey/WebAuthn | Phishing-resistant user and administrator authentication | Provider support, device lifecycle, recovery, cross-device behavior, workforce vs. customer identities | Candidate; not selected |
| Provider-managed TOTP authenticator | Broad authenticator compatibility; design docs mention TOTP fallback | Phishing/real-time relay risk, shared-secret protection, enrollment binding, clock skew, replay prevention and recovery | Candidate; no provider or policy approved |
| Provider-managed SMS/email OTP | May help contact verification or fallback | SIM swap, mailbox compromise, delivery/data residency, weaker assurance; should not be assumed equivalent to MFA | Not selected; verification is not automatically MFA |
| Application-managed factor | Could allow InvoiceTruth-controlled enrollment/step-up | Adds secret storage, recovery, secure UX, abuse controls, audit and operational burden; duplicates IdP capability | Not proposed unless a separate architecture decision approves it |

Prefer provider-native factor enforcement if the approved provider can reliably report the required authentication assurance. Define how claims are validated and how fresh they must be. Never accept an unvalidated `amr`/`acr` or client-supplied â€œMFA completeâ€ flag.

## Enrollment lifecycle proposal

1. Require a currently authenticated user and recent authentication before starting enrollment. Resolve the userâ€™s account status and ensure the operation is permitted by current policy.
2. Create a pending enrollment at the selected provider or approved factor service. Bind it to the authenticated user and enrollment transaction. Do not activate the factor merely because a QR code or setup secret was displayed.
3. Show setup material only to that user over a protected channel. Do not log it, place it in analytics, persist it in browser storage, or include it in URLs. Enrollment pages must avoid third-party scripts and use an approved CSP.
4. Require successful proof with the new factor before marking it active. For TOTP, protect the shared secret at rest with approved envelope encryption/key management; limit access to the authentication component. Apply a defined time window and anti-replay policy.
5. If recovery codes are approved, generate high-entropy single-use values, display them once after successful enrollment, and store only a one-way verifier (or use the providerâ€™s protected mechanism). Do not make them available again in plaintext.
6. Rotate the application session after enrollment/step-up, record an audit event, notify the user through approved verified contact channels, and enforce policy on subsequent requests.
7. If enrollment is interrupted or expires, keep the factor inactive and safely discard pending material according to an approved retention policy.

Do not invent enrollment timeouts, TOTP digits/period/skew, attempt limits, recovery-code count, or algorithm parameters here. Select and review these with the provider/security design.

## Verification and step-up

At sign-in or before a protected action, the server evaluates the active policy for the user and active organization/resource. The factor proof must be validated by the approved authority and bound to the correct user and transaction. Failed, expired, replayed or wrong-user proofs fail closed. Attempts are bounded and monitored without revealing which factors an account has enrolled.

Step-up completion should create a short-lived server-side assurance state bound to the user, session, action (and organization/resource if required). It must not be a reusable bearer grant or authorization for unrelated actions. Rotate the session identifier after step-up and recheck the requested actionâ€™s authorization and state before execution. Exact freshness windows and whether the action context is bound are policy decisions.

## Recovery codes and lost factors

Recovery must not become an easier account-takeover path than normal MFA:

- Recovery codes are optional and require explicit approval. If used, generate them securely, show only once, store only protected verifiers, consume atomically and reject replay. Rate-limit attempts and audit use without logging code material.
- A lost-factor process requires an already verified independent factor or the providerâ€™s independently verified recovery process. Do not use security questions, a tenant administratorâ€™s assertion, matching email text or a support agentâ€™s judgment as proof unless a separately approved recovery design says otherwise.
- High-risk recovery revokes application sessions and relevant provider token families, notifies existing verified contacts where supported, records a security event and requires re-enrollment if assurance changed.
- Never silently remove a required factor or lower assurance. If no approved recovery proof exists, fail closed and direct the user to the selected providerâ€™s official recovery/support process.
- Recovery-code depletion, factor replacement and lost device behavior must be explicit in policy. Do not promise account recovery that has not been designed and tested.

## Disablement and factor changes

Removing or replacing a factor is security-sensitive. Require recent authentication with an existing factor or approved recovery proof, CSRF protection for cookie-authenticated requests, explicit user confirmation and notification to existing verified contacts. Enforce that the user cannot remove the last factor required by current role policy or downgrade to a weaker unapproved method. Re-evaluate current roles and outstanding privileged sessions, rotate/revoke sessions as policy requires, and audit the actor, target, factor type, reason and result.

Role changes can change MFA requirements. Before granting a privileged role, ensure the recipient meets the required assurance; do not grant and defer silently. On downgrade, retain audit history and apply the approved policy to existing sessions rather than assuming the old assurance remains sufficient.

## Administrative accounts

Require MFA for platform staff and named privileged operational accounts. Prefer phishing-resistant factors where supported and use separate staff identity/session boundaries. Tenant administrators are not platform administrators and receive no cross-tenant data access. Tenant administrator actions that manage users/factors remain scoped to their organization and cannot perform global account recovery or remove another userâ€™s global MFA without an explicit, approved recovery/administration policy. Support access is denied by default and cannot be used to bypass MFA.

## Abuse controls, audit and secret handling

Apply rate limits and monitoring to enrollment starts, factor verification, step-up, recovery-code use, recovery, disablement and resend operations. Use provider-side controls and application controls as appropriate; avoid permanent attacker-triggered lockout. Thresholds, challenge duration, anomaly signals and notification policy require approval.

Audit enrollment started/completed/failed, factor added/removed/replaced, verification/step-up result category, recovery-code generation/use/depletion, recovery, lockout/throttle and policy/role change that affects MFA. Include actor and subject, organization where relevant, timestamp, outcome, factor category, safe reason and correlation/session reference. Never log TOTP/shared secrets, QR payloads, OTPs, recovery codes, session cookies, provider tokens or raw authentication responses. Protect audit access and integrity and define retention before implementation.

## User interface states (design only)

When approved, the UI should provide:

- Required enrollment and clear explanation of why it is required.
- Factor choices limited to the approved methods.
- Protected setup material and explicit proof before enrollment activates.
- Single-display recovery codes only if approved, with clear save/continue confirmation and no redisplay.
- MFA challenge, step-up, retry/throttle, expired session and provider-unavailable states.
- Factor removal/replacement requiring reauthentication and explicit confirmation.
- Lost-factor recovery using only approved methods; no support bypass.
- Accessible error messages that do not reveal factor inventory or account existence.

No MFA interface is implemented because there is no application frontend or approved factor/provider contract.

## Required security test matrix after approval

These acceptance cases are not all verified. Current automated evidence is summarized in the Phase 04 completion report; provider-backed and PostgreSQL behavior remains outstanding.

| Scenario | Expected result |
|---|---|
| Eligible user enrolls a factor and proves possession | Factor activates only after valid proof; session rotates; audit event recorded |
| Enrollment is abandoned or proof invalid/expired | Factor stays inactive; pending secret is not exposed or retained beyond approved policy |
| Wrong user/session attempts to confirm enrollment | Denied; no factor is attached to the wrong account |
| Invalid, expired or replayed MFA proof | Denied; replay cannot satisfy another request or action |
| Privileged role sign-in without required MFA | No full session or protected access; no grace bypass unless explicitly approved |
| User lacks current membership in selected tenant | MFA completion does not grant tenant access |
| Step-up for one action replayed against another action/resource | Denied; step-up context is not a general authorization grant |
| Recovery code used twice or concurrently | At most one use succeeds; code secret never appears in logs |
| Lost-factor recovery without approved proof | Denied; factor cannot be silently removed or downgraded |
| User removes last factor required by role policy | Denied until an approved replacement is proven |
| Enrollment secret at rest / log sentinel scan | Secret protected by approved key design; no secret appears in logs, traces, responses or analytics |
| TOTP time-window boundary and replay (if TOTP approved) | Only policy-valid, unused code accepted; exact boundary behavior matches reviewed configuration |
| Admin factor operation across organization boundary | Denied; tenant admin cannot administer another tenant or global staff identity |
| Abuse attempts exceed policy limits | Throttled/monitored with no permanent attacker-triggered lockout |
| MFA policy/role change affects active sessions | Existing session assurance re-evaluated or revoked within approved policy |

## Approval prerequisites

1. Close P00-018 strategic/pilot gates and approve Phase 03, application stack and runtime.
2. Select and assess the identity provider; confirm factor enforcement, assurance claims, recovery, audit, region and data-processing behavior.
3. Ratify NFR-SEC-02 factor policy: required roles, broader user coverage, accepted methods, phishing-resistance requirements, rollout/grace behavior and step-up operations.
4. Approve secret/recovery-code storage, key management, session rotation/revocation, rate limits, audit retention and lost-factor/support processes.
5. Approve API/route/UI contracts; implement only against the selected provider and run the negative/security test matrix with synthetic identities.

## Related documents

- [Identity Architecture](./identity-architecture.md)
- [Authentication Strategy](./authentication-strategy.md)
- [Login & Session Management](./login-and-session-management.md)
- [Password Recovery](./password-recovery.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Authentication Foundation](../security/authentication-foundation.md)
- [Authentication Flows](../design/authentication-flows.md)
- [Authentication Screens](../design/authentication-screens.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)

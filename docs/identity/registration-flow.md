# InvoiceTruth Registration Flow

**Prompt:** P04-003 â€” User Registration & Account Creation  
**Status:** Proposed workflow only; self-service registration and implementation are not approved  
**Date:** 2026-12-01

## Scope and current state

This remains a candidate registration flow. The repository now has a runnable application and test suite, but self-service registration remains disabled until an approved identity proof and onboarding contract exist. Phase 03 and Phase 04 remain BLOCKED; see the current implementation inventory.

The source documents distinguish two related concepts:

- **Account registration:** establish or resolve a person's verified identity and InvoiceTruth user record.
- **Organization registration:** provision an independent tenant and grant its first Owner membership.

P00-012 FR-ORG-01 describes organization registration through verified email/phone OTP or SSO (Google/Microsoft), but P00-012 is draft. The design wireframe marks `/register` as a candidate route and explicitly says open self-service registration is not approved. The managed OIDC pattern has no selected provider. Therefore the anonymous public flow described here must remain unavailable until Product, Security, Architecture, Privacy/Legal and Operations approve its availability and method.

## Decisions and assumptions that remain open

| Topic | Current evidence | Required decision |
|---|---|---|
| Who may register | Open self-service is not approved; invitation/request-access alternatives appear in proposed flows | Product approves eligibility, availability, geography and invitation-only behavior |
| Authentication method | P00-012 draft mentions email/phone OTP or Google/Microsoft SSO; Phase 01 proposes managed OIDC without vendor selection | Approve method, provider/federation, region, data processing and outage/exit behavior |
| Account versus tenant creation | PRD FR-ORG-01 combines verification and tenant setup; wireframe says organization creation follows identity registration | Product approves whether account creation is separate, whether one flow creates both, and recovery for partial completion |
| Required fields | Wireframe shows identity contact and legal links; no approved field contract exists | Product approves minimum fields and validation; do not collect a password unless a credential design is explicitly approved |
| Terms acceptance | Wireframe shows Privacy/Terms links; no approved legal requirement or consent record is specified | Privacy/Legal define required notices, acceptance, version/evidence and jurisdiction behavior |
| Email verification | Provider-verified assertion or approved purpose-bound challenge is proposed | Approve provider, channel, expiry, resend/attempt limits and contact uniqueness/reuse policy |
| Duplicate handling | Requirements expect duplicate conflicts while security guidance requires avoiding account enumeration | Approve internal conflict semantics; public responses remain generic |
| Tenant first Owner | Phase 01 proposes first eligible creator as Owner; decision register says product rule needs confirmation | Approve eligibility, authority grant, recovery and last-owner protections |
| Abuse limits | Security guidance calls for layered throttling and monitoring | Approve endpoint-specific limits, challenge controls, alert ownership and privacy retention |

## Proposed workflow

### A. Entry and initiation

1. Expose a public registration entry only after Product approves open registration. Otherwise route the person to an approved invitation acceptance or request-access flow.
2. Present only approved authentication choices. Do not offer a local password field or password confirmation unless an application-managed credential design is separately approved. Under the current OIDC proposal, credentials are entered at the identity provider, not collected by InvoiceTruth.
3. Collect the minimum approved identity/contact fields. Validate email syntax server-side as well as in the browser; browser validation is usability only. Normalize according to the approved contact-identity policy, not an assumed universal lowercase rule.
4. Do not collect organization financial details or create a tenant until identity proof succeeds and the approved onboarding flow requires it. Keep legal consent fields conditional on an approved legal policy.

### B. Identity proof and duplicate-safe handling

1. Apply abuse controls before sending a challenge or redirecting to the provider. Use a generic response that does not disclose whether an account, verified contact or organization already exists.
2. For OIDC, use the approved Authorization Code + PKCE flow with one-time state/nonce, exact registered redirect URIs, strict issuer/audience/signature/expiry validation and callback replay defense. The provider must be selected and configured before this is implementable.
3. For an approved email/phone challenge, require short-lived, purpose-bound, single-use verification with atomic consumption, attempt/resend throttling and secret-safe delivery/logging. Do not invent a delivery provider or expiry/attempt threshold here.
4. Resolve identity by validated `(issuer, subject)` or the approved verified-contact identity policy. Never auto-link or merge accounts solely because email strings match. A duplicate or already-registered identity receives the same public-shaped acknowledgement; the user can proceed through sign-in/recovery without being told which internal condition occurred.
5. Invalid, expired, replayed, mismatched or unverified proof does not create an active user, session or tenant. Provide a generic retry/help path and record a security-safe outcome.

### C. Account creation and initial state

After valid identity proof, create or resolve the stable InvoiceTruth user identity using an idempotent operation protected by database uniqueness constraints once an approved database exists. Initial status and contact-verification state must follow the approved account lifecycle; do not infer global account status from a tenant membership or create a second user due to a uniqueness race.

Never accept client-supplied user ID, provider subject/issuer, account status, verification status, login timestamp, audit fields, roles or organization membership as writable registration data. Server-side code owns those fields. No password is stored in the proposed managed-IdP strategy.

### D. Organization provisioning and Owner grant

Only continue to tenant creation if the approved product flow explicitly includes organization setup. Collect the approved minimum business profile after verification. Validate and reserve the requested organization slug server-side with an atomic uniqueness constraint. Do not use the slug as the tenant security identifier.

Provision the organization, its initial eligible Owner membership, required intake-address/resource and audit/provisioning records atomically or through a durable, idempotent workflow with explicit compensation/recovery. Do not expose an active/success-shaped workspace until the tenant is usable. On conflict or partial failure, return generic safe guidance and allow a retry that cannot create duplicate tenants or silently grant a second Owner. The PRD's under-five-second target is a draft requirement and must be verified after the real dependencies and workflow are approved.

The initial Owner grant is a privileged action. It must have a documented eligibility rule, server-side authorization, audit event and tested uniqueness/race behavior. No client field may request an administrative role during ordinary account registration.

### E. Session and completion

After successful identity resolution, apply the current approved MFA policy. Establish an application session only using the approved session design; the Phase 01 proposal is a random opaque server-side browser session in a Secure, HttpOnly cookie with CSRF protection. Do not expose provider access/refresh tokens to browser code or local/session storage. Rotate session state after authentication and organization selection, and revalidate membership before entering a tenant workspace.

Show completion only after authoritative account and any requested tenant provisioning succeeds. A verified account with no organization should go to the approved onboarding/invitation/workspace-resolution state, not receive default access to a tenant.

## Validation and response behavior

### Input validation

- Validate required fields against the final approved registration contract on the server.
- Validate email syntax with a maintained standards-aware validator if the chosen stack provides one; do not treat syntactic validity as proof of mailbox control.
- Enforce length and request-body limits once approved; reject unknown fields and avoid echoing submitted secrets or full sensitive values in errors.
- Treat client validation as UX only. All account, provider, uniqueness, consent and authorization rules are enforced by the backend.
- Password policy and hashing are **not applicable** to the proposed managed-IdP flow. If application-managed passwords are approved later, require a separate credential design with a vetted password hash, recovery, breach/abuse defenses and never plaintext storage.

### Safe public responses

Use a generic acknowledgement for registration initiation and duplicate conditions, such as â€œIf the request can be completed, instructions will be sent.â€ Match status, body shape and observable work as closely as practical so responses do not become an account-existence oracle. Do not reveal whether an email is registered, unverified, suspended, already linked, or belongs to an organization.

Do not claim registration succeeded until proof and required provisioning are authoritative. Validation errors may identify safe field-format issues, but must not echo OTPs, provider codes, passwords, tokens or secret-bearing query values. Use the approved central API error contract when one is ratified; the current API conventions remain proposed.

## Abuse protection

Apply layered, configurable, endpoint-specific protections to initiation, verification, resend and provider callback operations. Candidate dimensions include network source, normalized contact, provider/client, challenge/session and operation cost. Use bounded attempts, backoff or temporary throttles, replay prevention, bot controls only where justified, provider-side limits, anomaly monitoring and operational alerting. Avoid permanent lockout an attacker can trigger against a victim. Thresholds, CAPTCHA/challenge policy, retention and alert actions are unresolved and must not be guessed into code.

Responses should include a retry delay only where known and safe under the approved API contract. Logs and metrics may contain event category, safe correlation ID, result, provider identifier and coarse abuse signals, but never passwords, OTPs, auth codes, tokens, cookies, full provider payloads or unnecessary contact data. Do not put secrets in URLs, referrers, analytics or traces.

## Audit events

Record registration initiation/result, verification success/failure at safe granularity, identity resolution/link decisions, account creation, organization provisioning, initial Owner grant, conflict/compensation, and abuse throttling. Include timestamp, outcome, actor/subject where known, correlation, provider issuer (not token), and reason code. Audit records must not contain passwords, OTPs, callback codes, tokens, cookies, raw provider responses or unnecessary PII. Define retention, access and integrity controls before implementation.

## UI behavior (design only)

The Phase 02 wireframe proposes a focused identity form, legal links, a verification action, sign-in link, disabled-submit loading state, generic non-enumerating result, and success only after verification. These are design proposals, not an approved route or implementation contract.

When the route and method are approved, the UI should:

- Show only enabled identity methods; show no password field for OIDC-only registration.
- Explain which minimum fields are required and provide accessible inline format errors without implying that an email is registered.
- Disable duplicate submission while pending and preserve only safe fields after recoverable failures.
- Show neutral pending/success guidance that does not confirm account existence; distinguish provider outage or a confirmed provisioning failure without exposing internal details.
- Link to approved Privacy/Terms content. Capture acceptance only if Legal requires it, with the approved version and evidence model.
- Never treat frontend route protection or hidden controls as backend security.

No registration UI can be built from the current repository: there is no frontend source tree or approved route contract.

## Required tests after implementation approval

These are acceptance cases, not test results. No executable tests can run in the current repository.

### Positive cases

- Valid approved identity proof creates exactly one user with the approved initial status and verification state.
- Successful first-tenant onboarding creates exactly one organization, one eligible initial Owner membership and required audit/provisioning records.
- Safe retry after an idempotent transient failure does not duplicate user, tenant, slug reservation or Owner grant.
- Verified account without an organization receives only the approved onboarding/invitation/workspace-resolution path.

### Negative/security cases

- Invalid email syntax, missing required field, unknown/protected field, oversized request and malformed provider result are rejected server-side.
- Bad issuer/audience/signature/state/nonce/redirect, expired or replayed callback, or failed/unverified contact creates no active account/session/tenant.
- Duplicate and unknown contact initiation responses do not disclose account existence by body, status or material timing difference.
- Duplicate simultaneous submissions and slug races do not create duplicate users, organizations or initial Owner memberships.
- Caller cannot set user ID, provider identity, verification/account status, role, organization ID as authorization, login timestamp or audit metadata.
- Contact-string match never links two identities; linking requires the separately approved proof/reauthentication flow.
- Abuse limits throttle initiation, verification and resend, while an attacker cannot permanently lock a target account.
- No password, OTP, auth code, token, cookie, provider payload or full contact secret appears in logs, errors, traces, browser storage or analytics.
- Provisioning failure does not return a success-shaped workspace or leave an apparently usable partial tenant; retry/compensation is safe and audited.
- Tenant A cannot select Tenant B or receive any tenant access without an active authorized membership; no default Owner/admin role is granted from client input.

## Approval and implementation prerequisites

Before endpoint or UI implementation:

1. Close P00-018 decisions and pilot gates; approve the Phase 03 foundation and an executable project stack.
2. Ratify product registration eligibility and whether account creation and organization provisioning are one flow; resolve the `/register` route and API contract.
3. Select and approve an identity provider/method, region, processing terms, verification/recovery behavior and provider outage policy.
4. Approve user/contact uniqueness and lifecycle, initial account state, first Owner rule, tenant provisioning transaction/recovery model and slug behavior.
5. Approve legal notice/terms requirements, abuse limits, audit retention and MFA/session policy.
6. Implement service/API/UI only on the approved stack, then execute the positive and negative acceptance matrix against isolated synthetic test identities and database.

## Related documents

- [Identity Architecture](./identity-architecture.md)
- [Authentication Strategy](./authentication-strategy.md)
- [User Data Model](./user-data-model.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Authentication Flows](../design/authentication-flows.md)
- [Registration Wireframe](../design/wireframes/01-public-identity-onboarding.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)

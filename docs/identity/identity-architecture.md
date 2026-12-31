# InvoiceTruth Identity Architecture

**Document:** P04-001 / Identity Architecture Investigation  
**Status:** Approved as logical architecture (implementation scoped to available foundation)  
**Date:** 2026-12-02  
**Scope:** Identity, organization membership, authorization and tenant context  
**Approver:** Product Owner (Phase 3 foundation approval)

## Executive summary

Adopt a provider-neutral, managed OpenID Connect (OIDC) pattern for human authentication, with Authorization Code + PKCE for browser sign-in. InvoiceTruth owns its product user, organization, membership, role and authorization records. The identity provider (IdP) authenticates a person; it does not decide which InvoiceTruth tenant data that person may access.

For the browser application, use a server-managed opaque session in a secure, HttpOnly cookie. Keep provider tokens server-side only when needed. Treat every organization identifier from a URL, header or request body as a selector that must be checked against the authenticated user's current membership. Construct tenant context on the server, authorize each protected operation, and apply tenant constraints again in repositories and the database.

This document is approved as a **logical architecture**. It authorizes
implementation of the database schema, repository layer, API routes, and
tenant-context foundation that does not depend on a selected OIDC provider.
Provider selection, session store wiring, MFA policy, and production deployment
remain gated on P00-018 strategic decisions and vendor due diligence.

Implementation status update (2026-12-03): the repository now contains a FastAPI/React application, PostgreSQL models and migrations, provider-neutral OIDC routes, opaque database-backed sessions, authorization checks, and SQLite API tests. No provider is selected, migrations are not live-applied, and Phase 03/04 gates remain blocked. This logical architecture does not clear those gates.

## Investigation findings

- **Phase 01:** [P01-016 Authentication & Authorization Architecture](../architecture/authentication-architecture.md) proposes managed OIDC, Authorization Code + PKCE, server-side browser sessions, app-owned memberships and tenant authorization. It explicitly selects no vendor and remains proposed for review.
- **Phase 03:** [Completion report](../engineering/phase-03-completion-report.md) and [validation results](../engineering/phase-03-validation-results.md) contain historical statements that no auth implementation or runnable foundation exists; those statements predate the implementation follow-up and are superseded by the current status inventory. Phase 03 is BLOCKED.
- **Existing authentication technology:** Generic Authlib OIDC routes and database-backed server sessions exist, with provider selection/configuration still absent. See the current implementation status for scope and validation limits.
- **Governance:** P00-018 is CONDITIONAL GO and blocks coding/provisioning pending D-01, D-02, D-04, D-05, D-07, D-16 and its OCR/customer validation gates. Identity-provider region, subprocessors, data processing, and operating model depend especially on deployment and residency decisions.
- **Existing relevant design:** Phase 01 proposes PostgreSQL with tenant-aware RLS, request-scoped server-created TenantContext, tenant-owned user/membership data, and per-operation authorization. Tenant context and per-operation authorization have partial implementation; database RLS and production approval remain unverified.

## Identity provider and authentication flow

### Proposal

Use a managed OIDC provider selected through a later vendor and residency review. Support only an approved provider integration; do not add an unapproved local-password fallback. Use OIDC Authorization Code + PKCE, one-time `state` and `nonce`, exact redirect URI matching, issuer/audience/signature/expiry validation, callback replay protection, and CSRF protection for state-changing application requests. Fail closed if callback validation or required provider checks cannot complete.

The provider returns a validated `(issuer, subject)` identity. Store that pair as an external identity link to a stable InvoiceTruth user ID. Treat email as mutable contact data, not a primary identity key. Never auto-link identities solely because email strings match. Linking another identity requires recent reauthentication and proof of control of both identities.

Use a separate identity boundary for platform staff. Staff authentication and session controls must not confer tenant-data access. Support access to tenant records is denied by default; any future exception needs a separate approved, tenant-scoped, time-limited and audited grant.

### Managed IdP versus application-managed authentication

| Approach | Advantages | Costs and risks | Assessment |
|---|---|---|---|
| Managed OIDC IdP | Delegates credential storage, sign-in protocol operation, verification and recovery capabilities to a specialist; supports federation and MFA; reduces custom authentication code | Vendor/region/subprocessor dependency; outage and account lifecycle dependency; contract, data residency, availability, export and migration review required; provider configuration errors remain InvoiceTruth risks | **Preferred proposal**, consistent with Phase 01; vendor is not selected |
| Application-managed passwords and recovery | Greater control over UX and identity lifecycle; avoids a single hosted IdP dependency | InvoiceTruth must safely implement password hashing, reset, verification, breach/abuse defenses, MFA, credential stuffing defenses, monitoring and operational response; larger attack surface and support burden | **Not selected.** Do not implement as a fallback without a separately reviewed and approved ADR |
| Federated enterprise identity | Supports customer-managed workforce policy and lifecycle | Requires tenant/provider connection binding, issuer and domain verification, safe JIT provisioning, claim mapping, recovery boundary and misconfiguration controls | Possible later capability; not in the initial identity foundation absent product approval |

Provider due diligence must cover launch-region availability, data location and subprocessors, assurance and incident processes, MFA/recovery features, rate limits, tenant isolation, service availability, audit export, deletion/export, key rotation, outage behavior, pricing, contractual terms, and migration/exit path. Do not claim certification or compliance based on vendor claims alone.

## User, organization and membership model

### Core records

- **User:** Stable internal identifier, lifecycle state, profile, timestamps and verified contact points. Global account suspension is separate from tenant membership suspension.
- **ExternalIdentity:** Internal user ID plus unique `(issuer, subject)`, provider metadata needed for safe lifecycle management, and link/unlink audit history. No raw tokens in this record.
- **Organization:** Independent tenant with immutable internal ID and active/suspended/closed lifecycle state. Slug is a display/routing selector, not a security boundary.
- **Membership:** `(user_id, organization_id)` relationship, status, role/capabilities, optional entity/branch scope, invitation provenance and authorization version. One user may have memberships in multiple organizations.
- **Session:** Random opaque identifier whose server-side record references the user and selected organization context. Session state is revocable and not a substitute for live authorization.
- **Invitation:** Tenant-bound, recipient-bound, exact-scope, single-use invitation. Store only a token hash; expiry is 72 hours per PRD FR-ORG-04. Acceptance requires authenticated identity and verified invited contact.
- **Audit event:** Append-only security event for identity, membership, privilege, recovery and support-access changes.

Apply database uniqueness and referential constraints to prevent duplicate identity links and duplicate active memberships. Tenant data records carry non-null tenant IDs; cross-tenant references must be prevented structurally as well as in application logic. The exact schema and migration tooling await database approval.

### Registration and first owner

Registration begins only through an approved verified contact challenge or approved OIDC sign-in. Avoid account-enumerating responses. Provision organization, initial eligible Owner membership, identity link and audit event atomically or with a durable idempotent workflow and explicit failure recovery. Uniqueness races must not leave a usable partial tenant. Do not silently grant admin rights: the first Owner grant is a named, audited product rule and must be confirmed against the approved onboarding policy. Apply the PRD provisioning-time target only once its workflow and dependencies are defined and verified.

## Authentication, sessions and tokens

### Browser

After the OIDC callback is validated and exchanged server-side, issue a cryptographically random opaque session ID. Store session state server-side in a shared revocation-capable store. The cookie should be host-only where practical, `Secure`, `HttpOnly`, and `SameSite=Lax` or stricter as compatible with the approved callback design. Use anti-CSRF tokens and appropriate Origin validation for state-changing requests. Logout invalidates server-side state and clears the cookie.

Rotate the session identifier after authentication, step-up authentication, organization switch, recovery and privilege changes. Enforce idle and absolute expiry. Proposed initial values in P01-016 (30 min idle / 12 h absolute for members; 15 min / 8 h for privileged staff) are illustrative and **not approved policy**. Revoke sessions following logout, global suspension, membership deactivation where applicable, role downgrade, organization suspension, recovery, suspected compromise and administrative revocation. PRD requires deactivated-user sessions to stop working within 60 seconds; use shared revocation/version state and verify this with an implementation test.

Do not keep access or refresh tokens in browser JavaScript, local storage or session storage. If provider tokens are needed for an integration, keep them encrypted server-side, narrowly scoped, access-controlled and rotated/revoked according to provider capabilities. Do not issue a refresh token to the browser.

### Other clients

Native clients or public APIs are not approved by this proposal. If later approved, use short-lived audience-restricted access tokens and an explicitly reviewed refresh-token profile (rotation, reuse detection, revocation, protected client storage). Each service must still resolve current product membership/capability; token claims do not grant tenant access. Workload identities should use short-lived workload credentials, not copied user refresh tokens.

## Authorization model

Authentication answers who the actor is. Authorization answers what that actor may do to which resource, in which organization and scope. Resolve authorization using current InvoiceTruth records on every protected operation:

1. Validate the application session or approved client credential and resolve the stable user/service identity.
2. Treat requested organization ID/slug as an untrusted selector. Verify the organization exists and is active and the actor has a current active membership (or an explicitly authorized workload grant).
3. Resolve capabilities from the approved role/permission policy and entity/branch scope. Do not trust IdP role/group claims, client claims or cached browser state as grants.
4. Authorize the requested action on the specific resource, including ownership/tenant scope and high-impact policy requirements such as step-up MFA.
5. Create a server-only TenantContext and pass it through the use case, repository and transaction. Missing context must fail closed.
6. Constrain reads and writes by tenant and applicable entity/branch scope in repositories and database RLS. A missing tenant context yields no tenant rows or a hard failure.

Roles are bundles of explicit capabilities, not implicit access to all tenant features. Membership in one organization never authorizes access to another. Tenant administrators administer only their own membership/organization controls and gain financial approvals or broad data access only through explicit capabilities. Platform operations roles grant no default tenant access.

## Tenant context and isolation

The browser may select an organization, but only the backend can establish trusted tenant context after membership validation. Do not accept a client-supplied tenant value directly into a database session, cache key, storage path or worker job as authorization.

Use defense in depth consistent with [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md): non-null tenant IDs on tenant-owned rows; tenant-consistent foreign keys; tenant-aware repositories requiring a non-optional context; transaction-local database RLS using a restricted runtime role; tenant-prefixed private object references resolved through authorized metadata; tenant-scoped cache/search keys; and verified tenant provenance on asynchronous jobs. Explicit cross-tenant platform operations, if ever approved, use a separate narrowly scoped audited path.

## Email verification and recovery

Prefer provider-managed verification and recovery flows. A contact is verified only after an accepted provider assertion or successful short-lived, single-use challenge. Recovery may use only an already verified factor or an independently verified provider process. Responses should not reveal whether an account exists. Rate-limit requests and attempts; bind codes to purpose/contact/session, expire and consume atomically, and never log code material.

Changing a verified contact requires recent reauthentication, proof of the new contact and notification to the old verified contact when available. Recovery revokes application sessions and relevant provider token families, notifies existing verified contacts, records an audit event and requires MFA re-enrollment if the assurance level changed. Support staff cannot assert identity on behalf of a user.

## MFA and abuse controls

P00-012 FR-ORG-05 requires MFA, but the acceptable factors, enrollment/grace policy and rollout are unresolved. Proposed baseline: require MFA for organization users, with step-up for role grants, financial approvals, sensitive exports, integration secret changes, recovery and support access. Require MFA for all platform staff, preferring phishing-resistant factors where supported. Recovery must not silently lower assurance; single-use recovery codes are stored only in protected form and revealed once.

Protect sign-in, registration, verification, recovery, invitation and MFA endpoints with layered limits by IP, account/contact, provider and operation; escalating delays or temporary throttles; bot/automation controls where justified; generic responses; monitoring and alerting. Avoid permanent lockout that an attacker can trigger against a victim. Thresholds, duration, CAPTCHA policy and notification behavior require abuse/security review. Record outcomes without logging credentials, OTPs, tokens, cookies or recovery codes.

## Audit and operational boundaries

Record registration, authentication result, verification, identity link/unlink, session creation/rotation/revocation, MFA enrollment/removal/recovery, membership/invitation changes, role/capability grants, account and organization suspension, recovery, step-up result, and support-grant lifecycle. Include actor/subject, tenant where known, timestamp, outcome, reason, correlation and policy/session reference. Keep audit data access controlled and alteration-resistant. Never include secrets or unnecessary financial/document content.

## Threat-to-control summary

| Threat | Principal controls in the proposal | Residual concern / verification needed |
|---|---|---|
| Credential theft / account takeover | Managed IdP, MFA, verified contacts, secure recovery, suspicious-activity monitoring, generic responses | Provider assurance, phishing resistance, recovery strength and user support process need review |
| Session hijacking / fixation | Opaque server-side session, TLS, Secure/HttpOnly cookie, rotation, CSRF protection, idle/absolute expiry, revocation | XSS remains material; CSP and frontend security need approval; shared-store behavior must be tested |
| Brute force / credential stuffing | Endpoint throttles, provider protections, adaptive abuse controls, monitoring, no permanent attacker-triggerable lockout | Limits and alert thresholds require threat-informed tuning |
| Privilege escalation | App-owned role/capability data, explicit audited grants, least privilege, step-up, last-owner protection | Role matrix and maker/checker requirements need product/security approval |
| Cross-tenant access | Server-validated membership, per-resource authorization, mandatory TenantContext, RLS and tenant-scoped dependent systems | RLS is not protection against arbitrary SQL under a role allowed to choose tenant context; test every data path |
| Token replay / theft | OIDC state/nonce and callback replay checks; no browser bearer/refresh tokens; server-side revocation | Provider token rotation/reuse detection and client-specific profiles depend on chosen provider |
| Insecure account recovery | Verified independent factor, rate limits, generic responses, session revocation, notifications and audit | Provider recovery process and exception handling require due diligence |
| IdP outage / compromise | Fail-closed sign-in, session revocation, scoped integration and incident playbooks | Availability, exit strategy, key compromise and tenant blast radius require provider review |

## Approval conditions and next steps

This proposal may be approved as a logical architecture independently of a vendor, but it does not authorize implementation. Before implementation, owners must close the P00-018 gates, approve the stack/deployment and data-residency context, select and assess the IdP, decide MFA/session/abuse policy, approve role and support-access matrices, and define a testable database/session-store architecture. Security review must include negative authorization and cross-tenant tests. No production-readiness or compliance claim is made.

## Related sources

- [P01-016 Authentication & Authorization Architecture](../architecture/authentication-architecture.md)
- [Tenant Isolation Strategy](../architecture/tenant-isolation-strategy.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [Phase 03 Validation Results](../engineering/phase-03-validation-results.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

# InvoiceTruth Account Settings

**Prompt:** P04-008 â€” User Profile & Account Settings Management  
**Status:** Proposed account-settings contract only; API and UI are unapproved  
**Date:** 2026-12-01

## Scope and implementation status

This document defines a candidate boundary for personal profile and security settings. It does not create endpoints, services, validation schemas, UI, persistence models, session-management code, or executable tests. Repository status update (2026-12-03): backend, frontend, database models/migrations, tests and provider-neutral OIDC/server-session code now exist. The specific lifecycle in this proposal remains unavailable or partial as recorded in the Phase 04 implementation status. Phase 03 and Phase 04 remain BLOCKED; see the current completion reports before treating this proposal as implementation evidence.

The existing Phase 02 settings design places personal profile, password/MFA, linked identity and active-session controls under the user profile, separate from organization settings and platform operations. Phase 01 authentication architecture is proposed, not approved. The account identifier, fields, preference schema, contact uniqueness, deletion/retention policy and authentication provider remain open.

## Authorization and field ownership

The account settings surface operates on the authenticated principal resolved by the server. It must not accept a caller-selected `user_id` as authority. A user may read/update only their own permitted profile and preferences unless an explicit administrative capability and policy authorize a narrowly scoped operation.

Organization membership and roles are not personal profile fields. An account user cannot modify their own organization role, capability grants, membership state, Owner status, account-security flags, provider identity reference, verified status, timestamps, last-login data, audit metadata, or another user's profile through this interface. Organization administrators use tenant-scoped membership management; they do not gain access to personal credentials, MFA secrets or global account recovery.

All reads and writes require authentication and current account/session validation. Sensitive changes require recent reauthentication or step-up according to approved policy, CSRF protection for cookie-authenticated mutations, server-side field allowlists and append-only security audit. Frontend route checks are not authorization controls.

## Profile retrieval and updates

### Proposed user-visible fields

Only fields approved for a real product use case should be stored or exposed. Candidate profile fields include display name and verified contact summaries. Locale/time zone or other preferences may be added only after Product approves supported values and behavior. The repository does not currently approve a profile field contract.

The profile response must be a public DTO and exclude internal security metadata, provider `(issuer, subject)` references, session identifiers, challenge state, audit internals and secrets. Mask contact values where full display is not necessary. Do not expose last-login or account-status details to unauthenticated callers.

### Update rules

- Accept only explicit allowlisted editable fields; reject unknown and protected fields instead of silently ignoring them.
- Treat display-name updates as profile data only; they do not change login identity, verified contact, permissions, audit attribution or organization ownership.
- Validate field types, lengths and allowed preference values on the server. Do not mass-assign a request into an identity/security model.
- Use optimistic concurrency/version checks if the approved API and persistence design supports concurrent editing; return a safe conflict for stale updates.
- Audit security-sensitive changes and record only the changed field category and safe before/after representation. Avoid copying unnecessary personal data into logs.

Preference controls may affect only supported user experience/notification choices. They must not suppress required security notices, security audit events, legal notices, or organization-level workflow records. Channel availability and categories are not implemented or approved.

## Email/contact change workflow

An email/contact update is a security-sensitive identity operation, not a plain profile edit:

1. Require an authenticated account and recent reauthentication/step-up as policy requires.
2. Start a pending change for the new contact without replacing the current verified contact.
3. Prove control of the new contact using the approved provider or verification flow. A matching email string alone does not link identities or establish control.
4. Apply approved uniqueness/conflict policy without revealing another account's existence. Reject or safely resolve duplicate identity claims; never silently merge accounts.
5. On successful proof, atomically update the contact and its verification state, invalidate pending challenges for the previous transition, and audit the change.
6. Notify the old verified contact when supported and required. Notification must not expose reset codes or grant authority.
7. Revoke or revalidate sessions and linked-provider state if the approved security policy requires it. The change does not alter organization memberships or roles.

Exact verification method, contact uniqueness, transition race handling, notification content and provider are unresolved. See [Email Verification](./email-verification.md).

## Password and identity credentials

Under the proposed managed OIDC architecture, InvoiceTruth does not collect, store, or change a user's password. Password change/reset is owned by the selected identity provider. A profile page must not show an active password-change form unless local-password authentication is separately approved. See [Password Recovery](./password-recovery.md).

If local credentials are approved later, require a separate credential design for hashing, policy, breach defenses, recovery, session revocation, audit and tests. Never store plaintext passwords, send an existing password, or log credentials. Identity linking/unlinking is also a separate reauthenticated and audited flow; it must not be exposed as a casual profile edit.

## Active sessions and revocation

If the selected session architecture supports it, show the user's own active application sessions with only safe metadata needed for recognition (for example, device/browser summary, approximate last activity, created time and current-session marker). Do not expose raw session IDs, cookies, IP history beyond approved privacy need, provider tokens or secret device fingerprints.

The user may revoke an individual other session or all their sessions, subject to the approved session-store and policy. Protect these actions with CSRF defenses and recent authentication/MFA where required. Revoke server-side session state, not merely the browser cookie. Current-session logout clears the cookie after invalidation; other sessions must stop working when their server-side records are revoked. Provider sessions/tokens are separate and require provider-specific behavior.

Organization administrators may revoke a member's InvoiceTruth access only through scoped `membership.manage` controls. This is distinct from the member's personal all-session control and may not inspect or reset that user's secret factors. Membership removal in one organization cannot authorize cross-tenant access or silently alter unrelated memberships.

The PRD specifies active session deactivation within 60 seconds for a deactivated user. Do not claim that behavior until the shared invalidation mechanism is implemented and measured. Session listing/revocation support itself remains conditional on the selected provider/store architecture.

## Account deactivation, closure and deletion

Distinguish the following operations:

- **Organization membership offboarding:** A tenant administrator with the correct grant may deactivate/remove a user from that organization. Preserve historical documents, approvals and actor attribution. Revoke that organization's access within the approved interval; do not globally suspend the user's other memberships.
- **User-requested account deactivation/closure:** A global identity lifecycle request requiring authentication, explicit confirmation, session revocation and safe notification. It affects all memberships and must not be presented as a routine profile toggle.
- **Data deletion/anonymization:** A separate policy process governed by privacy/legal obligations, financial audit needs, retention schedules, legal holds, backups and downstream processors. Account closure does not imply immediate hard deletion of all records.
- **Organization/tenant offboarding:** A separate Owner-controlled workflow and is not available through personal account settings.

The repository has no approved retention, statutory basis, legal-hold handling, anonymization strategy, backup deletion timeline or data-subject request process. Do not choose a universal retention duration or promise permanent deletion. Before implementation, Privacy/Legal and Product must define what personal data can be erased/anonymized, which attribution/audit records must remain, how linked identities and integrations are removed, how backups age out, and how pending exports/jobs are handled. The account closure flow must report only a policy-backed result and track asynchronous work to completion.

Do not let a user self-deactivate if doing so would violate a product-approved last-Owner continuity rule; provide the explicit ownership-transfer/offboarding path. This is not permission to block a legally required privacy request; distinguish organization continuity from the separate privacy/legal process.

## Proposed API and UI contract

No endpoint, route, error contract or profile UI is approved. Candidate operations are:

- Read and update the current user's allowlisted profile/preferences.
- Begin and confirm a verified-contact change.
- List and revoke the current user's sessions where supported.
- Start an authenticated account-closure request and view its authoritative status after policy is approved.
- Redirect to provider-owned password/security controls when available.

Exact paths, methods, schemas and response codes must be ratified with the API and route contracts. Avoid endpoints that take arbitrary `user_id` for personal self-service. Session IDs and contact verification secrets never appear in request paths or responses except where a separately approved, one-time challenge requires a secret proof.

The UI should separate profile/preferences from security-sensitive settings, explain impact before contact changes/session revocation/closure, require confirmation and reauthentication where policy requires, and show only controls actually implemented and authorized. No interface is created because no frontend source tree or approved route contract exists.

## Audit events

Record display/contact/preference changes as required by the approved data policy; email change start/success/failure; identity link/unlink; session listing/revocation; account deactivation/closure request and lifecycle outcome; and authorization denial for protected-field/self-escalation attempts at an appropriate safe granularity. Include actor, subject, event time, outcome, reason, correlation and tenant where relevant. Never log credentials, challenge secrets, cookies, provider tokens or full security URLs. Define retention and access controls before implementation.

## Required tests after approval

These acceptance cases are not all verified. Current automated evidence is summarized in the Phase 04 completion report; provider-backed and PostgreSQL behavior remains outstanding.

| Scenario | Expected result |
|---|---|
| User reads/updates own allowed profile field | Allowed; validated, scoped and audited as required |
| User supplies another user's ID | Denied or ignored by a contract that does not allow target selection; no other profile data disclosed |
| User submits own organization role, permissions, security flag or verification state | Rejected; no privilege or identity-state change |
| User submits protected provider/session/audit/timestamp fields | Rejected; fields do not appear in public response |
| Email change without reauthentication or proof of new contact | Rejected; old verified contact remains authoritative |
| Duplicate contact/identity claim | Safe generic conflict; no auto-link or account enumeration |
| Concurrent contact change or replayed verification | At most one valid transition; obsolete proofs rejected |
| Password change attempted while provider-managed credentials are configured | Redirected/disabled per approved provider behavior; no local password collected |
| User revokes another active session | Server-side session is unusable; no token/ID disclosure |
| User requests logout-all | Only caller's sessions revoked; another user's sessions unaffected |
| Tenant admin accesses member's secret factor/profile outside explicit policy | Denied and audited; no secret disclosure |
| Org A member/admin attempts to affect Org B membership/profile | Denied; cross-tenant non-disclosure |
| Account closure request with active ownership/legal hold | Follows approved transfer/legal workflow; no false deletion success |
| Deactivation vs. privacy deletion | Correctly distinct semantics; audit/retention policy honored |
| Secret-sentinel scan | No password, challenge, token, cookie or secret metadata appears in logs/traces/errors |

## Approval prerequisites

1. Close P00-018 strategic and pilot gates and approve Phase 03 foundation, runtime and API conventions.
2. Approve the identity provider, session architecture, profile/contact field contract and notification channels.
3. Approve email-change verification/uniqueness and contact-notification behavior.
4. Approve session listing/revocation policy and verify revocation timing.
5. Obtain Privacy/Legal and Product approval for account closure, deletion/anonymization, financial audit attribution, retention, legal holds and backup lifecycle.
6. Approve UI/routes and then implement with positive and negative authorization, replay, session-revocation and deletion-policy tests.

## Related documents

- [Identity Architecture](./identity-architecture.md)
- [User Data Model](./user-data-model.md)
- [Identity Decision Register](./identity-decision-register.md)
- [Email Verification](./email-verification.md)
- [Password Recovery](./password-recovery.md)
- [Login & Session Management](./login-and-session-management.md)
- [Organization Settings](../design/organization-settings.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Phase 03 Completion Report](../engineering/phase-03-completion-report.md)
- [P00-018 Risk & Feasibility Assessment](../P00-018-Risk-Feasibility-Assessment.md)

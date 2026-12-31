# InvoiceTruth Identity Decision Register

**Document:** P04-001 / Identity Decision Register  
**Status:** Decision inventory; approval ledger below records unresolved upstream identity approvals  
**Date:** 2026-12-03  
**Approver:** No identity provider/vendor approval recorded

This register separates proposed logical patterns and implementation evidence from decisions approved by an authorized owner. The user confirmed Phase 02 design-system approval, but did not select an identity provider or approve production security/deployment decisions. Generic OIDC/session implementation exists; implementation does not itself constitute approval.

## Decisions

| ID | Decision | Outcome | Status | Owner(s) to approve | Dependencies / closure evidence |
|---|---|---|---|---|---|
| ID-01 | Identity ownership | Provider authenticates; InvoiceTruth owns stable user, organization, membership, role/capability and tenant lifecycle records | Approved for foundation | Architecture, Security, Product | Align with P01-016 and approved product lifecycle |
| ID-02 | Identity provider pattern | Managed OIDC; provider-neutral interface; no vendor selected | Approved (pattern); vendor pending | Architecture, Security, Privacy/Legal, Operations | D-01, D-02, D-07; vendor due diligence, data terms, region and exit plan |
| ID-03 | Browser authentication flow | OIDC Authorization Code + PKCE with one-time state/nonce, strict callback validation and replay defense | Approved (flow); provider pending | Security, Architecture | Provider and deployment configuration; callback threat review |
| ID-04 | Browser session | Random opaque server-side revocable session in Secure/HttpOnly cookie; CSRF protections; no browser bearer/refresh tokens | Approved (pattern); store pending | Security, Architecture, Operations | Approved session-store, cookie, CSRF, expiry and revocation design |
| ID-05 | Native/public API token model | Out of initial scope; any future bearer access/refresh model needs its own decision | Deferred | Product, Architecture, Security | D-16 and approved client/product scope |
| ID-06 | Password handling | No application-managed password store or fallback in proposed initial design | Approved | Security, Product | If reconsidered, separate threat review and credential lifecycle ADR |
| ID-07 | External identity key/linking | Stable internal user ID; unique `(issuer, subject)` link; never auto-link solely by email | Approved | Architecture, Security | Schema constraints, linking/recovery workflow and migration tests |
| ID-08 | Multi-organization membership | One user may have multiple independently scoped memberships; organization selected after authentication and revalidated server-side | Approved | Product, Architecture, Security | Confirm organization/entity scope and membership lifecycle in approved product contract |
| ID-09 | Role and authorization model | InvoiceTruth-owned role-to-capability policy, evaluated in active organization and resource scope on every protected operation | Approved for foundation | Product, Security, Architecture | Approve role matrix, capability catalog, SoD/maker-checker rules and audit policy |
| ID-10 | Tenant context and isolation | Server-created mandatory TenantContext; tenant-aware repositories; database RLS and dependent-system scoping as defense in depth | Approved for foundation | Database, Security, Architecture | Approve database/deployment; define roles/RLS and test no-context/cross-tenant behavior |
| ID-11 | Email/contact verification | Provider-verified assertion or purpose-bound, short-lived, single-use challenge; generic responses and rate limits | Provider pending | Security, Product, Operations | Provider capability, channel/region, contact-change workflow and thresholds |
| ID-12 | Account recovery | Provider-managed verified recovery; revoke sessions/tokens, notify verified contacts, audit; no support impersonation | Provider pending | Security, Product, Operations | Provider assurance review, recovery exceptions and support runbook |
| ID-13 | MFA | FR-ORG-05 requires MFA; proposed MFA for all organization users and staff, step-up for high-impact actions | Policy pending | Security, Product, Operations | Choose factors, rollout/grace, lost-factor recovery, phishing resistance and step-up freshness |
| ID-14 | Abuse protection | Layered endpoint-specific throttling and monitoring; no permanent attacker-triggerable lockout | Approved (pattern); thresholds pending | Security, Operations | Threat-informed limits, alert response, provider controls and challenge policy |
| ID-15 | Session lifetime and revocation | Idle + absolute expiration; revoke on security/lifecycle events; satisfy PRD <=60-second deactivation revocation | Approved (pattern); values pending | Security, Product, Operations | Approve values, store/event topology and prove revocation timing |
| ID-16 | Identity audit events | Append-only security audit for identity, session, MFA, recovery, membership, privilege and support-grant lifecycle; exclude secrets | Approved for foundation | Security, Product, Operations | Approve retention, access, integrity and alerting controls |
| ID-17 | First organization Owner assignment | Only explicit, verified and audited provisioning rule can grant initial Owner; protect last-owner continuity | Approved (rule); product confirmation pending | Product, Security, Architecture | Approve eligibility, atomic/idempotent provisioning and ownership-transfer flow |
| ID-18 | Platform staff identity boundary | Separate staff identity/session boundary, named accounts, MFA and least privilege; no default tenant-data access | Approved (boundary); roles pending | Security, Operations, Product | Approve staff roles, support-grant process and audit separation |

## Approval ledger

| Approval item | Current record |
|---|---|
| Logical architecture approved | The Phase 04 architecture document records logical approval; historical authority/conditions conflict with the decision ledger and require reconciliation before production use |
| Authentication strategy approved | The strategy document records logical approval; historical authority/conditions conflict with the decision ledger and require reconciliation before production use |
| Identity provider/vendor selected | No; provider deliberately unselected |
| MFA and recovery policy approved | No; PRD requires MFA but detailed policy is open |
| Session store/lifetime policy approved | No |
| Role/capability matrix approved | Existing Phase 01 proposals only; approval record not found |
| Generic OIDC/session implementation | Present in repository; provider remains unselected; production enablement not approved |
| Phase 02 design-system approval | User explicitly confirmed on 2026-12-02; recorded in design reports |
| Production identity implementation authorized | No evidence; Phase 03 remains BLOCKED |

## Gate and change control

Record each approval with decision ID, outcome, owner name/role, date, evidence/link, scope, and any conditions. A proposed outcome must not be presented as approved because this register exists. Changes to provider, session/token model, identity linking, recovery, MFA, role semantics, tenant context or cross-tenant operational access require security and architecture review and updates to the associated threat model and tests.

P00-018 closure is a separate prerequisite for coding/provisioning; approval of this logical architecture alone does not satisfy it. Revisit this register when strategic gates close and before implementation choices become permanent.

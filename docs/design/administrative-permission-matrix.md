# InvoiceTruth Administrative Permission Matrix

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-032 - IntegrationHub, Administration & Settings Design  
**Status:** Proposed mapping; server-side authorization policy is authoritative  
**Date:** 2026-12-01

## 1. Purpose and notation

This matrix consolidates UI visibility, operation capability and required confirmation for IntegrationHub, Organization Settings and platform AdminControl. It does not grant access: the server must evaluate current identity, tenant membership or staff identity, capability, tenant/entity scope, resource state, field policy, SoD and any approval/step-up requirement on every request.

- **View** means a scoped read after authorization.
- **Manage** means only the named operation when its individual capability and state checks pass.
- **Conditional** means hidden/unavailable until feature, policy and permission are approved and implemented.
- **No default access** means deny unless a separate explicit capability/grant is issued.
- Platform roles and tenant roles are disjoint. A platform support grant is never a tenant membership or financial approval capability.

## 2. Role and boundary summary

| Principal | Identity boundary | Default administration scope | Explicit exclusions |
|---|---|---|---|
| Owner | Customer identity + active tenant membership | Organization profile, memberships/roles within policy, enabled integrations, approved exports and owner-only lifecycle decisions | No cross-tenant access or bypass of SoD, retention, approval or source-domain controls |
| Organization Admin | Customer identity + active tenant membership | Explicitly delegated non-financial settings and membership administration within grant ceiling | No implied financial read, approval, broad export, retention/legal-hold, or tenant offboarding authority |
| Finance Manager / authorized Finance role | Customer identity + active tenant membership | Financial capabilities; integration management only if separately granted | No platform configuration or staff support access |
| Other tenant member | Customer identity + active tenant membership | Own preferences and specifically delegated settings/reads | No authority from menu visibility or role label alone |
| Platform operator | Separate staff IdP/session and staff capability | Platform health, lifecycle, policy or support tasks expressly granted | No default tenant data, financial access, tenant role assignment, or customer impersonation |
| Auditor | Time-bound external read-only grant | Explicitly shared evidence/report scope | No organization or platform administration |

## 3. Organization and integration action matrix

| Screen/action | Owner | Organization Admin | Other tenant roles | Platform staff | Confirmation and enforcement |
|---|---|---|---|---|---|
| View enabled integration directory/details | As permitted | As permitted | Only where product visibility allows | Operational metadata only, if assigned | Directory never exposes future/unapproved connect actions |
| Connect/authorize/reconfigure provider | `integration.manage` | Only if explicitly delegated | Only with explicit capability | No tenant connection authority by default | Display provider account, scopes, data direction and tenant binding; explicit consent and step-up as policy requires |
| Test connection | `integration.manage` | Only if delegated | Only if explicitly granted | Safe health check only under operations role | Confirm test is non-mutating; no import on test |
| Start integration sync/import | `integration.manage` plus import capability | Only if explicitly delegated | No default | Only bounded operation/grant, if approved | Preview source/account/data classes; status-check ambiguous outcome; idempotent execution |
| Retry/replay integration failure | `integration.manage`; replay eligibility | Only if delegated | No default | Explicit operational capability or scoped grant | Retryability reason, checkpoint, idempotency check; DLQ replay reason and audit |
| Disconnect/revoke provider | `integration.manage` | Only if delegated | No default | No tenant consent revocation by default | Show sync/data impact, explicitly confirm, revoke provider authorization where possible, retain imported records |
| View business profile | `organization.read` | Scoped non-financial read | Only if explicitly granted | Operational metadata only, no tenant edit | Filter by tenant and field visibility |
| Edit ordinary profile fields | `organization.configure` | Only for explicitly delegated fields | Only if specifically granted | No | Preview changed fields; save/version/audit |
| Change jurisdiction/base currency/matching preset | Dedicated capability; Owner/step-up if policy requires | No default; only if specifically authorized | No default | No tenant policy mutation | Explain effects and effective version; explicit confirmation; preserve history |
| View/manage members and invitations | `membership.read/invite/manage` individually | Within grant ceiling | No default | Only support metadata as needed | Invitation shows recipient, exact grant and expiry; resend/revoke confirmed; no last-Owner removal |
| Assign/change role or scope | `membership.manage` and grant ceiling | Within delegated ceiling | No default | No direct customer role change by staff | Before/after effective access; prohibit self-escalation and unauthorized grants |
| Transfer ownership | `membership.transfer_owner` | No default | No | No | Reauthenticate; name both parties; ensure new Owner active before transfer |

## 4. Organization settings matrix

| Settings area/action | Required capability | Eligible principal | Confirmation / boundary |
|---|---|---|---|
| View Settings index/section | `organization.read` or section-specific read | Authorized tenant member | Show only sections the user may access; do not leak hidden controls |
| Edit own notification preferences | Own preference capability | Any authenticated member for self | Explain delivery preference vs. audit/event creation; security-critical alerts may not be disabled |
| Change organization notification defaults | Dedicated capability, if implemented | Owner or explicitly delegated admin | Show affected users/channels and effective time; explicit confirmation |
| View document policy/status | Scoped organization/document-policy read | Owner or specifically granted admin/member | Mask retention/legal-hold details where restricted |
| Change supported document handling setting | Dedicated policy capability | Owner or explicitly delegated administrator | Preview affected classes; version/audit; no implicit evidence deletion |
| Change retention/legal hold/delete policy | `retention.manage` plus applicable legal and approval gates | Owner/approved workflow only | Impact and legal-hold review, step-up/second actor where policy requires; durable job, no false success |
| View organization security policy | Security-settings read | Scoped tenant admin | Does not reveal individual factors, secrets or private session details |
| Change own password/MFA/sessions | `identity.manage_own`, reauthentication/step-up | Authenticated user for self | Explicitly explain session/factor effects; notify verified contact where required |
| Revoke another member's sessions/deactivate membership | `membership.manage` | Owner or scoped membership admin | Identify target and access loss; immediate revocation behavior; audit |
| Request/download allowed data export | `export.create` / `export.read` plus source row/field permissions | Explicitly authorized finance/owner/member; Organization Admin only for separately granted export types | Scope/fields/expiry preview; permission checks at generation and download |
| Initiate tenant archive/offboarding | `tenant.offboard`, ownership and approved workflow checks | Owner/approved operations workflow | Reauthentication, legal-hold/export review, explicit high-impact confirmation and job tracking |
| View platform controls from tenant Settings | None | No tenant principal | Not present in customer Settings; separate staff application only |

## 5. Platform AdminControl matrix

| Screen/action | Required staff capability | Access boundary | Confirmation / approval |
|---|---|---|---|
| View platform overview/health | `platform.health.read` | Aggregate/redacted operational telemetry | No confirmation; no tenant financial content |
| Search organization operational metadata | `platform.tenant.read` or assigned support capability | Minimum fields; tenant scope is explicit; no broad record discovery | Search may be audited; drill-down needs separate capability |
| Suspend/reactivate tenant | `platform.tenant.manage` | Lifecycle metadata only; does not grant tenant content access | Ticket/reason, impact/recovery, step-up, explicit confirmation and platform audit |
| Manage customer user or membership | No general staff capability | Customer-managed; only permitted support metadata through a scoped grant | Never silently mutate customer roles or credentials |
| Manage staff identities/roles | `platform.staff.manage` | Staff identity only; no self-elevation | Before/after grants, distinct approval for elevated role, audit |
| View/change subscriptions | Conditional `platform.billing.manage`, only after approved | Billing system of record; not derived from support access | Exact terms/effect preview, authorized billing approval and audit; feature absent until approved |
| View usage/quota telemetry | `platform.usage.read` | Aggregates and safe tenant references; no content | Distinguish measured/estimated/stale; no implication of billable usage |
| Change quota/feature entitlement | `platform.policy.manage` | Platform policy, not commercial contract mutation | Validate range/scope, diff, effective time, reason/ticket, approval for sensitive changes |
| View integration health | `platform.integration.read` | Provider/connection health metadata; no secrets or payloads | Tenant drill-down only with assigned operational need |
| Retry/replay integration work | `platform.integration.operate` or exact active support grant | Must honor tenant consent and domain authorization | Error/checkpoint preview, reason, idempotency/status check, audited |
| View system configuration | `platform.config.read` | Non-secret configuration and environment state | Secret material never rendered |
| Publish system configuration | `platform.policy.manage` | Versioned global/staff policy; tenant configuration remains tenant-owned | Diff, blast-radius review, validation, rollback, step-up and second approval where required |
| View/respond to security events | `platform.security.read/respond` | Security-safe summaries and redacted identifiers | Disposition requires reason; original event immutable |
| Read/export platform audit | `platform.audit.read/export` | Separate platform audit; tenant audit excluded absent grant | Export separately authorized, scoped, expires and is itself audited |
| Request/approve/revoke support grant | `platform.support.grant`; distinct approver as policy requires | JIT, ticket/purpose/tenant/action-bound, time-limited, preferably read-only | Explicit scope and duration review; dual control for sensitive scope; immediate revoke/expiry |
| Access tenant data via support grant | Active exact grant and operation capability | No broader tenant access; no impersonation | Grant context visible; per-operation reauthorization; platform and tenant audit |

## 6. Global deny rules and required audit

1. Deny by default when identity, tenant/staff context, membership, capability, scope, state or policy cannot be resolved.
2. A role label, route, client-supplied tenant ID, provider account ID, support ticket or confirmation click does not prove authorization.
3. No platform role grants default customer document, payment, invoice, bank, audit or export access.
4. Organization Admin status does not imply financial read/approval, unrestricted export, ownership transfer, retention management or offboarding.
5. No UI, API or worker retry bypasses connector consent, idempotency, domain validation, approval or SoD.
6. All consequential configuration, membership, integration, lifecycle, export and support actions record actor, capability, target/scope, reason where required, before/after/version, time, result and correlation ID in the appropriate append-only audit.
7. Denials and revocations clear stale client/cache state and are rechecked on direct route, API, job and download.

## 7. Related specifications

- [IntegrationHub Design](./integrationhub-design.md)
- [Organization Settings](./organization-settings.md)
- [AdminControl Design](./admincontrol-design.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Screen Role Matrix](./screen-role-matrix.md)

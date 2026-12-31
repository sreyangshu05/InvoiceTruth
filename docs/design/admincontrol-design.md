# InvoiceTruth AdminControl Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-032 - IntegrationHub, Administration & Settings Design  
**Status:** Proposed platform staff interface; staff policy, roles and operational actions require approval  
**Date:** 2026-12-01

## 1. Purpose and strict boundary

AdminControl is a staff-only platform operations application for service health, organization lifecycle metadata, usage telemetry, integration operations, platform configuration, security events, platform audit and support grants. It is not part of a customer tenant's Settings, and must not share customer navigation or imply that a platform operator is a tenant administrator.

Platform staff authenticate with a separate staff identity provider/session, mandatory MFA, named accounts and least-privilege operational capabilities. No platform role grants default customer document, financial or audit-content access. A tenant-data support session requires a separate approved, tenant-scoped, purpose/ticket-bound, time-limited grant; sensitive access requires dual control under policy. There is no hidden impersonation.

Use the [Authorization Matrix](../architecture/authorization-matrix.md), [Role and Permission Model](../architecture/role-permission-model.md), [Authentication Architecture](../architecture/authentication-architecture.md), and [Multi-Tenancy Architecture](../architecture/multi-tenancy-architecture.md) as the authority for staff separation.

## 2. Application shell and shared behaviors

- Separate staff domain/application, staff identity, session, navigation and audit trail.
- Show persistent “Platform staff” context and the operator's assigned capability set.
- Never display a customer workspace switcher. A support grant, when active, is a conspicuous bounded context with tenant, purpose, approved actions, approver, expiry and read-only/write scope.
- Require reason/ticket and explicit confirmation for consequential actions; display before/after state and durable operation ID.
- Apply least-privilege views and redaction to telemetry; no raw document content, bank narration, secrets, tokens, signed URLs or unnecessary financial values.
- Every action is reauthorized server-side at initiation and execution; async jobs recheck staff authority and target state.
- Platform activity is appended to the separate platform audit stream. If a valid support grant accesses tenant data, record access in both platform and applicable tenant audit streams.

## 3. Screen specifications

### 3.1 Platform overview

Role-scoped operational summary of service availability, incidents, queue age, error classes and deployment/configuration health. Show aggregate health and safe correlation identifiers, not tenant documents or financial facts. Tenant-identifiable drill-down is hidden unless the operator has an explicit operational need and capability; tenant-content access remains separately granted.

**Actions:** Open authorized service/incident detail; inspect platform status. No broad “act as customer” action.

### 3.2 Organization management

Find an organization using authorized support/operations metadata (e.g. stable ID or approved contact locator), show only necessary operational fields: lifecycle status, region/deployment cell, entitlement/feature state, safe usage/quota status, connection/job health and prior administrative events. Results, counts and search facets are filtered by staff scope.

Tenant suspension/reactivation or lifecycle changes require `platform.tenant.manage`, reason/ticket, impact review, confirmation and audit. Any suspension affecting access describes the consequence and recovery path; it does not delete evidence or bypass retention policy. Platform staff cannot modify tenant financial records, grant tenant roles, or change retention/legal hold through this screen.

### 3.3 User management

Manage platform staff identities and staff-role assignment only where explicitly authorized. Customer user/membership review is limited to necessary account-support metadata; no tenant role mutation by platform staff except a separately approved customer-owned workflow. Account suspension or credential changes follow the identity provider/security process and must not expose or set a user's password/MFA secret.

Staff role changes require a grant-ceiling check, independent approval for privileged roles, reauthentication and audit. Do not allow self-elevation or last security-admin removal.

### 3.4 Subscription management (conditional)

This screen is **not available until commercial plans, billing authority, subscription data, legal terms and permissions are approved and implemented**. Pricing model and subscription scope are unresolved; do not render invented tiers, amounts, trial/discount/renewal controls or customer entitlements.

If approved in a future release, show source-of-truth billing reference, effective terms and status, an audit trail, role-limited adjustments, and a confirmation flow that names exact financial/commercial effects. Platform staff must not infer subscription change authority from general tenant support access.

### 3.5 Usage monitoring

Show policy-defined service usage and quotas (e.g. storage/job counts) at tenant/period aggregate only when permitted. Distinguish measured, estimated, delayed and unavailable telemetry. Usage is not a billable amount unless an approved billing contract explicitly defines it. Avoid contents, raw payloads and high-cardinality labels that expose identities or records.

Quota changes require `platform.policy.manage`, validated range, affected tenant/feature, effective time, reason/ticket, explicit confirmation and audit. They must not silently change a tenant's commercial contract.

### 3.6 Integration monitoring

Monitor provider-level health, rate-limit/error classes, queue/cursor age, run outcomes and safe connection references. Tenant-level drill-down requires an assigned operational capability and minimal scope. Provider secrets, OAuth tokens, raw payloads and source financial records are never shown.

Retry/replay requires `platform.integration.operate` (if approved) or a bounded support grant with appropriate action scope, reason and idempotent status check. Replays cannot bypass tenant consent, connector authorization, mapping validation or owning-module checks. Tenant connection setup/revocation remains an organization-admin action.

### 3.7 System configuration

Show environment and versioned platform-wide configuration, feature flags, deployment region and operational policies. Distinguish tenant-level settings from staff-managed global controls. Region/residency, security controls, retention/legal policy and secret-manager values are not editable through generic configuration UI.

Changes use draft → validation → review/approval → scheduled or explicit publish; display diff, blast radius, rollback plan and audit entry. Require `platform.policy.manage`, step-up, and a second approver for security-critical/high-blast-radius changes. No direct editing of production secrets or tenant-owned business policy.

### 3.8 Security events

Present actionable identity, authorization, suspicious access, grant and integrity event summaries with severity, actor/system identity, time, safe target reference, correlation ID and response state. Apply role-based redaction and privacy filters. Security-event feeds are not a surveillance view of document contents.

Acknowledge, assign, escalate or close an event only with the relevant security-response capability; require reason for disposition. Investigation notes exclude secrets and unnecessary customer data.

### 3.9 Platform audit logs

Append-only, filterable history of staff authentication, role changes, tenant lifecycle/configuration changes, support grant requests/approvals/use/revocation, exports and privileged operations. Provide immutable event ID, actor, action, target class/reference, time, reason/ticket, outcome and correlation reference, with sensitive field masking.

Read is capability- and scope-controlled. Export of platform logs is separately authorized and audited. No update/delete UI exists. Tenant business audit is not merged into this feed; tenant audit access requires explicit grant and remains auditable.

### 3.10 Support management

Grant workflow states: requested → approved/denied → active → expired/revoked. A request requires target tenant, ticket, purpose, exact actions/data scope, read-only preference, duration, requester and requested approver. The approver must be a distinct eligible actor for high-risk access.

Before activation, show the target tenant, exact permitted operations, expiry, user-visible/audit consequences and whether tenant notification is required. Grant only the approved scope; no tenant password/session impersonation. Recheck grant validity on every operation; revoke promptly on completion, expiry, ticket closure, membership/role change or policy trigger. Record all grant use in platform and (where tenant data was accessed) tenant audit.

## 4. Platform action and confirmation inventory

| Action | Required capability | Required confirmation |
|---|---|---|
| View platform health/metrics | `platform.health.read` or assigned operations capability | None; telemetry remains redacted and role-scoped |
| Search organizations/users | Specific staff support/operations read capability | Search target/scope is audited where policy requires; results are minimized |
| Suspend/reactivate organization | `platform.tenant.manage` | Reason/ticket, named target, effect/recovery summary, step-up, explicit confirm; no deletion implication |
| Change feature gate/quota | `platform.policy.manage` | Before/after diff, range validation, target scope, effective time, impact, reason, approval for sensitive change |
| Change staff role | `platform.staff.manage` | Before/after grants, grant-ceiling validation, distinct approval for elevated role; prohibit self-escalation |
| Retry/replay integration work | Explicit operational capability plus tenant connector consent | Show failure class/checkpoint/expected effect; reason for replay; status/idempotency check; audit |
| Publish system configuration | `platform.policy.manage` | Versioned diff, blast radius, validation, rollback, step-up and second approval where required |
| Acknowledge/close security event | `platform.security.respond` | Require disposition/reason; retain event; do not erase or alter original record |
| Read/export platform audit | `platform.audit.read` / `platform.audit.export` | Export scope preview, purpose and expiry; audit the export itself |
| Request/approve/revoke support grant | `platform.support.grant` plus separate approval when required | Tenant, ticket, purpose, actions, read-only/write scope, duration and approver; explicit activation/revocation |
| Access tenant data under grant | Active grant with exact action/resource scope | Visible support context; reauthorize each access; audit both sides; no access beyond grant |
| Modify commercial subscription | Future dedicated capability only, if approved | Exact terms/amount/effective date preview, authorized billing approval, explicit confirmation and audit |

There is no UI action for platform staff to approve payments, alter reconciliations, edit source invoices, or bypass a tenant's approval policy.

## 5. States, accessibility and responsive behavior

- Staff session expired, MFA required, capability denied, grant pending/expired/revoked and target unavailable are distinct states.
- Destructive/high-impact actions require typed or equivalent explicit confirmation and cannot be triggered by an ambiguous row click.
- Async tasks display queued/running/succeeded/partial/failed/unknown states and safe correlation IDs; do not report completion before verified outcome.
- Use semantic tables, clear status labels, keyboard access, focus management and accessible diffs/confirmation dialogs.
- Small screens prioritize read-only health and grant status; high-risk configuration should require the full review flow, not a cramped shortcut.

## 6. Related specifications

- [Administrative Permission Matrix](./administrative-permission-matrix.md)
- [Organization Settings](./organization-settings.md)
- [IntegrationHub Design](./integrationhub-design.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Authentication Architecture](../architecture/authentication-architecture.md)
- [Multi-Tenancy Architecture](../architecture/multi-tenancy-architecture.md)
- [Integration Architecture](../architecture/integration-architecture.md)
- [Report Export Workflows](./report-export-workflows.md)

# InvoiceTruth Organization Settings

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-032 - IntegrationHub, Administration & Settings Design  
**Status:** Proposed interface; supported settings and policy defaults require approval  
**Date:** 2026-12-01

## 1. Scope and boundary

Organization Settings is tenant-scoped and appears inside the authenticated customer workspace. It contains only settings that are implemented, approved and authorized for the current member. Personal profile/session controls remain under the user's profile; platform configuration and staff support tools live in a separate platform application.

Owner and explicitly scoped Organization Admin may administer selected non-financial settings. Organization Admin is not a financial superuser. Every operation is server-authorized by current tenant membership, capability, entity/branch scope, record state and policy. Hiding a page or control is not an authorization check.

The Settings index shows only available sections, each with a short purpose, effective state and capability requirement. Unsupported or future settings are not represented as working controls.

## 2. Settings screen specifications

### 2.1 Business profile

**Purpose:** Maintain the organization identity and approved operational profile.

**Fields:** Legal/display name, supported jurisdiction, explicit ISO base currency, fiscal year, approved industry preset, and supported address/tax details when required. Distinguish legal from display name; mask sensitive identifiers for unauthorized readers. Do not imply external verification from format validation.

**Behavior:** Show current value, effective value, version/last changed attribution and downstream impact. Base-currency, jurisdiction or matching-preset changes receive a dedicated impact review; do not silently reinterpret historical amounts or existing reconciliation decisions. Version and audit each accepted change.

**Access:** `organization.configure` with field-specific scope; high-impact fields may be Owner-only or require step-up per approved policy.

### 2.2 Team management

**Purpose:** View active/pending memberships and invite, resend, revoke, change or remove members within the actor's grant ceiling.

**Data:** Member identity and safe contact summary, role/capability bundle, entity/branch scope, membership status, invitation expiry and relevant change history.

**Safeguards:** Invitations are single-use, contact/tenant/role-bound and expire after 72 hours. Resend invalidates the previous token. Recheck seat/role limits and current membership before sending. Preserve historical authorship and audit attribution after removal.

**Access:** Separate `membership.read`, `membership.invite` and `membership.manage` capabilities. Organization Admin acts only within explicitly delegated grants. Cannot grant own elevation, bypass SoD, or deactivate/remove the last active Owner. Ownership transfer is a separate guarded flow.

### 2.3 Roles and permissions

Show approved V1 role templates and a plain-language comparison of capabilities, restricted data and scope. Role assignment is available only if supported and permitted by product policy; do not expose a generic permission editor or wildcard admin role.

Before a change, show current and proposed effective access, affected entities/branches, financial/approval implications, grant ceiling, SoD restrictions and when the change takes effect. Do not allow self-escalation, grants outside the actor's authority, or last-Owner removal.

### 2.4 Notification preferences

**Purpose:** Let a member adjust supported notification channels and categories without suppressing required security or business audit events.

**Controls:** Only channels actually implemented (for example in-app and approved transactional email); category choices for actionable workflow, integration health and account/security notices only where policy allows. Explain whether a preference changes delivery, not event creation or audit retention.

**Access:** Member may change their own preferences. An authorized administrator may view/manage organization-wide defaults only if a dedicated capability is approved. No administrator may silently alter another user's security notices.

**Confirmation:** Save shows exact changed channels/categories; changing a verified contact or disabling a security-critical alert requires the relevant identity/security flow and explicit confirmation.

### 2.5 Document policies

**Purpose:** View and, where explicitly supported, configure organization document handling rules.

**Content:** Supported upload types/size limits, intake forwarding status, enabled processing options, duplicate-review behavior, retention-policy reference and legal-hold status where the actor is permitted to see them. Retention and deletion limits remain governed by approved legal policy; no universal retention duration is implied.

Only expose settings that the product implements. Changing retention, archive, legal hold, deletion, or evidence immutability is not a casual preference: require the dedicated `retention.manage` or approved policy capability, impact review, legal-hold check, step-up/approval where required, and an append-only audit event. Never delete or overwrite accepted evidence as an implicit configuration effect.

### 2.6 Security settings

Separate organization policy/status from a member's personal account controls. The organization page may show supported policy state, membership/session administration and integration security status without exposing secrets or another user's private authentication factors.

Personal password, MFA, linked identities and active sessions are managed by the user under `/profile/security` with reauthentication/step-up. Organization admins may revoke sessions or deactivate memberships only under `membership.manage`; they cannot inspect or reset a user's secret factor or bypass identity-provider recovery.

Changes to organization-level security policies require a specific supported capability, explicit impact preview, step-up where required, staged/publish review when affecting many members, and audit attribution. Do not show unimplemented controls as toggles.

### 2.7 Data export

**Purpose:** Request and retrieve only approved organization data/evidence export types under a separate export capability.

**Flow:** Select allowlisted export, scope, filters, fields and purpose if required; preview resulting scope and sensitive fields; authorize `export.create`; show asynchronous job and exact expiry; reauthorize `export.read` and current membership at download. Log request, scope, generation, manifest/checksum, download, expiry and revocation as policy requires.

An organization administrator has no implied financial export access. Tenant-wide archive/offboarding export follows a separate `tenant.offboard` workflow, legal-hold/retention validation and owner/approval checks. Never expose a durable bearer URL or raw storage key.

### 2.8 Account management

**Purpose:** Review organization lifecycle and initiate approved ownership transfer or offboarding.

**Access:** Owner and a designated approved workflow; `tenant.offboard` is not conferred by ordinary organization-admin status.

**Offboarding confirmation:** Reauthenticate/step-up. Show tenant identity, users' access impact, integration revocations, pending jobs/exports, evidence retention/legal holds, archive options and what cannot yet be deleted. Require an explicit typed confirmation or equivalent high-friction acknowledgment and any required second approver. Submission creates a tracked lifecycle job; it does not claim deletion until every required step is verified.

Ownership transfer names the current and new Owner and previews membership/permission effects; confirm with step-up and audit. Never remove the last Owner without a successful transfer.

## 3. Action and confirmation rules

| Action | Permission | Confirmation behavior |
|---|---|---|
| View a settings section | `organization.read` or section-specific read capability | None; scope is tenant-bound |
| Save ordinary profile/preference field | `organization.configure` or own-preference capability | Show changed fields; confirm save; resolve stale-version conflict explicitly |
| Change jurisdiction, base currency, matching preset | Dedicated profile/matching capability; Owner/step-up if policy requires | Impact summary; effective date/version; explicit confirmation; no historical rewrite |
| Invite/resend/revoke member | `membership.invite`/`membership.manage` | Show recipient, granted role/scope and expiry; confirm send/revoke; status-check uncertain outcomes |
| Change role/scope or deactivate member | `membership.manage`, grant ceiling, SoD | Before/after access and affected scope; explicit confirmation; immediate revocation semantics disclosed |
| Transfer ownership | `membership.transfer_owner` | Name both parties, reauthenticate, confirm; never leave tenant ownerless |
| Change retention/legal-hold policy | `retention.manage` plus legal/policy gates | Show affected record classes and dates; legal-hold check; step-up/second approval where required |
| Create/download export | `export.create` / `export.read` and source permissions | Preview fields/scope and expiry; confirm request; reauthorize at generation/download |
| Start organization offboarding | `tenant.offboard` and approved owner/approval workflow | High-impact summary, legal hold/export check, step-up, explicit typed confirmation, durable status tracking |
| Change own security/session settings | Own identity capability and required step-up | Reauthenticate for sensitive changes; explain session revocation and notify verified contact |

All changes are versioned and audited. Confirmation does not substitute for server-side authorization or final state validation.

## 4. Loading, error and accessibility behavior

- Preserve unsaved non-secret drafts after recoverable failure; clear secrets and sensitive previews on sign-out/session expiry.
- Show saved, pending, rejected, unknown-outcome and failed states distinctly. Check status before offering retry for consequential/ambiguous operations.
- On permission change, clear inaccessible data and return to an authorized section without retaining stale financial content.
- Use persistent labels, explicit optional/required states, error summary, accessible focus and keyboard-operable controls.
- Destructive/high-impact confirmation states identify the exact organization and consequence in text; color is not the only warning.
- Mobile layouts use single-column settings, readable permission summaries and non-truncated confirmation content.

## 5. Related specifications

- [IntegrationHub Design](./integrationhub-design.md)
- [AdminControl Design](./admincontrol-design.md)
- [Administrative Permission Matrix](./administrative-permission-matrix.md)
- [Organization Management Screens](./organization-management-screens.md)
- [Application Shell](./application-shell.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Multi-Tenancy Architecture](../architecture/multi-tenancy-architecture.md)
- [Document Storage Architecture](../architecture/document-storage-architecture.md)
- [Report Export Workflows](./report-export-workflows.md)

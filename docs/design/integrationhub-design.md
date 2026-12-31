# InvoiceTruth IntegrationHub Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-032 - IntegrationHub, Administration & Settings Design  
**Status:** Proposed interface; connector availability and provider selection remain gated  
**Date:** 2026-12-01

## 1. Purpose and release boundary

IntegrationHub lets an authorized organization member inspect and manage only the integration channels that are implemented, enabled for that tenant, and approved for the active product release. It does not imply that a listed provider is selected, contracted, available in the user's region, or authorized to access data.

V1 supports user-initiated document upload and CSV/PDF/OFX import/export, plus a tenant forwarding address only when provisioned. Live accounting connectors are V1.5 candidates; consented bank feeds are V2 candidates. No payment initiation, bank-login scraping, or unrestricted mailbox access is offered. Provider options and timing remain subject to the [Integration Architecture](../architecture/integration-architecture.md), [Integration Registry](../architecture/integration-registry.md), and unresolved product/security decisions.

## 2. Information architecture

1. **Directory:** enabled integrations/channels and manual fallback options, with release and availability labels.
2. **Integration detail:** purpose, supported data direction, required permissions, region/plan caveats, data handling, known limits and fallback.
3. **Connection setup:** account selection, consent, minimum scopes and tenant/entity binding.
4. **Connection status:** health, granted scopes, consent/credential expiry, last successful validation and safe next action.
5. **Synchronization history:** run status, time, records accepted/rejected/duplicated, mapping version and correlation reference.
6. **Failed synchronization:** safe error category, actionable recovery, retry eligibility and terminal/DLQ status.
7. **Disconnect confirmation:** affected future syncs and credential revocation; previously imported records remain governed by their source-of-truth and retention policies.

The page identifies the active organization and any supported legal-entity scope. Do not expose a connection or record from another tenant.

## 3. Screen specifications

### 3.1 Integration directory

- **Purpose:** Discover currently usable ingestion and synchronization paths.
- **Content:** Name, purpose, direction, release availability, connection state, data classes, permission summary and manual fallback.
- **V1 entries:** Direct upload and supported file imports. Show a forwarding address only if it exists and is active.
- **Future entries:** Accounting and bank connectors remain hidden or explicitly labeled “Not available in this release”; never show a connect control for a future/unapproved provider.
- **Actions:** Open details; start configuration only when actor has `integration.manage` and the connector is enabled.
- **Empty state:** Explain that no live connector is enabled and point to supported file-based workflows.

### 3.2 Integration details

Before connection, disclose provider/tenant account binding, data objects and direction, requested scopes, data retention and processing location when known, synchronization behavior, possible fees/plan requirements, disconnect effects and the manual fallback. Distinguish “read/import” from any proposed write-back; write-back is not enabled by implication.

Do not claim provider certification, security review, availability, pricing, or supported records unless confirmed for the selected connector and deployment. Where these are unresolved, show “Requires confirmation” and do not proceed to consent.

### 3.3 Connection setup and authorization

1. Recheck active membership, `integration.manage`, tenant/entity scope and step-up requirements.
2. Explain the purpose and exact provider permissions before redirecting.
3. Use the provider's approved OAuth Authorization Code + PKCE flow where applicable, one-time `state`/`nonce`, exact redirect validation and explicit user consent. For a supported non-OAuth connector, accept only its documented, least-privilege credential in a protected entry flow.
4. Bind the chosen provider account/organization to the current InvoiceTruth tenant and authorized entity. Do not accept client-supplied tenant/provider IDs as authority.
5. Validate access and connection health without importing or mutating business records unless the user separately confirms an import/sync action.
6. Show success only after durable connection state and a successful validation. If the redirect/response is ambiguous, check connection status before retrying.

Secret values never appear in the directory, detail, history, logs, or settings API. Store secrets in a secret manager and expose only a safe connection reference, masked account identity, scope names and lifecycle state.

### 3.4 Connection status

Show:

- Provider and masked provider account/organization identifier.
- Connected, validation-required, reauthentication-required, paused, disconnected, or failed state.
- Granted scopes and connection owner, without tokens or secret material.
- Consent expiry/revocation where provided, last successful validation, last successful sync, next scheduled sync only if a schedule exists, and manual fallback.
- Clear action to reconnect, inspect history, or disconnect when authorized.

An API reachability check does not establish that an import is complete or that financial records are correct.

### 3.5 Synchronization history and failed synchronization

Each run shows a safe run/correlation ID, initiated-by actor/system, start/end timestamps, status, source/account scope, mapping version, counts of fetched/accepted/rejected/duplicate records, and safe failure class. Do not display raw payloads, mailbox content, bank narration, financial amounts, secrets, or signed URLs.

Failure states distinguish transient retry, reauthentication/consent needed, provider throttling, partial completion, mapping/schema issue, permanent rejection and dead-lettered status. Recovery:

- Retry only transient failures, respecting provider limits and `Retry-After`.
- Reauthentication requires explicit user consent and a new authorization flow.
- Correct mapping/schema errors before a new run; do not retry permanent errors blindly.
- Partial runs resume from a durable checkpoint and preserve completed outcomes.
- Unknown outcomes are status-checked before resubmission.
- Replay is idempotent and cannot duplicate documents, payments, allocations, approvals or audit facts.

### 3.6 Disconnect confirmation

The confirmation identifies the provider/account, tenant/entity scope, when future pulls stop, whether a running sync must finish or can be safely cancelled, and what happens to previously imported data. Require explicit confirmation; use stronger reauthentication for high-risk disconnects if policy requires it.

After confirmation, revoke provider consent/credentials where supported, stop future syncs and queued work safely, record a tombstone/audit event, and show the verified result. Do not delete accepted source records or evidence as a side effect. If revocation cannot be confirmed, state the remaining risk and provide a safe follow-up.

## 4. Organization roles and actions

`integration.manage` is required for every configuration, authorization, sync initiation/replay and disconnect action. The actor must also meet connector-specific role, entity-scope and step-up policies. Owner or an expressly authorized Organization Admin/Finance role may manage a connection; role name alone is not sufficient. View-only connection status may be separately granted. Platform staff do not gain tenant integration access through platform roles; any support access requires an explicit scoped grant.

| Action | Required access | Confirmation / safeguard |
|---|---|---|
| Browse directory/details | `organization.read` or relevant feature visibility | No confirmation; future/unavailable connectors cannot be started |
| Connect / authorize / change account or scopes | `integration.manage`, connector enabled, step-up as required | Review provider account, requested scopes, direction and tenant binding; explicit consent; cancel returns safely |
| Test connection | `integration.manage` | Explain test scope; no import/write. Confirm only after a successful provider response |
| Start sync/import | `integration.manage` and owning import capability | Show source/account, record classes and consequences; idempotency/status check for uncertain submission |
| Retry/replay failed sync | `integration.manage`; operator/replay eligibility | Show error class and retryability; require reason for DLQ replay; preserve checkpoint and audit |
| Rotate/replace credential | `integration.manage`, step-up where required | Explain current connection impact; secret entered once; never display saved secret |
| Disconnect/revoke consent | `integration.manage`, step-up where required | Explicit destructive-impact review; confirm provider/account and future sync stop; preserve accepted records |

## 5. Accessibility, responsive layout and states

- Use headings and status text, not color alone; expose connection and run state to assistive technology.
- Consent/scope lists use readable labels and keyboard navigation. Provider redirects and return failures preserve a safe route.
- Desktop uses a directory/detail split or full detail page; mobile stacks provider facts before actions.
- Loading, no connection, unsupported release, expired consent, partial sync and failure are distinct states.
- Do not show a fabricated healthy state, a fake last-sync time, or a zero-record success when a provider call failed.

## 6. Related specifications

- [Organization Settings](./organization-settings.md)
- [AdminControl Design](./admincontrol-design.md)
- [Administrative Permission Matrix](./administrative-permission-matrix.md)
- [Integration Architecture](../architecture/integration-architecture.md)
- [Integration Registry](../architecture/integration-registry.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Role and Permission Model](../architecture/role-permission-model.md)
- [Application Shell](./application-shell.md)

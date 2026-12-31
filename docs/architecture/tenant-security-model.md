# InvoiceTruth Tenant Security Model

**Phase:** 01 - System Architecture  
**Prompt:** P01-006 - Multi-Tenant SaaS Architecture  
**Status:** Proposed security model for review  
**Date:** 2026-11-30

## 1. Security objective and trust assumptions

**Objective:** A user, worker, integration, or platform operator acting for one tenant must not read, infer, alter, export, or delete another tenant's financial information unless an explicitly approved and audited administrative workflow authorizes a narrowly scoped action.

The model assumes:

- The browser, uploaded files, email content, provider callbacks and client-supplied identifiers are untrusted.
- The application runtime and its deployment identity are trusted components, but may contain defects; RLS and scoped repositories provide defense in depth.
- External identity, OCR, email, accounting and banking providers are separate trust boundaries with their own availability, retention and residency constraints.
- Shared-schema RLS is not a guarantee against a fully compromised application process/database credential. Higher-assurance tenants may require dedicated infrastructure.

## 2. Protected assets and security principals

### Protected assets

- Original invoices, purchase orders, delivery evidence, bank statements, extracted fields and correction history.
- Tenant identities, memberships, roles, entity/branch permissions, supplier/customer aliases and integrations.
- Reconciliation outcomes, payment allocations, discrepancy/approval decisions and audit records.
- Export archives, object URLs, OAuth tokens, integration mappings, encryption keys, backups and operational telemetry.

### Principals

| Principal | Scope |
|---|---|
| Tenant user | Active membership, capabilities and assigned entity/branch scope |
| External auditor | Time-bounded, revocable, read-only scope for explicitly shared evidence |
| Background worker | Specific persisted job, tenant, operation and required object access only |
| Integration provider | Specific OAuth/webhook connector and tenant mapping, not general platform data access |
| Platform operator | Separate staff identity with just-in-time approved administrative scope |
| Migration/backup identity | Non-interactive infrastructure scope; unavailable to normal API and worker processes |

## 3. Authentication, tenant selection and authorization

1. Authenticate via managed OIDC/session control; apply MFA for sensitive roles and export/approval actions as required by the PRD.
2. Derive a stable `actor_id` from the authenticated identity. Resolve the requested organization/tenant from a server-side membership record.
3. Verify active tenant, active membership, effective role/capabilities, and entity/branch scope before invoking a use case.
4. Build immutable `TenantContext` and pass it through API, repository, storage, search, notification and worker adapters.
5. Revalidate or invalidate membership/session on revocation and role changes. Do not trust long-lived JWT role/tenant claims as the only source of current authorization.
6. Enforce policy at the API/service layer and again at data-access boundaries. A route guard or hidden menu item is only UX.

Tenant selection may appear in a URL, header or route for navigation, but that value is a selector. A signed-in user can switch only to a tenant for which the server confirms current membership. Entity IDs are subject to an additional scope check.

## 4. Isolation control matrix

| Boundary | Preventive control | Detection / verification |
|---|---|---|
| API and application | Authorization middleware; non-optional tenant context; tenant-aware repositories; parameterized queries; DTO field filtering | Authorization matrix and cross-tenant IDOR tests; audit and alert on denied probes |
| PostgreSQL | `tenant_id NOT NULL`; RLS on every tenant table; `USING` + `WITH CHECK`; forced RLS; non-owner/non-`BYPASSRLS` runtime role; separate migration identity | Tests with production-like role/context; missing-context and pooled-connection tests; query plan/schema inventory |
| Entity/branch scope | Separate entity authorization evaluated in addition to tenant membership; policies on entity-scoped rows | Same-tenant cross-entity tests covering APIs, reports, search and exports |
| Object storage | Private regional buckets; immutable tenant UUID paths; Evidence service authorizes short-lived scoped URLs; no browser listing/overwrite; hash verification | Cross-prefix URL-guessing, expiry, version and deletion tests; periodic orphan/object inventory reconciliation |
| Background jobs | Trusted publisher IAM; persisted outbox/job ownership check; tenant-scoped context; idempotency; least-privilege worker roles | Forged/mismatched tenant-job, replay, duplicate delivery, DLQ and suspended-tenant tests |
| Cache | Disabled by default; tenant/entity/auth-scope cache key; short TTL/invalidation; no privileged response reuse | Tenant switch, role change, cache collision and logout tests |
| Search | Server-injected mandatory tenant/entity filters before results/facets; tenant-leading relational indexes; index docs retain immutable scope | Cross-tenant query/facet/suggestion and stale-index/rebuild tests |
| Integrations | Server-side connection-to-tenant mapping; OAuth state/scopes; signed/replay-protected webhooks; secrets manager | Tampered tenant field, invalid signature, replay and credential rotation tests |
| Audit/export | Tenant-scoped queries; append-only events; authorized export jobs; short-lived download link; manifest | Cross-tenant export/audit IDOR, hash verification, link expiry, restore and deletion tests |
| Operations | Separate staff IdP/roles; MFA; short-lived just-in-time grants; no default impersonation | Immutable platform audit, periodic access review, support-grant and break-glass exercise |
| Logs/telemetry | Redact PII, amounts, document text and bank narration; use correlation IDs and approved tenant IDs only | Automated log-scrubbing tests and periodic trace review |

## 5. RLS limitations and role separation

RLS provides valuable protection against a missing `WHERE tenant_id = ...` in ordinary queries. It is not, by itself, a hostile-code or application-compromise boundary: if the runtime role can execute arbitrary SQL and choose its own transaction-local tenant setting, malicious SQL may set that context to another tenant.

Therefore:

- Prevent injection with parameterized queries and safe query construction.
- Restrict the runtime database role to required operations; it must not own tables, alter RLS policies, or have `BYPASSRLS`.
- Use `FORCE ROW LEVEL SECURITY` where appropriate and test actual production grants.
- Keep migration, backup/restore, and platform-operation credentials separate and unavailable to web-facing processes.
- Consider database-per-tenant/cell, tenant-specific database credentials or controlled database functions if a stronger boundary is needed by enterprise threat model.
- Do not advertise RLS as cryptographic separation or protection from a fully compromised shared application.

## 6. Special data handling

### Financial evidence and extraction

Original files remain immutable and checksum-verified. OCR/extraction outputs are versioned metadata. OCR/VLM providers receive only the required content under approved regional and retention/no-training terms. Model outputs are proposals, not authorization or financial truth.

### Receiver and auditor access

- Receiver payloads omit supplier prices, invoice totals and bank balances before serialization.
- Auditor access is explicitly scoped, read-only, revocable and time-limited. One-time grants are exchanged for a restricted session, removed from visible URL/history, redacted from logs, and rechecked for every sensitive request.
- Neither role gains broader tenant access because a document link or evidence ID is known.

### Tenant integrations

OAuth secrets are not stored in plaintext application tables. Webhook recipient/connection mapping is resolved server-side; provider payloads cannot choose a tenant. Consent and scopes are recorded and revocable. Never collect raw bank login credentials or scrape private mail/messaging accounts.

### Retention and deletion

A tenant deletion request first checks export, legal hold, statutory retention and D-10 policy. Deletion jobs are tenant-scoped, idempotent and audited; they purge live indexes/caches/objects only when permitted and document backup aging. A legal hold or retention requirement blocks destructive deletion with an explicit status.

## 7. Platform and support access

Platform-level identity and administrative APIs are separate from customer-facing sessions. Operators use named accounts, MFA, least-privilege roles and just-in-time time-limited grants with a reason/ticket. Support access is denied by default, read-only where possible, limited to a chosen tenant and action, and logged in a separate platform audit stream and (where tenant data is accessed) the tenant audit history.

There is no general `is_admin` bypass in repository code, no shared support account, and no UI-only lock on platform endpoints. Break-glass access is a documented emergency procedure with post-use review.

## 8. Security and isolation verification gates

Before production:

- Test every tenant-scoped endpoint using Tenant A credentials against Tenant B IDs; verify no content, filename, count, timing oracle or signed URL leaks.
- Exercise RLS for reads, inserts, updates and deletes; absent context; wrong context; nested transactions; connection-pool reuse; table owner; and migration role.
- Test same-tenant entity/branch scoping for Receiver, Finance, Accountant and Auditor access.
- Test object key guessing, upload overwrite attempts, signed URL expiry, bucket listing and malware/quarantine paths.
- Test async job tenant tampering, duplicate delivery, retry, DLQ replay and tenant suspension.
- Test caches/search faceting if enabled; until a cache is justified, assert that the application does not introduce an unscoped cache.
- Verify API payload masking, exports, audit access, integration webhooks, logs and support grants.
- Run a restore/offboarding drill that verifies tenant counts and SHA-256 checksums without combining tenant data.

Any cross-tenant result, field, count, object reference, audit event or export entry is a release-blocking defect, even if the API returned `403` for the main record.

## 9. Related documents

- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [Backend Architecture](./backend-architecture.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md)


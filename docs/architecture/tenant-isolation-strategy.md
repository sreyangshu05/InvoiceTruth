# InvoiceTruth Tenant Isolation Strategy

**Phase:** 01 - System Architecture  
**Prompt:** P01-006 - Multi-Tenant SaaS Architecture  
**Status:** Proposed control strategy  
**Date:** 2026-11-30

## Implementation status (2026-12-07)

Migration `0017_tenant_rls` now enables and forces RLS on the DocumentHub and TruthOCR tables, including child result/audit rows. API tenant context is set transaction-locally only after current membership validation; workers set context from the persisted job payload and verify it against the RLS-filtered OCR job. A local PostgreSQL test verifies missing-context denial and tenant A/B read/write isolation. This test uses the current non-superuser/non-BYPASSRLS table-owner role, so a separate restricted non-owner runtime role and production PostgreSQL validation are still required. Identity membership and organization administration tables continue to use application authorization and are not covered by this migration.

## 1. Defense-in-depth model

No single control is treated as sufficient. A tenant-bound request/job passes through identity and membership authorization, tenant-aware application/repository APIs, database RLS, and tenant-scoped storage/search/cache/integration access. Denial at one boundary must not be bypassed by supplying a different tenant ID at another.

The client tenant slug/ID is a **selector only**. The server resolves the organization and verifies current membership, role/capability, and entity/branch scope before constructing a trusted `TenantContext`.

## 2. Database isolation: shared tables plus RLS

### Data model rules

- Every tenant-owned row has a `tenant_id NOT NULL`.
- Entity/branch-scoped rows also carry the relevant entity scope and validate it against the tenant.
- Tenant-scoped uniqueness uses keys such as `(tenant_id, external_id)` rather than global uniqueness where not required.
- Cross-module and child references are tenant-consistent; composite constraints include `tenant_id` where appropriate.
- Tenant ID is immutable after creation. Moving data between tenants is an explicit, audited migration, not an update to a row's tenant field.

### PostgreSQL RLS policy

Use a dedicated runtime database role that is not a table owner, superuser, or `BYPASSRLS` role. Apply RLS to every tenant-owned table and `FORCE ROW LEVEL SECURITY` where appropriate. A separate restricted migration role performs schema changes.

At the start of **each database transaction**, after the API has validated membership, set transaction-local context using a bound parameter (for example, `set_config('app.tenant_id', :tenant_id, true)`). Policies use that context for both row visibility and write checks:

```sql
USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid)
```

An absent context must return no tenant rows or fail closed. Use transaction-local context, not a connection-wide `SET`, so pooled connections cannot retain another request's tenant. Apply equivalent policy to entity scope on tables that require it.

RLS mitigates accidental omission of a tenant filter and constrains normal runtime-role queries. It is **not** a boundary against arbitrary SQL execution under a compromised application role if that role can choose a different tenant context. Prevent SQL injection, restrict database privileges, keep query construction parameterized, and use dedicated databases/cells where the threat model requires stronger isolation.

## 3. Tenant-aware repository and authorization middleware

Every use case/repository requiring tenant-owned data must receive a non-optional server-created context:

```text
TenantContext {
  actor_id,
  tenant_id,
  authorized_entity_scope,
  capabilities,
  correlation_id
}
```

Implementation rules:

1. Authentication middleware validates the identity/session; authorization resolves active membership for the requested organization.
2. Route/body/header tenant values are parsed as selectors, then verified against that membership. The middleware must not set database context directly from an unverified request value.
3. Tenant repositories require `TenantContext`; do not provide a `findById(id)` path that omits tenant scope for application code.
4. Services authorize capabilities at the operation boundary, then repositories constrain all queries/writes by tenant and applicable entity scope.
5. The transaction manager sets RLS context before any tenant-table query and clears it automatically when the transaction ends.
6. Explicit cross-tenant platform jobs use a separate, narrow service identity and audited use case; do not add `tenant_id = NULL` or generic "skip RLS" flags to normal code.
7. Connection pools, async task contexts and unit-of-work objects are never shared across requests/tenants.

Authorization middleware does not replace module-level policy checks for high-risk actions such as role changes, exports, approvals, support grants, and tenant deletion.

## 4. Object storage isolation

- Use private buckets/containers in the approved tenant region; block public access.
- Use canonical immutable tenant UUIDs in object paths, e.g. `tenants/{tenant_id}/evidence/{evidence_id}/{version}`. Do not use a client-supplied prefix or mutable organization slug as the security boundary.
- Evidence service authorizes the actor and tenant before creating a short-lived, method/key/content-length-scoped upload or download URL.
- Finalization verifies that the object key, tenant, evidence ID, MIME/content validation, file size, version and SHA-256 match the server-created upload intent.
- Never allow general bucket listing from the browser. Do not trust an object key alone; load its server-side evidence metadata under RLS before issuing access.
- Preserve originals with versioning/immutability controls per approved retention policy; do not grant clients overwrite/delete permissions to originals.
- Use separate service identities for upload, OCR read, export write and retention/deletion. Consider per-tenant access points/keys for enterprise tenants.
- Avoid shared CDN caching of private evidence. If a CDN is later used, require authorization-aware private caching and a verified purge strategy; default is no shared cache.

## 5. Background jobs and queues

Every job/event has a tenant context, actor/request provenance where applicable, job ID, event ID/schema version, aggregate reference, idempotency key and correlation ID. Payloads contain references, not document bytes or unnecessary financial/PII fields.

Worker rules:

1. Only the trusted outbox dispatcher/runtime identity can publish to tenant-processing queues.
2. Treat message fields as untrusted input even on internal queues. Verify that the job ID and tenant ID match a persisted job/outbox record before processing.
3. Set transaction-local RLS context only after job ownership and tenant status are validated. Recheck that the tenant is active and the operation remains permitted.
4. Fetch evidence through the Evidence interface; verify tenant and object metadata before reading bytes.
5. Use idempotent state transitions and deduplication. Never use a message-provided tenant ID as sole authorization.
6. Acknowledge only after durable outcome; retry bounded transient errors and route terminal failures to a tenant-safe DLQ/replay workflow.
7. Replay tools require operator authorization, explicit tenant/job selection, audit, and the same tenant checks as normal processing.

## 6. Cache and search isolation

### Cache

No general-purpose backend cache is required initially. If one is introduced:

- Namespace keys with tenant ID and, for user/permission-sensitive results, the effective access scope or authorization version.
- Include entity scope and query parameters when they affect visibility.
- Clear or invalidate on tenant switch, logout, membership/role change, entity-permission change, and relevant mutation.
- Do not cache unmasked responses and then reuse them for a Receiver or Auditor.
- Never treat cache data as authoritative for authorization, financial state, audit history, or job completion.
- Test key construction and invalidation with two-tenant and mixed-role fixtures.

### Search

- Initial PostgreSQL search applies tenant and entity predicates before filtering, ranking, pagination, counts, or facets; tenant-leading indexes support the query.
- The server derives filters from `TenantContext`; a client-supplied tenant filter cannot widen scope.
- If an external search index is added, every document carries immutable tenant/entity fields; server-side filters are mandatory on every request, including aggregations and suggestions.
- Use index-level separation or dedicated search domains for high-isolation tiers if required. Search results are re-authorized before generating download URLs.
- Rebuild/replay and deletion jobs verify tenant scope. Never expose a global search endpoint to tenant clients.

## 7. Integrations and tenant configuration

- OAuth connections, webhook subscriptions, mail-forwarding addresses and external IDs are mapped to a tenant server-side.
- Store provider secrets only in a secret manager/encrypted credential store with tenant-scoped access controls; database rows store references and status.
- Validate OAuth state, scopes, webhook signatures, timestamps and replay IDs. Do not trust a `tenant_id` in a provider payload; resolve the connection/recipient using the server-side integration mapping.
- Every callback is normalized and routed to a public application command with a validated `TenantContext`.
- Data residency and processor retention/no-training terms must be approved before financial documents are sent to OCR/VLM providers.
- Integration sync status, errors, cursors and exports are tenant-scoped and audited.

## 8. Tenant-level audit, export and deletion enforcement

- Audit queries require active tenant membership and capability; RLS also constrains audit rows by `tenant_id`. Platform-level actions go to a separate platform audit stream.
- Audit events include tenant ID, actor, action, target, time and correlation ID. They are append-only; application roles cannot update/delete them.
- Exports are created for one tenant per job, with a tenant-scoped manifest, checksum verification, authorized fields, short-lived download access and complete audit logging.
- Offboarding blocks new sessions/jobs, revokes integrations and download grants, and purges caches/indexes/queued work for that tenant.
- Live evidence deletion is delayed until legal retention, statutory obligations, legal hold, export, and backup policy are resolved. D-10 is open; do not implement unconditional immediate deletion.
- Backup restore tests verify tenant IDs, object hashes, retention markers and that no restore/export workflow combines tenants unintentionally.

## 9. Isolation test strategy

Isolation is a release gate, not a one-time penetration test.

| Boundary | Required negative test |
|---|---|
| Authentication/membership | Tenant A user selects Tenant B slug/ID, altered role, revoked membership, expired invitation or stale session; request is denied and no Tenant B data/metadata leaks |
| API/object IDOR | Substitute Tenant B document, supplier, entity, match, audit and export IDs into Tenant A requests; return safe `403`/`404` with no body, count, filename, or signed URL disclosure |
| PostgreSQL RLS | Connect as production-like app role; missing tenant context returns zero rows/fails closed; Tenant A context cannot read/write Tenant B rows; test `USING`, `WITH CHECK`, forced RLS, pooled connection reuse, and owner/migration-role separation |
| Entity/branch scope | User with access to one entity cannot query another entity within the same tenant, including search, exports and dashboard aggregates |
| Object storage | Guess/alter tenant prefix, evidence ID, version or signed URL; cross-tenant read/write/delete and bucket listing fail; expiry and revocation behavior verified |
| Background processing | Forge or replay a message with mismatched tenant/job IDs; duplicate delivery; suspended tenant; wrong evidence object; worker must reject or process only the persisted authorized job |
| Search | Cross-tenant query, filter omission, facet/count/suggestion, stale index document, and reindex replay do not reveal another tenant's rows |
| Cache | Key collision, mixed-role response, tenant switch, logout and membership revocation do not return stale/cross-tenant values |
| Integrations | Callback attempts to change tenant ID, invalid signature, replayed webhook, OAuth state mismatch and connector reassignment fail closed |
| Audit/export/offboarding | Audit IDOR, cross-tenant export input, tampered manifest, expired link, concurrent deletion/export and restore verification are tested |
| Logs/telemetry | PII/amount/document strings absent; tenant/correlation identifiers are present only in approved fields; metric labels avoid unbounded tenant cardinality |

Run these as unit/property tests, DB integration tests using the production-like role, API authorization-matrix tests, worker fault/replay tests, and periodic independent security testing. Acceptance requires zero cross-tenant data leakage, not merely a denial status code.

## 10. Related documents

- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Backend Architecture](./backend-architecture.md)
- [Backend Dependency Map](./backend-dependency-map.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)


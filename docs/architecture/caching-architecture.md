# InvoiceTruth Caching Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-020 - Caching & Performance Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

**Do not add a general-purpose application cache for V1.** Start with PostgreSQL indexes, query-shape improvements and rebuildable reporting projections/materialized views. Use a CDN only for immutable, content-hashed static frontend assets. Keep Redis as a conditional option for measured short-lived coordination or distributed rate limiting; do not deploy it solely to cache application data.

Financial balances, payment allocations, reconciliation outcomes, approval/authorization state, evidence integrity and job completion always use an authoritative database/domain read. A cache or dashboard projection may not silently present stale financial state as current. Redis, if later approved, is an optimization and never a source of truth.

## 2. Cacheability and authoritative data

| Resource | V1 policy | Consistency / invalidation if cached later |
|---|---|---|
| Hashed frontend JS/CSS/fonts | CDN cache permitted; immutable filename and long TTL. | A new asset hash creates a new key. Keep HTML/bootstrap responses short-lived so deployments switch promptly. No private customer content in the shared CDN. |
| Public, versioned reference metadata (e.g. ISO currency code list) | Candidate only if profiling shows repeated read cost. Not enabled by default. | Key by dataset/schema version; long TTL (proposed 24 hours); invalidate on reference-data release. Do not cache tenant-specific tax/accounting rules as global metadata. |
| Low-risk tenant display/configuration metadata (locale, display preferences) | Candidate after measured need; server derives tenant scope. | Key by tenant and configuration version; proposed TTL <= 60 seconds; invalidate from committed tenant-setting change and on tenant switch. Stale display preference is tolerable; region, retention and security settings are not. |
| Dashboard operational counts/trends excluding financial totals | No cache initially; may use a rebuildable tenant-scoped projection for measured read load. | Include `as_of`/projection version and display freshness. Proposed maximum staleness 30 seconds; publish invalidation/update from domain outbox events and refresh on read-after-write. |
| Dashboard financial totals, outstanding balances, ready-to-pay totals, payment status, reconciliation decision/status | **Do not serve from a general cache.** Query authoritative primary state or a transactionally consistent versioned snapshot with explicit `as_of` semantics. | A stale or lagging cache/projection is not allowed to appear current. If a deliberately historical report uses a snapshot, label it as such and show its capture time/version. |
| Memberships, roles, permissions, authorization results, Receiver masking | **Do not cache across requests in V1.** Request-scoped resolution is allowed. | Always resolve active membership and policy from authoritative state; role/membership changes take effect on the next authorized operation. No stale authorization window. |
| Invoices, payment allocations, bank rows, reconciliation candidates/decisions, approvals, discrepancies, audit events | **Do not cache as authoritative reads.** | Read from the owner module and authoritative primary; use optimistic version/ETag where applicable. Never invalidate correctness by TTL. |
| Documents, evidence bytes, extraction text, signed URLs, private exports, integration payloads/secrets | **Do not place in a shared application cache.** Keep in authorized object storage or owning domain store. | Private HTTP responses use `Cache-Control: no-store` where sensitive; issue a fresh signed URL only after authorization. Apply document retention/deletion policy in its owning store. |
| Rate-limit counters/short-lived coordination | Not an application-data cache; Redis is a conditional backing service if distributed enforcement needs it. | Atomic token bucket/window operations with short expiry, explicit failure policy and tenant/actor scope. Never use as authorization or financial state. |

### Sensitive and non-cacheable data

Never shared-cache raw statements, bank narration/account identifiers, invoice images/PDFs, OCR text, party PII, tax IDs, approval notes, payment balances, audit history, access tokens, secret references, or permission-filtered API payloads. Do not cache an unmasked response and reuse it for a Receiver, Auditor or another business entity.

Browser/local storage is not a trusted backend cache. Do not store sensitive financial/document responses in persistent client storage; use memory only where necessary and clear it on sign-out, tenant switch and session expiry.

## 3. Cache key convention

Cache keys are opaque identifiers and contain no names, emails, invoice numbers, tax IDs, bank details, document text or other PII. Derive tenant and access context server-side; never trust a client-provided `tenant_id` as cache authorization.

If a cache is later approved, use a namespaced structure equivalent to:

`<environment>:<service>:<resource>:<tenant-scope>:<entity-scope>:<authorization-version>:<resource-version>:<normalized-query>:<schema-version>`

Requirements:

- Include environment/service and schema version to prevent collisions across deployments or incompatible payloads.
- Include tenant ID for every tenant-owned object; include business entity/branch scope when access differs within a tenant.
- Include a stable authorization/visibility version for any user/role-filtered representation. Prefer not caching personalized/permission-filtered output at all.
- Canonicalize filters, sorting, pagination cursor, locale and currency only when they affect the result.
- Hash normalized query components when they could reveal private identifiers in cache inspection tools.
- Use explicit resource/config generation in keys to avoid stale-fill races after invalidation.
- Use key TTLs as a cleanup boundary, not a correctness guarantee.

Example shape only: `prod:api:tenant-summary:<tenant>:<entity-scope>:<config-version>:<query-hash>:v1`.

## 4. Expiration and invalidation baseline

There is no general cache to invalidate in V1. For a future cache, define the owning resource, maximum acceptable staleness, invalidation event, fallback, and retention before enabling it. Suggested initial TTLs are proposal values to benchmark and approve:

| Candidate | Proposed maximum TTL | Invalidation / refresh |
|---|---:|---|
| Hashed static assets | 1 year, immutable | Change filename/hash on release; do not mutate a published asset key. |
| Global versioned reference list | 24 hours | Deploy/reference-data version change. |
| Low-risk tenant presentation setting | 60 seconds | Commit emits version change; tenant config update invalidates or advances version key. |
| Operational dashboard projection | 30 seconds | Domain events/outbox update projection epoch; explicit refresh after user mutation; UI shows `as_of`. |
| Rate-limit bucket | Policy-specific short window | Atomic counter/token refill; expire after the configured enforcement window. |

Invalidation must be triggered only after the source transaction commits. Use the outbox to deliver invalidation/update work reliably; duplicate invalidations are harmless. Prefer versioned keys over wildcard deletion. If an invalidation event is delayed, short TTL provides eventual cleanup, but data requiring immediate correctness must not use a cache.

Tenant switching, logout, membership/role changes and entity-scope changes must clear request-local state and prevent use of any prior-user cache key. Cache failures must be observable; optional cache outage falls back to the authoritative database only when that read is safe. If the origin cannot meet load without the cache, apply backpressure rather than return stale financial/authorization data.

## 5. Redis evaluation

| Evaluation dimension | Assessment |
|---|---|
| Performance | In-memory lookups can reduce repeated reads, but no measurements yet demonstrate a V1 need. PostgreSQL is expected to meet targets after indexing/query tuning. |
| Security and tenancy | Requires private network access, TLS, ACLs, encryption at rest where supported, secret-managed credentials, tenant/scope-aware keys, no sensitive values in keys/payloads, and isolation tests. A shared keyspace increases blast radius if namespacing or ACLs fail. |
| Consistency | TTL and eviction are not safe consistency guarantees. Authorization and financial state remain authoritative in PostgreSQL. |
| Scale and availability | Managed Redis can support shared counters/coordination, but introduces service quotas, failover behavior, memory eviction and regional placement to operate. |
| Cost and maintenance | Adds a stateful service, monitoring, sizing and failure modes. Cost and operational burden are unjustified absent measured latency or distributed-coordination need. |
| Decision | **Not selected for general caching in V1.** Reassess after benchmarks for distributed rate limiting or short-lived coordination; any addition needs a narrow use case and failure policy. |

Redis must not become the queue (selected queue architecture is managed cloud queue), authorization store, ledger, source of reconciliation truth, audit store, or only record of a scheduled job.

## 6. Dashboard and metadata strategy

Do not introduce a blanket “cache the dashboard” rule. Start with tenant/entity-filtered SQL, selective indexes and a rebuildable reporting read model. The dashboard should distinguish:

- **Current financial facts** (balances, ready-to-pay values, allocation/reconciliation status): authoritative primary read/consistent snapshot.
- **Operational summaries** (queue counts, processing trends, aging distribution): projection may be eventually consistent if its `as_of` timestamp and freshness are visible; initial maximum staleness proposal is 30 seconds.
- **Historical reports**: immutable generated snapshot, labeled with time range, source watermark and generation time. It is not a live balance.

Frequently requested low-risk metadata may be cached only after profiling, with tenant/entity scope where applicable, a clear version, bounded TTL and documented invalidation. Tenant roles, effective permission, retention, residency, integration consent and money-related policies must not use a stale shared cache.

## 7. HTTP and CDN behavior

- Public content-hashed frontend assets may use shared CDN caching.
- Authenticated financial, document, user, tenant, search, dashboard-total, signed-link and export responses are private; use `Cache-Control: no-store` where sensitive and never permit shared CDN reuse.
- If an endpoint is explicitly approved for private browser caching, bind it to a user/session and tenant scope, use short TTL, reauthorize on every server request, and clear on logout/tenant switch. Default remains no-store.
- Do not cache redirects to signed object URLs or let a CDN extend signed URL validity.
- Avoid caching `401`, `403`, tenant-not-found or authorization responses in a way that leaks existence across tenants.

## 8. Monitoring and failure handling

If a cache is introduced, monitor hit/miss/eviction rate, origin fallbacks, stale serves, invalidation lag/failures, cache errors, key cardinality, memory/CPU, hot keys, TTL distribution and tenant fairness. Avoid tenant IDs, user IDs, invoice IDs and other high-cardinality/sensitive labels in aggregate telemetry. Use sampled, redacted diagnostic traces.

Alert on:

- Any stale authorization or financial response (zero tolerance).
- Failed or delayed permission/tenant-setting invalidation.
- Cache outage, eviction/memory pressure or origin fallback surge.
- Dashboard projection age beyond its declared maximum.
- Redis key growth, connection saturation, hot-key contention or repeated stampede.

The safe fallback is authoritative database access for optional cached resources. If fallback threatens database SLOs, rate-limit expensive reads or return an explicit retryable service error; do not substitute a success-shaped stale value.

## 9. Related documents

- [Performance Strategy](./performance-strategy.md)
- [Cache Invalidation Policy](./cache-invalidation-policy.md)
- [Database Architecture](./database-architecture.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [API Architecture](./api-architecture.md)
- [Final Technology Stack](./final-technology-stack.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)

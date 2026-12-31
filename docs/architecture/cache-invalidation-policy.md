# InvoiceTruth Cache Invalidation Policy

**Phase:** 01 - System Architecture  
**Prompt:** P01-020 - Caching & Performance Architecture  
**Status:** Proposed policy; applicable only if a cache is later approved  
**Date:** 2026-11-30

## 1. Governing rule

No general-purpose cache is enabled for V1. This policy defines the approval and invalidation contract for any future cached projection or metadata. **A TTL is not an invalidation strategy, and invalidation is not a substitute for an authoritative read.** If the application cannot prove that a stale value is harmless and clearly represented as stale, do not cache it.

## 2. Resource-specific policy

| Resource / mutation | Cache treatment | Invalidation trigger | Consistency and recovery |
|---|---|---|---|
| Hashed static frontend asset | CDN allowed; immutable key, long TTL. | Deploy publishes a new content hash. | Old asset can expire naturally; HTML/bootstrap references the current hash. Purge only for emergency exposure/removal. |
| Global, versioned reference metadata | Optional future cache. | Controlled data release increments dataset version. | Versioned key and bounded TTL; stale values are limited to data explicitly approved as display/reference-only. |
| Tenant display preference or low-risk profile field | Optional future cache; not region, retention, security, access or financial settings. | Commit of owner-module update emits invalidation/version event via outbox. | Key includes tenant and config version; proposed TTL <= 60 seconds. If version freshness cannot be established, read primary. |
| Tenant membership, role, capability, entity scope, field masking | Not shared-cached. | Every request resolves current authoritative authorization; user state is discarded at request end. | Role removal or tenant/entity switch applies on next request. Any stale grant is a security incident; TTL is not an acceptable mitigation. |
| Financial balance, allocation, payment status, reconciliation result, approval | Not cached as current state. | Not applicable. | Primary/domain transaction read or explicit consistent snapshot. After a mutation, read from primary. Never rely on event invalidation to show current money or state. |
| Document metadata, extracted values, audit events, private file/export | Not shared-cached. | Not applicable. | Owner-module/object-store authorization on each access; fresh scoped download URL only after authorization. |
| Operational dashboard counts/trends | Optional projection/cache only if approved; exclude financial totals and decision truth unless snapshot semantics explicitly permit. | Domain outbox updates projection generation; mutation-triggered refresh for read-after-write if needed. | Proposed maximum age 30 seconds; expose `as_of`/version. On projection lag, label stale or query primary; never show as live. |
| Rate-limit token bucket | Short-lived control state, not application-data cache. | Atomic bucket refill/expiry. | Use shared managed limiter only where distributed enforcement is needed; retain independent edge protection and documented backend-failure behavior. |

## 3. Invalidation mechanism

1. The source module commits the data change and an outbox event/version increment in one PostgreSQL transaction.
2. A consumer invalidates or advances the cache generation after commit. The event is safe to deliver more than once.
3. Keys for mutable candidates include the source resource/config generation. New reads use the new generation, leaving old entries unreachable until TTL expiry rather than requiring wildcard deletion.
4. Cache fills are conditional on the source version still matching the version used to create the value. A slow old fill must not repopulate a key after a newer version is committed.
5. If invalidation delivery is delayed or fails, monitoring alerts and TTL bounds cleanup; any resource requiring immediate correctness is not cache-eligible.
6. Tenant offboarding, tenant switch, logout and membership/entity-scope changes revoke access and clear applicable request-local state. Purge tenant-specific cache namespace if one exists, but do not depend on purge to protect authorization.

No event consumer may perform broad cache flushes that affect other tenants. Invalidation keys are server-generated and tenant-scoped; no client-supplied tenant value is used to select a cache namespace.

## 4. Consistency classes

### Strong/current

Use the authoritative PostgreSQL primary/domain command for authorization, tenant membership, protected resource access, financial balances, allocations, approvals, reconciliation status, payment settlement, evidence integrity and consequential workflow transitions. Do not serve from a stale cache or asynchronous read replica.

### Bounded eventual consistency

May be approved only for low-risk display metadata and operational summary projections. Define the maximum age, source event/watermark, tenant/entity scoping, visible `as_of` timestamp, invalidation owner, fallback and stale behavior. A user mutation that must appear immediately uses a read-after-write primary path or forces projection refresh before rendering.

### Immutable versioned

Hashed frontend assets and historical report snapshots use immutable versioned keys. A later source change creates a new version; it does not mutate an old snapshot. Historical snapshots must clearly state period, generation time and source watermark.

## 5. Failure and stale-data behavior

- Cache read/write/invalidation errors are logged and measured with redaction. Never hide them behind a fabricated success value.
- For an optional cacheable value, fall back to the authoritative origin if capacity allows. If fallback threatens database availability, apply rate control or return an explicit retryable error.
- Never fall back to stale authorization, stale money, stale reconciliation/approval status, or a stale signed URL.
- If dashboard projection age exceeds its maximum, show a stale indicator and timestamp or fetch authoritative data. Do not keep presenting stale data without disclosure.
- If the cache or invalidation stream is unavailable, queue invalidation work durably, alert on lag, and disable caching for affected resource classes until freshness is restored.
- On backend/cache recovery, reconcile generation/version watermarks before re-enabling reads. Purge is a cleanup mechanism, not the only correctness barrier.

## 6. Testing requirements

Any cache introduction requires tests for:

- Tenant A cannot read Tenant B keys or infer resource existence.
- Two users/roles within one tenant cannot reuse an unmasked or differently scoped result.
- Membership, role and entity permission changes take effect on the next authorized request.
- Resource update racing with a delayed cache fill cannot resurrect the previous version.
- Duplicate/out-of-order invalidation events are harmless; lost events are detected by lag monitoring and bounded TTL.
- Financial mutation followed by immediate read returns current primary state.
- Cache outage, eviction, stale projection and Redis failover do not produce success-shaped stale values.
- Tenant offboarding removes or renders inaccessible any tenant-specific key and private artifact.

No cache may be enabled in production before its owner documents its staleness class, key schema, invalidation event, fallback, retention, monitoring and security review.

## 7. Related documents

- [Caching Architecture](./caching-architecture.md)
- [Performance Strategy](./performance-strategy.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [Database Architecture](./database-architecture.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)

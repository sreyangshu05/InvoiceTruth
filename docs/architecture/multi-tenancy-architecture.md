# InvoiceTruth Multi-Tenancy Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-006 - Multi-Tenant SaaS Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Executive recommendation

Use a **shared application and shared PostgreSQL database with shared tables**, with a mandatory `tenant_id` on every tenant-owned record. Enforce isolation with server-side membership/capability authorization, tenant-aware repositories, PostgreSQL Row-Level Security (RLS), tenant-scoped object-store access, and isolation tests at every storage and processing boundary.

This is the best initial cost/operability fit for an SMB SaaS while preserving the option to move selected tenants to dedicated schemas, databases, keys, or deployment cells later. RLS is defense in depth: it catches missing tenant filters and restricts normal application-role queries, but it does not make a compromised application or a SQL-injection-vulnerable process safe.

## 2. Tenant, organization, and entity concepts

Use the following terms consistently:

- **Tenant:** The top-level security and data-isolation boundary. Every request, job, database row, object, search, cache entry and audit event is associated with a tenant.
- **Organization:** The customer's account/workspace and tenant-level profile: legal/trade name, tax and locale settings, base currency, industry preset, retention policy, memberships and enabled integrations. For V1, one customer organization maps to one tenant (`OrganizationId` and `TenantId` may share an identifier but remain conceptually distinct).
- **Business entity / branch / ledger:** A child scope inside an organization for multi-GSTIN, branch, or ledger use. It is not a separate tenant in the initial model. Rows that are entity-specific carry `business_entity_id`, and entity-scoped permissions are checked in addition to tenant permissions.
- **User membership:** A user's explicit association to one tenant with roles/capabilities and, when needed, an allowed entity/branch scope. One user may belong to multiple tenants (for example an accountant serving several customers); this does not create cross-tenant access.

Tenant/workspace selection in a URL or request is only a locator. The backend must resolve it to an active membership and effective capability on every request. Possession of a tenant ID, slug, UUID, object key, or queue message is never sufficient authorization.

## 3. Tenancy storage options

| Model | Isolation characteristics | Infrastructure and operating cost | Advantages | Risks / trade-offs |
|---|---|---|---|---|
| **Shared tables with `tenant_id` (shared schema)** | Application and RLS enforce row boundaries inside common tables | **Lowest initial cost and operational burden**; one database cluster, migration path, backup and monitoring plane | Simple onboarding; pooled capacity; straightforward cross-tenant SaaS operations; supports current modular-monolith design | A query omission can expose rows without RLS; noisy-neighbor contention; pooled backup/restore and tenant deletion need precise tooling; RLS does not contain a fully compromised app process |
| Schema per tenant | Separate table namespace per tenant in one database/cluster; still shares compute and failure domain | **Moderate/high operations** as tenant count grows: per-schema migrations, grants, search paths, restore and connection-pool complexity | Clearer logical namespace; can ease selective schema customization | Does not provide a separate database failure boundary; migration fan-out and schema drift; cross-tenant operations and provisioning become harder; schema name is not authorization |
| Database per tenant | Separate database per tenant, possibly separate instances/accounts | **Highest cost and operating burden**: database minimums, connections, backups, patching, monitoring, migrations, restore and tenant lifecycle repeated | Stronger blast-radius and performance isolation; tenant-specific backup/restore/keys/region options; useful for contractual enterprise isolation | Can be expensive at SMB scale; fleet management, upgrade consistency, connection routing, DR and support tooling are complex |

### Initial choice

Select **shared tables with `tenant_id` and PostgreSQL RLS** for V1, with entity-level scoping where a child business entity or branch is restricted. Keep tenant-routing and storage access behind interfaces so a high-assurance tenant can move to a dedicated database or cell without changing domain behavior.

This choice assumes a trusted backend application tier and conventional SaaS threat model. If a contract requires protection from a compromised shared application process or independent cryptographic/database administration, evaluate a dedicated tenant database/account and key boundary instead of claiming shared-schema RLS provides that guarantee.

## 4. Tenant identification and request context

For each API request:

1. Authenticate the user through the configured identity/session mechanism.
2. Resolve a tenant locator (workspace path or explicit selection) to a canonical tenant record on the server.
3. Verify that the membership is active, the tenant is active, the requested action is permitted, and any requested business entity is within the user's authorized entity scope.
4. Create an immutable request context containing `actor_id`, `tenant_id`, capabilities, authorized entity scope, `correlation_id`, and session/authentication attributes.
5. Begin a database transaction and set transaction-local tenant context for RLS. Pass the same context to every repository and external-storage adapter.
6. Clear transaction/cache/request context when the operation completes; never reuse it across pooled connections, async tasks, or tenant switches.

Reject requests with missing/ambiguous tenant context for tenant-owned data. Platform-level health/configuration endpoints use a separate narrowly scoped identity and repository path; they are not normal tenant requests with an omitted filter.

## 5. Tenant-scoped data and configuration

Every tenant-owned table includes a non-null `tenant_id`. Tables that are limited to particular business entities additionally include a `business_entity_id` or equivalent scope. Tenant-leading indexes, unique constraints, and (where appropriate) composite foreign keys prevent identifiers or references from being accidentally reused across tenants.

Tenant-specific configuration includes:

- Organization/business profile, region, locale, base currency, fiscal year and industry preset.
- Matching tolerances, approval policy, feature entitlements and quotas.
- Enabled integrations, connection state and provider mapping metadata.
- Data location, retention, legal hold and deletion status.

Configuration changes are versioned/audited. A tenant administrator may change only settings the product permits; region assignment, residency, retention/legal hold and security-critical policy are controlled by an authorized platform process and applicable legal policy. Do not allow tenant-supplied configuration to change its `tenant_id`, physical region or database route.

## 6. Membership, roles, and organization switcher

Membership records associate `user_id`, `tenant_id`, active status, role/capability assignments, and optional entity/branch scope. The server resolves this membership; it does not trust role names or tenant/entity claims supplied by the browser.

- A user who belongs to multiple organizations switches the active workspace. Every subsequent request is re-authorized for that tenant.
- A user within a multi-entity organization may have access to only selected business entities. Tenant membership alone does not grant all entity-scoped data.
- Role templates (Owner, Finance Manager, Bookkeeper, Accountant/CA, Procurement, Receiver) and read-only, time-bound Auditor access are enforced server-side.
- Receiver responses must omit unit prices, invoice totals and bank balances in the API response itself.
- Deactivation/revocation invalidates sessions and access promptly, according to the PRD's proposed sub-60-second target. Historical audit attribution remains.

## 7. Tenant-level audit, export, and deletion

### Audit

Every tenant business/audit record carries `tenant_id`. Audit events also include actor, role, action, target, UTC timestamp, correlation ID and appropriate before/after state. Tenant audit queries and exports always require membership/capability checks and RLS. Audit records are append-only and cannot be changed by tenant admins. Platform/operator actions use a distinct platform audit trail and are not hidden in tenant records.

### Export

An authorized owner/admin requests an asynchronous tenant export. The export process:

1. Captures a tenant-scoped consistent data set, including permitted metadata, original evidence, versions, audit history and a SHA-256 manifest.
2. Verifies that every exported row/object belongs to the requested tenant and authorized entities.
3. Stores the archive in private object storage and issues a short-lived, revocable download link to an authorized requester.
4. Records request, requester, export scope, checksum, completion, download and expiry/deletion audit events.

Large exports run asynchronously and must not time out or silently omit evidence. Bulk export cannot be used to bypass normal field masking unless the requesting role is explicitly permitted to export those fields.

### Deletion and offboarding

Deletion is a controlled lifecycle, not an immediate cascade:

1. Verify authority, re-authentication/MFA, pending export request and any legal hold or statutory retention obligation.
2. Disable sign-in, invitations, integrations, intake addresses and new jobs; mark the tenant as `offboarding`.
3. Produce/verify the tenant archive when requested or required by policy.
4. Purge tenant-specific search/cache/index records, queued jobs, provider mappings and active object references; revoke credentials and access grants.
5. Delete or anonymize personal/business data only when permitted. Preserve records subject to retention/legal hold and document the reason and expiry.
6. Ensure backups age out under the backup schedule; deletion from live storage is not a claim that every immutable backup is immediately rewritten.
7. Record completion and verify remaining tenant references, objects, indexes and credentials.

The PRD's D-10 retention policy (including possible 7-8 year statutory retention) is unresolved. Exact deletion timeframes, legal holds, backup expiry and treatment of append-only audit records require product/legal approval before implementation.

## 8. Cost and operational posture

Shared tables minimize baseline database and operations cost. Tenant isolation is implemented through application context, RLS, object controls, queue validation, and automated tests rather than one dedicated database per SMB. This concentrates performance and maintenance in one fleet, so capacity plans must also test noisy-neighbor behavior, large tenants, queue quotas, and search/index contention.

Shared-schema growth controls:

- Partition or shard only after measured table size, tenant throughput, maintenance windows, or noisy-neighbor impact requires it.
- Consider workload quotas and per-tenant upload/job limits for fairness.
- Keep tenant IDs in indexes and storage paths; never build a global unfiltered search query.
- Maintain a tenant directory/residency routing abstraction before adding regional cells.
- Track per-tenant cost/usage without exposing one tenant's billing or metrics to another.

## 9. Future enterprise isolation options

Escalate from shared tables only when contractual, regulatory, residency, performance, key-management, or restore requirements justify the added cost:

1. **Dedicated encryption key:** Per-tenant key management while retaining shared compute/data tables, if threat model and provider support make it meaningful.
2. **Dedicated schema:** Use only if schema-level customization or migration boundary has clear value; it is not equivalent to a separate database.
3. **Dedicated database / tenant cell:** Route selected tenant to a dedicated database, object namespace, queue, keys and perhaps application pool. Use the same public module interfaces and migration automation.
4. **Dedicated cloud account/region:** For contractual isolation or residency that cannot be met by a shared regional cell.

Do not introduce a second tenancy mode without automated provisioning, migrations, backup/restore, monitoring, support and deprovisioning workflows. Any dedicated mode still needs application authorization and tenant-scoped user memberships.

## 10. Related documents

- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [Tenant Security Model](./tenant-security-model.md)
- [Backend Architecture](./backend-architecture.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md)


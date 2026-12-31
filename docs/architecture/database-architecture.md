# InvoiceTruth Database Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-007 - Database Technology & Architecture Design  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Decision summary

Use **managed PostgreSQL as the primary transactional database**, deployed in the approved tenant region with managed high availability, encrypted backups and point-in-time recovery. Start with one shared database and shared relational tables partitioned logically by `tenant_id`, enforced by application authorization and PostgreSQL Row-Level Security (RLS).

Use PostgreSQL relational tables for canonical financial, workflow, identity, reconciliation and audit data. Use `JSONB` selectively for versioned provider/OCR payloads and evolving extraction metadata, not as the primary representation for amounts, line items, allocations or relationships. Store original documents in encrypted object storage rather than database BLOBs.

Do **not** add MongoDB, Redis, or a dedicated search database for V1. Add read replicas or specialized stores only after workload evidence demonstrates a need.

## 2. Source requirements

The design follows [the Phase 00 PRD](../InvoiceTruth_PRD_v1.0.md), [functional requirements](../P00-012-Functional-Requirements-Specification.md) and [non-functional requirements](../P00-013-Non-Functional-Requirements-Specification.md):

- Exact `NUMERIC`/decimal arithmetic for money, quantity, tax and FX; never IEEE-754 floating point for authoritative values.
- A many-to-many evidence chain among POs, delivery records, invoices, credit/debit notes and payments.
- Atomic payment allocations, partial payments and balance updates.
- Immutable original evidence and append-only extraction versions and audit events.
- Strict tenant and entity/branch isolation.
- Proposed search p95 <= 1 second for 50,000 documents per tenant; API reads p95 <= 300 ms and writes p95 <= 500 ms.
- Proposed managed Multi-AZ database availability >= 99.95%, RPO <= 15 minutes, RTO <= 4 hours; these targets require deployment/budget validation.
- Encrypted daily full and continuous incremental backups, with restore tests; retention duration and legal policy remain subject to D-10.

## 3. Logical data domains

The backend modules own their relational tables and migrations as described in [Backend Module Boundaries](./backend-module-boundaries.md). Principal data groups:

| Domain | Example records | Database treatment |
|---|---|---|
| Tenant and access | Organization, business entity, user membership, role, integration configuration | Relational, tenant/entity-scoped; unique constraints include scope |
| Evidence and documents | Logical document, evidence object reference, checksum, extraction version, classification, source channel | Relational metadata; binary source/derived files in object storage |
| Entity resolution | Canonical party, supplier/customer profile, alias, resolution decision | Relational canonical records and aliases; provider candidate payload may be versioned JSONB |
| Procurement and delivery | Purchase order/lines, supplier invoice/lines, tax components, delivery/GRN/lines | Relational, foreign-keyed within tenant; exact decimal fields |
| Payment | Bank import, normalized transaction, payment references, source-row provenance | Relational; source CSV/OFX document remains immutable evidence |
| Reconciliation | Match run, match result, evidence-chain link, payment allocation, policy snapshot | Relational and transactional; M:N links use junction tables |
| Discrepancy and workflow | Exception case, review task, approval assignment/decision, version | Relational lifecycle state with audit references |
| Audit | Append-only actor/action/target/before-after/correlation records | Relational append-only event table; tenant-scoped query and export |
| Reporting | Materialized or maintained read projections, report/export job status | Derived and rebuildable; not authoritative for financial state |

Use `tenant_id NOT NULL` on every tenant-owned row. Add `business_entity_id` to rows with branch/ledger restrictions. See [multi-tenancy architecture](./multi-tenancy-architecture.md) and [tenant isolation strategy](./tenant-isolation-strategy.md).

## 4. Relational model and JSONB

### Relational source of truth

Relationships and invariants are central to InvoiceTruth: invoices reference suppliers and POs; delivered quantities link to PO lines; payment allocations connect transactions to invoices; audit events record the transition. Represent these using normalized relational rows, foreign keys, unique constraints, check constraints and explicit transaction boundaries.

Many-to-many links such as an invoice linked to multiple delivery records and a payment allocated across multiple invoices use join tables with their own tenant ID, amount/quantity where relevant, provenance, and lifecycle. Do not encode these links as arrays or embedded mutable objects.

### JSONB use

`JSONB` is appropriate for:

- Raw/normalized provider response snapshots with schema version and provider provenance.
- Evolving OCR extraction payloads, confidence values, bounding boxes and fields not yet normalized.
- Low-frequency configuration that is genuinely flexible and does not participate in financial constraints.

Canonical supplier IDs, currencies, amounts, tax components, line items, allocations, approval state and audit keys remain relational columns/rows. Validate every payload against a versioned schema before storing it. Promote frequently filtered/aggregated values into typed columns. Add GIN/JSONB indexes only for measured query paths and maintain tenant filters in every query.

## 5. Indexing and query strategy

- Index tenant-scoped access patterns with `tenant_id` leading where query shape supports it, for example `(tenant_id, document_status, created_at)` or `(tenant_id, supplier_id, document_date)`.
- Use tenant-inclusive unique constraints for human/provider identifiers and scoped aliases.
- Index foreign keys and join columns needed for evidence-chain traversal and allocation queries.
- Use partial indexes for active/unmatched items where they materially reduce hot query cost.
- Use B-tree indexes for exact IDs/dates/status and PostgreSQL full-text/trigram indexes for initial document search.
- Keep JSONB GIN indexes narrow and evidence-based; broad JSON indexing increases write/storage cost.
- Run `EXPLAIN (ANALYZE, BUFFERS)` against representative tenant distributions. Include hot, large, and sparse tenants, not only uniform test data.
- Verify the PRD's 50k-document/tenant p95 search target with realistic filters, tenant/entity RLS and aggregation/faceting enabled.

Avoid global unfiltered queries. Apply tenant and entity authorization before counts, pagination, ranking or report aggregation.

## 6. Transactions and concurrency

PostgreSQL transactions provide atomic updates for business state, allocation totals, approval transitions and audit append. Use constraints for local invariants and explicit row locking or optimistic versioning for cross-row invariants.

For payment allocation, a single transaction should:

1. Lock the payment and affected invoice balance rows in deterministic order.
2. Verify tenant/currency, payment remaining amount, invoice remaining balance, idempotency key and current versions.
3. Insert allocation rows and update/recompute derived balances.
4. Record the reconciliation/workflow and audit state.
5. Commit all effects together; on any failure, roll back.

An allocation must never exceed the payment amount; invoice balances must update atomically. Use a unique idempotency key for retried commands. For complex invariants, use row-level locks and bounded transaction retries; use serializable isolation selectively where simpler locking is insufficient. Do not assume a `CHECK` constraint can safely enforce a sum across multiple rows.

Use `READ COMMITTED` as the normal starting isolation level with explicit constraints/locks. Evaluate `SERIALIZABLE` for specific operations after profiling; serialization failures must retry the full idempotent transaction. Keep external OCR, accounting, email and object-store calls outside database transactions.

## 7. Tenant isolation in the database

Use the [shared-table PostgreSQL model](./tenant-isolation-strategy.md):

- `tenant_id` is mandatory on tenant records and included in scoped unique keys/relationships.
- Each request/job receives a server-verified `TenantContext`.
- Set tenant context transaction-locally and apply RLS `USING` and `WITH CHECK` to all tenant tables.
- Runtime role is not table owner and has no `BYPASSRLS`; a separate migration role owns schema changes.
- Add entity/branch scope to policies where users may access only selected entities within a tenant.
- Every repository method requires tenant context; no normal application `findById(id)` without scope.

RLS is defense in depth against query omissions, not protection from arbitrary SQL under a compromised application credential. Parameterized queries, least privilege, secure app code, cross-tenant tests, and dedicated database/cell options for higher assurance remain necessary.

## 8. Reporting and read replicas

Start with primary PostgreSQL queries, appropriate indexes, and rebuildable reporting projections/materialized views. The PRD's live dashboard update and 50k-document search targets are not proof that a separate database is necessary.

**Read replicas are not required at launch.** Consider one only when sustained read load materially affects primary write/transaction SLOs and indexed queries/read projections are insufficient. Replicas are typically asynchronous and may be stale:

- Use replicas only for explicitly eventually consistent dashboards/reports.
- Read-after-write review, approval, tenant settings and export snapshot operations use the primary or an explicitly consistent snapshot.
- Never use a replica for authorization decisions or to confirm that a just-committed allocation/approval exists.
- Measure replication lag and stop/fallback reads when freshness requirements cannot be met.

Do not add a separate search store until PostgreSQL search fails a representative benchmark and the additional tenant-filter/index lifecycle is justified.

## 9. Migrations, backup, and recovery

Use Alembic migrations owned by the backend modules. Apply expand-and-contract changes: add compatible schema, deploy compatible readers/writers, backfill in bounded tenant-aware batches, switch behavior, then remove old structures. Avoid long locks and deploy migrations with a separate privileged role.

Use managed Multi-AZ PostgreSQL with encrypted automated backups and point-in-time recovery. The PRD proposes daily full plus continuous incremental backups, 30-90 day database backup retention, RPO <= 15 minutes and RTO <= 4 hours; confirm service tiers and residency before committing these as SLOs. Original evidence has separate object storage versioning/immutability and checksum verification; database backups alone do not back up source blobs.

Verify backups with recurring isolated restore tests: schema/migration replay, tenant row counts, audit/event integrity, financial invariants, object references, SHA-256 checksums, and correct regional routing. Define retention and deletion coordination after D-07 and D-10 are resolved.

## 10. Supporting data services

| Service | V1 decision | When to revisit |
|---|---|---|
| PostgreSQL primary | **Select** as the only primary database | Scale/region/enterprise isolation needs |
| MongoDB | **Do not add** | Only if a distinct document-native workload has independently proven value; not for invoices/audit/allocations |
| Redis | **Do not add as a database or cache initially** | Measured cache/coordination need; not source of financial truth |
| PostgreSQL read replica | **Defer** | Sustained read contention after query/projection optimization |
| Dedicated search database | **Defer** | Representative PostgreSQL search benchmark fails requirement |
| Object storage | **Required supporting store, not a database** | Stores immutable binaries and exports with tenant/region controls |
| Managed queue | **Required processing service, not a database** | Durable async processing; persistent job state remains in PostgreSQL |

## 11. Related documents and references

- [Database Technology Decision](./database-technology-decision.md)
- [Financial Data Strategy](./financial-data-strategy.md)
- [Backend Architecture](./backend-architecture.md)
- [Multi-Tenancy Architecture](./multi-tenancy-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [PostgreSQL Numeric Types](https://www.postgresql.org/docs/current/datatype-numeric.html)
- [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL JSON Types](https://www.postgresql.org/docs/current/datatype-json.html)
- [PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [PostgreSQL Backup and Restore](https://www.postgresql.org/docs/current/backup.html)
- [MongoDB Decimal128](https://www.mongodb.com/docs/manual/reference/bson-types/#decimal128-bson-data-type)


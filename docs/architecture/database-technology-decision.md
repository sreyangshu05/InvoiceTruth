# InvoiceTruth Database Technology Decision

**Decision ID:** ADR-P01-007  
**Title:** Managed PostgreSQL as the Primary System of Record  
**Status:** Proposed for approval  
**Date:** 2026-11-30

## Context

InvoiceTruth records financial entities and evidence with many-to-many relationships and strong transaction requirements: purchase orders, invoice lines, delivery quantities, tax components, partial payments, allocations, credit/debit notes, reconciliation decisions, approvals and append-only audit events. Tenant isolation, exact amounts and recoverable history are core requirements.

The Phase 00 PRD specifies exact fixed-point monetary representation (example `DECIMAL(18,4)`), no IEEE-754 floats, atomic allocations/state changes, a many-to-many evidence chain, tenant-scoped RLS, append-only audit, and proposed managed Multi-AZ/backup targets. The PRD is still pending decision sign-off; NFR targets require validation.

## Decision

Select **managed PostgreSQL** as the primary transactional database, using shared tables with mandatory `tenant_id`, Row-Level Security, tenant-aware repositories, module-owned migrations, and `NUMERIC`/decimal for all authoritative monetary and quantity data.

Use relational rows and constraints for canonical financial/workflow data. Use PostgreSQL `JSONB` selectively for schema-versioned OCR/provider payloads and other genuinely variable metadata. Keep original files in private object storage. Do not add MongoDB, Redis, a separate search database, or read replicas at launch.

## Alternatives evaluated

| Criterion | PostgreSQL | MongoDB | InvoiceTruth implication |
|---|---|---|---|
| Relational vs document fit | Relational tables, foreign keys, join tables and constraints fit invoices, lines, taxes, allocations, evidence links and audit | Document model fits aggregates with flexible nested structures; references/transactions across invoice/payment/evidence documents need more design | Primary records are relational and cross-linked; PostgreSQL is the more natural source of truth |
| Exact amounts | Exact `NUMERIC` arithmetic | Supports Decimal128, so exact decimal storage is possible when used consistently | Both can store exact decimals; PostgreSQL gives exact decimal plus relational constraints in one model |
| Transactions/consistency | Mature ACID transactions across related rows and isolation levels | Multi-document transactions available, but document model should still be designed to avoid excessive cross-document transactional work | Atomic payment allocation and audit/state transitions are straightforward in a relational transaction |
| JSONB/flexible data | `JSONB` supports variable extraction/provider payloads with validation and selective indexes | Native nested document storage is flexible | JSON variability exists at the extraction edge, not across the whole financial system; PostgreSQL JSONB avoids a second primary store |
| Indexing/reporting | B-tree, GIN, full-text, trigram, joins and SQL aggregation support current dashboard/search requirements | Rich indexes and aggregation pipeline; cross-collection reporting and tenant-safe joins require careful modeling | Start with PostgreSQL indexes/aggregates; benchmark the 50k-document search target before a separate search engine |
| Tenant isolation | RLS can enforce tenant predicates in the database as defense in depth; app authorization still required | Application must consistently include tenant filters or use a more isolated deployment strategy | PostgreSQL aligns with the chosen shared-schema model; RLS is not a defense against compromised app SQL |
| Concurrent writes | Row locks, unique/check constraints, MVCC and transaction isolation support allocation and workflow invariants | Atomicity is strongest within a document; multi-document transactions are available but introduce transaction design/operations concerns | Payment and invoice allocation is naturally multi-row; lock and commit in one PostgreSQL transaction |
| Migrations | Alembic plus SQL schema migrations; expand/contract and controlled backfills | Schema flexibility can reduce upfront migration friction but still requires application/schema evolution governance | Explicit migrations are preferred for financial invariants and compatibility |
| Operations and cost | Managed relational service cost is predictable at current scale; shared DB minimizes per-tenant overhead | Managed MongoDB is also operationally viable, but would add a technology and data-model conversion path | One managed primary plus object storage and queue; no second operational data platform |

## Rationale

The decisive factor is not that PostgreSQL is popular. It is the product's invariant-heavy relational graph. A payment may be split across invoices; an invoice may be settled by partial payments; credit notes may adjust one or more original invoices; reconciliation runs must preserve the evidence/version set that was evaluated. These updates need foreign-key integrity, exact arithmetic and atomic multi-row transitions.

MongoDB's Decimal128 is technically capable of exact decimals and it can run transactions; it is not rejected for inability to store money. It is not selected because the main model is highly relational, the PRD requires SQL-style audits/reports, and flexible extraction payloads can be handled in PostgreSQL JSONB without introducing a second primary database.

## Consequences

### Benefits

- Single ACID source of truth for financial state, allocations, workflow and audit writes.
- Relational constraints and tenant-scoped RLS support the consistency/isolation model.
- SQL and PostgreSQL indexing support dashboard, search, exports and ad-hoc audit queries without a second database initially.
- JSONB supports evolving extraction/provider response shapes while canonical fields remain typed.
- Managed service, one migration path and one backup/restore plane reduce V1 operations.

### Costs and trade-offs

- Schema design and migrations require discipline; JSONB must not become an unvalidated escape hatch.
- RLS, indexes, query plans, connection pools and tenant-leading access patterns need deliberate testing.
- Large tenants can create noisy-neighbor contention in the shared cluster; capacity, quotas and future partition/cell routing are needed.
- A shared application/database is not equivalent to a dedicated database security boundary for a compromised process.
- PostgreSQL replicas are eventually consistent; read-after-write and high-risk decisions must use the primary.

## Supporting-store decisions

- **Object storage:** Required for immutable source bytes, derived previews and export archives; it is not a replacement database.
- **Managed queue:** Required for async OCR/import/reconciliation/export dispatch; PostgreSQL persists authoritative job state/outbox.
- **Redis:** Not a primary or supporting database at launch. Revisit only for a measured cache/coordination requirement.
- **Dedicated search:** Defer until representative PostgreSQL indexing fails the validated search SLO.
- **Read replica:** Defer until measured sustained read load threatens primary write/availability objectives.

## Approval gates

Before production, approve tenant geography/residency and retention (D-01/D-07/D-10), verify the selected managed PostgreSQL service supports the required region/HA/PITR, test RLS with the runtime role, benchmark 50k-doc search and target concurrent transactions, and complete financial invariant and restore tests. No fixed cloud-provider or monthly-cost decision is made here.

## Related documents and references

- [Database Architecture](./database-architecture.md)
- [Financial Data Strategy](./financial-data-strategy.md)
- [Tenant Isolation Strategy](./tenant-isolation-strategy.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [PostgreSQL Numeric Types](https://www.postgresql.org/docs/current/datatype-numeric.html)
- [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL JSON Types](https://www.postgresql.org/docs/current/datatype-json.html)
- [MongoDB Decimal128](https://www.mongodb.com/docs/manual/reference/bson-types/#decimal128-bson-data-type)
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/)


# InvoiceTruth Backend Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-005 - Backend Architecture Design  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Architecture summary

Implement the backend as a **modular monolith with independently deployed API and background-worker processes**, following [the system architecture decision](./system-architecture-decision.md). The 20 modules in this design are logical ownership boundaries, not 20 microservices.

The API handles authentication context, tenant selection, short-lived use cases, and versioned REST/JSON contracts. Background workers handle OCR, document processing, imports, matching batches, notifications, and exports. Both use the same domain packages and PostgreSQL system of record. A managed queue and transactional outbox isolate long-running work from interactive requests.

Use Python/FastAPI as selected in the [technology stack recommendation](./final-technology-stack.md). Cloud vendor, region, OCR provider, and some external connectors remain conditional on Phase 00 decisions.

## 2. Backend layers and boundaries

```text
HTTP / OIDC / Webhook / Queue Adapters
                   |
            Application Use Cases
        (transactions, authorization context,
           orchestration, idempotency)
                   |
       Public Module Commands and Queries
                   |
         Domain Modules / Owned Data
                   |
     PostgreSQL | Object Storage | Providers
```

### In-process service boundaries

- Each module owns its domain rules, persistence mapping, migrations, and public command/query interface.
- API handlers, queue consumers, and integration callbacks are adapters. They invoke application use cases; they do not contain business rules.
- Modules may call another module only through an explicitly published interface. They must not import its repositories, ORM models, internal tables, or private services.
- Cross-module identifiers (such as `SupplierId`, `DocumentId`, and `EvidenceId`) are opaque references. Cross-module foreign keys are allowed only where ownership and lifecycle are stable and documented.
- Shared contracts contain neutral value types, tenant/actor context, error envelopes, event envelopes, money/decimal helpers, and ports. They must not become a dumping ground for domain logic.

### Data and transaction boundaries

- PostgreSQL is the authoritative store for tenant/user metadata, document records, extraction metadata, entities, procurement/delivery/payment records, reconciliation decisions, workflow state, and audit records.
- Evidence bytes live in private encrypted object storage. The Evidence module owns their checksum and storage metadata; the Document module owns logical document identity and lifecycle.
- Each module owns its tables and migrations. Enforce ownership through package boundaries, module-specific repositories, migration ownership, architecture tests, and database grants where practical.
- A command that changes financial state and its audit record must use one transaction. The application use case coordinates the transaction and invokes the audit append port; the Audit implementation has no dependency back into domain modules.
- Cross-module data is read through public queries or versioned projections. Never update another module's rows directly.
- Use exact decimal types for monetary and quantity values. Use idempotency keys and optimistic concurrency/version checks on retried or competing commands.

## 3. Request and background processing

### Synchronous request path

1. Authenticate the principal and create a trusted `ActorContext`.
2. Resolve a tenant membership and effective capability; do not trust a client-supplied tenant ID.
3. Validate request schema and invoke the owning module's command/query.
4. Apply PostgreSQL RLS and application authorization for tenant-scoped reads/writes.
5. Commit business state and audit append atomically for sensitive changes.
6. Map known domain errors to safe HTTP responses and include a correlation ID.

Large file uploads use a short-lived scoped object-storage URL. The API returns accepted/queued state after object durability and job/outbox persistence; it does not wait synchronously for OCR.

### Asynchronous request path

1. The initiating use case commits job state and an outbox event in the same database transaction.
2. The dispatcher publishes a versioned, reference-only message to the managed queue.
3. A worker establishes tenant context from trusted persisted job state, re-authorizes the operation, and processes idempotently.
4. Results, versions, workflow changes, and audit events are persisted before acknowledging the message.
5. Transient errors use bounded backoff; terminal failures go to a monitored DLQ with controlled replay.

Queue messages contain identifiers, schema version, correlation ID, tenant ID, and minimal processing options. They do not carry raw documents, secrets, or unnecessary PII/financial details.

## 4. Module ownership and contract catalogue

The full responsibility, data, interface, event, error, and security contract for every requested module is defined in [Backend Module Boundaries](./backend-module-boundaries.md). The main module responsibilities are:

| Module | Primary responsibility | Authoritative data owner |
|---|---|---|
| Authentication | Verify identity and maintain application session context | Identity-subject mapping and session metadata |
| Organization | Tenant lifecycle and organization profile/settings | Organization and tenant configuration |
| User Management | Memberships, invitations, roles and capability assignments | User profile, membership, invitation and role records |
| Supplier | Supplier-specific procurement profile | Supplier profile linked to canonical `PartyId` |
| Customer | Customer-specific profile, primarily future AR scope | Customer profile linked to canonical `PartyId` |
| Document Management | Logical document record, intake and processing lifecycle | Document metadata/status/classification |
| OCR Processing | Extraction run, provider provenance and candidate fields | OCR job/run and extraction result versions |
| Entity Resolution | Canonical parties, aliases and resolution decisions | Tenant-scoped entity/alias registry |
| Procurement | Purchase orders, supplier invoices, lines and terms | Procurement records |
| Delivery | Delivery challans/GRNs and received quantities | Delivery records and verification status |
| Payment | Bank statements and normalized payment transactions | Imported statement and payment records |
| Reconciliation | Match decisions, evidence-chain links and allocations | Reconciliation results and allocation records |
| Discrepancy | Duplicate/variance case and investigation state | Discrepancy cases and reasons |
| Workflow | Review tasks, approval process and decision state | Tasks, assignments and workflow decisions |
| Evidence | Immutable blob references, hashes and retention state | Evidence metadata and object-store reference |
| Reporting | Tenant-scoped read models and reports | Derived projections only; never source business truth |
| Notification | In-app notifications and delivery attempts/preferences | Notification records/preferences/delivery status |
| Integration | External connector configuration, cursors and normalized inbound results | Connector config/state and provider mapping metadata |
| Audit | Append-only actor/action/change record | Audit records and integrity metadata |
| Administration | Platform policy, feature gates, quotas and privileged support grants | Platform-level administrative configuration |

## 5. Error handling and security conventions

### Error boundaries

Use typed error categories across modules:

- **Validation:** malformed/unsupported input; return safe field-level errors or an explicit quarantine/rejection status.
- **Not found / forbidden:** tenant-scoped lookup or policy failure; do not disclose another tenant's resource existence.
- **Conflict:** duplicate/idempotency conflict, stale version, invalid lifecycle transition, or SoD violation; return a safe conflict that supports correction.
- **Transient infrastructure/provider error:** timeout, database/queue/storage failure, or external provider `5xx`; retry only where the operation is idempotent and within a bounded policy.
- **Terminal processing error:** corrupt/password-protected file, unsupported format, or exhausted attempts; persist a visible job status and DLQ record.
- **Unexpected defect:** fail the operation, log a sanitized exception with correlation ID, alert as appropriate, and never return success-shaped data.

The HTTP adapter translates domain errors to stable API error codes. Queue adapters translate retryable failures to retry/visibility semantics. Provider-specific errors are mapped at the Integration/OCR adapter boundary. No module silently defaults, swallows, or mislabels an error as success.

### Security baseline for every module

- Require `ActorContext` and `TenantContext` for tenant-owned data operations; background jobs derive these from authenticated persisted job state.
- Enforce tenant scope in both application policy and PostgreSQL RLS; use tenant-scoped object keys and short-lived object URLs.
- Apply least privilege, server-side RBAC, field-level masking, input validation, and audit coverage. Receiver APIs must omit prices, invoice totals, and bank balances.
- Use TLS in transit, managed encryption keys at rest, secret-manager references rather than credentials in records/logs, and no PII/amounts/document content in operational logs.
- External processing requires approved data-processing terms, region, retention/no-training controls, and consent where applicable. Do not store raw bank credentials or scrape private accounts.

## 6. Administration and operational separation

Organization/User Management modules provide customer-facing tenant administration. The Administration module is for platform-level configuration and tightly controlled operational actions; it does not own tenant members or replace tenant authorization.

Privileged platform access uses a separate identity/policy path, MFA, least privilege, time-bounded grants, approval where required, and immutable audit. Support access is denied by default, purpose-bound, and visible in the tenant audit history where it can affect tenant data. Do not implement hidden impersonation or unrestricted cross-tenant query paths.

## 7. Related documents

- [Backend Module Boundaries](./backend-module-boundaries.md)
- [Backend Dependency Map](./backend-dependency-map.md)
- [System Architecture Decision](./system-architecture-decision.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)


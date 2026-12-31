# InvoiceTruth Backend Dependency Map

**Phase:** 01 - System Architecture  
**Prompt:** P01-005 - Backend Architecture Design  
**Status:** Proposed dependency rules  
**Date:** 2026-11-30

## 1. Dependency direction

The map below shows **compile-time/application-port dependencies**, not queue subscriptions. An arrow points from a caller/consumer to the public contract it is allowed to use. It is intentionally acyclic.

```mermaid
flowchart TB
    api["HTTP / Queue / Webhook Adapters"]
    usecases["Application Use Cases<br/>transaction + orchestration"]
    shared["Shared Contracts<br/>IDs • context • errors • event envelope"]
    org["Organization"]
    users["User Management"]
    auth["Authentication"]
    evidence["Evidence"]
    entity["Entity Resolution"]
    documents["Document Management"]
    ocr["OCR Processing"]
    supplier["Supplier"]
    customer["Customer"]
    procurement["Procurement"]
    delivery["Delivery"]
    payment["Payment"]
    reconciliation["Reconciliation"]
    discrepancy["Discrepancy"]
    workflow["Workflow"]
    reporting["Reporting"]
    notification["Notification"]
    integration["Integration"]
    audit["Audit"]
    admin["Administration"]
    infra["Ports / Adapters<br/>PostgreSQL • object store • queue<br/>IdP • OCR • external systems"]

    api --> usecases
    usecases --> shared
    usecases --> auth
    usecases --> org
    usecases --> users
    usecases --> evidence
    usecases --> entity
    usecases --> documents
    usecases --> ocr
    usecases --> supplier
    usecases --> customer
    usecases --> procurement
    usecases --> delivery
    usecases --> payment
    usecases --> reconciliation
    usecases --> discrepancy
    usecases --> workflow
    usecases --> reporting
    usecases --> notification
    usecases --> integration
    usecases --> audit
    usecases --> admin

    users --> org
    auth --> users
    supplier --> entity
    supplier --> org
    customer --> entity
    customer --> org
    documents --> evidence
    ocr --> evidence
    procurement --> supplier
    procurement --> entity
    procurement --> documents
    delivery --> procurement
    delivery --> documents
    delivery --> evidence
    payment --> entity
    payment --> documents
    payment --> evidence
    reconciliation --> procurement
    reconciliation --> delivery
    reconciliation --> payment
    reconciliation --> entity
    discrepancy --> reconciliation
    discrepancy --> evidence
    workflow --> users
    notification --> users
    reporting --> shared
    audit --> shared
    admin --> auth
    admin --> org
    admin --> users
    admin --> integration

    auth --> shared
    org --> shared
    users --> shared
    evidence --> shared
    entity --> shared
    documents --> shared
    ocr --> shared
    supplier --> shared
    customer --> shared
    procurement --> shared
    delivery --> shared
    payment --> shared
    reconciliation --> shared
    discrepancy --> shared
    workflow --> shared
    reporting --> shared
    notification --> shared
    integration --> shared
    audit --> shared
    admin --> shared

    infra --> shared
```

### Interpretation and constraints

- The application use-case layer owns orchestration and transaction boundaries. It can call multiple module ports without causing domain modules to call each other back.
- Domain modules depend inward on shared value/contract types and explicitly listed public ports. The diagram does not authorize direct repository/table access.
- Persistence/provider adapters implement ports and are injected at composition time. Infrastructure points to shared port contracts; application/domain packages do not depend on a cloud SDK or ORM adapter.
- Authentication depends on User Management's membership query; User Management depends on Organization's lifecycle query. The reverse calls are prohibited.
- Reconciliation may query Procurement, Delivery, Payment, and Entity Resolution through public read interfaces; these source modules do not depend on Reconciliation.
- Workflow stores subject references and approval state, not discrepancy or invoice internals. An application use case validates and coordinates a decision.
- Audit exposes an append port through shared application contracts; domain mutations do not import the Audit implementation. The append operation joins the caller's transaction.
- Reporting and Notification consume event contracts. They do not own or mutate authoritative module data.
- External integration adapters call public use-case commands and publish normalized events; domain modules do not depend on provider-specific code.

## 2. Event flow is not a module dependency

The logical event flow can return a result to the original business capability (for example `DocumentReadyForExtraction` leads to `ExtractionCompleted`). This is not a circular code dependency:

```mermaid
flowchart LR
    document["Document Management"]
    coordinator["Processing Use Case / Queue Consumer"]
    ocr["OCR Processing"]
    evidence["Evidence"]
    reporting["Reporting Projection"]
    notification["Notification"]
    workflow["Workflow"]
    events[["Versioned Event Contracts + Outbox/Queue"]]

    document -->|"DocumentReadyForExtraction"| events
    events --> coordinator
    coordinator -->|"load authorized source"| evidence
    coordinator -->|"process candidate"| ocr
    ocr -->|"ExtractionCompleted / NeedsReview"| events
    events --> coordinator
    coordinator -->|"record extraction reference/status"| document
    events --> reporting
    events --> notification
    events --> workflow
```

The queue and outbox transport facts/commands, while the coordinator depends on each module's public interface. Neither Document nor OCR imports the other's implementation. Event schemas are versioned, consumers are idempotent, and authoritative state is committed before an event is published.

## 3. Data ownership and access rules

| Rule | Enforcement approach |
|---|---|
| One owner per write model | Each module owns its tables, repository, migration set, and write paths. |
| No internal table access | Cross-module reads use public query ports or an explicitly owned projection; no importing ORM models/repositories or joining another module's private tables. |
| Stable cross-module references | Use opaque IDs and documented public DTOs. Cross-module foreign keys are limited to stable lifecycle relationships and reviewed in design. |
| Transaction ownership | The application use case opens the unit of work. A module command owns its invariants; multi-module transactions are explicit, short, and tested. |
| Audit consistency | Sensitive state and audit append are committed together through a transaction-bound append port. Audit has no business-module callbacks. |
| Asynchronous consistency | Use an outbox for committed events; consumers own deduplication/retry state and cannot mutate producer-owned data. |
| Tenant isolation | Tenant context is mandatory in every repository/API/worker call; PostgreSQL RLS and service checks enforce tenant boundaries. |
| External data | Integration adapters normalize provider data before invoking domain ports; no provider SDK/model type crosses into domain contracts. |

If a read model needs fields from several modules, Reporting owns a projection built from published events or approved read contracts. The projection is explicitly derived, rebuildable, tenant-filtered, and never a source for authoritative financial updates.

## 4. Circular dependency prevention

1. Maintain the dependency direction shown in Section 1 as an architecture fitness test.
2. Prohibit imports from another module's `internal`, `repositories`, `models`, or private persistence packages.
3. Permit cross-module references only through `public` commands, queries, DTOs, and versioned event contracts.
4. Put workflow sequencing in application use cases or queue consumers, not in two domain modules that call each other.
5. If two modules require each other's private data to complete one command, reconsider the boundary: move the invariant to one owner or introduce an application orchestration port/projection.
6. Keep the Shared Contracts package dependency-free from business modules. It may contain IDs, decimal/value types, actor/tenant context, event envelopes, and error categories, but no business workflows.
7. Review new module edges and database joins during code review; reject cycles even when hidden behind a service locator.
8. Use module-owned migrations and tests that assert no unauthorized import/table dependency has been introduced.

## 5. Dependency and failure ownership

- The API adapter owns HTTP status/error serialization, request IDs, and safe response shape.
- The application use case owns transaction scope, idempotency coordination, tenant context propagation, and orchestration failures.
- A domain module owns validation, invariant, lifecycle, and conflict errors for its data.
- An infrastructure adapter owns database/queue/storage/provider error classification and retryability translation.
- A queue consumer owns acknowledgment, retry/backoff, DLQ routing, and idempotent handling.
- Authentication/authorization failures fail closed. External OCR/accounting/bank outages do not silently become successful business outcomes.
- Logs and traces include correlation/tenant identifiers only as approved, never raw document data, bank narration, secrets, or unnecessary PII/amounts.

## 6. Related documents

- [Backend Architecture](./backend-architecture.md)
- [Backend Module Boundaries](./backend-module-boundaries.md)
- [System Architecture Decision](./system-architecture-decision.md)
- [High-Level System Architecture](./high-level-architecture.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)


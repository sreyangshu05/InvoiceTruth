# InvoiceTruth High-Level System Architecture

**Phase:** 01 - System Architecture  
**Prompt:** P01-003 - Complete High-Level System Architecture  
**Status:** Proposed architecture for review  
**Date:** 2026-11-30

## 1. Architecture summary

InvoiceTruth is a multi-tenant web SaaS for collecting financial evidence, extracting document data, resolving entities, reconciling purchases and payments, and supporting auditable review. The proposed system uses a static web client, a stateless API, a modular business application, independently scaled background workers, a relational system of record, and immutable object storage.

Long-running or bursty work is asynchronous. OCR workers are isolated from interactive API processes and may use a distinct resource profile and queue. They remain part of the same application/domain codebase for V1; OCR isolation does not imply a separately owned microservice. Synchronous business operations use application interfaces and database transactions where atomicity is required.

This design follows [ADR-P01-002](./system-architecture-decision.md) and the [recommended technology stack](./final-technology-stack.md). It is based on the consolidated Phase 00 PRD, which is marked pending decision sign-off. Cloud vendor, launch region, deployment model, OCR provider, and data-residency choices remain subject to D-01, D-02, D-05, and D-07.

## 2. Component responsibilities

| Component | Responsibilities | Trust / data rules |
|---|---|---|
| Web client | Registration/sign-in, tenant-aware screens, browser/mobile uploads, review/correction UI, reconciliation queues, approvals, dashboards, and export requests | Treat all browser input as untrusted. Do not decide tenant authorization or field masking in the client. |
| Identity integration | OIDC login/SSO, session/token validation, optional email/password + MFA fallback per product decision | Identity proves the user; InvoiceTruth still resolves tenant membership and product permissions. |
| API edge and application API | TLS/API boundary, input validation, authentication, rate limiting, tenant-context resolution, server-side RBAC, field masking, REST/JSON contracts, short synchronous use cases | No OCR or large-file processing in request threads. Never accept a client tenant ID as authorization. |
| Tenant and access module | Organizations, memberships, roles, permissions, receiver blind-masking policy, tenant settings | All access is tenant-scoped; privileged actions are audited. |
| Intake and evidence module | Direct uploads, email-ingestion handoff, file size/type validation, malware/quarantine checks, SHA-256, immutable original reference, document lifecycle | Original blob is never overwritten. Reject or quarantine unsupported, encrypted, or unsafe input with an explicit status. |
| Document storage | Encrypted regional object storage for originals, derivatives/previews if allowed, and export archives; versioning and retention controls | Private buckets/containers, tenant-scoped keys, short-lived scoped upload/download URLs, integrity verification. |
| Processing orchestrator and queue | Durable jobs, outbox dispatch, retry/backoff, idempotency, job status, dead-letter capture and replay | Queue messages carry references and IDs, not document bytes or unnecessary PII. At-least-once delivery is expected. |
| Classification and OCR workers | File/page normalization, digital-PDF text extraction, OCR provider adapter, optional constrained VLM fallback, confidence/bounding-box provenance, extraction versions | Run separately from API. Provider processing is conditional on regional availability and approved zero-retention/no-training terms. |
| Human extraction review | Side-by-side source and extracted fields, correction/version creation, confidence-aware review queue | Corrections append a new extraction version; they do not mutate source evidence. |
| Entity resolution | Tenant-scoped supplier/customer/vendor aliases, identifiers, narration tokens, candidate resolution and review | Suggestions are explainable and auditable; ambiguous entity merges require authorized action. |
| Procurement and delivery records | Purchase orders, supplier lines, delivery photos/GRNs, quantities, tolerances, and documentary evidence links | Physical delivery is not asserted; system reconciles submitted documentary evidence only. |
| Bank import and payment parsing | V1 CSV/OFX import, format validation, overlap deduplication, transaction/narration normalization, balance continuity checks | No raw bank credentials or unsupervised bank-login scraping. Consented live bank feeds are a later-phase integration. |
| Reconciliation engine | Deterministic two-/three-way PO, delivery, invoice and bank/payment matching; allocations; confidence/evidence references | Monetary arithmetic uses fixed-point decimals. A model does not authorize or finalize a financial match. |
| Duplicate and discrepancy detection | Cross-channel duplicate shield, price/quantity variance checks, exceptions, reason codes and evidence links | Detection produces explainable findings; it does not silently alter records or execute payments. |
| Workflow and approvals | Review assignment, progressive approval, waiver/reason capture, segregation of duties, state transitions | Server-side role checks; audit event committed with each sensitive state change. |
| Audit, reporting, and export | Append-only activity timeline, dashboards/read models, audit ZIP, original file manifest and checksums, portable exports | No update/delete path for audit events; export access is authorized and time-bound. |
| Tenant administration | Manage tenant profile, users, roles, operational preferences, import/export settings, and permitted integrations | Tenant admins cannot administer other tenants or bypass server authorization. |
| Platform operations | Service health, queue/DLQ, backup/restore, key management, deployment and controlled support access | Separate privileged operational plane; least privilege, time-bounded support access and audited actions. Any support console is an implementation boundary, not a Phase 00 customer feature commitment. |
| Integration adapters | Inbound email parser, OCR/VLM adapter, and future accounting/bank connectors | Provider-specific credentials and payload mappings stay outside core domain logic. Apply timeouts, circuit breakers, and data-processing controls. |

## 3. Product capability coverage

| Product capability | Architectural component(s) | Scope note |
|---|---|---|
| Multi-tenant registration, organizations, RBAC | Identity integration; Tenant and access module; API | V1 |
| Direct web/mobile document intake | Web client; API; Intake and evidence; object storage | V1 |
| Inbound supplier email forwarding | Email integration adapter; Intake and evidence | V1, dedicated per-tenant address; no unsupervised account scraping |
| Classification and line-item extraction | Processing orchestrator; OCR workers; human extraction review | V1; vendor/provider awaits D-05/D-07 |
| Immutable evidence and correction history | Object storage; evidence module; extraction versions; audit | V1 |
| Entity and alias resolution | Entity resolution; tenant-scoped relational data | V1 |
| Duplicate detection | Duplicate detection; normalized document/entity data; reconciliation workflows | V1 |
| PO + delivery + invoice matching | Procurement, delivery, reconciliation engine | V1 core AP evidence loop |
| Bank CSV/OFX and UPI/UTR reconciliation | Bank import; entity resolution; reconciliation engine | V1 upload-based flow |
| Discrepancy investigation and approvals | Detection; workflow and approvals; audit | V1 |
| Audit trail, ZIP and portable exports | Audit/reporting/export; object storage | V1 |
| Dashboards and review queues | Web client; API query services/read models | V1 core dashboard |
| Accounting synchronization | Accounting adapter | V1.5; CSV/PDF fallback in V1 |
| Consented live bank/payment feeds | Bank/provider adapters | V2.0; CSV/OFX upload is V1 fallback |
| AR/O2C and broader industry features | Additional reconciliation/workflow capabilities | Later roadmap scope; not represented as a V1 dependency |

## 4. External systems and dependency status

| External dependency | Direction and purpose | Planned release | Criticality / behavior |
|---|---|---|---|
| Identity provider (Google/Microsoft OIDC or managed equivalent) | User authentication and SSO | V1 | Login may be unavailable during IdP outage; existing sessions follow approved session policy. Keep application authorization local and independently enforced. Provider is not selected. |
| Inbound email service / SMTP webhook | Delivers messages and attachments to dedicated tenant addresses | V1 | Optional intake path; direct upload remains available. Validate recipient-to-tenant mapping and sender/content controls. |
| Cloud OCR / document AI provider | Text, layout, table, or field extraction | V1 | Asynchronous and failure-prone; queue, retry, circuit breaker, and manual review preserve upload availability. Selection blocked on D-05/D-07 and benchmark. |
| Cloud object storage, PostgreSQL, managed queue, KMS/secrets | Core platform data plane | V1 | Critical platform dependencies; provider/region not selected. Require backups, restore tests, encryption, and regional controls. |
| Accounting products (Zoho, QuickBooks Online, Xero, Tally bridge) | Import/sync of accounting data | V1.5 | Not required for V1; CSV/PDF import/export fallback. |
| Consented bank/payment data feeds (RBI AA, Plaid, Razorpay/Stripe) | Consented transaction/payment event intake | V2.0 | Not required for V1; statement CSV/OFX upload is the fallback. No raw bank credentials. |
| External suppliers/customers | Send documents or participate in correspondence | V1 | No platform accounts required for counterparties. They are not granted access to tenant data. |
| Time-bound external auditor | Read-only access or an authorized audit package | V1 | Restricted, revocable and time-limited access; audit every issuance and use. |

Release timing above reflects PRD intent, not vendor selection or an implementation commitment. Data residency and processor terms must be approved before live financial documents are sent to any external service.

## 5. Information flow

### A. Tenant setup and access

1. Owner/admin authenticates through the configured IdP (or approved local + MFA fallback).
2. The API validates the identity, resolves membership and active tenant server-side, and applies role/field permissions.
3. Tenant setup creates tenant-scoped configuration, users/roles, and audit events. The UI never grants its own role or tenant authority.

### B. Document intake and extraction

1. A user submits a PDF/image from the web/mobile browser, or a message arrives at a tenant-specific forwarding address. Direct upload remains available if email intake is unavailable.
2. The API validates tenant membership, size/type limits, and upload intent. The browser uploads bytes through a short-lived scoped URL to private object storage; an inbound email adapter stages attachments under the resolved tenant.
3. Intake scans MIME/content and malware status. Unsafe, password-protected, or unsupported files are quarantined or rejected with an explicit reason.
4. The service calculates SHA-256, confirms durable object storage, creates immutable evidence metadata and an extraction job in a database transaction, and records an outbox item.
5. The outbox dispatcher publishes a reference-only message to the managed queue. The API returns a queued/accepted state without waiting for OCR.
6. A worker reloads authorized tenant-scoped metadata and the original object, extracts embedded PDF text first, then calls the configured OCR adapter when needed.
7. The worker stores a new versioned extraction with confidence, page/bounding-box references and provider/model provenance. A failure is retried and eventually visible in the DLQ; OCR outage does not delete or reject the original upload.
8. The review UI displays the original beside the proposed fields. Corrections append a new extraction version and audit event.

### C. Entity resolution and reconciliation

1. Reviewed fields are normalized into typed document, line, supplier/customer, and payment records; exact decimal types are used for quantities and money.
2. Entity resolution proposes canonical tenant entities using aliases/identifiers and bank narration tokens. Ambiguous results are surfaced for review.
3. Procurement/delivery records and invoice lines enter deterministic reconciliation. The engine considers relevant PO, delivery/GRN, invoice, and bank rows, configured tolerances, duplicates, and supporting evidence.
4. A match, partial match, duplicate, or discrepancy is persisted with its evidence links, decision provenance, and audit event. Corrections or retries are idempotent and do not duplicate ledger links.
5. The workflow module routes exceptions for review/approval/waiver. Role checks and segregation of duties run server-side; blind-receiving responses omit restricted price and bank fields.
6. Dashboard and review queues read authorized tenant-scoped projections from the relational system of record.

### D. Bank statement, exports, and future integrations

1. The user uploads a CSV/OFX statement; parser validates format, overlaps, duplicate rows and running-balance continuity, then imports asynchronously.
2. Bank rows are resolved against tenant entities and matched to invoices/payments. Mismatches become reviewable discrepancies; InvoiceTruth does not execute payments or store bank credentials.
3. An auditor or authorized user requests an export. The export worker assembles permitted original files, SHA-256 manifest, extraction versions and chronological audit records. The API issues a short-lived authorized download link.
4. V1.5 accounting connectors and V2.0 consented bank feeds enter through adapters and consented OAuth/webhook flows; they do not change the V1 CSV fallback or core reconciliation ownership.

## 6. Trust boundaries and security controls

| Boundary | Contents | Required controls |
|---|---|---|
| TB-0: Public clients and counterparties | Browser/mobile browser, supplier/customer email, uploaded files | TLS; treat all input as hostile; file size/type validation, malware scanning, rate limits, no counterparty access to tenant data |
| TB-1: Application edge | Static web/CDN and API ingress | TLS termination; secure headers and session protections; API authentication; request limits; deployment-specific edge/WAF decision remains open |
| TB-2: Application runtime | API, domain modules, queue consumers/workers | Private service identity; least privilege; no raw PII in logs; authorization on every request/job; separate CPU/memory limits for workers |
| TB-3: Tenant data plane | PostgreSQL, object storage, queue, keys/secrets, backups | Same approved residency boundary; encryption at rest/in transit; PostgreSQL RLS plus app checks; tenant-scoped object keys; private storage; managed keys; backup/restore and retention controls |
| TB-4: External processors | IdP, email processing, OCR/VLM, future accounting/bank systems | Explicit data-flow/consent review; minimum data disclosure; processor agreements, regional availability and retention/no-training terms; timeouts/circuit breakers; no raw bank credentials |
| TB-5: Privileged operations | Cloud control plane, deployments, support/operational tooling | Separate identity and least privilege; MFA; short-lived access; approval and audit for sensitive support actions; no routine cross-tenant access |

Tenant identity and authorization remain enforced inside InvoiceTruth even when an external identity provider authenticates the user. Database RLS, service-layer policy checks, tenant-scoped object access, and cross-tenant tests are defense in depth, not alternatives to one another.

## 7. Critical dependencies and failure behavior

| Dependency | Failure impact | Designed behavior |
|---|---|---|
| PostgreSQL | Core reads/writes and workflow state unavailable | Managed HA/PITR per selected cloud; surface service unavailability; never report an uncommitted operation as successful |
| Object storage | New uploads/previews/exports may be unavailable | Do not dispatch extraction until object durability is confirmed; retry safe operations; preserve DB/object reconciliation and checksum verification |
| Managed queue/outbox dispatcher | Background jobs delayed | Commit upload/job/outbox state durably; alert on outbox age and queue depth; resume dispatch without duplicate effects |
| OCR/VLM provider | New extraction delayed or fails | Keep upload and manual review available; circuit breaker, bounded retries, DLQ visibility and reprocessing; do not silently substitute an unapproved provider |
| Identity provider | New login/SSO may fail | Follow session-expiry policy and approved fallback; do not bypass authentication or use a platform-wide shared account |
| Inbound email processor | Email ingestion unavailable | Direct web/mobile upload continues; report processing failure and provide a safe retry path |
| External accounting/bank integration | Synchronization delayed | Not a V1 critical path; use CSV/PDF fallback and reconciliation status; do not write partial/unverified financial updates |
| KMS/secrets/telemetry | Encryption-dependent operations or visibility impaired | Fail closed where key/security checks cannot be satisfied; alert through independent health monitoring without logging sensitive payloads |

## 8. Architecture artifacts

- [System context diagram](./diagrams/system-context.mmd)
- [Container architecture diagram](./diagrams/container-architecture.mmd)
- [Component architecture diagram](./diagrams/component-architecture.mmd)
- [External integration diagram](./diagrams/external-integration.mmd)
- [Architecture style analysis](./architecture-style-analysis.md)
- [System architecture decision](./system-architecture-decision.md)
- [Technology stack recommendation](./final-technology-stack.md)
- [Integration architecture](./integration-architecture.md)
- [Integration registry](./integration-registry.md)
- [External data mapping](./external-data-mapping.md)
- [Background processing](./background-processing.md)
- [Queue architecture](./queue-architecture.md)
- [Event catalogue](./event-catalogue.md)
- [Caching architecture](./caching-architecture.md)
- [Performance strategy](./performance-strategy.md)
- [Cache invalidation policy](./cache-invalidation-policy.md)
- [Observability architecture](./observability-architecture.md)
- [Logging policy](./logging-policy.md)
- [Monitoring metrics](./monitoring-metrics.md)
- [Alerting strategy](./alerting-strategy.md)
- [Security architecture](./security-architecture.md)
- [Threat model](./threat-model.md)
- [Security control matrix](./security-control-matrix.md)
- [Privacy architecture](./privacy-architecture.md)
- [Scalability strategy](./scalability-strategy.md)
- [Reliability strategy](./reliability-strategy.md)
- [Disaster recovery plan](./disaster-recovery-plan.md)
- [Capacity planning](./capacity-planning.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)


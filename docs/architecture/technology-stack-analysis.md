# InvoiceTruth Technology Stack Analysis

**Phase:** 01 - System Architecture  
**Prompt:** P01-001 - Complete Technology Stack Investigation & Selection  
**Status:** Recommendation for review; not an approved architecture  
**Date:** 2026-11-30

## 1. Executive summary

InvoiceTruth is a greenfield, multi-tenant SaaS product for sensitive financial evidence. The Phase 00 PRD describes an authenticated web application, API-first integration boundary, immutable file evidence, asynchronous extraction and matching, and an audit-ready relational record. The recommended starting point is a **modular monolith** with a React/TypeScript browser application, a Python/FastAPI API and worker codebase, managed PostgreSQL, encrypted object storage, and a managed queue.

This keeps core financial rules in one transactional system and puts variable-cost, failure-prone document processing behind asynchronous adapters. It avoids premature microservices, Kubernetes, a separate search cluster, and a general-purpose cache.

This is a technical recommendation, not a claim that the Phase 00 decisions are approved. In particular, **D-01 (geography), D-02 (deployment model), D-05 (OCR strategy), and D-07 (residency)** remain open in the PRD's open-decisions register. Therefore cloud vendor, region, OCR vendor, and identity-provider contract must be validated before procurement or production data is used.

## 2. Source requirements and status

The approved-for-review baseline is [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md), with technical detail in [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md) and unresolved choices in [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md). The PRD itself says it is pending decision sign-off; its quantitative requirements include proposed baselines and validation notes. Treat them as design inputs, not contractual SLAs.

| Requirement | PRD target or constraint | Stack implication |
|---|---|---|
| Tenant isolation | Every database, search, object, and cache operation tenant-scoped; cross-tenant access denied | PostgreSQL Row-Level Security (RLS), tenant context enforced server-side, tenant-scoped object keys and signed access |
| API responsiveness | Core API read p95 <= 300 ms; write p95 <= 500 ms | Keep upload and OCR out of synchronous request paths; benchmark before scaling architecture |
| Search | 50,000 documents per tenant at p95 <= 1 second | Start with PostgreSQL indexes/full-text and trigram search; add a search service only if measured tests fail |
| Processing | Single-page image/PDF extraction p95 <= 15 seconds (proposed; provider validation needed) | Durable async queue, independently scaled workers, timeouts, retries, and OCR adapter |
| Scale | 500 concurrent active users; 120 documents/minute and 2,000 bank rows/second (proposed) | Stateless API, horizontal worker scaling, batch-oriented import and load tests |
| Reliability | At-least-once jobs, idempotent transitions, DLQ after three retries | Idempotency keys and durable job state; do not rely on an in-process task queue |
| Evidence integrity | SHA-256 originals, no mutation, versioned corrections, tamper-evident audit | Object storage separate from relational metadata; immutable/versioned retention and append-only audit events |
| Security/privacy | TLS, encryption at rest, MFA, server-side RBAC, malware checks, no PII in logs, regional residency | Managed identity and data services; private network paths where practical; explicit regional processing and retention controls |
| Cost | >= 70% gross margin target; OCR/VLM variable spend must fit SMB pricing | Deterministic parsing first, metered OCR, selective model fallback, per-tenant and per-document cost telemetry |
| Interoperability | Versioned REST/JSON, OpenAPI 3.x, portable CSV/JSON/ZIP exports | OpenAPI-generated contracts and provider-neutral integration adapters |
| Accessibility | WCAG 2.1 AA proposed baseline | Accessible component primitives and automated plus manual accessibility testing |

## 3. Recommended architecture shape

1. **Browser application:** Static React application served from a CDN. It calls a versioned API and uses an OIDC authorization-code flow with PKCE.
2. **API:** Stateless FastAPI application, organized by business domains (tenant/access, ingestion, evidence, entities, reconciliation, approvals, exports). Keep the HTTP boundary separate from domain rules.
3. **Transactional store:** Managed PostgreSQL for tenants, users/memberships, document metadata, extracted versions, matching results, workflow state, and audit events. Use `NUMERIC`/decimal arithmetic for money.
4. **Evidence store:** Regional encrypted object storage for original files, with versioning/immutability controls, checksums, and retention policy. The database stores metadata and object references, not the file bytes.
5. **Async processing:** A managed queue and dead-letter queue feed independently scaled Python workers. Upload acceptance must not depend on OCR availability. Persist job state and make every transition safe to repeat.
6. **External processing:** A deterministic parser/OCR pipeline behind interfaces. A managed OCR provider is the V1 direction only after a representative corpus, residency, privacy terms, latency, and unit-cost benchmark. A vision-language model is an exception path for low-confidence cases, not the default for every page.
7. **Operations:** Docker images, GitHub Actions, OpenTelemetry instrumentation, managed runtime services, encrypted backups, and tested restore procedures.

The API and worker can be separate deployable processes from the same Python codebase. This supports independent scaling without creating a microservice per domain.

## 4. Technology investigation and recommendation

### Frontend

**Recommend:** React + TypeScript + Vite, Tailwind CSS, and accessible Radix-based components (for example, shadcn/ui as a source-code pattern).

The primary product is an authenticated, workflow-heavy SaaS application; the PRD does not require public pages, search-engine indexing, or server rendering. A static SPA reduces server/runtime complexity and can be deployed through any CDN. TypeScript catches contract and UI-state mistakes, while generated API types can be based on FastAPI's OpenAPI schema. Tailwind supports consistent responsive screens; Radix primitives provide keyboard and assistive-technology behavior that still requires WCAG verification.

**Alternative considered:** Next.js is appropriate if public, SEO-sensitive routes, server rendering, or server-side composition become product requirements. It is not selected for the initial authenticated UI because those benefits do not justify another server runtime and deployment boundary today.

### Backend and domain implementation

**Recommend:** Python + FastAPI as a modular monolith, with Pydantic request/response validation and separate API and worker processes.

The extraction and document-processing ecosystem is strongest in Python, and sharing the language between API and workers keeps interfaces and validation aligned. FastAPI exposes OpenAPI naturally. Use explicit domain/service boundaries and keep reconciliation, permissions, and audit behavior deterministic and independently testable.

**Alternatives considered:** Express is minimal but requires assembling validation, dependency, and API-contract conventions. NestJS adds a structured TypeScript backend, but duplicates the language boundary with Python document workers or requires Python services anyway. A separate service per domain or a general microservice architecture adds deployment and operational cost without a current PRD need.

### Data and search

**Recommend:** Managed PostgreSQL with ACID transactions, foreign keys, `NUMERIC` monetary values, tenant-scoped indexes, and Row-Level Security. Use a migration tool (Alembic) and SQLAlchemy 2.x or an equivalent typed data-access layer.

The evidence chain, identities, memberships, approvals, allocations, and audit records are relational and need referential integrity and atomic state transitions. PostgreSQL JSONB can hold provider-specific extraction payloads while canonical financial fields remain typed and validated. MongoDB's document-first model is not a better fit for cross-document financial links and approval transactions. Redis is not a system of record.

For V1 search, start with PostgreSQL full-text, trigram, and B-tree indexes. Seed a representative 50,000-document tenant and verify the p95 target. Do not select Elasticsearch/OpenSearch or a hosted search product until the benchmark shows PostgreSQL cannot meet the requirement.

### OCR and intelligent extraction

**Recommend:** Tiered extraction behind a provider-neutral interface; no OCR vendor is selected until D-05 and D-07 are resolved.

1. Extract embedded text from digital PDFs and structured files before invoking OCR.
2. Normalize image orientation/quality and send supported scans to a managed OCR/document-AI provider only after confirming regional processing, enterprise data-use/retention terms, and cost.
3. Route low-confidence fields to assisted review; preserve the source image and bounding-box/evidence references.
4. Use a vision-language model only for a measured subset of ambiguous layouts, with structured output validation and human confirmation. Never make an LLM the authority for financial reconciliation.
5. Record provider/model/version, confidence, processing cost, and correction history for reproducibility.

PaddleOCR and Tesseract avoid per-page vendor charges and offer deployment control, but transfer model hosting, tuning, language/layout quality, scaling, and on-call responsibility to InvoiceTruth. Managed services reduce that burden but introduce per-page charges, external data processing, regional-availability constraints, and provider-specific output. Benchmark Textract, Azure Document Intelligence, and Google Document AI against a labeled InvoiceTruth corpus, including phone photos and delivery challans; test accuracy, p95, failure modes, and cost per *useful* extraction rather than raw OCR page.

### Documents and evidence storage

**Recommend:** Cloud object storage, selected to match the eventual cloud and tenant region. Store immutable originals separately from mutable extracted metadata. Use server-side encryption, versioning/retention controls, a SHA-256 checksum, and short-lived scoped upload/download URLs.

Avoid database BLOBs for the original evidence corpus. A successful upload should be recorded durably before OCR dispatch. Malware scanning and file-type/size validation occur before a document becomes available to downstream parsers. Object Lock/WORM configuration and legal hold/retention settings require review against D-10 and deletion/privacy obligations.

### Background processing and queues

**Recommend:** A managed cloud queue with a DLQ, plus durable database job state and idempotent workers. Select SQS, Azure Service Bus, or Google Cloud Pub/Sub only after the cloud decision. Use a transactional outbox or equivalent dispatch pattern so a committed upload cannot be lost between the database and queue.

Cloud queues handle redelivery and scaling without operating a broker cluster. Celery with RabbitMQ is a capable self-managed option; Redis-backed queues are convenient but add another stateful service and Redis should not be confused with durable evidence storage. A workflow engine such as Temporal is not justified until long-lived, compensating multi-step workflows are proven too complex for persisted job state and queues.

### Caching

**Recommend:** No general-purpose application cache for V1. Serve static assets from a CDN; use PostgreSQL and measured query/index optimization for transactional reads. Add managed Redis only for a demonstrated need such as high-volume rate limiting or short-lived coordination.

Financial and tenant-specific data is easy to cache incorrectly. If a cache is introduced, keys must include tenant and authorization scope, TTLs must be short, invalidation behavior must be explicit, and the cache must never be authoritative for money, access control, job state, or evidence.

### Authentication and authorization

**Recommend:** OIDC-compatible managed identity provider; use authorization-code flow with PKCE, MFA, and short-lived sessions. Keep organization memberships, product roles, field-level permissions, and blind-receiving masking in the application domain and enforce them server-side on every request.

Do not build password storage, MFA, recovery, or federation from scratch. Do not accept a client-supplied tenant ID as authorization. Resolve tenant membership from the authenticated identity and enforce it again in PostgreSQL RLS and object access. Select the IdP after target region, data-processing terms, required MFA/passkey/federation, MAU profile, and price are known. Keycloak is an open-source option if self-hosting is required, at the cost of operating a security-critical service.

### API contracts and documentation

**Recommend:** Versioned REST/JSON API with OpenAPI 3.x generated from FastAPI. Publish a reviewed schema and interactive reference for developers; generate TypeScript client types to reduce drift. Add contract tests and explicit deprecation rules. Do not maintain a second hand-authored API schema.

### Testing

**Recommend:** `pytest` and HTTPX for Python unit/API tests; Hypothesis for financial invariants and edge-case generation; PostgreSQL-backed integration tests (Testcontainers or an equivalent disposable test database); Vitest and Testing Library for UI units; Playwright for browser journeys and accessibility checks; k6 for API/queue load testing.

Prioritize automated tests for tenant isolation, RBAC/field masking, immutable original hashes, decimal arithmetic, idempotent job retries, duplicate uploads, OCR-provider outage recovery, and audit event completeness. Use synthetic or explicitly approved redacted test documents; never copy production financial documents into general CI logs or third-party test systems.

### Deployment, CI/CD, and monitoring

**Recommend:** Docker images, GitHub Actions with least-privilege OIDC deployment credentials, and managed container hosting (Cloud Run, Azure Container Apps, or ECS/Fargate depending on the eventual cloud). Host the static frontend on the matching CDN. Use managed PostgreSQL, queue, object storage, secret manager, and key management in the same selected region.

Avoid Kubernetes for the initial scale and team size implied by the PRD; it increases cluster operations without a demonstrated scheduling or portability need. Use OpenTelemetry for traces, metrics, and log correlation, with a cloud-native or managed backend selected by price, regional availability, and retention. Logs must not contain PII, bank narration, document content, or financial amounts. Alert on queue age/DLQ, extraction latency and cost, tenant-isolation failures, API errors, DB saturation, and backup/restore health.

## 5. Cost and operational model

An absolute monthly estimate is not defensible before D-01/D-02/D-03/D-05/D-07 and a workload profile are set. Page count, document size, retention period, OCR mix, egress, region, HA/DR, and identity MAUs materially change the result. Use cloud pricing calculators with a measured pilot rather than treating a technology comparison as a quote.

Model monthly cost as:

`managed compute + PostgreSQL/HA/backups + object storage/requests/egress/retention + queue + OCR pages + exceptional VLM calls + identity MAUs + telemetry ingestion + support`

Track per-tenant and per-document variable cost. The PRD's >=70% gross-margin target implies a maximum total cost of service of 30% of net revenue; include variable OCR/model spend in that ceiling. Do not send every page to a vision model. The pricing pages below show that OCR charges are metered by provider/feature and storage includes more than bytes stored; re-check region-specific rates before approval.

| Option | Cost profile | Main cost/operational risk |
|---|---|---|
| Managed PostgreSQL, queue, object storage, container runtime | Moderate predictable baseline; scales with capacity/retention | HA, backups, logs, egress, and idle minimum capacity matter more than prototype compute |
| PostgreSQL + self-hosted Redis/RabbitMQ + self-hosted OCR | Lower direct vendor usage charges at scale | Engineer/on-call time, patching, failover, model serving, and capacity headroom are real costs |
| Managed OCR on all pages | Fastest path to a production-quality baseline | Per-page variable cost may breach SMB margin targets |
| Tiered parsing/OCR with selective VLM fallback | Better cost control, more routing/quality engineering | Requires labeled corpus, confidence policy, and unit-cost telemetry |

## 6. Risks and validation gates

| Risk / gate | Required validation before production commitment |
|---|---|
| Geography, deployment, and residency are open | Resolve D-01, D-02, D-07; then shortlist services available in approved regions and document data flows |
| OCR quality and price are open | Resolve D-05 via representative corpus benchmark and written provider retention/training terms |
| Proposed scale/performance targets | Validate with seeded 50k-document tenant, 500-user workload, 120-doc/min worker test, and month-end burst test |
| Gross-margin viability | Build a cost model using actual page/doc mix, storage lifecycle, vendor prices, support, and candidate D-03 packaging |
| Long financial retention / privacy conflict | Resolve D-10 and legal hold/deletion policy before enabling immutable retention |
| Managed identity choice | Compare regional support, MFA, B2B tenant membership needs, federation roadmap, MAU pricing, and exportability |

## 7. References

- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md)
- [Amazon Textract pricing](https://aws.amazon.com/textract/pricing/)
- [Azure Document Intelligence pricing](https://azure.microsoft.com/en-us/pricing/details/document-intelligence/)
- [Google Cloud Document AI pricing](https://cloud.google.com/document-ai/pricing)
- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/)
- [PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [OpenTelemetry documentation](https://opentelemetry.io/docs/)
- [OpenAPI specification](https://spec.openapis.org/oas/latest.html)


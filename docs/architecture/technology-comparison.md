# InvoiceTruth Technology Comparison

**Phase:** 01 - System Architecture  
**Prompt:** P01-001 - Complete Technology Stack Investigation & Selection  
**Status:** Comparative recommendation for review  
**Date:** 2026-11-30

## 1. How to read this comparison

The ratings are qualitative fit for the InvoiceTruth V1 described by [the PRD](../InvoiceTruth_PRD_v1.0.md), not universal rankings. `High` cost means higher expected spend or operational burden for this use case; actual price depends on region, workload, contracts, retention, and support. An unresolved vendor choice is not treated as an approved selection.

The PRD's performance, throughput, availability, pricing, and retention numbers are proposed baselines pending validation. The recommendations below preserve room to test them rather than assuming a product name guarantees the target.

## 2. Frontend and component options

| Option | Fit / productivity | Security, scale, and maintenance | Cost / complexity | Decision |
|---|---|---|---|---|
| React + TypeScript + Vite | High for authenticated dashboard and workflow UI; broad ecosystem; typed API clients | Static assets minimize server attack surface; scales through CDN; team owns client routing/data patterns | Low runtime cost; moderate frontend setup | **Recommend** |
| Next.js | Strong when SSR, SEO, or server-side composition is needed | Adds server/runtime and framework-specific caching/security behavior; scales well when operated correctly | Moderate; unnecessary runtime complexity for current authenticated app | Revisit if public SEO pages or SSR become requirements |
| Tailwind CSS | Fast consistent responsive styling; utility-based conventions | No runtime styling service; output can be small; requires design-token discipline | Low direct cost; low/moderate learning curve | **Recommend** |
| Radix-based primitives / shadcn/ui pattern | Reusable accessible interaction primitives and editable source | Accessibility depends on correct assembly, focus management, and testing | Low direct cost; moderate maintenance of copied components | **Recommend with WCAG testing** |
| Full component suite (e.g. MUI) | High initial productivity and broad widgets | Mature ecosystem; customization can create version/design coupling | Low-to-moderate entry cost; some features/licensing vary | Consider if rich tables/forms materially accelerate delivery |

## 3. Backend options

| Option | Performance and scale | Security / ecosystem / maintenance | Cost and complexity | Decision |
|---|---|---|---|---|
| Python + FastAPI | Adequate for stateless APIs; async I/O and horizontally scaled workers suit expected workload | Strong document/ML ecosystem; Pydantic validation and OpenAPI; requires disciplined modular structure and dependency upkeep | Low infrastructure cost; low-to-moderate framework complexity | **Recommend** |
| Node.js + Express | Efficient I/O; good ecosystem; performance is adequate | Minimal conventions mean teams must choose and maintain validation/auth/API conventions; Python workers would add a second backend language | Low infra; low entry cost but more assembly and consistency risk | Not preferred over FastAPI for OCR-heavy product |
| Node.js + NestJS | Strong modular conventions, dependency injection, TypeScript support | Mature patterns for larger API teams; Python remains useful for OCR, requiring a service/language boundary | Moderate runtime and engineering complexity | Viable if backend team is strongly TypeScript-oriented |
| Python + Django/DRF | Mature batteries-included platform and admin | Good security defaults and ORM; heavier conventions than needed for API + workers | Low-to-moderate cost; could accelerate an admin-heavy product | Viable alternative; not selected because OpenAPI-first async API is central |
| Microservices by domain | Independent scaling and deployment when boundaries and teams justify it | Distributed authorization, tracing, data consistency, and incident response multiply | High operational and engineering overhead | **Do not use for V1** |

## 4. Database, search, and cache

| Option | Data/performance fit | Security / scaling / operations | Cost / complexity | Decision |
|---|---|---|---|---|
| PostgreSQL | Excellent fit for tenants, evidence links, approvals, audit, and atomic financial updates; JSONB handles variable extraction payloads | RLS, mature transaction and indexing features; managed HA/backups reduce ops; requires tenant-aware query/index design | Moderate managed baseline; low-to-moderate operations | **Recommend managed PostgreSQL** |
| MongoDB | Flexible document schema and horizontal scaling | Less natural for relational evidence links and multi-record financial transactions; tenant authorization still must be built and tested | Moderate; extra data-model complexity for this domain | Not selected as primary store |
| Redis | Very fast ephemeral cache/coordination | Volatile by design unless configured otherwise; cache isolation/invalidation risks; additional service to secure and operate | Low-to-moderate cost, but adds an always-on dependency | **Defer**; introduce only after profiling |
| PostgreSQL full-text/trigram search | Good initial fit for structured filters and moderate per-tenant document index | Fewer services and simple consistency; benchmark 50k-doc tenant and update patterns | Low incremental cost | **Start here** |
| Elasticsearch/OpenSearch or hosted search | Rich search relevance and independent scaling for large/faceted corpora | More data copies, access-control synchronization, and operational/security surface | Moderate-to-high | Add only if PostgreSQL fails a measured search benchmark |

## 5. OCR, document processing, and AI/ML

| Option | Accuracy / latency / scale fit | Privacy / security / maintenance | Cost | Decision |
|---|---|---|---|---|
| Digital PDF/text extraction (e.g. pypdf/PyMuPDF) | Very fast for text already embedded; does not solve scanned images | Runs in controlled worker environment; parser hardening and file validation still required | Low variable cost | **Always attempt before OCR** |
| Tesseract | Mature open-source OCR; broad deployment control; quality varies with image/layout/language and tuning | Self-hosted data path; team owns tuning, packaging, scaling, and monitoring | No per-page license fee; material compute/engineering cost | Benchmark as baseline/fallback |
| PaddleOCR | Modern open-source detection/recognition pipelines and self-hosting flexibility | Team owns model serving, updates, hardware, language/layout validation, and support | No per-page vendor charge; GPU/CPU and maintenance cost | Benchmark against real photos and challans |
| Amazon Textract | Managed OCR and structured document APIs; provider feature and region coverage must be tested | Verify region, retention/data-use terms, service limits, and error behavior | Metered by page/feature; calculate using current [pricing page](https://aws.amazon.com/textract/pricing/) | Candidate only; not selected before D-05/D-07 |
| Azure Document Intelligence | Managed text, tables, and structured field extraction; benchmark needed for InvoiceTruth corpus | Verify supported region, processing terms, output fidelity, and service limits | Metered by operation/page; check [pricing page](https://azure.microsoft.com/en-us/pricing/details/document-intelligence/) | Candidate only; not selected before D-05/D-07 |
| Google Document AI | Managed OCR/document processors; processor-specific quality and availability need testing | Verify region and processor data handling; provider output needs normalization | Processor-based pricing; check [pricing page](https://cloud.google.com/document-ai/pricing) | Candidate only; not selected before D-05/D-07 |
| LLM/VLM API for every document | Flexible extraction, but latency and consistency vary; inappropriate as sole financial authority | Sends sensitive documents to third party; strict processor, region, retention, and no-training terms required | High/variable; can dominate SMB unit economics | **Reject as default path** |
| Selective VLM fallback | Can help ambiguous layouts after deterministic parsing/OCR | Constrain data scope, validate structured output, retain human review and audit trail | Variable but controllable when fallback rate is measured | Conditional option after privacy/cost benchmark |

**Comparison rule:** Evaluate field-level precision/recall, critical monetary-field error rate, page p95, outage behavior, language and handwriting support, manual correction rate, and cost per accepted extraction. A high raw character-recognition score is not sufficient. Use a labeled, permissioned corpus that includes digital invoices, scans, phone photos, and delivery documents.

## 6. Storage, queue, and caching options

| Option | Fit | Tradeoffs | Decision |
|---|---|---|---|
| Cloud object storage (S3 / Azure Blob / Google Cloud Storage) | Excellent for large immutable originals and regional retention | Low unit storage cost, but requests, retrieval, egress, replication, and long retention also bill; configure versioning/immutability carefully | **Recommend provider-matched regional object storage** |
| PostgreSQL BLOBs | Transactional simplicity for small files | Database backups/replicas grow with all binary data; weak separation of file delivery and relational workload | Reject for evidence originals |
| Managed cloud queue + DLQ | Durable async handoff and independent worker scaling | Provider-specific delivery semantics; at-least-once means worker idempotency is mandatory | **Recommend; select after cloud decision** |
| Celery + RabbitMQ | Mature task abstraction and routing | Operate broker, HA, upgrades, capacity, and monitoring; duplicate delivery still possible | Alternative for self-hosted deployment |
| Redis-backed queue | Simple developer setup | Adds Redis dependency and durability/retention semantics to validate; Redis also creates temptation to conflate cache and queue | Not recommended as initial durable queue |
| In-process/background tasks | Simple prototype | Lost on process restart/deploy; cannot independently scale or reliably retry | Reject for production processing |
| No general application cache | Avoids stale or cross-tenant financial data | More DB reads; optimize with indexes and query plans | **Recommend initially** |
| Managed Redis cache | Useful after measured hot-key/coordination bottleneck | Tenant-scoped invalidation, sensitive data, availability, and extra spend | Reconsider only with benchmarks |

## 7. Authentication, API documentation, testing, and operations

| Concern | Alternatives | Comparison | Recommendation |
|---|---|---|---|
| Authentication | Managed OIDC provider vs self-hosted Keycloak vs custom auth | Managed services reduce password/MFA operations but vary by region, federation, MAU pricing, and data terms. Keycloak avoids a SaaS IdP but creates a security-critical service to run. Custom auth has the highest risk and maintenance burden. | Managed OIDC with MFA/PKCE; choose vendor after D-01/D-07 and pricing review. Do not build custom auth. |
| API contract | OpenAPI-generated vs hand-maintained docs | Generated schemas reduce drift; hand-maintained specs duplicate truth | FastAPI-generated OpenAPI 3.x, generated TS types, contract tests |
| Python tests | pytest/HTTPX vs unittest/manual-only | pytest ecosystem and HTTPX support API and async testing; Hypothesis helps discover money/rounding edge cases | pytest + HTTPX + Hypothesis |
| UI/E2E tests | Vitest/Testing Library, Playwright | Unit tests catch local logic; browser tests validate real upload/review/approval journeys and accessibility | Vitest + Testing Library + Playwright |
| Load tests | k6/Locust | Both can model API traffic; k6 integrates well with scripted CI checks, Locust offers Python-based scenarios | k6 initially; use representative throughput and month-end profiles |
| Deployment | Managed containers vs Kubernetes/self-managed VMs | Managed containers reduce platform ops; Kubernetes gives flexibility but requires cluster expertise and continuous care | Docker + managed container runtime; defer Kubernetes |
| CI/CD | GitHub Actions vs self-hosted CI | GitHub Actions fits repository workflows; use OIDC and least privilege instead of long-lived cloud keys | GitHub Actions |
| Monitoring | Cloud-native tools, Prometheus/Grafana, Datadog/New Relic | Self-hosting improves control but adds ops; commercial APM reduces setup but cost and regional retention must be assessed | OpenTelemetry instrumentation; choose managed/cloud-native backend after region and budget |

## 8. Relative cost and complexity

Scores below are directional for a small-to-medium V1 engineering team, not vendor quotes.

| Architecture choice | Initial cost | Operating cost | Engineering complexity | Main cost driver |
|---|---:|---:|---:|---|
| React/Vite static UI + modular FastAPI API/workers | Low | Low-to-moderate | Moderate | Managed API/worker capacity and database |
| Next.js SSR + separate FastAPI services | Moderate | Moderate | Moderate-high | Additional web runtime and deployment boundary |
| PostgreSQL + managed queue/object storage | Moderate | Moderate | Low-moderate | HA database, retention, egress, request volume |
| Self-host PostgreSQL, queue, OCR, and monitoring | Low cloud bill at small scale can be misleading | High engineering/on-call | High | People time, availability, upgrades, incident recovery |
| Managed OCR for every page | Low setup | Potentially high and variable | Low-moderate | Pages and feature tier |
| Tiered parser/OCR with selective VLM | Moderate setup | Controllable if measured | Moderate-high | Fallback frequency and quality operations |
| Microservices + Kubernetes + search cluster + Redis | High | High | High | Multiple always-on platforms and operational toil |

For an actual estimate, specify launch region, monthly tenants/documents/pages, pages per file, extraction mix, storage GB and retention years, monthly egress, HA/DR targets, identity MAUs, and telemetry retention. Then use provider calculators and benchmarked pilot data. Object-storage cost includes storage class, requests, retrieval, transfer, and replication; OCR costs depend on processor/features and pages. No absolute monthly total is asserted here.

## 9. Sources

- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md)
- [Amazon Textract pricing](https://aws.amazon.com/textract/pricing/)
- [Azure Document Intelligence pricing](https://azure.microsoft.com/en-us/pricing/details/document-intelligence/)
- [Google Cloud Document AI pricing](https://cloud.google.com/document-ai/pricing)
- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/)
- [PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [Tesseract OCR](https://tesseract-ocr.github.io/)
- [PaddleOCR documentation](https://www.paddleocr.ai/)
- [OpenTelemetry documentation](https://opentelemetry.io/docs/)
- [OpenAPI specification](https://spec.openapis.org/oas/latest.html)


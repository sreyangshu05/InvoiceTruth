# InvoiceTruth Final Technology Stack Recommendation

**Phase:** 01 - System Architecture  
**Prompt:** P01-001 - Complete Technology Stack Investigation & Selection  
**Status:** Recommended for approval; cloud/provider decisions remain conditional  
**Date:** 2026-11-30

## 1. Decision summary

Adopt a **modular-monolith SaaS architecture**: a static React/TypeScript web application, a Python/FastAPI API, and independently scaled Python background workers. Use managed PostgreSQL for transactional data, regional object storage for immutable evidence, and a managed queue with a DLQ for asynchronous work.

This stack directly supports the PRD's relational evidence chain, tenant isolation, human-reviewed extraction, idempotent background processing, and provider-swappable integrations. It favors technologies for fit and operational simplicity rather than popularity.

The Phase 00 PRD is still pending decision sign-off. The stack below is therefore an engineering recommendation, not permission to provision production infrastructure or transmit financial records to a third party.

## 2. Recommended stack

| Layer | Recommendation | Decision / justification |
|---|---|---|
| Web UI | React + TypeScript + Vite | Selected. Authenticated workflow UI does not currently need SSR/SEO; static delivery reduces runtime and deployment complexity. |
| Styling/components | Tailwind CSS + Radix-based accessible primitives (shadcn/ui pattern) | Selected. Responsive utility styling with keyboard-capable primitives; validate the assembled UI to WCAG 2.1 AA. |
| API/backend | Python + FastAPI + Pydantic | Selected. One backend language for API and document workers; validation and OpenAPI are first-class. Keep the API stateless and modular. |
| Domain structure | Modular monolith; separate API and worker processes | Selected. Clear boundaries and independent scaling without premature microservices. |
| Persistence | Managed PostgreSQL; SQLAlchemy 2.x or equivalent; Alembic migrations | Selected. ACID relations and transactions fit evidence, approvals, audit, and financial allocation. Use `NUMERIC`/decimal for money. |
| Tenant isolation | PostgreSQL RLS plus mandatory tenant context in application services | Selected control. Use a non-owner application role, `FORCE ROW LEVEL SECURITY` where appropriate, transaction-local tenant context, and cross-tenant tests. RLS complements, not replaces, authorization checks. |
| Search | PostgreSQL B-tree, full-text, and trigram indexes | Selected for V1. Benchmark the 50k-doc/tenant requirement before adding a separate search service. |
| Original files | Encrypted regional cloud object storage with versioning/immutability controls | Selected pattern; cloud/vendor and exact WORM/retention policy are conditional on D-01/D-02/D-07/D-10. Store SHA-256 and metadata in PostgreSQL. |
| OCR/extraction | Tiered pipeline behind an OCR adapter; managed provider direction; no vendor selected yet | Conditional on D-05/D-07. Parse embedded PDF text first; benchmark managed OCR options. Human review remains available. |
| LLM/VLM | No LLM in the reconciliation authority path; selective VLM fallback only for low-confidence extraction | Selected guardrail; model/provider is unselected pending D-05, privacy terms, residency, and cost benchmark. |
| Background queue | Managed cloud queue + DLQ; durable job state and idempotent workers | Selected pattern; choose SQS, Azure Service Bus, or Pub/Sub only after cloud selection. Use an outbox/equivalent dispatch safeguard. |
| Cache | No general-purpose cache initially; CDN for static assets | Selected. Add managed Redis only after profiling demonstrates a need; never use cache as authorization or financial source of truth. |
| Authentication | Managed OIDC identity provider; authorization code + PKCE, MFA | Selected pattern; vendor awaits region, federation, MAU, pricing, and privacy review. Product roles and tenant permissions stay server-side. |
| API documentation | FastAPI-generated OpenAPI 3.x; generated TypeScript client/types | Selected. One contract source, versioning and contract tests. |
| Testing | pytest + HTTPX + Hypothesis; Vitest + Testing Library; Playwright; disposable PostgreSQL integration tests; k6 | Selected. Focus on tenant/RBAC, decimal correctness, immutable evidence, retries, accessibility, and target-load tests. |
| Deployment | Docker + GitHub Actions; managed container runtime and static CDN | Selected pattern. Cloud Run, Azure Container Apps, or ECS/Fargate are candidates, not an approved vendor choice. No Kubernetes for V1. |
| Observability | OpenTelemetry instrumentation + regional managed/cloud-native telemetry backend | Selected standard; backend/vendor and retention are conditional. Scrub PII, document contents, bank narration, and amounts from logs. |
| Secrets/keys | Cloud secret manager and managed KMS/HSM-equivalent | Required security pattern; provider follows cloud and regional decision. |

## 3. Request and processing flow

```text
Browser (React SPA)
  | OIDC + HTTPS / versioned API
  v
FastAPI API ---------------------------> PostgreSQL
  | signed, scoped upload URL               | tenant/RLS + job/outbox state
  v                                         |
Regional object storage                     | managed queue + DLQ
  | checksum / version / retention          v
  +------------------------------------ Python workers
                                          | text extraction / OCR adapter
                                          | optional constrained VLM fallback
                                          | deterministic matching
                                          +----> PostgreSQL + audit events
```

Uploads should be accepted and durably recorded even when an OCR provider is unavailable. The UI can show queued/processing/review states; worker retries must be idempotent and terminal failures visible in a monitored DLQ.

## 4. Implementation guardrails

1. **Preserve evidence:** Never overwrite the original bytes. Hash on intake; keep extraction/correction versions separately; record actor, UTC time, and before/after changes.
2. **Authorize at every boundary:** Resolve tenant membership from identity; check role/field access in the API; enforce tenant-scoped database and object access. Blind-receiving must omit restricted fields server-side.
3. **Keep money deterministic:** Use decimal arithmetic and explicit currency/rounding rules. ML/LLM outputs are proposals requiring validation, not financial facts.
4. **Make jobs repeatable:** At-least-once delivery is expected. Use durable state, idempotency keys, bounded retries, circuit breakers, and DLQ/replay procedures.
5. **Keep vendors replaceable:** OCR, email intake, accounting connectors, and identity/storage integrations have explicit adapters. Do not leak provider-specific payloads into core reconciliation rules.
6. **Keep the system small:** No microservices, Kubernetes, Redis cache, or dedicated search engine until measurements or operational constraints justify them.
7. **Measure unit economics:** Attribute pages, model calls, storage, and compute to tenant/document. Route to expensive extraction only when needed and enforce budget/volume limits.
8. **Avoid sensitive telemetry:** Carry correlation and tenant IDs as controlled identifiers; redact names, document contents, account identifiers, narrations, and amounts.

## 5. Decisions required before production provisioning

| Decision | Required outcome | Stack consequence |
|---|---|---|
| D-01 Target geography | Select initial launch market(s) | Determines region availability, locales, banking formats, and support expectations |
| D-02 Deployment model | Confirm multi-tenant cloud SaaS or alternative | Confirms managed-runtime approach and local/on-prem requirements |
| D-05 OCR strategy | Approve managed/self-host/hybrid direction after a representative benchmark | Selects OCR provider/model, fallback policy, and processing budget |
| D-07 Data residency | Approve tenant-region and backup/processor residency rules | Pins database, object, queue, OCR, identity, and telemetry services |
| D-03 Pricing and D-10 retention | Approve packaging and retention/deletion policy | Required for OCR budget and storage lifecycle/WORM configuration |
| Identity provider | Approve provider after region, MFA, federation, and total-cost review | Avoids binding tenants to a noncompliant or uneconomic identity service |

### Approval recommendation

Approve the framework and architecture direction in Section 2 for prototyping. Defer cloud-region and vendor commitments until the listed decisions are resolved. Before a production launch, require the OCR corpus benchmark, tenant-isolation test suite, load tests against the proposed NFRs, a per-document cost model, and a successful backup/restore and regional-recovery exercise.

## 6. Related documents and references

- [Technology Stack Analysis](./technology-stack-analysis.md)
- [Technology Comparison](./technology-comparison.md)
- [InvoiceTruth PRD v1.0](../InvoiceTruth_PRD_v1.0.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md)
- [Amazon Textract pricing](https://aws.amazon.com/textract/pricing/)
- [Azure Document Intelligence pricing](https://azure.microsoft.com/en-us/pricing/details/document-intelligence/)
- [Google Cloud Document AI pricing](https://cloud.google.com/document-ai/pricing)
- [PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [OpenTelemetry documentation](https://opentelemetry.io/docs/)


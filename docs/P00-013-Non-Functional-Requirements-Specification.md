# P00-013 — Non-Functional Requirements Engineering

**Document ID:** P00-013  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder & Infrastructure Review  
**Classification:** Internal — Software Architecture & Quality Engineering  
**Prerequisites:**  
- [P00-003 — Proposed Solution Definition](./P00-003-Proposed-Solution-Definition.md)  
- [P00-004 — Global & Regional Market Research](./P00-004-Global-Regional-Market-Research.md)  
- [P00-012 — Functional Requirements Specification](./P00-012-Functional-Requirements-Specification.md)

---

> [!NOTE]
> **Target-Setting Discipline.**  
> No arbitrary SLA or performance numbers are fabricated as final commitments. Every quantitative target below is labeled as:
> - **[PROPOSED BASELINE]** — Justified engineering starting point derived from SMB usage assumptions (`P00-001` `A-02`, `P00-004`) and SaaS industry norms.  
> - **[NEEDS VALIDATION]** — Requires confirmation via customer discovery, load testing, or infrastructure cost modeling (`D-02`, `D-05`, `D-07`).
>
> Every critical NFR specifies a concrete, **measurable verification method**.

---

## Table of Contents

1. [Non-Functional Requirements Specification (All 18 Attributes)](#1-non-functional-requirements-specification-all-18-attributes)
2. [Performance Target Matrix](#2-performance-target-matrix)
3. [Availability Strategy](#3-availability-strategy)
4. [Reliability Requirements](#4-reliability-requirements)
5. [Scalability Requirements](#5-scalability-requirements)
6. [Quality Attribute Scenarios (ATAM Format)](#6-quality-attribute-scenarios-atam-format)

---

## 1. Non-Functional Requirements Specification (All 18 Attributes)

### 1.1 Performance (`NFR-PRF`)
* **`NFR-PRF-01` — Synchronous API Latency:** Core read/write REST endpoints (excluding file upload & async OCR) shall target `p95 ≤ 300 ms` and `p99 ≤ 800 ms` under normal load `[PROPOSED BASELINE]`. *Justification:* Keeps bookkeeper review queues (`PER-07`) snappy. *Verification:* Automated k6/Locust load tests in CI/staging + APM percentile telemetry.
* **`NFR-PRF-02` — Document Search Latency:** Faceted search across 50,000 documents per tenant shall return results in `p95 ≤ 1,000 ms` `[PROPOSED BASELINE]`. *Justification:* Replaces slow email/Drive manual searching. *Verification:* Synthetic search benchmark against seeded 50k-doc tenant.
* **`NFR-PRF-03` — Document Processing Pipeline Latency:** Single-page PDF/image ingestion-to-extracted state (`J-06 → J-08`) shall complete within `p95 ≤ 15 seconds` (async) `[PROPOSED BASELINE — NEEDS VALIDATION against D-05 OCR provider latency]`. *Verification:* End-to-end timestamp delta (`queued_at` to `extracted_at`) in pipeline metrics.
* **`NFR-PRF-04` — Upload Limits:** Single file upload up to `25 MB`; batch ZIP up to `250 MB` or `100 files` per batch `[PROPOSED BASELINE — NEEDS VALIDATION]`. *Justification:* Covers multi-page scanned PDFs and high-res mobile photos without memory exhaustion. *Verification:* Integration tests enforcing `413 Payload Too Large` above limits.

### 1.2 Availability (`NFR-AVL`)
* **`NFR-AVL-01` — Platform Uptime:** Core web/API availability target of `99.9%` monthly (`≤ 43.8 min` unplanned downtime/month) `[PROPOSED BASELINE — NEEDS VALIDATION against D-02 budget]`. *Justification:* Sufficient for SMB accounting workflows without multi-region active-active cost overhead. *Verification:* External synthetic uptime probes (every 60s) across core endpoints.
* **`NFR-AVL-02` — Database Availability:** Primary transactional database availability `≥ 99.95%` via managed Multi-AZ primary + synchronous standby `[PROPOSED BASELINE]`. *Verification:* Managed DB failover drill + health-check uptime logs.

### 1.3 Reliability (`NFR-REL`)
* **`NFR-REL-01` — API Error Rate:** Unhandled server error rate (`HTTP 5xx`) shall remain `< 0.1%` of total requests over any rolling 24-hour window `[PROPOSED BASELINE]`. *Verification:* Structured access log aggregation & alerting.
* **`NFR-REL-02` — Background Job Delivery & Idempotency:** Ingestion, OCR, and matching workers shall guarantee **at-least-once** execution with idempotent state transitions, dead-letter queue (DLQ) capture after 3 retries, and `< 0.5%` permanent job failure rate (excluding corrupt/encrypted user inputs) `[PROPOSED BASELINE]`. *Verification:* Chaos/fault-injection tests killing workers mid-job + DLQ monitoring.

### 1.4 Scalability (`NFR-SCL`)
* **`NFR-SCL-01` — Concurrent Users & Peak Burst:** V1 architecture shall support `500` concurrent active users and `200` concurrent document uploads/minute (`3x` month-end / GST-deadline burst capacity) `[PROPOSED BASELINE — NEEDS VALIDATION]`. *Justification:* Accounts for `1st–15th` of month reconciliation crunch (`P00-002` §10.2). *Verification:* Load test simulating 3x month-end spike with auto-scaling workers.
* **`NFR-SCL-02` — Background Throughput:** Async extraction/matching workers shall sustain `≥ 120 documents/minute` and `≥ 2,000 bank CSV rows/second` `[PROPOSED BASELINE — NEEDS VALIDATION]`. *Verification:* Queue drain benchmark with 1,000-doc bulk upload.

### 1.5 Security (`NFR-SEC`)
* **`NFR-SEC-01` — Encryption in Transit & At Rest:** All external and internal traffic encrypted via `TLS 1.2+` (prefer `TLS 1.3`); all database volumes, object blobs, and backups encrypted with `AES-256` `[PROPOSED BASELINE]`. *Verification:* SSL Labs / TLS scanner + cloud infrastructure compliance audit.
* **`NFR-SEC-02` — Authentication & Session Hardening:** Passwords hashed with Argon2id/bcrypt; MFA (TOTP/passkey) supported for all users and **mandatory** for `Owner`, `Org Admin`, and `Finance Manager` roles handling approvals/exports `[PROPOSED BASELINE]`. *Verification:* Security integration tests + penetration testing.
* **`NFR-SEC-03` — Server-Side RBAC & Input Sanitization:** Every API endpoint must enforce server-side RBAC, field masking (`BR-13`), rate limiting, and malware scanning on uploads (`FR-DOC-02`). *Verification:* Automated authorization-matrix test suite (testing `403` on every unauthorized role/endpoint pair) + annual OWASP/pen test.

### 1.6 Privacy (`NFR-PRV`)
* **`NFR-PRV-01` — Consent & No Unsupervised Access:** Zero storage of raw bank credentials; zero unsupervised scraping of email/WhatsApp (`BR-14`). *Verification:* Architecture review + OAuth scope audit.
* **`NFR-PRV-02` — Regulatory & Data Residency Readiness:** Support regional data residency pinning (e.g., India region for Indian tenants per DPDP Act; EU/US for GDPR/US per `D-07`) and PII redaction in application logs `[NEEDS VALIDATION with D-01/D-07]`. *Verification:* Log-scrubbing automated checks + infrastructure region pinning audit.

### 1.7 Data Integrity (`NFR-INT`)
* **`NFR-INT-01` — Immutable Evidence & Checksums:** Every ingested file must store a `SHA-256` content hash; original blobs use WORM/object-lock or immutable bucket policies (`BR-01`). *Verification:* Integrity-check job comparing stored blob hashes against DB records; automated test verifying overwrite rejection.
* **`NFR-INT-02` — Financial Precision & Atomicity:** All monetary calculations must use fixed-point decimal arithmetic (never binary floating-point); multi-invoice payment allocations and state transitions must execute inside ACID transactions. *Verification:* Unit/property-based tests on rounding, partial splits, and concurrent edits.

### 1.8 Tenant Isolation (`NFR-TNT`)
* **`NFR-TNT-01` — Strict Multi-Tenant Isolation:** Every database query, search index query, object storage key, and cache entry must be scoped by `tenant_id` (enforced via Row-Level Security or mandatory tenant context middleware). *Verification:* Automated cross-tenant isolation test suite attempting Tenant A token access to Tenant B IDs (must return `403`/`404`).

### 1.9 Maintainability (`NFR-MNT`)
* **`NFR-MNT-01` — Modular Domain Boundaries:** Ingestion, OCR/VLM adapters, Entity Resolution, Reconciliation Engine, and Accounting Connectors must be decoupled behind explicit interfaces so OCR providers (`D-05`) or new accounting integrations can be swapped without rewriting core domain logic. *Verification:* Architecture fitness tests / module dependency checks + code coverage `≥ 80%` on core reconciliation domain logic.

### 1.10 Accessibility (`NFR-ACC`)
* **`NFR-ACC-01` — WCAG Conformance:** All core web workflows (upload, side-by-side verification, exception queue, approvals) shall conform to **WCAG 2.1 Level AA** (keyboard navigation, screen-reader ARIA labels, `≥ 4.5:1` text contrast, non-color-only status indicators — e.g., icons + text alongside red/green badges) `[PROPOSED BASELINE]`. *Verification:* Automated `axe-core` / Lighthouse CI checks (`0` critical/serious violations) + manual keyboard-only & screen-reader walkthrough.

### 1.11 Usability (`NFR-USB`)
* **`NFR-USB-01` — Time-to-First-Match & Mobile Capture Speed:** A new user shall complete registration + first invoice upload in `≤ 3 minutes`; mobile delivery-photo capture (`PER-01`, `PER-04`, `ROLE-07`) shall require `≤ 3 taps` `[PROPOSED BASELINE]`. *Verification:* Moderated usability testing with 5+ target SMB users during Phase P01/prototype validation.

### 1.12 Compatibility (`NFR-CMP`)
* **`NFR-CMP-01` — Browser, Mobile & File Format Support:** Web UI supports latest 2 major versions of Chrome, Edge, Safari, and Firefox on desktop and mobile viewports (`≥ 360px` width). Ingestion supports `PDF (1.4–2.0)`, `JPEG`, `PNG`, `HEIC`, `CSV (UTF-8/Windows-1252)`, `OFX`, and `XML/JSON`. *Verification:* Cross-browser Playwright test matrix + sample corpus ingestion suite.

### 1.13 Observability (`NFR-OBS`)
* **`NFR-OBS-01` — Structured Telemetry & Correlation:** Every API request and async document job shall carry a `correlation_id` and `tenant_id` (no PII/amounts in plain logs) across structured JSON logs, latency/error metrics, and distributed traces. *Verification:* Trace-completeness check in staging verifying `API upload → Queue → OCR → Match` shares one trace ID.

### 1.14 Disaster Recovery (`NFR-DR`)
* **`NFR-DR-01` — RTO & RPO Targets:**
  * **RPO (Recovery Point Objective):** `≤ 15 minutes` (continuous WAL/point-in-time DB recovery + cross-AZ/region object replication) `[PROPOSED BASELINE]`.
  * **RTO (Recovery Time Objective):** `≤ 4 hours` for full regional infrastructure restoration `[PROPOSED BASELINE — NEEDS VALIDATION against D-02]`.
  * *Verification:* Semi-annual tabletop & live staging DR restore drill measuring actual RPO/RTO.

### 1.15 Backup and Restoration (`NFR-BKP`)
* **`NFR-BKP-01` — Automated Encrypted Backups:** Automated daily full + continuous incremental DB backups retained for `30–90 days`; immutable object storage versioning/replication for raw financial documents retained per statutory policy (`D-10`, e.g., 7–8 years) `[NEEDS VALIDATION]`. *Verification:* Monthly automated restore test into an isolated sandbox verifying row counts and SHA-256 blob checksums.

### 1.16 Auditability (`NFR-AUD`)
* **`NFR-AUD-01` — Tamper-Evident Audit Log:** All state changes, data corrections (`v1 → v2`), entity merges, discrepancy waivers, approvals, and admin actions are recorded in an append-only log with `actor_id`, `role`, `UTC timestamp`, `source_ip`, and `before/after` diff. *Verification:* Automated immutability test + sample Audit Evidence Pack verification by an external CA/auditor.

### 1.17 Interoperability (`NFR-IOP`)
* **`NFR-IOP-01` — Open Data Formats & Standard APIs:** Provide versioned REST/JSON APIs (OpenAPI 3.x), OAuth 2.0 connectors for accounting ledgers (QBO, Xero, Zoho Books, Tally XML/bridge), and portable ZIP/JSON/CSV offboarding exports (`FR-GOV-04`). *Verification:* Contract tests against accounting sandbox APIs + full round-trip export/import validation.

### 1.18 Cost Efficiency (`NFR-CST`)
* **`NFR-CST-01` — Unit Economics Ceiling:** Variable compute + OCR/VLM + storage cost per processed document must remain compatible with SMB companion pricing (`₹499–₹1,999/mo` India / `$19–$49/mo` Global at `~250–500` docs/mo, targeting `≥ 70%` gross margin) `[PROPOSED BASELINE — NEEDS VALIDATION with D-03 & D-05]`. *Justification:* Unbounded VLM calls on every page would destroy India SMB unit economics. *Verification:* Per-document token/API cost telemetry + tiered OCR routing (cheap deterministic parser/OCR first, VLM fallback only for low-confidence/complex layouts).

---

## 2. Performance Target Matrix

| Operation / Metric | Initial Target | Validation Status | Justification | Verification Method |
|---|---|---|---|---|
| **API Read / List (`p95`)** | `≤ 300 ms` | `[PROPOSED BASELINE]` | Responsive review queue UX | k6 load test + APM |
| **API Write / State Change (`p95`)** | `≤ 500 ms` | `[PROPOSED BASELINE]` | Atomic DB + audit log write | k6 load test + APM |
| **Document Search (`p95`, 50k docs)** | `≤ 1,000 ms` | `[PROPOSED BASELINE]` | Instant lookup vs. email search | Seeded index benchmark |
| **Max Single File Upload** | `25 MB` | `[NEEDS VALIDATION]` | Multi-page PDFs & raw photos | API boundary test |
| **Max Batch Upload** | `100 files / 250 MB` | `[NEEDS VALIDATION]` | Monthly CA/SME catch-up | Batch stress test |
| **OCR + Classification Latency (`p95`)** | `≤ 15 seconds` | `[NEEDS VALIDATION]` | Near real-time feedback (`D-05`) | Pipeline timestamp metrics |
| **Bank CSV Import (5,000 rows)** | `≤ 5 seconds` | `[PROPOSED BASELINE]` | Fast month-end statement load | Integration benchmark |
| **Concurrent Users (V1)** | `500` (burst `1,500`) | `[NEEDS VALIDATION]` | Month-end / GST filing crunch | Load test (3x burst) |
| **Worker Throughput** | `≥ 120 docs/min` | `[NEEDS VALIDATION]` | Clears 1,000-doc bulk in <9 min | Queue drain benchmark |
| **API 5xx Error Rate** | `< 0.1%` | `[PROPOSED BASELINE]` | High-trust financial platform | Log/APM alerting |

---

## 3. Availability Strategy

1. **Stateless Application Tier:** Web and API servers run as stateless containers behind load balancers across `≥ 2` Availability Zones (AZs), enabling zero-downtime rolling deployments.
2. **Managed Multi-AZ Database:** Primary relational store deployed with synchronous Multi-AZ standby for automatic failover (`≥ 99.95%` DB availability).
3. **Graceful Degradation:** If an external OCR provider (`D-05`) or Accounting Sync API experiences an outage, **document upload and manual review must remain 100% available**; failed async jobs buffer safely in retry queues rather than dropping user uploads.
4. **Maintenance Windows:** Schema migrations must be backward-compatible (expand-and-contract) to avoid planned downtime during business hours.

---

## 4. Reliability Requirements

1. **Idempotent Ingestion & Matching:** Network retries or duplicate webhook deliveries must never create duplicate ledger/chain links (enforced via idempotency keys and `SHA-256` checks).
2. **Dead-Letter Queue (DLQ) & Replay:** Jobs failing transient retries (3 attempts with exponential backoff) move to a monitored DLQ with 1-click replay after root cause fix.
3. **Circuit Breakers:** External calls (OCR APIs, QBO/Xero/Zoho OAuth APIs) are wrapped in timeouts and circuit breakers so third-party slowness never exhausts API worker threads.
4. **Balance-Continuity & Arithmetic Guards:** Bank statement and invoice parsers must explicitly flag arithmetic or running-balance breaks (`BR-11`) rather than silently swallowing partial extractions.

---

## 5. Scalability Requirements

1. **Horizontal Worker Scaling:** OCR, Classification, and Matching workers scale independently on queue depth (e.g., scaling up during `1st–15th` month-end/GST crunch and scaling down off-peak for `NFR-CST-01`).
2. **Storage Tiering:** Original immutable documents reside in object storage with lifecycle policies moving `Archived` documents (>12 months old) to infrequent-access storage while keeping metadata/search hot.
3. **Tenant Partitioning Readiness:** Indexing (`tenant_id` leading key) and storage prefixes (`/tenants/{tenant_id}/...`) support future sharding if large CA practices or high-volume distributors exceed single-cluster capacity.

---

## 6. Quality Attribute Scenarios (ATAM Format)

| Scenario ID | Quality Attribute | Source | Stimulus | Artifact | Environment | Response | Response Measure |
|---|---|---|---|---|---|---|---|
| **QAS-01** | **Performance & Scalability** | 50 Bookkeepers / CAs | Bulk upload 500 PDFs simultaneously during GST filing deadline | Ingestion API & OCR Worker Pool | Peak month-end load (3x normal) | API queues uploads immediately; workers auto-scale and process asynchronously | API ack `p95 ≤ 500 ms`; all 500 docs extracted in `≤ 10 min`; `0` dropped files |
| **QAS-02** | **Tenant Isolation & Security** | Malicious / buggy client | Sends API request with valid Tenant A token requesting Tenant B `document_id` | API AuthZ Middleware & DB | Normal production operation | Request rejected server-side before data serialization | `HTTP 403/404` returned; `0` bytes of Tenant B data leaked; security alert logged |
| **QAS-03** | **Data Integrity & Auditability** | Bookkeeper | Corrects OCR-misread invoice total from `₹10,000` to `₹10,800` | Document Version Service & Audit Log | Normal operation | Creates `Extraction v2` with diff; original PDF & `v1` remain untouched | `SHA-256` of original unchanged; audit timeline records actor, UTC timestamp, `v1→v2` |
| **QAS-04** | **Reliability** | External Cloud OCR API | OCR provider returns `HTTP 503` for 10 minutes | Extraction Worker & Retry Queue | Normal operation | Circuit breaker opens; uploads still succeed; jobs retry with backoff & recover | `0%` upload failures; `100%` queued docs processed within 15 min of OCR recovery |
| **QAS-05** | **Availability & DR** | Cloud Availability Zone | Primary DB AZ suffers sudden outage | Managed Multi-AZ DB & Stateless API | Production peak | DB fails over to synchronous standby; stateless API reconnects automatically | Failover completes in `≤ 60 seconds`; `RPO = 0` for committed transactions |
| **QAS-06** | **Accessibility** | Vision-impaired / keyboard-only Bookkeeper | Navigates Exception Queue and approves 10 discrepancies using keyboard + screen reader | Web Operator Workspace | Normal operation | Full focus indicators, ARIA labels, and non-color status badges guide every action | `0` WCAG 2.1 AA critical/serious violations; task completed without mouse |

---

*End of Document P00-013*

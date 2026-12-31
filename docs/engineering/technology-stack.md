# InvoiceTruth Technology Stack Decision

**Prompt:** P03-002 — Technology Stack Approval & Engineering Compatibility Verification  
**Phase:** 03 — Development Environment & Project Foundation  
**Assessment date:** 2026-12-01  
**Updated:** 2026-12-02  
**Approval status:** **ENGINEERING AUTHORIZED for Phase 03 foundation** — production vendor/residency/OCR choices remain open

See [Engineering stack authorization](./stack-approval.md) for the 2026-12-02 owner authorization. The 2026-12-01 text below is retained as the original proposal register.

## 1. Decision

The Phase 03 foundation now implements the candidate stack. Production cloud, identity-provider, OCR and residency selections remain open. The 2026-12-01 finding that no Phase 01 blueprint was formally ratified still applies to production provisioning. The Phase 01 stack and ADRs are explicitly recommendations/proposals; the Phase 00 PRD is pending sign-off; and [P00-018](../P00-018-Risk-Feasibility-Assessment.md) records a **CONDITIONAL GO** that blocks coding and infrastructure provisioning pending six strategic decisions and two pilot-validation gates.

This report classifies the existing proposals, checks package metadata and declared compatibility where available, and records a candidate stack for approval. It does **not** approve framework versions, package managers, managed providers, cloud services, OCR vendors, or production dependencies.

**Approval record:** No approver, approval date, or accepted ADR is recorded. Do not treat this report's candidate recommendations as authorization to scaffold, install packages, provision services, or process financial data.

## 2. Classification

| Class | Technologies / decisions | Meaning |
|---|---|---|
| **Approved** | **None** | No Phase 01 technology/architecture approval was evidenced. |
| **Proposed** | React + TypeScript + Vite; Tailwind CSS and Radix-based primitives; React Router; Python + FastAPI + Pydantic; modular monolith with separate worker processes; managed PostgreSQL; SQLAlchemy 2.x/Alembic or equivalent; PostgreSQL search; cloud object storage; managed queue/DLQ; OIDC; OpenAPI; Docker; GitHub Actions; OpenTelemetry; the test tools below | Phase 01 recommendations only. Each remains subject to governance, compatibility, security, provider and/or version approval. |
| **Rejected/not selected at proposal level** | Microservice-per-domain and Kubernetes for V1; DB BLOBs for originals; a VLM/LLM on every document or as reconciliation authority; custom-built password/MFA auth; in-process background jobs; MongoDB as the primary source of truth; general Redis cache or dedicated search at launch | These are Phase 01 design recommendations, not separately ratified decisions. A future approved requirement may reopen a choice. |
| **Undecided** | Exact runtime and package versions; frontend state/form/data-fetching libraries; Node and Python package managers; SQL driver and migration versions; cloud/deployment vendor and region; PostgreSQL managed service/major; object store; queue; OIDC provider; OCR/model/parser versions; local service emulators; browser support matrix; telemetry backend; retention/processor terms | Must be resolved by the appropriate product, architecture, security, privacy/legal and engineering owners before implementation or provisioning. |

## 3. Candidate stack for approval (not an approved stack)

The recommendations below preserve the intent of [P01-001 Final Technology Stack](../architecture/final-technology-stack.md), [P01-001 Stack Analysis](../architecture/technology-stack-analysis.md), [P01-001 Comparison](../architecture/technology-comparison.md), [ADR-P01-002](../architecture/system-architecture-decision.md) and [ADR-P01-007](../architecture/database-technology-decision.md).

### Frontend

| Concern | Phase 01 proposal | P03-002 finding |
|---|---|---|
| Framework / language / build | React + TypeScript + Vite, served as a static SPA | Registry packages are available and current metadata shows a compatible Node/Vite/React candidate set; no dependency resolver or application build has been run. |
| Styling / component primitives | Tailwind CSS + Radix-based accessible primitives (shadcn/ui source pattern) | Tailwind's official Vite integration exists. Accessibility still depends on correct assembly and rendered testing; the PRD/P02 WCAG target conflict remains open. |
| Routing | React Router is recommended in frontend architecture | Current package metadata can pair React Router 8 with React 19 and Node 26; the exact app route contract and package major remain unapproved. |
| State management | No library selected | Keep authorization, workflow and financial truth server-authoritative. Decide transient UI and server-state boundaries before choosing a client library. |
| Form management | No library selected | Use accessible, typed forms; do not add a form dependency until validation, error and draft requirements are contractually clear. |
| Data fetching | Generated TypeScript types from FastAPI OpenAPI are proposed; fetch/query/cache library is not selected | Select client generation and cache behavior together with API contracts, tenant switching and permission revocation rules. No client cache may become an authority. |

### Backend

| Concern | Phase 01 proposal | P03-002 finding |
|---|---|---|
| Runtime / framework | Python + FastAPI, with separate API and worker processes | Python 3.14 is a conservative candidate runtime; exact minor/patch and OCR/native-wheel compatibility are not approved or fully verified. |
| Validation | Pydantic typed request/response models | Current PyPI metadata declares Python support across the common 3.11–3.15 set for FastAPI/Pydantic; exact locked versions and integration are untested. |
| Architecture | Modular monolith, stateless API and independently scaled asynchronous workers | Consistent across the proposed architecture documents; ADR-P01-002 remains proposed. |
| Authentication | Managed OIDC pattern, Authorization Code + PKCE, MFA | Provider is undecided pending geography, residency, federation, privacy, pricing and security review. Product authorization stays server-side. |
| API documentation | FastAPI-generated OpenAPI 3.x and generated TypeScript contracts | Compatible as a design approach; generated client tool, schema checks and contract CI are not selected/implemented. |
| Persistence adapter | SQLAlchemy 2.x or equivalent, Alembic migrations | PostgreSQL fit is proposed. Exact ORM, driver, version set, migration ownership and RLS verification remain open. |

### Data and supporting infrastructure

| Concern | Phase 01 proposal | P03-002 finding |
|---|---|---|
| Relational database | Managed PostgreSQL; exact decimals, tenant-aware authorization/RLS | PostgreSQL is the proposed system of record, not approved. Choose a provider-supported major after region/deployment decisions and test RLS with the runtime role. |
| Cache | No general application cache initially; CDN for static assets | No Redis dependency at launch is the proposal. Revisit only from measurements and an explicit invalidation/security design. |
| Queue | Managed queue + DLQ; durable job state/outbox; idempotent workers | SQS, Azure Service Bus and Pub/Sub are examples, not selections. Provider, local/test emulator and delivery policy remain undecided. |
| Object storage | Private, encrypted, regional object storage for immutable originals | S3, Azure Blob and Google Cloud Storage are candidates only. Residency, retention, object lock and signed-access policies are open. |
| Search | PostgreSQL indexes/full-text/trigram first | Benchmark the PRD's proposed 50,000-document tenant target; do not add a search service before measurement. |

### Document intelligence

| Concern | Phase 01 proposal | P03-002 finding |
|---|---|---|
| OCR strategy | Tiered, adapter-based; embedded PDF text before OCR; managed provider direction pending D-05/D-07 | No provider/model approved. P00-018 requires a representative accuracy/unit-cost benchmark before coding/provisioning. |
| Processing runtime | Python background workers | Fits the proposed API/worker language; native OCR/ML, CPU/GPU, operating-system and wheel compatibility require corpus-based verification. |
| File parsing | `pypdf` or PyMuPDF are examples in the technology comparison | Neither is selected. PyMuPDF's AGPL-3.0/commercial licensing path needs legal approval; `pypdf` is BSD-3-Clause. Both still require sandboxing and hostile-file testing. |
| OCR alternatives | Tesseract and PaddleOCR for benchmark/self-host comparison; Textract, Azure Document Intelligence and Google Document AI as managed candidates | Not selected. Model weights, language/data assets, service region, retention terms, per-page cost and license scope must be reviewed independently of package license. |
| LLM/VLM | No LLM in the reconciliation authority path; selective VLM fallback only if measured and approved | Every-document LLM use is rejected in the Phase 01 proposal. Any fallback needs privacy, data-processing, cost, accuracy, structured-output and human-review gates. |

### Engineering infrastructure

| Concern | Phase 01 proposal | P03-002 finding |
|---|---|---|
| Package management | Not selected | Choose one frontend manager and one Python manager, establish exact-version pins and commit lockfiles. Do not mix lockfile authorities. |
| Testing | pytest + HTTPX + Hypothesis; Vitest + Testing Library; Playwright; disposable PostgreSQL integration tests; k6 | Proposed tools are published, but no project dependencies, test config or test execution exists. |
| CI/CD | GitHub Actions with least-privilege OIDC deployment credentials | Proposed only; no repository or workflow exists. Deployment credentials cannot be selected until cloud/identity approval. |
| Containerization | Docker; managed runtime; no Kubernetes for V1 | Proposed pattern only; no container or local Compose files. Base images/runtime pins await approval. |
| Monitoring | OpenTelemetry instrumentation; backend/provider undecided | Standard is proposed; vendor, region, retention, redaction and budget remain unresolved. |
| Secrets | Cloud secret manager/KMS pattern | Required proposal; no provider selected and no integration exists. Secrets must not be stored in source control or committed env files. |

## 4. Security, licensing and maintenance

### Security posture

- There are no dependency manifests or lockfiles, so no dependency tree, CVE status, integrity/SBOM, license inventory or patch baseline can be certified.
- Registry metadata confirms package publication; it is **not** a vulnerability assessment. No package was installed and no audit tool was run.
- When dependencies are approved, require pinned versions, lockfile review, provenance/integrity checks, vulnerability and license scanning, supported-runtime checks, transitive dependency review, and a documented exception process.
- Reject unsupported/EOL runtimes and packages with unresolved critical/high security advisories. Any exception requires an explicit owner, compensating controls and expiry.
- OCR/file parsers run on untrusted inputs; licensing acceptance does not replace sandboxing, limits, malware checks, egress controls and security testing.

### License considerations

| Candidate | Observed license / concern | Action before adoption |
|---|---|---|
| React, Vite, Vite React plugin, Tailwind, Radix primitives, React Router | Current npm metadata reports MIT for the sampled packages | Keep third-party notices and verify complete transitive license inventory at lock time. |
| TypeScript, Playwright | Current npm metadata reports Apache-2.0 | Preserve notices; include transitive browser binaries/licenses in distribution review. |
| FastAPI, Pydantic, SQLAlchemy/Alembic | Common permissive open-source projects, but package versions and full transitive tree are not pinned here | Verify package metadata and notices against the actual lockfile; do not infer a full-tree license conclusion from top-level packages. |
| `pypdf` | BSD-3-Clause in upstream license | Include notice and scan transitive dependencies. |
| PyMuPDF | Upstream source includes AGPL-3.0; a commercial licensing route is offered by the project | **Do not adopt without Legal approval of the deployment/use model and license/commercial terms.** |
| Tesseract / PaddleOCR | Upstream project repositories identify Apache-2.0 | Independently review model weights, language packs, datasets, native libraries and distribution terms. |
| Managed cloud/OCR/identity/telemetry providers | Commercial terms, data processing, regions, retention, subprocessors and price vary | Privacy/Legal/Security approval and D-01/D-02/D-05/D-07 resolution required. |

This is a screening note, not legal advice or a final SBOM. The full license review is only meaningful after dependency versions and model/assets are pinned.

### Ecosystem and maintenance risks

- Node 26 is the current Active LTS on the checked Node release schedule; Node 20 is already EOL even though the latest Vite package still permits Node `^20.19`.
- The latest React Router major requires Node `>=22.22.0`; its package is available, but a newly selected major must be tested with the application route/auth model.
- TypeScript 7 is published, but current related package metadata surfaced TypeScript 5.9/6.0 in maintainer development dependencies. Treat TypeScript 7 as unverified with the complete app toolchain until an actual build/typecheck proves compatibility.
- Python 3.14 and 3.15 are in bug-fix support. OCR/native packages, database drivers and document parsers can lag runtime support; verify wheels and behavior on the target OS/architecture.
- PostgreSQL 19 is community-supported but newly released. Managed-provider availability, extensions, migration tooling and driver behavior need verification before selection.
- Managed services reduce operations but create region, pricing, data-processing, provider lock-in and exit-plan obligations; none is resolved.

## 5. Approval blockers and next action

The exact blocking decisions and owners are listed in [Decision Gaps](./decision-gaps.md). The immediate blockers from P00-018 are `D-01`, `D-02`, `D-04`, `D-05`, `D-07`, `D-16`, plus the OCR accuracy/cost benchmark and 5–10 user interviews. Until closed, this report must remain a proposal register—not an approved stack.

After those gates close, the authorized approvers should:

1. Ratify architecture/product scope and the technology choices, including explicit rationale and rejected alternatives.
2. Select region, deployment model, managed providers and processor terms.
3. Confirm exact runtime/package versions against support schedules and native dependency compatibility.
4. Produce frontend/backend lockfiles and a compatible API/data contract in the approved repository.
5. Run clean installs, build/type checks, security/license scans, database/tenant integration tests and representative browser tests.
6. Record named approvals and dates; update this document to **APPROVED** only with documentary evidence.

## 6. Related reports and evidence

- [Technology Compatibility](./technology-compatibility.md)
- [Runtime Versions](./runtime-versions.md)
- [Foundation Readiness](./foundation-readiness.md)
- [Decision Gaps](./decision-gaps.md)
- [P01-001 Final Technology Stack](../architecture/final-technology-stack.md)
- [P01-001 Technology Stack Analysis](../architecture/technology-stack-analysis.md)
- [P01-001 Technology Comparison](../architecture/technology-comparison.md)
- [ADR-P01-002 System Architecture](../architecture/system-architecture-decision.md)
- [ADR-P01-007 Database Technology](../architecture/database-technology-decision.md)

### Public version and license sources checked 2026-12-01

- [Node.js release schedule](https://nodejs.org/en/about/previous-releases)
- [Python version status](https://devguide.python.org/versions/)
- [PostgreSQL supported versions](https://www.postgresql.org/support/versioning/)
- [React versions](https://react.dev/versions)
- [Vite requirements](https://vite.dev/guide/)
- [Tailwind Vite integration](https://tailwindcss.com/docs/installation/using-vite)
- [npm package metadata: React](https://registry.npmjs.org/react/latest), [Vite](https://registry.npmjs.org/vite/latest), [Vite React plugin](https://registry.npmjs.org/%40vitejs%2fplugin-react/latest), [Tailwind](https://registry.npmjs.org/tailwindcss/latest), [Radix Dialog](https://registry.npmjs.org/%40radix-ui%2freact-dialog/latest), [React Router](https://registry.npmjs.org/react-router/latest), [TypeScript](https://registry.npmjs.org/typescript/latest), [Playwright](https://registry.npmjs.org/playwright/latest)
- [PyPI package metadata: FastAPI](https://pypi.org/pypi/fastapi/json), [Pydantic](https://pypi.org/pypi/pydantic/json), [SQLAlchemy](https://pypi.org/pypi/sqlalchemy/json)
- [pypdf upstream license](https://raw.githubusercontent.com/py-pdf/pypdf/main/LICENSE), [PyMuPDF upstream license](https://raw.githubusercontent.com/pymupdf/PyMuPDF/main/COPYING), [Tesseract upstream license](https://raw.githubusercontent.com/tesseract-ocr/tesseract/main/LICENSE), [PaddleOCR upstream license](https://raw.githubusercontent.com/PaddlePaddle/PaddleOCR/main/LICENSE)

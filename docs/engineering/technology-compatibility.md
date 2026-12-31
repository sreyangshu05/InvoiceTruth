# InvoiceTruth Technology Compatibility Assessment

**Prompt:** P03-002 — Technology Stack Approval & Engineering Compatibility Verification  
**Assessment date:** 2026-12-01  
**Status:** Metadata-level compatibility review; **no stack approved and no application build performed**

## 1. Scope and method

Reviewed the existing P01 stack, comparison and architecture documents; checked official runtime support pages and current package metadata from the npm registry and PyPI. The repository has no source code, dependency manifest, lockfile, build configuration or test suite. Therefore this review can verify package publication and declared engine/peer/Python compatibility, but **cannot** verify a dependency resolution, installation, compiled application, native library, service integration, security scan or behavior.

The package versions below are the registry's `latest` tag observed on 2026-12-01. They are evidence of availability, not dependency pins or approvals. See [Technology Stack Decision](./technology-stack.md) for the approval status and full selection classification.

## 2. Frontend package compatibility

| Component | Available metadata observed | Declared constraint relevant here | Result |
|---|---:|---|---|
| Node.js | 26.14.0; release page labels v26 LTS | Candidate runtime must be Active/Maintenance LTS | **Compatible candidate** with sampled toolchain; production choice still needs approval and exact patch pin. |
| React | 19.3.1 | React Router 8.5.3 declares peer React `>=19.2.7` | **Compatible by declared peer range**. Browser behavior/build not tested. |
| Vite | 8.4.0 | Engine `^20.19.0 || >=22.12.0` | Node 26 meets engine. Vite 20.19 allowance does not make EOL Node 20 acceptable. |
| `@vitejs/plugin-react` | 6.3.0 | Engine `^20.19.0 || >=22.12.0`; peer Vite `^8.0.0` | **Compatible by declared engine/peer ranges** with Node 26/Vite 8. |
| `@tailwindcss/vite` + `tailwindcss` | 4.3.5 / 4.3.5 | Vite plugin peer supports Vite `^5.2.0 || ^6 || ^7 || ^8`; the Vite version is 8.4.0 | **Compatible by declared peer range**. Official Tailwind docs document Vite integration. |
| Radix Dialog | 1.3.1 | Peer supports React/React DOM 16.8, 17, 18 and 19 | React 19 is within metadata peer range; only the Dialog primitive was sampled, not the full component family. |
| React Router | 8.5.3 | Node `>=22.22.0`; peer React/React DOM `>=19.2.7` | Node 26.14.0 and React 19.3.1 satisfy declared constraints. Route behavior remains untested. |
| TypeScript | 7.0.2 | Registry metadata declares Node `>=16.20.0` | Package is available, but integration is **not verified**. Sampled related upstream development metadata includes TypeScript 5.9.3 and 6.0.3; do not infer TypeScript 7 compatibility from its own engine range. |
| Testing Library React / Playwright | 16.3.3 / 1.65.1 | Node `>=18` / `>=20` | Node 26 satisfies these declared engines. No tests or browser binaries installed/run. |

The sampled package metadata reveals no declared Node/Vite/React peer-range conflict for this candidate combination. It does **not** prove that the entire UI dependency graph resolves, that TypeScript 7 works with it, or that the selected package majors are acceptable to the project. Run a clean locked install, typecheck, build and browser test after approval.

## 3. Backend, database and document compatibility

| Combination | Evidence checked | Result / remaining test |
|---|---|---|
| Python 3.14 + FastAPI + Pydantic + SQLAlchemy | Python 3.14 is in bug-fix support; current FastAPI, Pydantic and SQLAlchemy package classifiers include Python 3.14 (as well as 3.11–3.15) | **Declared support overlap exists.** Exact release metadata, Python patch, full transitive lock, OS wheels, async driver and OCR/parser libraries must be tested together. |
| Python 3.15 candidate | Python 3.15 is in bug-fix support and sampled FastAPI/Pydantic/SQLAlchemy classifiers include it | **Declared support overlap exists**, but newer runtime increases risk from native OCR, PDF and database-driver wheels. Candidate only until complete lock/install/CI checks pass. |
| FastAPI-generated OpenAPI → TypeScript client | P01 proposes OpenAPI 3.x generation and generated frontend types | **Architecturally compatible**, but the code generator, schema style, breaking-change policy and actual generated client are undecided. |
| SQLAlchemy/Alembic → PostgreSQL | P01 proposes SQLAlchemy 2.x/Alembic or equivalent; P01 proposes PostgreSQL with exact numerics/RLS | **Architecturally compatible**, not runtime-tested. Confirm driver, PostgreSQL major, RLS/runtime-role behavior, transaction isolation and migration compatibility. |
| OCR/parser packages → Python worker | P01 offers `pypdf`, PyMuPDF, Tesseract, PaddleOCR and managed OCR candidates | **Unverified.** No package/model/provider/version, OS/CPU/GPU target or benchmark corpus has been selected. Native wheels, model assets, service terms and cost need separate checks. |
| Managed queue/object storage/OIDC/telemetry | Provider names are alternatives, not selected dependencies | **No compatibility claim possible.** Region, provider, SDK, local emulator, IAM, data contracts and end-to-end failure behavior are undecided. |

The package metadata proves project distribution and declared interpreter classifiers, not runtime test coverage on InvoiceTruth's eventual deployment image. In particular, OCR frameworks, native parsers, cryptographic libraries and PostgreSQL drivers must be tested on the chosen OS/architecture and exact Python patch.

## 4. Unsupported or unacceptable combinations

| Combination / choice | Assessment |
|---|---|
| Node.js 20 for a new build | Vite 8 metadata still permits Node 20.19, but the official Node schedule marks v20 EOL (March 2026). **Reject as a new project runtime** absent an approved exception. |
| React Router 8.5.3 with Node below 22.22.0 | Outside the package's declared engine range; **unsupported by current metadata**. |
| React Router 8.5.3 with React/React DOM below 19.2.7 | Outside its declared peer range; **unsupported by current metadata**. |
| `@tailwindcss/vite` 4.3.5 with Vite below 5.2 or outside its declared supported majors | Outside the declared peer range. |
| Python 3.10 for a new service | Official Python lifecycle marks 3.10 EOL on 2026-10-01; current FastAPI metadata begins at Python 3.11. **Reject for new foundation** absent approved exception. |
| Python 3.16 | At the assessment date it is the development/main branch, not a released stable runtime; **do not use for production foundation**. |
| PostgreSQL 14 | Official PostgreSQL schedule marks support ended 2026-11-12. **Reject for a new project** absent a documented migration/compatibility constraint. |
| PostgreSQL 19 with a managed provider that does not support it | Upstream release support does not guarantee managed-service availability. **Unsupported by that provider**; provider's supported major list must decide. |
| PyMuPDF in a network SaaS without an approved licensing decision | Upstream COPYING is AGPL-3.0 and commercial licensing is offered; **do not adopt without Legal review**. |
| In-process/background tasks as durable OCR/import dispatch; full LLM path as financial authority | Rejected by the P01 recommendation because of durability/latency and financial authority risks; not suitable without a changed and approved architecture. |

This table applies to the version metadata reviewed on the stated date. Re-check support when actual versions are pinned.

## 5. Cross-layer compatibility principles

The proposed integration boundaries are compatible in principle if these contracts remain explicit:

1. **Browser/API:** REST/JSON over HTTPS; OpenAPI is the schema source; exact monetary/quantity values remain decimal strings; auth/session and tenant authorization are server-side.
2. **API/database:** one PostgreSQL system of record; use numeric/decimal columns, transaction-bound audit append, tenant RLS plus application authorization, and a supported PostgreSQL driver.
3. **API/worker:** durable job state/outbox and managed queue; workers revalidate ownership and permissions, process idempotently and expose progress/failure through durable application state.
4. **Database/object storage:** database stores metadata/checksum/version references; objects remain private and immutable; scoped access is reauthorized.
5. **Test architecture:** HTTPX/API tests and Vitest/browser tests can exercise shared OpenAPI contracts; integration tests need an isolated supported PostgreSQL and an approved object/queue test strategy.

These are design compatibility statements from the proposed architecture, not evidence that an implementation exists.

## 6. Licensing and supply-chain checks

- Sampled npm metadata: React, Vite, `@vitejs/plugin-react`, Tailwind, Radix Dialog and React Router report MIT; TypeScript reports Apache-2.0; Playwright reports Apache-2.0.
- The `pypdf` upstream license is BSD-3-Clause. PyMuPDF upstream `COPYING` contains AGPL-3.0; require Legal's explicit path before adding it.
- Tesseract and PaddleOCR upstream LICENSE files identify Apache-2.0. Separately review Paddle model weights/data, language assets, native libraries and any downstream model/service licenses.
- These are direct-package screens only. A complete license/notice/SBOM check requires a resolved lockfile and model/assets manifest.
- No npm audit, pip audit, OS image scan or source scan was run: there is no dependency tree or code to audit. Registry publication and signed npm metadata do not establish that a package is free of vulnerabilities.

## 7. Verification status

| Validation | Result |
|---|---|
| Public package availability | Sampled latest npm/PyPI metadata endpoints returned package records for the versions listed. |
| Declared runtime/peer compatibility | Reviewed for the listed frontend candidates; Python package classifiers and runtime lifecycle were compared. |
| Full dependency resolution / clean install | **Not run** — no manifest or lockfile exists. |
| Frontend build / TypeScript check | **Not run** — no frontend source or build configuration exists. |
| Backend import/startup / tests | **Not run** — no backend source, environment or dependencies exist. |
| Database migration/integration tests | **Not run** — no database schema, driver, service or migrations exist. |
| CVE and transitive-license scans | **Not run** — no dependency resolution exists. |
| Managed-provider compatibility | **Not verified** — cloud/deployment provider and geography remain undecided. |

## 8. Sources checked 2026-12-01

- [Node.js release schedule](https://nodejs.org/en/about/previous-releases)
- [Python version status](https://devguide.python.org/versions/)
- [PostgreSQL versioning and supported releases](https://www.postgresql.org/support/versioning/)
- [React version history](https://react.dev/versions)
- [Vite guide and Node requirement](https://vite.dev/guide/)
- [Tailwind Vite integration](https://tailwindcss.com/docs/installation/using-vite)
- npm latest metadata: [React](https://registry.npmjs.org/react/latest), [Vite](https://registry.npmjs.org/vite/latest), [Vite React plugin](https://registry.npmjs.org/%40vitejs%2fplugin-react/latest), [Tailwind](https://registry.npmjs.org/tailwindcss/latest), [Tailwind Vite plugin](https://registry.npmjs.org/%40tailwindcss%2fvite/latest), [Radix Dialog](https://registry.npmjs.org/%40radix-ui%2freact-dialog/latest), [React Router](https://registry.npmjs.org/react-router/latest), [TypeScript](https://registry.npmjs.org/typescript/latest), [Testing Library](https://registry.npmjs.org/%40testing-library%2freact/latest), [Playwright](https://registry.npmjs.org/playwright/latest)
- PyPI metadata: [FastAPI](https://pypi.org/pypi/fastapi/json), [Pydantic](https://pypi.org/pypi/pydantic/json), [SQLAlchemy](https://pypi.org/pypi/sqlalchemy/json)
- Upstream licenses: [pypdf](https://raw.githubusercontent.com/py-pdf/pypdf/main/LICENSE), [PyMuPDF](https://raw.githubusercontent.com/pymupdf/PyMuPDF/main/COPYING), [Tesseract](https://raw.githubusercontent.com/tesseract-ocr/tesseract/main/LICENSE), [PaddleOCR](https://raw.githubusercontent.com/PaddlePaddle/PaddleOCR/main/LICENSE)

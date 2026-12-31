# InvoiceTruth Runtime and Version Policy

**Prompt:** P03-002 — Technology Stack Approval & Engineering Compatibility Verification  
**Assessment date:** 2026-12-01  
**Updated:** 2026-12-02  
**Status:** Foundation pins are in `.nvmrc` (Node 24.6.0), `.python-version` (Python 3.14.0), `apps/web/package-lock.json` and `backend/pyproject.toml`. Production managed-service versions remain open.

## 1. Decision status

No application runtime is installed/configured by the repository, and no Phase 01 technology decision is formally approved. The version candidates below are a dated compatibility review to inform approval. They are **not** environment pins, a lockfile, a promise of provider availability, or permission to begin coding.

Recheck upstream support and package constraints when decisions are approved and before creating manifests, images or CI.

## 2. Runtime candidate matrix

| Layer | Current upstream status at 2026-12-01 | Candidate for approval | Not approved / required follow-up |
|---|---|---|---|
| JavaScript build/runtime | Node.js v26.14.0 is listed as LTS; v24 and v22 are also LTS. v20 is EOL (2026-03-24). | **Node 26 LTS**, with exact patch pinned when the project is authorized. It meets Vite 8's declared engine and React Router 8.5.3's `>=22.22.0` requirement. | The actual project manager, patch-update policy and build image are undecided. |
| Python API/worker runtime | Python 3.14 is in bug-fix support through scheduled 2030-10; Python 3.15 is in bug-fix support through scheduled 2031-10. Python 3.13 is security-only; 3.10 is EOL (2026-10-01). | **Python 3.14.x** is the conservative candidate pending exact-version native-wheel and OCR/parser checks. Python 3.15.x is a valid alternative only after dependency/OS support tests. | Exact patch, interpreter build, package manager, base image and minimum supported Python are not approved. |
| TypeScript compiler | TypeScript 7.0.2 is available from npm. React Router's current package development metadata references TypeScript 6.0.3; Vite's React plugin metadata references 5.9.3. | Do not select solely by `latest`; validate a compiler against React types, Vite, generated API client and lint tooling first. | TypeScript 7 app compatibility is unverified. No `tsconfig` exists. |
| PostgreSQL | Community-supported majors include 19 (19.0, through 2031-11), 18 (18.7, through 2030-11), 17 (17.12, through 2029-11), and 16 (16.16, through 2028-11). PostgreSQL 15 support ends 2027-11; 14 is EOL. | **PostgreSQL 18.x** is a conservative candidate subject to managed-provider support. Evaluate 19.x only if the selected provider, extensions, ORM/driver and migrations support it. | No database vendor/region or major approved. Exact minor, extensions, RLS strategy and upgrade window must be approved and tested. |
| Browser targets | Design documents set responsive and accessibility goals, but no supported browser/version matrix is frozen. | Establish browser targets with Product/QA before cross-browser support promises. | No browser baseline can be approved from current evidence. |
| OCR/parser/native runtime | Python workers are proposed; OCR provider/model/library and local CPU/GPU target remain undecided. | Keep OCR/parser dependencies behind adapters and select only after the P00-018 corpus benchmark and OS/architecture package checks. | No Python OCR package, model, native system package or GPU runtime can be pinned now. |
| Managed service/API runtime | Queue, storage, OIDC, telemetry and cloud provider are not chosen. | Pin service API versions and SDKs only after geography/deployment/residency approval. | No cloud service version or compatibility commitment is available. |

The Python lifecycle dates are scheduled upstream dates and can change. PostgreSQL support applies to community versions; managed providers can have different availability and support windows.

## 3. Package-version availability snapshot

The following package versions were returned by official package registries on the assessment date. They document **availability only**; they are not recommended lockfile contents.

| Ecosystem | Package/version observed | Compatibility note |
|---|---|---|
| npm | React 19.3.1 | Meets React Router 8.5.3's declared React peer minimum (`>=19.2.7`). |
| npm | Vite 8.4.0 | Declared Node engine: `^20.19.0 || >=22.12.0`; use only a supported non-EOL Node LTS. |
| npm | `@vitejs/plugin-react` 6.3.0 | Declares Vite peer `^8.0.0`; Node engine matches the current Vite range. |
| npm | `tailwindcss` / `@tailwindcss/vite` 4.3.5 | Vite integration plugin declares compatibility with Vite 5.2, 6, 7 and 8; sampled Vite 8.4 is in range. |
| npm | `@radix-ui/react-dialog` 1.3.1 | Sampled peer range includes React 19. This does not certify every Radix component or composed UI. |
| npm | `react-router` 8.5.3 | Declared Node engine `>=22.22.0`; declared React/React DOM peer `>=19.2.7`. |
| npm | TypeScript 7.0.2 | Published and declares Node `>=16.20.0`; full app/toolchain support remains unverified. |
| npm | `@testing-library/react` 16.3.3 / Playwright 1.65.1 | Published; declared Node engines `>=18` and `>=20`, respectively. |
| PyPI | FastAPI, Pydantic and SQLAlchemy current metadata | Their classifiers include Python 3.14 and 3.15; this does not prove every transitive/native dependency supports those interpreters. |

The exact latest tags can change. At approval time, capture the complete dependency graph and artifact hashes in lockfiles and re-run all compatibility checks.

## 4. Version pinning and reproducibility policy to approve

When implementation is authorized, record one version source of truth for each runtime and enforce it in developer setup, CI and container builds:

1. Pin a supported Node LTS release and package manager; commit exactly one native lockfile for the frontend.
2. Pin one Python minor and exact patch/runtime image; select one Python dependency manager and commit its lockfile.
3. Pin supported PostgreSQL server major/minor in local/test/CI where possible; use immutable image digests for build artifacts and document managed-service patch policy.
4. Pin OCR binaries/models separately, including model/license/source hashes and supported CPU/GPU/OS matrix.
5. Use bounded update automation, recurring security review and documented emergency patch procedures. Do not use floating `latest` tags in CI or production.
6. Regenerate locks only through reviewed dependency updates; verify clean install, tests, build, SBOM, license and vulnerability scans.

This policy does not choose npm vs pnpm, uv vs Poetry, or a container provider. Those remain explicit decisions; no version files or locks were created during P03-002.

## 5. End-of-life and version exclusions

- Do not choose Node 20 for a new app: its official lifecycle is EOL even though Vite 8 still accepts a Node 20.19 engine range.
- Do not choose Python 3.10 or earlier for new production foundation; Python 3.10 reached EOL on 2026-10-01 and the current FastAPI package metadata starts at 3.11.
- Do not choose unreleased Python 3.16 from the development branch.
- Do not choose PostgreSQL 14 or earlier; the official support window has ended.
- Do not combine React Router 8.5.3 with Node below 22.22.0 or React/React DOM below 19.2.7.
- Do not call a package supported solely because it publishes a wheel or appears on a registry; verify security maintenance, platform support, license and upstream support policy.

## 6. Version approval checklist

- [ ] Resolve P00-018 blockers and receive explicit product/architecture approval.
- [ ] Select Node/Python/PostgreSQL version families and patch policy based on application and managed-provider support.
- [ ] Resolve package managers and lockfile formats; test reproducible clean installs.
- [ ] Confirm the entire dependency graph's peer, engine, Python, OS and native-wheel compatibility.
- [ ] Validate TypeScript, generated API client, Vite plugins, framework and component-library compatibility with an actual typecheck/build.
- [ ] Verify PostgreSQL driver, ORM/migration tool, RLS and extensions against the approved managed-server version.
- [ ] Benchmark PDF/OCR packages and model assets on supported runtime/OS/CPU/GPU combinations.
- [ ] Produce SBOM, license notices, vulnerability scan and exception records for the resolved locks.
- [ ] Record approver, date, sources, exact versions and CI evidence in this document before changing status to approved.

## 7. Sources checked 2026-12-01

- [Node.js release schedule](https://nodejs.org/en/about/previous-releases)
- [Python version lifecycle](https://devguide.python.org/versions/)
- [PostgreSQL version support](https://www.postgresql.org/support/versioning/)
- [Vite Node requirements](https://vite.dev/guide/)
- [React version history](https://react.dev/versions)
- [npm registry](https://registry.npmjs.org/) package records linked in [Technology Compatibility](./technology-compatibility.md)
- [PyPI FastAPI](https://pypi.org/pypi/fastapi/json), [Pydantic](https://pypi.org/pypi/pydantic/json), and [SQLAlchemy](https://pypi.org/pypi/sqlalchemy/json) metadata

## Related decisions

- [Technology Stack Decision](./technology-stack.md)
- [Technology Compatibility](./technology-compatibility.md)
- [Decision Gaps](./decision-gaps.md)

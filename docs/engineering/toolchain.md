# InvoiceTruth Development Toolchain

**Prompt:** P03-003 — Runtime, SDK & Development Toolchain Standardization  
**Assessment date:** 2026-12-01  
**Status:** **PROPOSED TOOLCHAIN ONLY — no version files, manifests or runtime guards created**

## 1. Approval and source-of-truth status

The repository has no signed Phase 01 stack approval or accepted runtime ADR. [P00-018](../P00-018-Risk-Feasibility-Assessment.md) states that coding and infrastructure provisioning must wait for six blocking strategic decisions and two pilot-validation gates. P03-001/P03-002 therefore classify the stack as proposed and the runtime versions as candidates.

There is a wording inconsistency in [P01-001 Final Technology Stack](../architecture/final-technology-stack.md): its status says **“Recommended for approval”**, while several rows use “Selected.” No approval artifact was found to resolve that difference. This toolchain treats those rows as proposals until the accountable approvers record a decision.

## 2. Toolchain decision register

| Tool / runtime | Proposed or candidate value | Project decision | Action required before pinning |
|---|---|---|---|
| Node.js | Node 26 LTS candidate; Node 26.14.0 observed in P03-002's dated registry/runtime check | **Undecided** | Approve Node major/minimum patch, update policy, manager and CI/runtime image; verify all framework and tooling constraints. |
| Frontend framework/tooling | React, TypeScript, Vite | **Proposed** | Approve exact package versions, resolve TypeScript version, select lint/format tooling and verify clean install/typecheck/build. |
| JavaScript package manager | npm or pnpm | **Undecided** | Select one versioned manager, lockfile, workspace policy and installation/CI commands. Do not commit both lockfiles. |
| Python | Python 3.14.x candidate | **Undecided** | Approve exact minor/patch, interpreter distribution, support floor and OS/architecture; test FastAPI, database driver, OCR and document-parser wheels. |
| Python package manager | uv or Poetry candidates; neither is approved | **Undecided** | Select one manager, lock format, build backend and installation commands after the dependency graph is approved. |
| API / worker | FastAPI / Pydantic; separate worker processes | **Proposed** | Ratify architecture, exact dependency pins, API contract and worker job interface. |
| PostgreSQL | PostgreSQL 18.x candidate; managed PostgreSQL proposed | **Undecided** | Select provider/region/major/minor, extensions, driver, supported client version, local/test setup and upgrade policy. |
| `psql` / database SDK | Not specified | **Undecided** | Establish if developers need a CLI/SDK, pin it and document client/server compatibility. No `psql` is installed on the inspected host. |
| Docker | Docker proposed for containerization | **Undecided** | Decide whether local development requires Docker, which Engine/Desktop/Compose versions, supported host OS, licensing, image policy and local service topology. |
| Cloud/service SDKs | No provider selected | **Not selected** | Wait for cloud, queue, storage, identity, OCR and telemetry decisions; then pin only required SDKs. |
| Git | Git is necessary for engineering collaboration; exact host workflow is not established | **Repository setup missing** | Establish authorized Git origin, branch/review policy and credential policy before source changes. |
| Browser tooling | Playwright proposed for tests | **Proposed** | Approve browser/version matrix and Playwright version with the frontend test strategy. |

## 3. Runtime and package-manager candidates

See the dated lifecycle evidence, compatibility constraints and exclusions in [Runtime Versions](./runtime-versions.md) and [Technology Compatibility](./technology-compatibility.md). The P03-002 compatibility check found declared metadata overlap for a possible Node 26/Vite 8/React 19/React Router 8 combination and a Python 3.14/FastAPI/Pydantic/SQLAlchemy combination. It did **not** resolve lockfiles, install packages, verify native dependencies, build an app or test a clean machine. These are compatibility candidates only.

The host currently has Node 24.6.0, npm 11.6.2, pnpm 10.19.0, Python 3.14.0, Docker 29.8.0 and Git 2.55.0.windows.4. This inspection found no `uv`, Poetry or `psql`. These observations do not make those host versions the project standard; see [Development Prerequisites](./development-prerequisites.md).

## 4. Version files and compatibility guards

No `.nvmrc`, `.node-version`, `.python-version`, `.tool-versions`, `package.json`, lockfile, `pyproject.toml`, container file or CI workflow was found. **No version-management file was created** because a candidate written into a pin file would falsely imply approval and would become an uncontrolled foundation decision.

Once approved, establish a single consistent version source across local development, CI and containers:

- Use exactly one Node version file/manager and enforce the approved runtime in the project manifest and CI.
- Use exactly one Python version file/manager and enforce the approved `requires-python` range and CI runtime.
- Pin frontend and Python dependencies in their native lockfiles; fail CI on lock drift.
- Verify PostgreSQL server and client compatibility in local/test/CI, and test migrations and tenant RLS against the selected major.
- Pin Docker base images by supported version and immutable digest; use only approved service emulators.
- Add CI guards for supported runtime versions, lockfile install, formatting/lint, typecheck, unit/API/integration tests, container build, SBOM, license and vulnerability checks.
- Re-test the full matrix on every supported operating system. Do not claim compatibility because a tool starts or package metadata allows a version.

## 5. Operating-system and hardware support

No supported developer operating system or minimum hardware/software profile is approved. The current workspace is Windows/PowerShell, but no Windows build exists. Linux containers are a Phase 01 pattern proposal; Docker Desktop, WSL2, native Linux and macOS support were not tested. OCR may add CPU/GPU, memory, disk, native-library and model-storage requirements that cannot be estimated responsibly before the OCR strategy and benchmark are approved.

Do not publish numeric minimum requirements or a support promise until the team has selected target developer OSs, local service strategy, document-processing mode and test matrix. Record the resulting minimum CPU/RAM/disk/network/browser/tool versions in [Development Prerequisites](./development-prerequisites.md).

## 6. Setup instructions and validation state

At present there are no approved installation or project startup commands. [Development Prerequisites](./development-prerequisites.md) contains a safe PowerShell host-inventory command; it does not install dependencies. Running a clean-environment setup is impossible because the approved versions, package managers, manifests and services do not exist.

| Validation requested | Actual status |
|---|---|
| Confirm current host runtime/tool versions | **Done, read-only**; versions recorded in Development Prerequisites. |
| Confirm candidate framework metadata compatibility | **Done at metadata level** in [Technology Compatibility](./technology-compatibility.md); no application build or resolution. |
| Confirm approved project runtime/package-manager versions | **Blocked** — no versions/managers are approved. |
| Confirm PostgreSQL client/server pair | **Blocked** — no provider/major/client requirements; `psql` absent on current host. |
| Confirm Docker requirement | **Blocked** — proposal only; no project container/service definitions. |
| Test installation on a clean environment | **Not run / not possible** — no approved install steps or dependency manifests. |
| Establish OS and minimum hardware support | **Blocked** — no approved platform requirements; OCR execution choice unresolved. |

## 7. Required decisions to close

1. Resolve the P00-018 blocking decisions and pilot gates; maintain the coding/provisioning hold until the source gate is satisfied.
2. Obtain an explicit stack/runtime approval and reconcile P01-001's “Selected” row wording with its “Recommended for approval” status.
3. Decide Node/Python/PostgreSQL versions and update policy; choose npm/pnpm and uv/Poetry; select the database client.
4. Decide Docker's role, supported OSs, hardware baseline, browser targets and local service/emulator needs.
5. Create version files and lockfiles only after decisions have named approvers and documented versions.
6. Validate from clean Windows and any approved Linux/macOS environments; record commands, outputs and failures before marking the setup ready.

## Related reports

- [Development Prerequisites](./development-prerequisites.md)
- [Runtime Versions](./runtime-versions.md)
- [Technology Compatibility](./technology-compatibility.md)
- [Technology Stack Decision](./technology-stack.md)
- [Decision Gaps](./decision-gaps.md)

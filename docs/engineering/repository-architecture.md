# InvoiceTruth Repository Architecture

**Prompt:** P03-004 — Monorepo vs Multi-Repository Engineering Structure  
**Assessment date:** 2026-12-01  
**Decision status:** **PENDING APPROVAL — no repository strategy or initial source tree established**

## 1. Executive result

The best-fit **provisional recommendation is a monorepo** for the web application and the modular backend (API plus independently deployed worker processes). This aligns with [ADR-P01-002](../architecture/system-architecture-decision.md), which proposes one business codebase, shared domain modules and separately deployable API/worker processes.

This is **not an approved repository decision**. ADR-P01-002 is marked “Proposed for approval”; the Phase 01 stack recommendation is “Recommended for approval,” despite using “Selected” in some rows; [P00-018](../P00-018-Risk-Feasibility-Assessment.md) still blocks coding and infrastructure provisioning pending its gates. The current workspace has only a `docs/` directory and is not a Git repository. The task's sample monorepo layout is explicitly conditional on an approved architecture decision.

Accordingly, this report evaluates the options and records a candidate layout, but **does not select a final strategy, create application directories, add configuration, initialize Git, or generate scaffolding**. The requested acceptance criteria requiring an approved structure are blocked pending approval.

## 2. Evidence and constraints

- [ADR-P01-002](../architecture/system-architecture-decision.md) proposes a modular monolith for business domains with durable asynchronous workers. API and workers are separate deployment units from the same codebase.
- The architecture decision calls for explicit module interfaces and owned invariants; modules are not separate services by default.
- The architecture analysis recommends keeping tightly coupled financial workflows and audit writes within one application/database transaction, while isolating OCR and other long-running workloads in worker processes.
- [P01-001 Final Technology Stack](../architecture/final-technology-stack.md) is headed “Recommended for approval,” although some rows say “Selected.” No approval artifact was found to resolve that wording.
- [P03-001 Decision Gaps](./decision-gaps.md) records the six P00-018 strategic blockers and pilot gates, the unapproved architecture, and absent Git governance.
- Repository inspection found only `docs/` at the workspace root; there is no `.git` directory, source tree, manifest, lockfile, CI configuration, `.gitignore` or README at root.

Treat the approved product and architecture artifacts as the source of truth once approvals are recorded. Until then, do not translate a recommendation into a committed repository structure.

## 3. Monorepo vs multi-repository

| Criterion | Monorepo | Multi-repository | InvoiceTruth assessment |
|---|---|---|---|
| Deployment independence | Separate pipelines/artifacts can deploy web, API and worker from one versioned codebase; path-aware CI avoids unrelated work. | Each repository has independent pipelines and release cadence. | API and worker need separate deployment units, but ADR-P01-002 does not require independent code ownership or repositories. |
| Shared code and contracts | One review/change can update API schema, worker envelope and generated web client together. | Contracts and shared packages need publishing, versioning, compatibility windows and coordinated upgrades. | Strong current benefit for one backend codebase and API/worker boundaries; use generated contracts rather than duplicated hand-maintained types. |
| Dependency management | Separate native lockfiles per language/app remain possible; a monorepo does not require one package manager or a root workspace. | Dependencies/locks are naturally isolated per repository; duplicated policy and upgrade work can result. | Web and Python can keep their own package managers/locks. Do not introduce a universal workspace tool unless an approved need exists. |
| CI/CD complexity | Requires path-aware jobs and cross-component contract/integration checks; one pipeline can validate coordinated changes. | Smaller per-repo pipelines but requires cross-repo contract release/version compatibility and broader coordination. | Monorepo CI is proportionate if it is limited to the approved apps and their contract dependencies. |
| Development workflow | Easier local cross-layer debugging, atomic API/worker/client changes, one issue/PR context. | Clear isolated ownership and release process; cross-layer changes require multiple PRs and releases. | The proposed small team and shared domain code favor a single repository initially. |
| Access control | Repository-level permissions generally apply across applications; path ownership/review rules add accountability but do not provide strong confidentiality boundaries. | Different repositories can enforce distinct read/write access. | No current requirement for separately restricted codebases is documented. If one emerges, security/access-control needs can outweigh monorepo convenience. |
| Operations and governance | One repository policy, contributor model and dependency-update process; multiple deployment units remain explicit. | Multiple repository settings, secrets, branch rules, dependency policies and automation to maintain. | Repository governance is currently absent; either choice needs an authorized Git host and rules. |
| Future extraction | Modules can be split later after stable boundaries and evidence; extraction requires history/CI migration. | Easier to isolate independently owned services from the start, but creates overhead before autonomy is needed. | Keep future service extraction contingent on measured scaling, ownership, compliance or release needs in ADR-P01-002. |

### Provisional recommendation

If ADR-P01-002 and the foundation gates are approved, start with **one monorepo** containing the web app, the backend codebase, API/worker entry points and only the contracts/testing/infrastructure needed for the approved release. Keep deployables independently buildable/deployable where architecture requires it; repository consolidation does not mean a single runtime or release artifact.

Choose multi-repository only if named ownership, access-control, compliance, independent release or organizational boundaries require it. A preference for separate deployment alone is not sufficient justification: deployment units can be distinct within a monorepo.

## 4. Candidate minimal layout (not created)

The following is a discussion artifact to ratify, **not an approved or existing directory tree**. It intentionally avoids generic `shared-types`, `validation` and `config` packages until concrete consumers and stable contracts justify them.

```text
invoicetruth/
├── apps/
│   └── web/                     # React client, only if the frontend stack is approved
├── backend/
│   ├── src/                     # Shared modular business application
│   ├── api/                     # API process entry point
│   └── workers/
│       └── document/            # Initial document/OCR worker process only if approved
├── contracts/
│   ├── openapi/                 # Generated/published API contract artifacts
│   └── jobs/                    # Versioned async envelope schemas, if needed
├── tests/
│   └── integration/             # Cross-boundary integration tests
├── docs/
├── infrastructure/              # Only approved IaC/deployment assets
└── .github/                      # Only after repository host and CI policy approval
```

### Layout safeguards

- `backend/src` represents one modular business codebase. The API and worker entry points call its public application interfaces; do not copy domain logic into separate app trees.
- Create only the initially justified document worker. Add matching/import/export worker pools only when approved workload boundaries require them.
- `contracts/openapi` and `contracts/jobs` are candidate locations, not instructions to check in duplicate generated outputs. Ratify whether generated clients are committed or built in CI.
- Do not add shared `config`, generic validation, UI component, database, or infrastructure packages preemptively.
- Keep independent package manifests/lockfiles only where separate language/toolchains require them. A root `package.json` or monorepo orchestrator is not implied by choosing a monorepo.
- Add `infrastructure/` and `.github/` configuration only after deployment, provider, Git host and CI permissions are approved.

## 5. Module boundaries and code ownership

The candidate boundaries follow ADR-P01-002 and remain logical modules, not separate repositories or services:

1. Tenant and authorization.
2. Intake and immutable evidence.
3. Classification and extraction.
4. Master entities and aliases.
5. Reconciliation and allocations.
6. Discrepancy and approval workflow.
7. Audit and export.
8. External integration adapters.

Each module should own its invariants and write paths. Other modules use explicit public application interfaces rather than internal tables or private functions. Keep coupled financial state and its audit event transactional; long-running extraction/import/export is dispatched through a durable asynchronous boundary. These boundaries should be ratified with the architecture ADR before they become enforced directories or dependency rules.

### Ownership conventions to adopt after the Git organization is established

- Assign a named engineering owner for the repository and a named owner for each approved module; no team names or reviewers are invented by this report.
- Require review from the relevant module owner for changes to its invariants, schema or public interface.
- Require Architecture review for module-boundary changes, API/job contract changes and repository-wide dependency policy.
- Require Security review for identity, authorization, tenant isolation, secrets, file handling and sensitive telemetry changes.
- Require Data/Database ownership review for migrations, tenant RLS, audit behavior and financial numeric semantics.
- Add path-based `CODEOWNERS`, branch protection and required checks only after owners, Git host and permissions have been approved.
- Keep architecture decisions and significant cross-cutting changes documented; use accepted ADRs rather than informal folder conventions as the source of truth.

## 6. Shared contract placement and compatibility

**Provisional source of truth:** the backend API owns its OpenAPI schema. The web client should consume a generated TypeScript client/types artifact from that schema; do not hand-maintain matching frontend interfaces as a second contract. Generation, artifact location and CI enforcement require approval.

For asynchronous boundaries, the backend owns versioned job/event envelope schemas. Messages should carry stable identifiers, schema version, tenant reference and correlation metadata, not raw files or unnecessary PII. API and worker consumers must preserve the backward-compatibility and idempotency behavior described in ADR-P01-002.

Database migrations and persisted domain models belong to the backend codebase; the web application must not become a second source for persistence or authorization rules. A general cross-language “shared types” package is unnecessary unless a specific stable contract cannot be generated from OpenAPI or the job schemas.

## 7. Decision and establishment gates

Before selecting the repository strategy or creating the proposed layout:

1. Close the P00-018 blockers and pilot-validation gates recorded in [Decision Gaps](./decision-gaps.md).
2. Obtain explicit acceptance of ADR-P01-002 and reconcile its status with the P01-001 “Selected” wording.
3. Confirm whether any application requires a separate access-control boundary, team ownership, compliance regime or independent release that justifies multi-repository.
4. Approve Git hosting, authorized origin, repository administration, branch/review policy and contributors.
5. Approve the candidate top-level layout, language/package-manager boundaries, contract generation policy and module owners.
6. After approval, create only the necessary directories/configuration, then validate structure, clean builds, contract generation, test selection and path-filtered CI.

## 8. Verification and acceptance status

| Check | Result |
|---|---|
| Existing repository inspected | **Yes** — workspace root contains `docs/` only; no `.git` root. |
| Architecture approval status checked | **Yes** — ADR-P01-002 is “Proposed for approval”; P00-018 gate remains conditional. |
| Monorepo/multi-repository trade-offs evaluated | **Yes** — see comparison table. |
| Provisional module boundaries/shared-contract location documented | **Yes**, explicitly conditional on approval. |
| Final repository strategy approved | **No** — approval evidence absent. |
| Initial application directory structure created | **No** — would imply an unapproved architecture and violate the prompt's conditional layout rule. |
| Git/repository configuration or scaffolding created | **No** — repository governance and foundation gate unresolved. |
| Builds/tests run | **Not applicable** — documentation-only assessment; no application or config was created. |

The acceptance criteria “repository structure reflects approved architecture” and “shared code has a clear location” are **pending ratification**. This report provides a minimal candidate and contract boundary but does not misrepresent them as approved or implemented.

## Related reports

- [System Architecture Decision](../architecture/system-architecture-decision.md)
- [Architecture Style Analysis](../architecture/architecture-style-analysis.md)
- [Final Technology Stack Recommendation](../architecture/final-technology-stack.md)
- [Foundation Readiness](./foundation-readiness.md)
- [Decision Gaps](./decision-gaps.md)
- [Technology Stack Decision](./technology-stack.md)
- [Toolchain](./toolchain.md)

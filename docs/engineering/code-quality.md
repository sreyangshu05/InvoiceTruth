# InvoiceTruth Code Quality & Dependency Management

**Prompt:** P03-018 — Code Quality, Static Analysis & Dependency Management  
**Assessment date:** 2026-12-01  
**Status:** **Proposed controls — no application or quality tooling configured**

## 1. Decision and implementation status

There is no approved project stack, runtime, package manager, dependency graph, source application, test suite, or CI pipeline. [P00-018](../P00-018-Risk-Feasibility-Assessment.md) remains **CONDITIONAL GO** and prohibits coding/provisioning pending `D-01`, `D-02`, `D-04`, `D-05`, `D-07`, and `D-16`, plus its OCR benchmark and customer validation gates.

The Phase 01 stack recommends React/TypeScript/Vite, Python/FastAPI, pytest/Vitest/Playwright, Docker and GitHub Actions. These remain proposals. No ESLint, Prettier, TypeScript, Python linter/type checker, dependency auditor, lockfile, pre-commit config, quality script or CI workflow was added. This document proposes controls and candidates for approval; it does not claim that quality checks are enforceable or passing.

Repository inspection found no app manifests, lockfiles, quality configuration, test configuration or CI directory/workflow. Without a dependency manifest and lock, vulnerability, maintenance, license, transitive dependency and integrity status **cannot be assessed**. No vulnerable/unmaintained dependency finding is asserted.

## 2. Tool selection and enforcement candidates

Select tools only after runtime/package-manager approval, then pin them in the appropriate project toolchain and lockfile. The candidates below are not dependencies:

| Area | Candidate controls | Approval/validation required |
|---|---|---|
| TypeScript static checking | `tsc --noEmit` with strict compiler options | Approve TypeScript version and config; run against the actual generated API client and frontend. |
| TypeScript linting/formatting | ESLint and Prettier, with one formatter authority | Approve plugin/rule set and versions; ensure lint and formatter do not conflict; add clean-check scripts. |
| Python linting/formatting | Ruff is a possible combined linter/formatter; use a single explicit Python type checker such as mypy or Pyright only if approved | Approve interpreter/package manager, rules, type-check scope and compatibility with FastAPI/ORM/provider SDKs. |
| Dependency audit | Package-manager-native audit plus a selected SCA/advisory source; Python audit tooling such as `pip-audit` is a candidate | Approve data/source policy, severity thresholds, exception owner/expiry, private package handling and CI behavior. |
| Source/security analysis | Secret scanning and a selected SAST/code-analysis tool (for example, GitHub-native scanning if the repository host is approved) | Approve repository host/permissions, language coverage, false-positive workflow and data-processing terms. |
| License/provenance | Lockfile-based license inventory, provenance/integrity verification, and SBOM artifact | Approve accepted-license policy, model/native asset coverage and distribution obligations. |
| Unused dependencies | A package-specific dependency analyzer only where supported and reliable | Run against real import/build graphs; avoid false removal of plugin, dynamic or generated dependencies. |
| Pre-commit | Local hooks may run formatting/lint/secret checks as a convenience | CI remains authoritative; hooks must be pinned/reproducible, fast and documented, not a bypass for required CI. |

Do not install these tools globally as a substitute for project-pinned versions. Do not select multiple overlapping tools that produce conflicting fixes or duplicate audit findings without a clear owner.

## 3. Repeatable local and CI checks

After approval, expose consistent top-level commands, wired to the approved workspace/package managers:

1. **Format check:** Verify formatting without editing files.
2. **Lint:** Run frontend/backend lint rules, including accessibility/security rules where applicable.
3. **Type check:** Run TypeScript and backend type checks against the locked toolchain.
4. **Static analysis:** Run approved SAST, secret, configuration and architecture-boundary checks.
5. **Dependency audit:** Check direct/transitive locked dependencies, advisories, licenses and allowed provenance.
6. **Lock enforcement:** Install strictly from committed lockfiles (no lock regeneration), verify lockfile/manifests are in sync, and fail on unreviewed drift.
7. **Tests/build:** Run the configured unit, API/contract, database/tenant, worker and browser suites, then production build.
8. **Report:** Publish machine-readable results with tool versions, counts, severity, exit codes and reviewed exceptions.

For frontend, a single package manager/lockfile must cover ESLint, Prettier, TypeScript, test tools and application dependencies. For Python, one approved package manager and its native lock must capture runtime and development tools. Do not commit competing lockfiles or rely on mutable “latest” dependencies. Exact commands (for example, `npm ci`, Python lock sync, or `pre-commit run --all-files`) are illustrative until the project manager is selected.

CI is the required enforcement boundary. Local hooks may provide faster feedback but cannot be the only control because they can be skipped or unavailable.

## 4. Dependency policy and audit workflow

For every future dependency change:

- Require an explicit purpose, owning application/module, maintainer/support status, license, data/network behavior and alternatives in the change review.
- Pin reproducible versions through the approved lockfile. Review both manifest and lockfile changes, including transitive additions, native binaries, browser/model assets and post-install scripts.
- Prefer actively maintained packages with compatible supported-runtime releases. Check release/advisory history and upstream support policy at adoption and during scheduled updates.
- Run advisory, license, secret, provenance/integrity and vulnerability scans against the resolved dependency tree. An audit must identify the exact package/version/path and advisory/source; registry availability alone is not a security assessment.
- Prioritize remediation by exploitability, reachability, severity, exposure and available fixes. Do not automatically upgrade across breaking majors without compatibility tests and owner review.
- Block new critical/high findings by default once thresholds are approved. Exceptions require a named owner, reason, compensating controls, expiry date and tracked remediation; never silently suppress or accept indefinite risk.
- Generate an SBOM for releasable artifacts after the format/tool is approved. Include relevant native libraries, OCR engines/models, language packs and browser/runtime assets, not only top-level package metadata.
- Re-audit on dependency changes and on a scheduled cadence defined by Security; process newly disclosed advisories promptly.

No vulnerabilities, stale packages, malicious packages or license violations have been assessed in this repository because there is no dependency tree. This is a known inventory gap, not evidence of a clean bill of health.

## 5. Lockfiles and unexpected-change controls

- Commit exactly one authoritative lockfile per approved package manager/workspace.
- CI performs a clean locked install and rejects manifest/lock divergence or a lockfile mutation during install.
- Dependency update PRs are isolated, include a lockfile diff, release/advisory/license notes and relevant tests, and cannot conceal unrelated application changes.
- Protect dependency configuration and CI workflows with code review by the package/runtime owner and Security for high-risk changes.
- Avoid version ranges for tools where the ecosystem supports a reliable lock. Pin container base images and external tools by approved version/digest once containerization is authorized.
- Record approved registries, integrity behavior, private package scopes and proxy settings; never put registry credentials in committed configuration or logs.

There are no current lockfiles to enforce and no registries/package manager have been selected.

## 6. Static analysis and insecure-configuration controls

When the corresponding code/configuration exists, quality gates should detect:

- Unsafe/unchecked boundary casts, disabled type checking, permissive deserialization, unknown fields silently accepted, and serialization of ORM/internal objects.
- SQL/query injection patterns, unscoped tenant lookups, authorization bypass, unsafe file parsing, path traversal, insecure URL handling, unsafe redirects, and missing tenant/RLS checks.
- Secret literals, committed environment files, credentials in command lines/CI outputs, sensitive logging, raw request/queue/provider payload logs, and unredacted exception capture.
- Weak crypto/TLS configuration, public object/database exposure, overly broad container permissions, privileged images, mutable image tags, unsafe CI permissions and unpinned actions.
- Unsupported/EOL runtimes and dependencies with known advisories, invalid licenses or missing provenance.

Static analyzers produce signals, not proof. Critical security/tenant/financial issues require review and targeted tests. No scanner output exists; none of these patterns has been audited in application code because no application code is present.

## 7. Coding and review conventions

Apply the proposed [Frontend Standards](./frontend-standards.md), [Backend Standards](./backend-standards.md), and [Shared Contracts](./shared-contracts.md) only after their source stack/contracts are approved.

Every code review should check:

- Scope and traceability to an approved requirement/decision; no silently changed architecture.
- Clear ownership/module boundaries, dependency direction, error behavior and maintainability.
- Correctness of tenant authorization, field masking, concurrency, retries/idempotency and audit transaction boundaries where relevant.
- Exact-decimal/currency/date behavior; no binary floating point for authoritative financial calculations.
- Validation at untrusted boundaries, safe logs/errors and no secrets/customer data in source, tests, fixtures, telemetry or screenshots.
- Tests that fail before the fix/change and verify the actual behavior; test results and exit code.
- Formatting, lint, type, static-analysis, dependency/license/SBOM, locked build and any justified exception.
- Security/privacy/Legal/Data/Finance owner review for the change areas they govern.

Do not approve based only on generated files, a successful format command, code coverage, or an audit tool that found no database to inspect. Required reviewer roles, branch protection, CODEOWNERS and CI status checks must be configured only after repository ownership/hosting is approved.

## 8. Proposed quality gate order

Once tools and CI are authorized, run checks in an efficient, fail-fast sequence:

1. Verify runtime and lockfile; clean install.
2. Secret/config scan and dependency/license audit.
3. Formatting check and lint.
4. Type check and static analysis.
5. Unit/API/contract/database/worker/browser tests as defined by [Testing Strategy](./testing-strategy.md).
6. Production build and container scan/build if approved.
7. Publish test/security/SBOM artifacts and require review of all exceptions.

Use the same pinned scripts locally and in CI. A failing command is a failing gate; do not report partial pass counts as green.

## 9. Current validation status

| Requirement | Actual status |
|---|---|
| Linter/formatter/type checker configured | **No** — no source, approved toolchain or package manifests. |
| Static analysis/security scan configured | **No** — no CI or analyzable application code. |
| Dependency vulnerabilities/unmaintained packages identified | **Not assessable** — no manifests or lockfiles; no clean scan can be claimed. |
| Lockfile enforcement | **Not configured** — no package manager or lockfile. |
| Unused dependency detection | **Not applicable yet** — no dependency graph. |
| Pre-commit/quality scripts | **Not configured** — no approved tools or source tree. |
| Quality checks executed | **Not run** — no project commands exist. |

The acceptance criterion “repeatable quality checks developers can execute locally and through CI” is **not met**. The requested quality configuration, dependency audit scripts and CI enforcement must wait for the governance gate and stack approval.

## 10. Required next actions

1. Close the P00-018 strategic decisions and OCR/customer validation gates.
2. Approve frontend/backend runtimes, package managers, directory/workspace structure and dependency update policy.
3. Approve exact lint/format/type/security/license/audit tools, rules and exception owners.
4. Create manifests and lockfiles only for real applications; use those locked dependency graphs for audit.
5. Add local scripts and CI quality gates, then validate them on a clean environment with at least one intentional negative case per control.
6. Establish branch protection/review ownership and report actual tool versions, findings, test counts and exit codes.

## Related documents

- [Technology Stack Decision](./technology-stack.md)
- [Toolchain](./toolchain.md)
- [Frontend Standards](./frontend-standards.md)
- [Backend Standards](./backend-standards.md)
- [Shared Contracts](./shared-contracts.md)
- [Testing Strategy](./testing-strategy.md)
- [Technology Compatibility](./technology-compatibility.md)
- [Git Workflow](./git-workflow.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)

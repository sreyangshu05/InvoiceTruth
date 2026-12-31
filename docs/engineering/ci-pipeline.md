# InvoiceTruth CI Pipeline

**Prompt:** P03-022 - Continuous Integration & Automated Verification Pipeline
**Assessment date:** 2026-12-01
**Status:** **Proposed pipeline design - no CI workflow or hosted checks configured**

## 1. Repository and decision status

The local workspace is a Git repository on branch `main`, with no commit and no configured remote. Its working tree contains untracked documentation and root contributor/ignore files. There is no `.github` directory, CI workflow, application source, package/dependency manifest, lockfile, test runner, build command or deployment target.

The Phase 01 stack recommends Docker and GitHub Actions, but the stack/toolchain documents explicitly mark these as proposals, not approved project decisions. P00-018 still prohibits coding and provisioning pending its six strategic decisions (`D-01`, `D-02`, `D-04`, `D-05`, `D-07`, `D-16`) and two pilot validation gates. Therefore:

- **CI platform:** not selected. GitHub Actions is a candidate only; the repository has no remote/hosting configuration to confirm its platform.
- **Workflow configuration:** not created. A workflow with guessed runtimes, package managers or placeholder commands would not provide real verification and would imply unapproved decisions.
- **Branch protection:** not configured. There is no hosted repository or status-check source.
- **Secrets/environments:** no CI or production secrets exist; none are to be created by this task.

This document defines the proposed behavior and gates for implementation after approval; it does not claim that pull requests can currently be checked automatically.

## 2. Intended pull-request pipeline

After the platform, runtime, package managers and project commands are approved, CI should run for pull requests to the protected default branch and for changes to that branch. The workflow should be deterministic, least-privilege, fail on every mandatory gate failure, and report exact commands, tool versions, exit codes, test counts and security findings.

### Proposed job order

1. **Checkout and verify toolchain:** Check out the exact candidate revision, use project-pinned runtimes and package managers, and fail if required version/lock files are absent or inconsistent.
2. **Locked dependency install:** Perform a clean installation strictly from committed lockfiles; do not rewrite manifests or locks. Cache package-manager download artifacts only, keyed by OS/runtime/package-manager/lockfile hash. Do not treat cached build output as authoritative or pass untrusted pull-request cache contents into a privileged release job.
3. **Security and dependency checks:** Run approved secret scanning, dependency advisory/license/provenance checks, and source/configuration scanning. Report tool versions and findings. An unreviewed critical/high finding fails its approved gate; exceptions require a named owner, rationale, compensating control, expiry and approval.
4. **Static quality checks:** Run formatting verification, linters and type checks for every approved application/module. Use pinned project scripts rather than unversioned global tools.
5. **Automated tests:** Run unit and API/contract tests plus approved database, tenant-isolation, worker and browser suites. Start only isolated synthetic test dependencies; do not connect to production data/services. Preserve exit codes and pass/fail/skip counts.
6. **Production build verification:** Build each approved deployable artifact from the tested revision. Do not deploy from pull requests. Container/image checks run only after containerization and registry policies are approved.
7. **Evidence and required status:** Publish sanitized test/audit/build summaries and non-secret artifacts. Each mandatory job is a required branch status check; any failure, cancellation, missing report or skipped required job leaves the pull request unmergeable.

The exact commands, runtime matrix, job boundaries and caching implementation must come from the approved manifests and toolchain. This document intentionally does not invent `npm ci`, Python lock-sync, `pytest`, build scripts or secret-scanning commands as if they were configured.

## 3. Pull-request and workflow security

- Use the platform's untrusted pull-request event model with read-only repository permissions by default. Grant narrowly scoped write permissions only to a job that demonstrably needs them.
- Never expose production secrets, deployment credentials, privileged cloud identities, write-capable tokens or production data to fork/untrusted pull-request code.
- Do not use a privileged pull-request-target workflow to check out and execute untrusted pull-request code. Separate any approved metadata-only automation from code execution.
- Do not deploy, publish packages, mutate infrastructure or access production environments from ordinary pull-request checks.
- Use synthetic fixtures and isolated test services. Any integration sandbox credential must be explicitly approved, scoped, masked, and unavailable to fork/untrusted PRs; no sandbox has been selected yet.
- If GitHub Actions is later approved, pin third-party actions to immutable commit SHAs, review their source/permissions, update them through reviewed changes and avoid broad reusable-workflow permissions.
- Do not interpolate untrusted PR titles, branch names, commit messages, issue text or user-controlled values into shell commands or executable workflow expressions without safe quoting/validation.
- Do not print environment variables, secrets, request payloads, database contents or unredacted scanner/test output. Sanitize generated reports and uploaded artifacts.
- Keep test, audit and build jobs independent of production secrets. Use separate protected deployment environments and workload identity only after deployment and identity approval.

## 4. Branch protection and review recommendations

Once an authorized Git host and remote are configured, protect `main` and make reviewed pull requests the normal merge path. Recommended settings:

- Require all mandatory CI status checks to pass before merge; do not permit skipped or stale required checks to count as successful.
- Require at least one independent approval, with additional owner/security review for changes to authentication, authorization, tenant isolation, secrets, data handling, CI/deployment or production infrastructure. Final reviewer count and CODEOWNERS must be approved by repository owners.
- Dismiss stale approvals when a new commit changes the reviewed diff; require review conversations to be resolved.
- Block force-push and branch deletion on the protected branch; restrict direct pushes and administrative bypass to named, audited emergency roles.
- Require the PR to be up to date with the protected branch when necessary for the required check result to remain valid.
- Define merge strategy, signed-commit policy, CODEOWNERS and bypass procedure through repository governance rather than assume organization settings.

These are recommendations, not active protections. No hosted repository, maintainers, CODEOWNERS or review permissions are configured.

## 5. Environment-specific verification

| Environment | Proposed use | Required safeguards |
|---|---|---|
| Pull request | Locked install, static checks, tests, audit and build | Read-only/no production secrets; synthetic data; isolated services; no deploy/publish. |
| Main branch CI | Repeat required checks on the reviewed merge commit | Still no production secrets for ordinary validation; artifact provenance tied to exact revision. |
| Deployment/release environment | Separate approval-gated publishing/deployment only after deployment decisions | Protected environment, least-privilege workload identity, explicit reviewers, audit trail and rollback plan. Not part of this CI task. |

Database, queue, storage, identity and external provider checks must use approved disposable services, local emulators or test doubles as specified in the testing strategy. Do not connect test jobs to production systems. Report unsupported integration tiers as blocked/unverified rather than silently skipping them.

## 6. Failure behavior and intentional-failure checks

For each configured mandatory check, validate both:

- **Passing scenario:** a representative clean revision completes the job and publishes the expected summary/status.
- **Failing scenario:** a controlled temporary test change causes the relevant check to fail non-zero and prevents the required PR check from passing. Examples include an intentionally failing test, formatting violation, lockfile drift or synthetic secret sentinel. Never commit or merge the intentionally failing change.

Also test that a fork/untrusted PR receives no production secret, cannot write repository contents or deploy, and cannot poison a cache consumed by a privileged release job. Retain the sanitized workflow run URL/log evidence and remove all temporary test changes before merge.

No positive/negative pipeline execution is possible now: no workflow exists, no remote is configured, and no application check commands or test cases are present.

## 7. Current implementation and validation status

| Requirement | Actual status |
|---|---|
| Local Git configuration inspected | **Done:** local repository, branch `main`, no commit and no remote. |
| CI platform approval | **Blocked:** GitHub Actions is proposed, not approved; hosting is unknown. |
| Workflow/dependency caching/lint/type/test/build/audit | **Not configured:** no workflow, manifests, locks, scripts, source, tests or build outputs. |
| PR verification and secret isolation | **Documented as requirements; not technically enforced.** |
| Branch protection | **Not configured:** no hosted repository or status checks. |
| Run pipeline against repository | **Not possible:** no configured pipeline or executable project checks. |
| Intentional failure scenarios | **Not run:** no workflow/gates exist to exercise. |

The acceptance criterion "Pull requests can be checked automatically before changes are merged" is **not met**. This document is a proposal and implementation handoff only; it does not claim a green pipeline.

## 8. Required decisions and next actions

1. Close the P00-018 strategic decisions and pilot validation gates.
2. Approve the project stack, runtimes, package managers, manifests, lockfiles, scripts and CI platform/hosting.
3. Establish an authorized remote, repository administrators, maintainers, code owners and branch/review policy.
4. Implement a PR-only verification workflow with least-privilege permissions, locked installs, approved checks, isolated synthetic test dependencies and no production credentials.
5. Run clean and intentional-failure scenarios, confirm required statuses block merge, inspect fork permissions/caches, and retain actual results.
6. Add deployment/release workflows only after deployment, region, identity and secret-provider approvals; keep them separate from untrusted PR verification.

## Related documents

- [Technology Stack Recommendation](../architecture/final-technology-stack.md)
- [Toolchain](./toolchain.md)
- [Code Quality](./code-quality.md)
- [Testing Strategy](./testing-strategy.md)
- [Repository Architecture](./repository-architecture.md)
- [Foundation Readiness](./foundation-readiness.md)
- [Contributing Guide](../../CONTRIBUTING.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)

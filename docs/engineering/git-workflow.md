# InvoiceTruth Git Workflow

**Prompt:** P03-005 — Git Repository Initialization & Version Control Strategy  
**Assessment date:** 2026-12-01  
**Status:** Local workflow established; remote-host controls remain unconfigured

## 1. Repository inspection and initialization

Before this task, the workspace was not a Git repository and had no `.git` directory or existing commit history. The root contained only `docs/`. No history was available to preserve. A local Git repository was initialized on `main`; no remote, commit, credential, hosted repository or GitHub/GitLab settings were created.

The Phase 01 architecture remains proposed and P00-018 still blocks application coding/provisioning. This Git initialization establishes source-control metadata and contribution rules only; it does not authorize application scaffolding or cloud provisioning.

## 2. Branch strategy

Use a lightweight, mainline-based strategy:

| Branch | Purpose | Rule |
|---|---|---|
| `main` | Default integration and release branch | Keep releasable; use reviewed pull requests once a remote host is configured. |
| `feature/<ticket>-<short-name>` | User-facing or engineering capability | Short-lived; branch from and merge back to `main`. |
| `fix/<ticket>-<short-name>` | Non-urgent defect correction | Short-lived; branch from and merge back to `main`. |
| `hotfix/<ticket>-<short-name>` | Urgent production correction | Branch from the affected release tag or `main` per the approved incident/release policy; review, test, merge and tag, then ensure `main` contains the fix. |
| `docs/<ticket>-<short-name>` | Documentation-only change | Short-lived; use the same review expectations as other changes. |
| `chore/<ticket>-<short-name>` | Maintenance/tooling change | Short-lived; disclose dependency/security and workflow impact. |

Do not create a permanent `develop` branch: there is no approved staged-release requirement, and it would add branch synchronization without demonstrated benefit. Do not create `release/*` branches by default; introduce them only if a future supported-version or release-freeze policy requires them.

`main` was selected as the local initial branch for this repository. A hosted repository must separately set its default branch to `main` and enforce branch protection; that cannot be configured until a host and authorized remote are chosen.

## 3. Commits

Use Conventional Commit subjects:

```text
type(scope): imperative summary
```

Allowed types: `feat`, `fix`, `docs`, `refactor`, `test`, `build`, `ci`, `chore`, `perf`, `revert`. Keep the subject concise and imperative. Add a body for motivation, relevant design trade-offs or migration notes. Use `BREAKING CHANGE:` in the footer when a public contract or user-visible compatibility break is intentional and approved.

Examples:

```text
docs(engineering): add repository workflow
feat(documents): persist upload metadata
fix(reconciliation): preserve decimal precision
```

No commit has been made as part of this task.

## 4. Pull-request requirements

Once an authorized remote exists:

1. Use a pull request for all changes; do not push directly to `main`.
2. Require at least one independent reviewer and relevant module/security/data-owner review for sensitive changes. Exact reviewer identities and thresholds need organizational approval.
3. Require CI checks for formatting, lint, type checks, tests, dependency/security scans and build artifacts as the codebase is established.
4. Require passing checks, resolved review discussions and updated documentation before merge.
5. Use squash or rebase merge consistently; choose the hosted merge mode when branch policy is approved.
6. Require signed commits only if organizational policy and key management support it; no signing requirement is currently approved.

These are documented requirements, not active hosted controls. There is no remote or CI workflow today.

## 5. Attributes and line endings

The root `.gitattributes` normalizes text to LF and marks common binary/document formats as binary. Windows `.bat` and `.cmd` files use CRLF. This reduces platform-dependent diffs while retaining binary handling for PDFs, spreadsheets, images, archives and fonts.

To inspect effective attributes:

```powershell
git check-attr text eol -- CONTRIBUTING.md docs/engineering/git-workflow.md
git check-attr text eol -- .gitattributes
```

Do not override attributes casually with per-user `core.autocrlf` assumptions. If a future tool requires different line endings, set the exception explicitly in `.gitattributes`.

## 6. Ignored files and secret handling

The root `.gitignore` excludes common:

- `.env` variants (while allowing `.env.example` templates), local credential/secret files, private keys and keystores.
- Local database files, backups, uploaded/local data and Terraform state/variable files.
- Node/Python dependencies, virtual environments, caches, coverage/build/test output and logs.
- Personal IDE and operating-system files.

Lockfiles are deliberately **not ignored**; when approved manifests exist, their lockfiles must be committed for reproducible builds. Ignore patterns do not replace secret scanning or review. Never commit production credentials, API keys, database passwords, access tokens, private certificates or real financial documents.

Verify patterns without creating sample secret files:

```powershell
git check-ignore --no-index -v -- .env .env.local secrets/api-key.txt server.key node_modules/pkg/index.js
git check-ignore --no-index -q -- .env.example
if ($LASTEXITCODE -eq 1) { 'Template is not ignored' } else { 'Unexpected ignore result' }
```

The second command is expected to return status 1 because `.env.example` is an allowed template. Keep examples synthetic and secret-free.

## 7. Release tags and hotfixes

- After a release process is approved, create annotated semantic-version tags: `vMAJOR.MINOR.PATCH`.
- Tag reviewed commits reachable from `main`; include release notes and migration/compatibility details.
- Use pre-release identifiers (for example `v1.0.0-rc.1`) only under an approved release plan.
- Do not move or reuse published tags. Correct a release by publishing a new version.
- A hotfix must be narrowly scoped, reviewed, tested, tagged through the same controlled path and merged back into `main`. Branch from an older supported release only if a support policy defines that branch.

There are no release tags, release automation, environments or support windows yet; these are conventions for future approval.

## 8. Contribution and ownership

[CONTRIBUTING.md](../../CONTRIBUTING.md) contains the contributor-facing checklist. Once owners and a hosting platform are established:

- Add `CODEOWNERS` for approved modules and cross-cutting/security-sensitive paths.
- Configure protected `main`, required reviews, required CI, stale-approval dismissal and restrictions on force-push/deletion.
- Establish team membership, repository administrator ownership, issue/PR templates and secret-scanning policy.
- Store tokens and credentials in the host's approved secret store with least privilege; do not place them in Git configuration or tracked files.

Do not invent team names, approvers, hosted settings or a production access model before the organization selects them.

## 9. Validation and limitations

| Validation | Result |
|---|---|
| Existing Git history checked | No Git repository/history existed before initialization. |
| Local initialization | Completed on branch `main`; repository is local-only and has no commit or remote. |
| Sensitive/generated ignore patterns | Verified using `git check-ignore --no-index`; `.env.example` remains trackable. |
| Line-ending attributes | Verified using `git check-attr`; text is LF-normalized and binary patterns are marked. |
| Hosted default branch/protection | Not configured; no remote host exists. |
| CI, pull-request workflow, CODEOWNERS | Not active; no team ownership or CI system exists. |
| Release tags/hotfix execution | Not exercised; no release or application exists. |

The repository is usable locally for source-control operations and documentation changes. The hosted pull-request and release process becomes enforceable only after an authorized remote, owners and CI controls are configured.

## Related documents

- [Contribution Guidelines](../../CONTRIBUTING.md)
- [Repository Architecture](./repository-architecture.md)
- [Foundation Readiness](./foundation-readiness.md)
- [Decision Gaps](./decision-gaps.md)

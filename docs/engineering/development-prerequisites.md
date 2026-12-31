# InvoiceTruth Development Prerequisites

**Prompt:** P03-003 — Runtime, SDK & Development Toolchain Standardization  
**Assessment date:** 2026-12-01  
**Status:** **NOT READY — no project toolchain is approved or installable reproducibly**

## 1. Decision

There is no approved, pinned InvoiceTruth developer toolchain yet. The Phase 01 stack is labelled “Recommended for approval,” and P00-018 still blocks foundation coding and infrastructure provisioning until its listed decision and pilot gates are closed. P03-002 records the candidate versions and their metadata-level compatibility; it does not approve or pin them.

Consequently, a clean-environment installation cannot yet be specified or validated without inventing decisions. This document records what is known, what is unresolved, and safe host-inspection commands. It is **not** an instruction to install runtimes, dependencies, Docker services or database clients.

## 2. Current repository requirements

The repository is documentation-only. It has no application source, package manifests, lockfiles, runtime-version files, database schema/client configuration, Docker/Compose files, CI runtime checks or executable setup scripts.

| Requirement area | Current approved requirement | Status |
|---|---|---|
| Node.js | None | React/TypeScript/Vite is proposed. P03-002 lists Node 26 LTS as a candidate, but no exact runtime is approved. |
| Python | None | Python/FastAPI is proposed. P03-002 lists Python 3.14.x as a candidate, pending native OCR/parser compatibility checks. |
| JavaScript package manager | None | npm and pnpm are both present on the inspected host; neither is selected for the project. |
| Python package manager | None | uv, Poetry or another manager is not selected. |
| Database/server/client | None | Managed PostgreSQL is proposed. Major, provider, client version and local/test strategy remain undecided. |
| Container tooling | None | Docker is a Phase 01 pattern proposal. Host vs CI use, Desktop/Engine/Compose version, local-service requirements and license review are not settled. |
| Cloud/service SDKs | None | Queue, object storage, identity, OCR, telemetry and cloud provider are not selected; do not install provider SDKs. |
| Git/repository host | None | Git is installed on the current host, but the project folder is not a Git repository; authorized remote and repository governance are unresolved. |
| Supported operating systems | None | The current workspace is on Windows. That fact is not a Windows support commitment; Linux/macOS/WSL2 support has not been validated. |
| Minimum developer hardware | None | No approved CPU, RAM, disk, GPU or network baseline is documented. OCR/local-service requirements depend on the unresolved processing and deployment choices. |
| Browsers | None | Design goals exist, but supported browser names and versions are not frozen. |

## 3. Inspected host (not a project standard)

The following read-only version check was performed on the current Windows host on 2026-12-01. It describes this machine only; it does not establish support or a team-wide baseline.

| Tool | Host result | Project interpretation |
|---|---|---|
| Windows | Microsoft Windows NT 10.0.26300.0 | Current host only; OS support remains undecided. |
| Node.js | v24.6.0 | Not the P03-002 Node 26 candidate pin. It satisfies the sampled Vite/React Router declared engine ranges, but does not establish project compatibility. |
| npm | 11.6.2 | Installed with Node; project package manager is undecided. |
| pnpm | 10.19.0 | Installed; project package manager is undecided. |
| Python / Python launcher | 3.14.0 | Matches the proposed Python 3.14 family only; exact version and package compatibility are not approved. |
| uv / Poetry | Not found | Neither is required or selected. |
| Docker | 29.8.0 | Installed; no InvoiceTruth container definition exists and project usage is not approved. |
| PostgreSQL client (`psql`) | Not found | No client requirement/version has been approved. |
| Git | 2.55.0.windows.4 | Available locally; repository has no Git metadata. |

## 4. Safe host-inspection commands

These PowerShell commands only report local versions. They do not install or configure software and are **not** InvoiceTruth setup commands:

```powershell
$tools = 'node', 'npm', 'pnpm', 'python', 'py', 'uv', 'poetry', 'docker', 'psql', 'git'
foreach ($name in $tools) {
    $command = Get-Command $name -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        Write-Output "$name : not found"
    } else {
        try {
            $version = & $name --version 2>&1 | Select-Object -First 1
            Write-Output "$name : $version"
        } catch {
            Write-Output "$name : available; version check failed"
        }
    }
}
```

Do not run `npm install`, `pnpm install`, `pip install`, `uv sync`, `poetry install`, Docker Compose or a database setup command for this repository: there are no approved manifests/configuration files, and the prerequisite approval gate is unresolved.

## 5. Clean-environment setup status

No clean-environment setup sequence can be provided as a working procedure until the following are approved:

1. Close the P00-018 blockers recorded in [Decision Gaps](./decision-gaps.md), including the exact Phase 00 decision and pilot evidence.
2. Record the approved stack, versions and owner in [Technology Stack Decision](./technology-stack.md); resolve the wording conflict in the Phase 01 recommendation noted in [Toolchain](./toolchain.md).
3. Choose Windows/macOS/Linux/WSL2 support, shell, local-vs-containerized services and minimum hardware.
4. Choose frontend and Python package managers, exact versions and lockfile formats.
5. Choose the PostgreSQL provider/major and client version, Docker requirement, service emulators and cloud SDKs.
6. Publish exact install commands and version checks, then run them in a clean supported environment (including documented OS variants).

After approval, this document should provide the tested install order, official download/install sources, exact commands, expected version output, first-run command, secret/configuration instructions, troubleshooting and a clean-environment CI validation. Until then, the acceptance criterion “a new developer can install the required toolchain without guessing” is **blocked**, not met.

## Related decisions

- [Toolchain](./toolchain.md)
- [Runtime Versions](./runtime-versions.md)
- [Technology Compatibility](./technology-compatibility.md)
- [Technology Stack Decision](./technology-stack.md)
- [Foundation Readiness](./foundation-readiness.md)
- [Decision Gaps](./decision-gaps.md)

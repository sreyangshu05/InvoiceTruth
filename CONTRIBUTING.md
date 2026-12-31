# Contributing to InvoiceTruth

## Before contributing

1. Read the relevant product, architecture, design and engineering documents. Do not silently override an approved decision.
2. Keep Phase 03 work limited to foundation behavior. Do not add invoice, OCR, matching or payment business modules here.
3. Never commit secrets, production credentials, customer documents or real financial data.

## Branches and commits

- Default branch: `main`
- Short-lived branches: `feature/<ticket>-<short-name>`, `fix/<ticket>-<short-name>`, `hotfix/<ticket>-<short-name>`, `docs/<ticket>-<short-name>`, `chore/<ticket>-<short-name>`
- Conventional Commits: `type(scope): imperative summary`

Do not add a permanent `develop` branch unless a later delivery process requires it.

## Pull requests

Every pull request should:

- Explain the problem, scope and behavior change
- Identify affected modules, contracts, migrations and security implications
- Include tests and the commands that were run
- Confirm that no secrets or generated local artifacts are included

CI must pass lint, typecheck, tests and production builds before merge.

## Local checks

See [Getting started](docs/engineering/getting-started.md) and [Code quality](docs/engineering/code-quality.md).

# Phase 03 Validation Evidence — 2026-12-28

**Current decision: BLOCKED.** This page is the authoritative Phase 03 status for this checkout as of 2026-12-28. Older Phase 03 tables are historical snapshots and are superseded here.

**Scope:** local Windows workspace. No Microsoft Defender setting, exclusion, or policy was changed. No paid account, cloud credential, or external provider account was created. The development database was queried read-only for its version and migration head; no migration was applied. The foundation round-trip test wrote one synthetic ping job to the isolated `invoicetruth_test` database and completed it.

## Verified in this checkout

| Check | Result | Evidence |
|---|---|---|
| PostgreSQL | **PASS, local** | PostgreSQL `17.6` is reachable; database `invoicetruth` reports Alembic revision `0047 (head)`. |
| API liveness and readiness | **PASS, local smoke** | Started the API from the current checkout; `GET /healthz` and `GET /readyz` each returned HTTP 200. The temporary API process was stopped after the check. |
| Foundation worker | **PASS, targeted** | `tests/test_foundation_job.py`: `1 passed`; the isolated `foundation.ping` job completed with the expected result. |
| TruthOCR | **PASS, local providers** | Deterministic pipeline, provider-safety, and real local Tesseract tests: `13 passed, 2 warnings`. The tests cover synthetic image and PDF OCR plus rule-based classification/extraction. |
| Windows malware scanner | **PASS, local Defender** | `.env` selects `enabled=true` and `provider=windows_defender`. The configured adapter scanned harmless synthetic bytes and the configured Tesseract executable; both returned `clean`. The service and signature checks remain in the adapter. No exclusions or remediation-policy changes were made. |
| Document storage/scanner tests | **PASS WITH SKIPS** | Targeted scanner, malware, storage, and Tesseract tests: `14 passed, 3 skipped, 2 warnings`. |
| Relevant backend style checks | **PASS, targeted only** | Ruff check and Ruff format check pass for the malware adapter and its scanner/storage/Tesseract tests, including the TruthOCR provider-safety test. |
| Frontend | **PASS, local** | ESLint: zero errors and warnings; TypeScript: pass; Prettier check: pass; Vitest: `29 passed`; Vite production build: pass. The generated JavaScript bundle is about 971 kB and Vite reports its 500 kB chunk-size advisory. |

The local Tesseract executable reports version `5.5.3.20260724`. Its installer SHA-256, `BEE9E3434BD94FD65387D9BE28CD467A41F61B1275383B55B0F59A1331270AE4`, matches the value in the [Microsoft WinGet package manifest](https://github.com/microsoft/winget-pkgs/blob/master/manifests/t/tesseract-ocr/tesseract/5.5.3/tesseract-ocr.tesseract.installer.yaml). Windows Authenticode reports a certificate-validity warning for the installer, so the installer was not run. The already-extracted executable was scanned by Defender before its version check and OCR tests.

## Open acceptance gates

| Gate | Current result | What remains |
|---|---|---|
| Full backend Ruff | **PASS** | `ruff check --no-cache src tests`: all checks pass with zero findings. |
| Full backend format | **PASS** | `ruff format --check --no-cache src tests`: all 460 backend Python files are formatted. |
| Full backend suite | **NOT RE-RUN** | The historical `301 passed, 30 skipped` result is not current evidence. Targeted tests listed above pass. |
| Docker infrastructure runtime | **BLOCKED** | Docker Desktop is installed. A start attempt reported “Starting Docker Desktop”, but the Linux Engine named pipe did not appear and `docker info` could not connect. PostgreSQL being installed separately does not prove the Compose runtime. |
| MinIO/object storage runtime | **BLOCKED** | The app currently uses its local filesystem adapter. No MinIO process or listener was available on ports 9000/9001. The shell could not reach the official binary download endpoint, so no server binary was fetched or run. |
| ClamAV signatures | **NOT REQUIRED FOR THIS WINDOWS CONFIG; OTHER HOSTS UNVERIFIED** | Windows uploads use the Defender adapter and passed a live clean scan. ClamAV and its signatures were not installed. Linux/container deployment still needs a configured scanner and current signatures or a separately verified equivalent. |
| Cloud OCR | **NOT CONFIGURED** | The no-cost local PDF-text, rule-based, and Tesseract pipeline passes. No cloud OCR account or credential was supplied, and no cloud provider was contacted. Cloud-provider execution therefore remains unverified. |
| Browser OIDC | **HISTORICAL EVIDENCE ONLY** | The prior report records a complete local flow. Keycloak was not listening on port 8081 during this validation, so the flow was not exercised again against a live provider. |
| Clean isolated dependency install and advisory scans | **INSTALL PASS; PYTHON ADVISORY OPEN** | A clean web `npm ci` installed 314 packages; a fresh Python environment installed `requirements.lock` and `pip check` found no broken requirements. `npm audit --audit-level=high` found 0 vulnerabilities. `pip-audit` found one advisory for Pillow `13.0.0`, `GHSA-rr9w-vmjp-9cg9`. The Pillow project advisory now marks `13.1.0` as patched, but the current [PyPI release page](https://pypi.org/project/Pillow/) still lists `13.0.0`, so the fixed version is not installable from the configured index. The application source has no `ImageMath` calls, which are required to trigger this specific divide/modulo crash. Keep the dependency advisory open until the fixed package is installable and the audit passes. [Advisory database](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9), [project advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9). |
| Git and hosted CI | **BLOCKED BY REPOSITORY STATE** | This checkout has no `HEAD` commit or Git remote; `git status --short` shows 592 staged entries and 166 untracked entries. No hosted workflow can be triggered from this state. |

## Work completed during this validation

- Fixed the TruthOCR provider-safety test so it supplies isolated synthetic settings after disabling `.env`; the pipeline and provider-safety set now passes.
- Fixed the frontend’s current lint errors and three stale/failing tests, and formatted the frontend with its repository Prettier command. The frontend quality commands now pass.
- Fixed repository-wide backend Ruff findings, removed shadowed duplicate definitions, and formatted the full backend tree. The zero-finding lint check and 460-file format check pass.
- Completed clean isolated frontend and Python dependency installs. The frontend advisory scan is clean; the Python scan has one open Pillow advisory whose fixed `13.1.0` release is not yet available from the current package index.
- Verified the configured Windows Defender adapter against harmless local data and the extracted local OCR executable without weakening Defender.
- Verified the local database revision and API readiness without applying migrations or changing database records.

## Cost and security boundary

The working local OCR route and Windows Defender route require no paid cloud service. A cloud OCR sandbox or [MinIO AIStor free license](https://docs.min.io/aistor/installation/windows/install/) would still require external account/license setup and credentials; neither is needed to run the local deterministic OCR path. The community MinIO runtime remains unavailable here because Docker Engine did not start and the network download was denied. No Defender bypass, exclusion, or security-policy change was attempted.

Phase 03 remains **BLOCKED** by the open Pillow advisory, Docker/MinIO runtime evidence, cloud OCR configuration, and Git/hosted CI evidence. Repository-wide backend lint/format and clean dependency installation now pass. The local Windows Defender scanner and local TruthOCR path are usable and have current passing evidence.

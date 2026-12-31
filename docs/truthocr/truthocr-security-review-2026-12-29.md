# TruthOCR Security Review & Production Assessment — 2026-12-29

**Status:** **LOCAL CONTROLS VERIFIED / PRODUCTION PROVISIONING PENDING**  
**Scope:** TruthOCR pipeline, provider adapters, worker dispatch, downstream outbox contracts, PostgreSQL RLS, and approved `ap-south-1` production architecture ([owner-decisions-2026-12-29.md](../engineering/owner-decisions-2026-12-29.md)).

**Superseded for current implementation (2026-12-31):** Cloud OCR and S3
provisioning below are no longer required. The active setup is local/self-hosted
per [Owner Decision Record §5](../engineering/owner-decisions-2026-12-29.md#5-owner-directive--strict-free-and-open-source-local-baseline-2026-12-31).

## 1. Verified Security Controls

| Control Area | Verification Evidence | Status |
|---|---|---|
| **Least-privilege DB role** | Live PostgreSQL `17.6` role `invoicetruth` reports `rolsuper=False`, `rolbypassrls=False`, `rolcreaterole=False`, `rolcreatedb=False`. | **PASS (local)** |
| **Forced RLS & missing-context fail-closed** | `relrowsecurity=True` and `relforcerowsecurity=True` verified on `documents`, `document_versions`, `document_duplicate_reviews`, `document_audit_events`, and `ocr_jobs`. Queries with no tenant context return `0` rows on `documents`, `ocr_jobs`, and `document_audit_events`. | **PASS (local)** |
| **Append-only audit trail** | `trg_document_audit_append_only` and `it_document_audit_events_phase04_append_only` verified live in `information_schema.triggers` on `document_audit_events`. | **PASS (local)** |
| **Malware-scan fail-closed gate** | Only `security_scan_status == "clean"` and non-deleted documents pass `handle_truthocr_job` and `EligibilityService`. | **PASS** |
| **Integrity on retrieval** | `SecureDocumentRetriever` validates SHA-256 checksum on every retrieved document before preprocessing/OCR. | **PASS** |
| **No implicit mock fallback** | Unconfigured `Settings` yield zero providers (`test_truthocr_provider_safety.py`). Mock providers cannot be registered via environment config. | **PASS** |
| **Downstream event tenant isolation** | `truthocr/integration/events.py` enforces contract allowlist, writes durable `jobs` + `outbox_messages` rows atomically, sets transaction-local tenant context, and rejects cross-tenant `Document` mismatches (`test_truthocr_downstream_and_eval.py`). | **PASS** |
| **Data residency alignment (D-07)** | Approved production AWS S3, PostgreSQL, backups, queues, logs, and AWS Textract are pinned to **`ap-south-1` (Mumbai, India)**. | **APPROVED** |
| **Retention & legal hold (D-10)** | 8-year financial/audit retention, 30-day soft-delete recovery window, strict legal-hold precedence; auto-purge remains disabled pending staging verification. | **APPROVED** |
| **Prompt-injection guard** | `PromptInjectionGuard` tested for basic instruction-override detection (`test_truthocr_e2e.py`). | **PASS (baseline)** |
| **OIDC session & CSRF controls** | Login → browser-binding cookie → callback → replay rejection → unverified-email rejection → org switch → CSRF-protected logout verified (`test_auth_oidc_flow.py`). | **PASS (unit/integration)** |

## 2. Residual Findings & Pre-Production Conditions

| Severity | Finding | Required Action Before Production GA |
|---|---|---|
| **Medium** | **Pillow `13.0.0` advisory (`GHSA-rr9w-vmjp-9cg9`)** | Upgrade to patched release (`13.1.0+`) once available on configured PyPI index and re-run `pip-audit`. Current app code does not call `ImageMath`. |
| **Medium** | **Cloud OCR / S3 / ClamAV production provisioning** | Provision AWS S3 (`ap-south-1`, SSE-KMS, versioning, Block Public Access), IAM least-privilege roles, DPA, AWS Textract (`ap-south-1`), and containerized ClamAV (`≤ 48h` signatures). |
| **Medium** | **Malware-signature (EICAR) detection proof** | Execute an authorized EICAR test against the Linux/container ClamAV runtime before accepting external customer uploads. |
| **Low** | **Synthetic-only corpus evaluation** | Tier 1 deterministic evaluation (`test_synthetic_labeled_corpus_evaluation`) achieved `5/5` classification and `14/14` field exact match on synthetic PDFs only. Run an approved real labeled corpus benchmark before publishing customer accuracy, latency, cost, or SLO claims. |
| **Low** | **Hosted CI & Git remote** | Configure authorized Git remote and run automated backend/frontend/security CI gates remotely. |
| **Low** | **Production DB role & load validation** | Re-run tenant A/B + revoked-membership RLS checks against the deployed staging/production PostgreSQL instance under concurrent worker load. |

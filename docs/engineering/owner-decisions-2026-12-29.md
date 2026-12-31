# Owner Decision Record — 2026-12-29 (free/local baseline superseded below)

**Status:** **APPROVED BY OWNER DIRECTIVE**  
**Effective date:** 2026-12-29  
**Approver:** Project Owner (explicit written directive in session)  
**Scope:** Closes the four open Phase 06 / Phase 01 decision items: **D-07** (data residency/region), **D-10** (retention/legal-hold/purge policy), **DocumentHub UX sign-off**, and **production storage / malware scanner / cloud OCR vendor selection**.

**Supersession:** The project owner later directed a strict no-cost/open-source baseline on 2026-12-31. Cloud region and vendor selections below are superseded for the current implementation by the local-only baseline in Section 5. Retention and UX decisions are unchanged.

> **Boundary note:** This record closes **product, architecture, and vendor selection decisions**. It does **not** claim that cloud accounts, IAM credentials, production buckets, legal/DPA executions, malware-signature tests, or hosted CI pipelines have already been provisioned or verified at runtime.

---

## 1. D-07 — Data Residency & Region

| Attribute | Approved Decision |
|---|---|
| **Primary production region** | **`ap-south-1` (Mumbai, India)** |
| **In-region scope** | Transactional PostgreSQL, private object storage, automated backups, queues, logs, OCR processing, and audit trails. |
| **Cross-region rule** | No cross-region replication outside India without explicit enterprise tenant opt-in and documented legal basis. |
| **Local/dev exception** | `127.0.0.1` PostgreSQL and `.local-data/objects` are permitted solely for synthetic, non-customer development/testing data. |

---

## 2. D-10 — Document Retention, Legal-Hold & Permanent Purge Policy

| Rule | Approved Policy |
|---|---|
| **Financial & tax evidence retention** | **8 years** from fiscal year end for invoices, credit/debit notes, purchase orders, delivery evidence, payment confirmations, and bank statements (configurable upward per tenant). |
| **Append-only audit trail retention** | **8 years minimum** (matching financial evidence; never shortened by soft-delete or document purge). |
| **Soft-delete recovery window** | **30 calendar days** in *Recently deleted* before a record is eligible for purge consideration. |
| **Legal-hold precedence** | An active legal hold blocks **all** automatic and manual permanent purge across the document, all immutable versions, extracted artifacts, and audit history. Releasing a hold requires privileged authorization, a mandatory reason code, and an immutable audit event. |
| **Permanent purge guardrails** | Automatic background purge remains **disabled** until staging verification confirms (a) retention period elapsed, (b) no active legal hold, (c) soft-deleted ≥ 30 days, (d) atomic object-byte + metadata deletion, (e) orphan-object reconciliation, and (f) retention of an immutable `document.purged` tombstone audit event. |

---

## 3. DocumentHub UX Sign-Off

| Attribute | Approved Decision |
|---|---|
| **Decision** | **APPROVED WITH CONDITIONS** (Owner UX Sign-Off, 2026-12-29) |
| **Approved v1 surface** | Document library/list, server-side filename search and filters, pagination, bounded multi-file upload queue with progress/cancel/retry, detail view, controlled category edit, browser preview and clean-gated original/version downloads, immutable version history, checksum duplicate review (`keep distinct` / `confirm & archive`), archive/restore, reversible soft-delete *Recently deleted*, and CSRF-protected bulk archive/restore. |
| **Governing accessibility target** | **WCAG 2.1 AA** for v1 launch (WCAG 2.2 AA enhancements tracked post-launch). |
| **Conditions before external GA** | Rendered screen-reader testing, mobile viewport verification, and automated accessibility conformance tooling remain mandatory pre-GA verification steps. |

---

## 4. Previous production storage, malware scanner & cloud OCR selections

| Capability | Approved Production Selection | Local / Dev Parity |
|---|---|---|
| **Object storage** | **AWS S3** (`ap-south-1`, private buckets, Block Public Access, SSE-KMS encryption, versioning enabled) via `object_storage_backend="s3"` | MinIO (Docker/container parity) or `LocalFilesystemStorageAdapter` (unit/local dev only) |
| **Malware scanner** | **ClamAV** (containerized, fail-closed, ≤ 48h signature freshness gate) for Linux/container hosts | Windows Defender (`-DisableRemediation`, fail-closed) on Windows dev hosts only |
| **OCR & extraction (tiered, in-region)** | **Tier 1:** `PDFTextProvider` (`pypdfium2`) + `RuleBasedClassificationProvider` / `RuleBasedExtractionProvider` (embedded-text PDFs)<br>**Tier 2:** `TesseractOCRProvider` (`eng`, local bounded fallback)<br>**Tier 3 (cloud primary):** **AWS Textract (`ap-south-1`)** behind the existing `aws_textract` adapter | Tiers 1 & 2 run locally with zero cloud credentials or external egress |

### Provisioning actions

The AWS account, S3 bucket, KMS keys, and Textract quotas listed here are no
longer part of the current setup. The local baseline below requires none of
them.

## 5. Owner directive — strict free and open-source local baseline (2026-12-31)

| Capability | Current implementation choice |
|---|---|
| Runtime | Run API, worker, and web app on owner-controlled hardware; no hosted instance is assumed. |
| Database and queue | Self-hosted PostgreSQL; jobs remain in PostgreSQL. |
| Document storage | Local filesystem; no S3 bucket or paid object-storage account. |
| OCR | Embedded-PDF text and rule-based extraction; optional locally installed Tesseract for scanned pages. Cloud OCR is disabled. |
| Malware scan | Optional local ClamAV or Windows Defender; no hosted scanner. |
| Email and identity | SMTP and hosted OIDC remain unset. Local account verification links and local app sessions work without provider accounts; Keycloak is optional and self-hostable. |
| Banking/accounting/payments | Provider integrations remain disabled by default. Test sandboxes may be used only for development; no live connector is required for the local baseline. |

This is a local/self-hosted baseline, not a claim of free, durable public cloud
hosting. Local disk and backups are the owner's responsibility.

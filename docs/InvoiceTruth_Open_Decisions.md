# InvoiceTruth — Open Decisions, Conflicts & Unresolved Questions

**Document ID:** PRD-OPEN-001  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** ACTION REQUIRED — Must Be Resolved Prior to Phase 01 Architecture  
**Parent Document:** [InvoiceTruth_PRD_v1.0.md](./InvoiceTruth_PRD_v1.0.md)

---

> [!CAUTION]
> **No Silent Assumptions.**  
> Per Phase 00 governance rules, unresolved strategic decisions, conflicting market/operational findings, and unvalidated assumptions are **preserved explicitly** here rather than silently converted into locked engineering requirements.

---

## Table of Contents

1. [Architecture-Blocking Decisions (Resolve Before Phase 01)](#1-architecture-blocking-decisions-resolve-before-phase-01)
2. [Product & Commercial Decisions](#2-product--commercial-decisions)
3. [Unresolved Research Conflicts & Strategic Tensions](#3-unresolved-research-conflicts--strategic-tensions)
4. [Consolidated Open Questions Register](#4-consolidated-open-questions-register)
5. [Unvalidated Critical Assumptions (Requiring Pilot Discovery)](#5-unvalidated-critical-assumptions-requiring-pilot-discovery)

---

## 1. Architecture-Blocking Decisions (Resolve Before Phase 01)

| Decision ID | Decision | Options Under Consideration | Architectural & Cost Impact | Source Ref | Recommended Owner |
|---|---|---|---|---|---|
| **D-01** | **Target Geography for V1 Launch** | **(a)** India-first (GSTIN, INR, UPI/UTR, Tally/Zoho)<br>**(b)** US/UK-first (Sales Tax/VAT, USD/GBP, ACH/QBO/Xero)<br>**(c)** Dual-region English-first | Determines tax schema, UPI/ACH parsers, currency formatting, data residency (`D-07`), and pricing (`D-03`). | `P00-001`, `P00-004` | Product / Business |
| **D-02** | **Deployment Model** | **(a)** Multi-tenant Cloud SaaS<br>**(b)** On-premises / Local-hosted<br>**(c)** Hybrid (Cloud + Local Tally Bridge) | Drives infra topology, Tally desktop sync strategy (`P00-005` `CMP-10`), ops overhead, and DR/RTO. | `P00-001`, `P00-013` | Engineering / Product |
| **D-04** | **Beachhead Industry Prioritization (V1)** | **(a)** Wholesale & Distribution + Multi-Supplier Retail (Recommended in `P00-014`)<br>**(b)** Construction & Trades<br>**(c)** Professional Services | Locks V1 matching mode (3-way GRN vs. 2-way), tolerance defaults, and pilot onboarding templates. | `P00-001`, `P00-004`, `P00-014` | Product / Business |
| **D-05** | **OCR / Document Extraction Strategy** | **(a)** Managed Cloud OCR + Vision-LLM hybrid (tiered routing)<br>**(b)** Single Cloud Document AI (Textract / Azure DI / Google DocAI)<br>**(c)** Self-hosted open-source OCR + LLM | Directly governs `NFR-PRF-03` (`≤15s` latency), `NFR-CST-01` (unit cost per doc), and data privacy (`D-07`). | `P00-001`, `P00-013` | Engineering |
| **D-07** | **Data Residency & Sovereignty** | **(a)** India-pinned cloud region (DPDP Act)<br>**(b)** US/EU regional pinning<br>**(c)** Single default region for V1 | Affects cloud region selection, backup replication (`NFR-BKP-01`), and third-party OCR API data-processing regions. | `P00-001`, `P00-013` | Legal / Engineering |
| **D-16** | **API-First vs. UI-First Architecture** | **(a)** API-first platform + modular web UI<br>**(b)** UI-first monolith with internal endpoints | Determines Phase 01 service boundaries, mobile readiness, and V2 public API readiness (`NFR-IOP-01`). | `P00-001`, `P00-015` | Engineering |

---

## 2. Product & Commercial Decisions

| Decision ID | Decision | Options Under Consideration | Impact | Source Ref |
|---|---|---|---|---|
| **D-03** | **Pricing & Packaging Model** | **(a)** Tiered by monthly document volume (e.g., 250 / 1,000 docs, like Dext)<br>**(b)** Flat per-organization<br>**(c)** Freemium + paid tiers<br>**(d)** CA Practice wholesale bundle | Revenue model, feature gating, and OCR cost ceiling (`NFR-CST-01`). | `P00-001`, `P00-004` |
| **D-06** | **Accounting Software Sync Depth (V1.5)** | **(a)** Read-only import (POs, Contacts, Payments)<br>**(b)** Bi-directional write-back (push verified bills/status) | Integration complexity, conflict resolution, and liability boundaries. *(V1 MVP uses CSV/PDF fallback per `P00-014`).* | `P00-001`, `P00-014` |
| **D-08** | **Matching Confidence Display Model** | **(a)** Binary Match / Review<br>**(b)** Probabilistic percentage (`0–100%`)<br>**(c)** 3-tier traffic light (`Auto / Confirm / Manual`) | User trust (`T-02`) and review queue throughput (`FR-INT-02`). | `P00-001`, `P00-003` |
| **D-09** | **Default Auto-Reconciliation Threshold** | `≥95%` confidence vs. `100%` human confirmation (`Full Review`) on Day 1 | Automation ROI vs. early user trust in financial accuracy. | `P00-001`, `P00-003` |
| **D-10** | **Document Retention Policy** | Statutory 7–8 years default vs. tier-based retention + Archive-only downgrade (`J-20`) | Object storage cost (`NFR-BKP-01`) and audit compliance. | `P00-001`, `P00-011` |
| **D-11** | **Multi-Entity Workspace Isolation (V1 vs. V1.5)** | Strictly 1 entity per account in V1 vs. lightweight CA switcher in V1 | Delays/accelerates CA channel adoption (`PER-07`). | `P00-001`, `P00-014` |
| **D-12** | **Offline Capability** | Online-only web app (V1) vs. offline-queued mobile PWA capture (`J-06`) | Needed if warehouse/construction sites lack reliable Wi-Fi (`A-11`). | `P00-001`, `P00-009` |
| **D-13** | **External Supplier/Customer Access** | Zero-account email/PDF only (V1) vs. magic-link upload/dispute view (V2/V3) | Security scoping and viral B2B adoption. | `P00-001`, `P00-009` |
| **D-14** | **Notification Channels** | Email + In-app only (V1) vs. WhatsApp Business API / SMS alerts | Per-message cost vs. high open rates in India SMBs. | `P00-001` |
| **D-15** | **Historical Data Migration at Onboarding** | Current-month forward only (V1) vs. bulk 12-month historical backfill | Ingestion burst capacity (`NFR-SCL-01`) and onboarding UX. | `P00-001` |

---

## 3. Unresolved Research Conflicts & Strategic Tensions

These conflicts emerged across `P00-001`–`P00-015` and are **explicitly preserved** for leadership resolution:

| Conflict / Tension ID | Conflicting Findings / Forces | Source Evidence | Current Mitigating Stance (Provisional) |
|---|---|---|---|
| **T-01: Simplicity vs. Multi-Industry Depth** | Brief requires multi-industry support (`P00-001`), while SMBs reject complex configuration (`P00-004` §5.2, `P00-010` `PER-01`). | `P00-001`, `P00-004` | V1 ships **one** clean Wholesale/Retail AP preset (`P00-014`); other industries wait for V2. |
| **T-02: AI Automation vs. Bookkeeper Trust** | Automation promises "minutes instead of days," yet accountants/owners distrust black-box AI (`P00-010` `PER-07`) and cultural "Munshi" inertia persists (`P00-004` §5.2). | `P00-004`, `P00-010` | Progressive trust (`BR-06`): side-by-side bounding-box preview + confidence scores + human confirmation. |
| **T-03: Evidence Immutability vs. Error Correction** | Original documents must be tamper-evident evidence (`FR-DOC-06`), yet OCR errors and manual typos require frequent edits (`J-09`). | `P00-001`, `P00-003` | Immutable raw blob (`SHA-256`) + append-only extraction versions (`v1, v2...`). |
| **T-04: India Volume/GST Tailwinds vs. Low ARPU** | India has 1.51Cr+ GSTINs and acute 3-way/WhatsApp pain, but pricing is `₹749–₹1,499/mo` (`~$9–$18/mo`) vs. `$30–$50/mo` in US/UK (`P00-004`). | `P00-004` | Requires strict per-doc OCR unit cost cap (`NFR-CST-01`) and CA multi-client channel economics. |
| **T-05: Multi-Channel Convenience vs. Input Quality** | Warehouse/store staff rely on WhatsApp photos (`P00-006` `ALT-11`), which produce blurry/handwritten inputs that degrade OCR accuracy. | `P00-002`, `P00-006` | Accept user-uploaded photos + always preserve raw photo as evidence even if quantity must be keyed manually (`J-11`). |
| **T-06: Tally Desktop Dominance vs. Cloud SaaS** | Indian SMEs overwhelmingly run local on-premise TallyPrime (`P00-005` `CMP-10`), resisting cloud-only lock-in. | `P00-004`, `P00-005` | V1 uses universal CSV/PDF import/export; V1.5 adds local Tally XML/Bridge connector. |
| **T-07: Single-Transaction vs. Many-to-Many Reality** | Initial assumption `A-12` (1 doc = 1 transaction) conflicts with `P00-002` §5 (blanket POs, consolidated invoices, 1-to-N payments). | `P00-001`, `P00-002` | Core data model (`DATA`) must support **M:N** document-to-chain relationships from Day 1, even if V1 UI starts with 1:1 defaults. |

---

## 4. Consolidated Open Questions Register

| Question ID | Open Question | Relates To | Needed For |
|---|---|---|---|
| **OQ-01** | Which exact accounting integration (`TallyPrime`, `Zoho Books`, `QuickBooks Online`, `Xero`) should be built first in V1.5? | `D-01`, `D-06` | Phase 01 Integration Design |
| **OQ-02** | Which bank CSV/OFX/PDF formats represent 80% of the initial beachhead geography's banks? | `FR-FIN-04` | Bank Parser Corpus |
| **OQ-03** | Should auto-matching thresholds (`D-09`) be global per org or configurable per supplier? | `FR-INT-02` | Rule Engine Schema |
| **OQ-04** | Is full-text OCR indexing inside original PDFs required for search (`FR-DOC-08`), or only extracted fields? | `NFR-PRF-02` | Search Infrastructure |
| **OQ-05** | What is the validated median and p95 monthly document volume per pilot SMB? | `NFR-SCL-01`, `NFR-CST-01` | Infra Sizing & Pricing |
| **OQ-06** | Will V1 pilot users accept CSV/PDF PO upload without live accounting sync, or is Tally/Zoho sync a hard V1 blocker? | `P00-014` §4 | MVP Scope Lock |
| **OQ-07** | What is the minimum viable handwriting accuracy required on physical delivery challans before users abandon capture? | `FR-DOC-04`, `FR-DLV-01` | OCR/VLM Benchmark (`D-05`) |
| **OQ-08** | Are external CAs willing to champion InvoiceTruth to clients if V1 lacks the Multi-Entity Practice Switcher (`FR-ORG-03`)? | `PER-07`, `P00-014` | Go-to-Market Validation |

---

## 5. Unvalidated Critical Assumptions (Requiring Pilot Discovery)

> None of the assumptions below have been validated with live customer interviews yet.

1. **`A-01` / `A-08`:** Primary users (Owner/Bookkeeper) will adopt InvoiceTruth *alongside* their existing accounting software rather than expecting a full replacement.
2. **`A-02`:** Typical V1 SMB volume sits below `500` reconcilable transactions/month (at `₹499–₹1,999/mo` or `$19–$49/mo`).
3. **`A-03`:** User-initiated forwarding/upload (without unsupervised WhatsApp/bank scraping) is low-friction enough for daily habit formation.
4. **`A-06`:** Beachhead SMBs can export machine-readable bank CSV/OFX statements for V1 (avoiding PDF bank statement OCR in MVP).
5. **`A-14`:** Users will trust progressive AI confidence scoring after inspecting side-by-side bounding-box evidence during initial weeks.

---

*End of Document `InvoiceTruth_Open_Decisions.md`*


---

## 6. Owner Resolution Addendum (2026-12-29)

**Superseded for implementation on 2026-12-31:** The owner's later strict
free/open-source directive replaces the cloud region, S3, and cloud OCR choices
below with the local baseline in [Owner Decision Record §5](./engineering/owner-decisions-2026-12-29.md#5-owner-directive--strict-free-and-open-source-local-baseline-2026-12-31).

The following decisions are now **APPROVED** by explicit owner directive — see [owner-decisions-2026-12-29.md](./engineering/owner-decisions-2026-12-29.md):

- **D-05 (OCR / extraction strategy):** Tiered in-region pipeline — `PDFTextProvider` (`pypdfium2`) + rule-based (Tier 1), local `TesseractOCRProvider` (Tier 2), and **AWS Textract (`ap-south-1`)** as Tier 3 cloud primary behind the existing adapter.
- **D-07 (Data residency & region):** **`ap-south-1` (Mumbai, India)** primary production region for PostgreSQL, object storage, backups, queues, logs, and OCR processing.
- **D-10 (Document retention & legal hold):** **8-year** financial and append-only audit retention, **30-day** soft-delete recovery window, strict legal-hold precedence; automatic permanent purge remains disabled pending staging purge/orphan-reconciliation verification.
- **DocumentHub UX & Vendors:** DocumentHub v1 UX **approved with conditions** (**WCAG 2.1 AA** baseline, pre-GA a11y checks required); **AWS S3 (`ap-south-1`)** selected for production object storage; **ClamAV** (Linux/container, fail-closed, ≤ 48h signatures) selected for production malware scanning.

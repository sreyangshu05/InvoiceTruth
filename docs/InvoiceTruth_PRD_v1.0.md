# InvoiceTruth — Product Requirements Document (PRD v1.0)

**Document ID:** PRD-IT-001  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** CONSOLIDATED PHASE 00 BASELINE — Pending Decision Sign-Off (`InvoiceTruth_Open_Decisions.md`)  
**Classification:** Internal — Product, Engineering & Architecture  

---

> [!IMPORTANT]
> **Governance & Epistemic Rules.**  
> This PRD consolidates all 15 Phase 00 discovery deliverables (`P00-001` through `P00-015`).  
> - **No invented validation:** Market and operational assumptions not yet tested with live users remain explicitly tagged `[ASSUMPTION]` or `[HYPOTHESIS]`.  
> - **Conflicts preserved:** Unresolved strategic choices (`D-01`–`D-16`) and tensions (`T-01`–`T-07`) are tracked in [InvoiceTruth_Open_Decisions.md](./InvoiceTruth_Open_Decisions.md).  
> - **Traceability IDs:** `FR` (Functional), `NFR` (Non-Functional), `BR` (Business Rule), `US` (User Story), `AC` (Acceptance Criterion), `SEC` (Security), `INT` (Integration), `DATA` (Data).

---

## Table of Contents

1. [Document Control & Version History](#1-document-control--version-history)
2. [Executive Summary](#2-executive-summary)
3. [Product Vision](#3-product-vision)
4. [Product Mission](#4-product-mission)
5. [Problem Statement](#5-problem-statement)
6. [Market Context](#6-market-context)
7. [Target Audience](#7-target-audience)
8. [User Personas](#8-user-personas)
9. [Stakeholder Analysis](#9-stakeholder-analysis)
10. [Business Objectives](#10-business-objectives)
11. [Product Objectives](#11-product-objectives)
12. [Scope & Exclusions](#12-scope--exclusions)
13. [Functional Requirements](#13-functional-requirements)
14. [Non-Functional Requirements](#14-non-functional-requirements)
15. [User Stories](#15-user-stories)
16. [Acceptance Criteria](#16-acceptance-criteria)
17. [Complete Feature Specifications](#17-complete-feature-specifications)
18. [Business Rules](#18-business-rules)
19. [User Journey Specifications](#19-user-journey-specifications)
20. [System Integration Requirements](#20-system-integration-requirements)
21. [Data Requirements](#21-data-requirements)
22. [Security Requirements](#22-security-requirements)
23. [Privacy Requirements](#23-privacy-requirements)
24. [Accessibility Requirements](#24-accessibility-requirements)
25. [MVP Specifications](#25-mvp-specifications)
26. [Future Roadmap](#26-future-roadmap)
27. [Dependencies](#27-dependencies)
28. [Assumptions](#28-assumptions)
29. [Risks](#29-risks)
30. [Success Metrics](#30-success-metrics)
31. [Release Criteria](#31-release-criteria)
32. [Open Questions](#32-open-questions)

---

## 1. Document Control & Version History

| Version | Date | Author | Status | Summary of Changes |
|---|---|---|---|---|
| **0.1–0.15** | 2026-11-30 | Phase 00 Research | Drafts | Individual discovery, market, competitor, UX, FR, NFR, MVP & roadmap docs (`P00-001`–`P00-015`). |
| **1.0** | 2026-11-30 | Principal PM & Req. Architect | **Baseline** | Consolidated all Phase 00 outputs into `InvoiceTruth_PRD_v1.0.md`, `InvoiceTruth_Requirements_Traceability.xlsx`, and `InvoiceTruth_Open_Decisions.md`. |

**Source Corpus:**
- `P00-001` Project Understanding | `P00-002` Root Cause Investigation | `P00-003` Solution Definition
- `P00-004` Market Research | `P00-005` Direct Competitors | `P00-006` Indirect Competitors
- `P00-007` Feature Benchmarking | `P00-008` Market Gap Analysis | `P00-009` Stakeholder Investigation
- `P00-010` User Personas | `P00-011` User Journeys | `P00-012` Functional Requirements
- `P00-013` Non-Functional Requirements | `P00-014` MVP Definition | `P00-015` Future Roadmap

---

## 2. Executive Summary

Small businesses lose working capital and operational time because their financial proof — **purchase orders, delivery challans/GRNs, supplier invoices, credit notes, payment receipts, and bank statements** — lives across disconnected channels (email, WhatsApp, paper drawers, accounting software, and bank portals). Existing SMB accounting tools (**QuickBooks Online, Xero, Zoho Books, TallyPrime**) manage ledgers and stop at 2-way PO-to-bill matching; capture tools (**Dext**) stop at pre-accounting extraction; and enterprise AP/reconciliation suites (**BILL Enterprise, Stampli, BlackLine**) are priced out of SMB reach (`P00-005`, `P00-007`).

**InvoiceTruth** is an **accounting-agnostic financial evidence and N-way reconciliation platform** (`P00-003`). It ingests user-submitted documents across channels, extracts line items, resolves supplier/customer aliases, links related documents into an immutable **Evidence Chain**, detects duplicates and price/quantity variances before payment, and structures discrepancy investigation and audit exports.

**V1.0 MVP Focus (`P00-014`):** Targets **Wholesalers, Distributors, and Multi-Supplier Product Retailers** (5–50 employees) and their **Bookkeepers/Accountants**, delivering one complete, testable **Accounts Payable (Procure-to-Pay) Evidence Loop** with CSV/PDF fallbacks so zero external integrations block Day-1 adoption.

---

## 3. Product Vision

**[CONFIRMED — `P00-001`]**  
> Build an intelligent financial evidence and reconciliation ecosystem for small businesses across multiple industries.

---

## 4. Product Mission

**[SYNTHESIZED — `P00-003` / `P00-008`]**  
> Give small business owners, bookkeepers, and accountants effortless, audit-ready confidence that **every bill paid or received matches what was ordered, delivered, and settled** — without replacing their existing accounting software or forcing counterparties into portals.

---

## 5. Problem Statement

**[CONFIRMED + ROOT CAUSES — `P00-001`, `P00-002`]**  
Small businesses cannot reliably reconcile invoices, purchase orders, delivery evidence, receipts, supplier records, customer payments, and bank transactions distributed across disconnected channels.

Seven underlying root causes drive 21 catalogued operational failures (`F-001`–`F-021` in `P00-002`):
1. **RC-01:** No centralized document-to-payment linking system (drives duplicate payments `F-010` — **Critical**).
2. **RC-02:** No payment-to-document reference protocol (cryptic bank narrations `F-011`).
3. **RC-03:** No structured exception management workflow (stale disputes `F-020`).
4. **RC-04:** No document lifecycle state management (unverified tax credits `F-015`).
5. **RC-05:** No real-time financial commitment visibility (cash-flow surprises).
6. **RC-06:** No standardized document intake process (lost WhatsApp/paper delivery proof `F-003`, `F-005` — **Critical**).
7. **RC-07:** No cross-document entity resolution capability (duplicate vendors `F-021`, misallocated payments `F-009`).

---

## 6. Market Context

All figures below are traceable to `P00-004` (`SRC-01`–`SRC-40`):
* **Adjacent Global Markets (2024–2026 baselines):**
  * **SMB Accounting Software:** `$5.86B–$8.22B` (2024–2025), CAGR `7.0%–11.4%`.
  * **AP Automation:** `$2.99B–$6.17B` (2025) / `$4.2B–$6.57B` (2026), CAGR `11.9%–21.3%`.
  * **AR Automation:** `$3.0B–$4.8B` (2025), CAGR `9.3%–13.4%`.
  * **Intelligent Document Processing (IDP):** `$3.0B–$3.1B` (2025), CAGR `32%–34%`.
  * **Reconciliation Software:** `$2.53B–$4.0B+` (2024–2025), CAGR `7.3%–15.8%`.
* **Target Geographies:**
  * **India:** `10.25+ crore` cumulative MSMEs (Udyam + UAP); `1.51+ crore` active GST taxpayers; mandatory GST e-invoicing above `₹5 crore` turnover (`SRC-18`–`SRC-22`). Companion pricing expectation: `₹499–₹1,999/mo` `[ASSUMPTION]`.
  * **US & UK:** `6.4M` US employer small businesses (`SBA`); `1.41M` UK employer SMEs (`DBT`). Companion pricing expectation: `$19–$49/mo` `[ASSUMPTION]`.
* **Confirmed White Space (`P00-007`, `P00-008`):** Accessible SMB 3-way matching (`PO ↔ Messy Delivery Challan ↔ Invoice ↔ Bank`), cross-document entity resolution, cross-channel duplicate protection, and structured discrepancy investigation.

---

## 7. Target Audience

* **Beachhead Industries (V1 — `P00-014`):** **Wholesalers**, **Distributors**, and **Multi-Supplier Retailers** (5–50 employees, 100–600 monthly purchase transactions).
* **Secondary Expansion Industries (V2 — `P00-009`, `P00-015`):** Construction & Trades, Small-Scale Manufacturing, E-Commerce/D2C, Restaurants & Hospitality, Small Exporters/Importers, Logistics, Professional Services.
* **Three Participation Circles (`P00-009`):**
  1. *Core Operators (Full Account):* Bookkeepers, Accountants/CAs, Business Owners, Finance Managers.
  2. *First-Mile Contributors (Scoped / Capture-Only):* Warehouse staff, Store Managers, Procurement Officers.
  3. *External Counterparties (Zero-Account):* Suppliers, Customers, Time-bound External Auditors.

---

## 8. User Personas

Consolidated from `P00-010` (`[RS]` = Research-Supported, `[PH]` = Provisional Hypothesis):

| ID | Persona | Representative | Status | V1 Tier | Primary Need |
|---|---|---|---|---|---|
| **PER-01** | Small Retail Owner | Priya Nair | `[RS]` | **Tier 1** | Mobile photo capture, price-hike & duplicate alerts |
| **PER-02** | Wholesale Owner | Rajesh Agarwal | `[RS]` | **Tier 1** | Bulk PO vs. challan vs. invoice matching, Tally sync |
| **PER-07** | Accountant / Bookkeeper | Meera Joshi | `[RS]` | **Tier 1** | Fast review queue, side-by-side OCR fix, clean audit/tax packs |
| **PER-03** | Mfg. Finance Manager | Vikram Deshmukh | `[PH]` | Tier 2 | Configurable tolerances, maker-checker SoD, audit vault |
| **PER-05** | E-Commerce Operator | Ananya Kapoor | `[RS]` | Tier 2 | Gateway/marketplace settlement vs. 3PL bill matching |
| **PER-06** | Procurement Manager | David Chen | `[PH]` | Tier 2 | Line-item PO price/qty variance alerts |
| **PER-09** | AR Manager | Sarah Jenkins | `[PH]` | Tier 2 | 1:N customer cash application & POD proof |
| **PER-10** | Platform Admin | Arjun Menon | `[PH]` | Tier 2 | RBAC templates, MFA, staff offboarding, sync health |
| **PER-04** | Restaurant Operator | Marco Rossi | `[PH]` | Tier 3 | 5-second kitchen crate photo capture |
| **PER-08** | Supplier (External) | Suresh Patel | `[PH]` | Tier 3 | Zero-login discrepancy summary emails |

---

## 9. Stakeholder Analysis

* **Highest Operational Burden:** Bookkeepers & Accountants (`PER-07`) — every upstream failure lands on their desk (`P00-002` §13.2).
* **Highest Financial Risk:** Business Owners (`PER-01`, `PER-02`) — absorb direct cash loss from duplicate payments and unverified deliveries.
* **Key Growth Channel:** External CAs/Bookkeepers managing 20–100+ SMEs (unlocked via V1.5 Practice Switcher).
* **Access Principle (`P00-009`):** Warehouse/store receivers (`ROLE-07`) must operate in **Blind-Receiving mode** (no visibility into supplier pricing or bank balances); Suppliers (`ROLE-08`) and Customers (`ROLE-09`) never require platform accounts in V1.

---

## 10. Business Objectives

| ID | Objective | Target Horizon |
|---|---|---|
| **BO-01** | Establish a repeatable beachhead in Wholesale & Multi-Supplier Retail SMBs without building a general ledger. | V1.0 Pilot |
| **BO-02** | Maintain gross margin `≥ 70%` at SMB companion pricing (`NFR-CST-01`) via tiered OCR/VLM routing. | V1.0–V1.5 |
| **BO-03** | Activate Accountants/CAs as a B2B2B distribution multiplier via clean audit packs (V1) and Practice Switcher (V1.5). | V1.5 |

---

## 11. Product Objectives

| ID | Objective | Measurable Signal |
|---|---|---|
| **PO-01** | Eliminate silent duplicate payments and undetected price/quantity overbilling. | `≥ 1` real discrepancy/duplicate caught per pilot in 30 days. |
| **PO-02** | Collapse time from document receipt to verified match from 30 days to same-day. | Time-to-first-reconciled-chain `≤ 10 min` (`P00-014` §7). |
| **PO-03** | Achieve high automated/assisted match coverage without sacrificing audit integrity. | `≥ 75%` match rate in V1; `0` mutated original blobs (`BR-01`). |

---

## 12. Scope & Exclusions

* **In-Scope (Platform Core — `P00-003` §11):** Multi-channel user-initiated ingestion, immutable evidence vault, OCR & classification, cross-document entity resolution, N-way reconciliation, duplicate/discrepancy detection, investigation & approval workflows, audit exports, reconciliation dashboards.
* **Explicit Exclusions (Permanent Anti-Scope — `P00-003` §13):**
  1. General ledger / double-entry bookkeeping (complements Tally/Zoho/QBO/Xero).
  2. Outbound invoice generation / billing.
  3. Payment execution / banking / payment gateway services.
  4. Direct unsupervised scraping of bank logins or private WhatsApp/email accounts (`BR-14`).
  5. Tax return preparation/filing or inventory/ERP management.
  6. Physical delivery verification (InvoiceTruth verifies *documentary* delivery evidence, not physical goods).

---

## 13. Functional Requirements

All **44 Functional Requirements (`FR-ORG-01` through `FR-GOV-05`)** defined in [P00-012](./P00-012-Functional-Requirements-Specification.md) are incorporated by reference and tracked in `InvoiceTruth_Requirements_Traceability.xlsx`. Summary by domain:

| Domain | ID Range | Count | V1.0 Must-Have | V1.5 Should-Have |
|---|---|---|---|---|
| **A. Organization Management** | `FR-ORG-01` – `FR-ORG-06` | 6 | 5 (`01, 02, 04, 05, 06`) | 1 (`03` Multi-entity) |
| **B. Document Management** | `FR-DOC-01` – `FR-DOC-08` | 8 | 8 (All) | — |
| **C. Procurement** | `FR-PRC-01` – `FR-PRC-05` | 5 | 5 (All) | — |
| **D. Delivery** | `FR-DLV-01` – `FR-DLV-05` | 5 | 2 (`01, 05`) | 3 (`02, 03, 04`) |
| **E. Financial Reconciliation** | `FR-FIN-01` – `FR-FIN-09` | 9 | 4 (`01, 03, 04, 05`) | 5 (`02, 06, 07, 08, 09`) |
| **F. Intelligence** | `FR-INT-01` – `FR-INT-06` | 6 | 6 (All) | — |
| **G. Governance** | `FR-GOV-01` – `FR-GOV-05` | 5 | 5 (Core scope; full sync/digest V1.5) | — |
| **Total** | | **44** | **35** *(33 core + 2 partial)* | **9** |

---

## 14. Non-Functional Requirements

Consolidated from [P00-013](./P00-013-Non-Functional-Requirements-Specification.md):
* **Performance:** `NFR-PRF-01` (API read `p95 ≤ 300 ms`, write `≤ 500 ms`), `NFR-PRF-02` (50k-doc search `p95 ≤ 1s`), `NFR-PRF-03` (OCR pipeline `p95 ≤ 15s` async), `NFR-PRF-04` (`25 MB` single / `250 MB` or `100 files` batch).
* **Availability & DR:** `NFR-AVL-01` (`99.9%` platform), `NFR-AVL-02` (`≥ 99.95%` Multi-AZ DB), `NFR-DR-01` (`RPO ≤ 15 min`, `RTO ≤ 4 hrs`), `NFR-BKP-01` (daily encrypted DB + immutable object versioning).
* **Reliability & Scalability:** `NFR-REL-01` (`< 0.1%` 5xx), `NFR-REL-02` (idempotent at-least-once workers + 3-retry DLQ), `NFR-SCL-01` (`500` concurrent users / `3x` month-end burst), `NFR-SCL-02` (`≥ 120 docs/min`, `≥ 2,000 bank rows/sec`).
* **Maintainability, Observability & Cost:** `NFR-MNT-01` (swappable OCR/accounting adapters), `NFR-OBS-01` (`correlation_id` + `tenant_id` without PII), `NFR-CST-01` (`≥ 70%` gross margin unit-cost ceiling).

---

## 15. User Stories

Key V1 User Stories mapped to Personas (`P00-010`) and FRs:

| Story ID | Persona | User Story | Linked FRs |
|---|---|---|---|
| **US-01** | `PER-01` / `PER-02` | As a Business Owner, I want to forward supplier invoice emails and upload delivery photos from my phone so all transaction proof lives in one place. | `FR-DOC-01`, `FR-DLV-01` |
| **US-02** | `PER-07` | As a Bookkeeper, I want incoming documents auto-classified and line-items extracted so I don't re-key bills manually. | `FR-DOC-03`, `FR-DOC-04` |
| **US-03** | `PER-07` | As a Bookkeeper, I want to fix OCR typos in a side-by-side view without altering the original file so audit integrity is preserved. | `FR-DOC-05`, `FR-DOC-06` |
| **US-04** | `PER-01` / `PER-07` | As an Owner/Bookkeeper, I want immediate alerts if an invoice is a duplicate (even across email PDF and WhatsApp photo) so I never pay twice. | `FR-DOC-07`, `FR-INT-04` |
| **US-05** | `PER-02` / `PER-06` | As a Wholesale Owner/Procurement Manager, I want PO, delivery proof, and invoice matched automatically so price hikes and short deliveries are flagged before payout. | `FR-PRC-05`, `FR-DLV-05`, `FR-INT-03` |
| **US-06** | `PER-07` | As a Bookkeeper, I want to upload a bank CSV and have UPI/UTR/NEFT debits matched to supplier invoices even when narrations are truncated. | `FR-FIN-04`, `FR-FIN-05`, `FR-INT-01` |
| **US-07** | `PER-02` / `PER-03` | As an Owner/Finance Manager, I want to review discrepancies side-by-side, approve/waive with a reason, and enforce Segregation of Duties. | `FR-INT-06`, `FR-GOV-01` |
| **US-08** | `ROLE-07` | As a Warehouse Receiver, I want a 2-tap mobile photo upload that hides supplier prices and bank balances. | `FR-ORG-06`, `FR-PRC-04`, `FR-GOV-03` |
| **US-09** | `ROLE-10` / `PER-07` | As an Accountant/Auditor, I want a 1-click ZIP export containing original files, SHA-256 manifest, and chronological approval logs. | `FR-GOV-02`, `FR-GOV-04` |
| **US-10** | `PER-09` | *(V1.5)* As an AR Manager, I want lump-sum customer bank credits matched across multiple open invoices and linked to PODs. | `FR-FIN-02`, `FR-FIN-07`, `FR-DLV-02` |

---

## 16. Acceptance Criteria

Master Acceptance Criteria (`AC-01`–`AC-10`) governing MVP readiness (granular per-FR ACs are in `P00-012` and `InvoiceTruth_Requirements_Traceability.xlsx`):

| AC ID | Criterion | Verification |
|---|---|---|
| **AC-01** | Every uploaded document receives an immutable `SHA-256` blob; manual corrections create `v2+` metadata without mutating `v1` or original binary (`BR-01`). | Automated storage immutability test |
| **AC-02** | Exact `SHA-256` duplicates are blocked at upload; cross-channel semantic duplicates raise a `Critical` alert blocking `Ready to Pay` (`BR-03`). | E2E duplicate test (PDF + JPG) |
| **AC-03** | 3-way match flags any `Invoiced Qty > Accepted Delivered Qty` (`BR-04`) and any price/tax variance above configured tolerance (`BR-05`). | Unit + E2E match engine tests |
| **AC-04** | Low/medium-confidence matches (`<95%`) never auto-reconcile (`BR-06`). | Confidence routing test |
| **AC-05** | Bank CSV imports deduplicate overlapping date ranges and verify running balance continuity (`BR-11`). | Bank parser integration test |
| **AC-06** | `Receiver` role API responses contain zero unit prices, invoice totals, or bank balances (`BR-13`). | Server-side RBAC test suite |
| **AC-07** | Cross-tenant ID lookups return `403`/`404` with zero data leakage (`NFR-TNT-01`). | Automated tenant isolation test |
| **AC-08** | External OCR outage (`HTTP 503`) triggers circuit breaker + retry without dropping uploads (`QAS-04`). | Chaos/fault-injection test |
| **AC-09** | Audit ZIP export includes original files + chronological log + verifiable `SHA-256` manifest. | Export integrity verification |
| **AC-10** | Core upload, side-by-side verification, and exception screens pass WCAG 2.1 AA (`0` critical/serious `axe-core` issues). | CI accessibility gate |

---

## 17. Complete Feature Specifications

All 10 cohesive features (`FEAT-01` through `FEAT-10`) defined in `P00-012` §8:
- **V1.0 MVP:** `FEAT-01` (Tenant/RBAC), `FEAT-02` (Intake & Immutable Vault), `FEAT-03` (Classification & Line-Item OCR), `FEAT-04` (Master Entity & Alias Resolution), `FEAT-05` (Cross-Channel Duplicate Shield), `FEAT-06` (2/3-Way PO & Delivery Verification), `FEAT-08` (AP Bank CSV + UPI/UTR Recon), `FEAT-09` (Discrepancy Investigation & Progressive Approvals), `FEAT-10` (Audit Trail, ZIP Export & Core Dashboard).
- **V1.5 Expansion:** `FEAT-07` (Full Partial Fulfillment & Returns/Credit/Debit Ledger), `FEAT-08` AR/O2C & 1:N Splits, `FEAT-01` Multi-Entity CA Switcher, Live Accounting Connectors.

---

## 18. Business Rules

All **14 Business Rules (`BR-01` through `BR-14`)** from `P00-012` §10 apply normatively:
* `BR-01` Original File Immutability | `BR-02` Audit Log Append-Only | `BR-03` Exact Hash Deduplication
* `BR-04` Zero Quantity Overbill Tolerance | `BR-05` Configurable Monetary Tolerance | `BR-06` Confidence Threshold Gate
* `BR-07` Segregation of Duties (SoD) | `BR-08` PO Closure Condition | `BR-09` Net Payable Formula
* `BR-10` Debit Note Sign Rule | `BR-11` Bank Balance Continuity | `BR-12` Tax-Verified Report Exclusion
* `BR-13` Blind-Receiving Masking | `BR-14` No Unsupervised External Access

---

## 19. User Journey Specifications

All **20 User Journeys (`J-01` through `J-20`)** and **12 Exception Workflows (`EXC-01`–`EXC-12`)** are specified in [P00-011](./P00-011-User-Journey-Business-Workflow-Mapping.md).
- **V1.0 Critical Path:** `J-01` (Reg) → `J-02` (Setup) → `J-06` (Upload) → `J-07` (Classify) → `J-08` (OCR) → `J-09` (Correct) → `J-10`/`J-11`/`J-12` (PO/Delivery/GRN) → `J-13` (Bank CSV) → `J-14` (Match) → `J-15`/`J-16`/`J-17` (Discrepancy/Approve) → `J-18`/`J-19` (Reports/Audit).

---

## 20. System Integration Requirements

| Int ID | Integration Target | Direction | Mechanism | Release | Fallback |
|---|---|---|---|---|---|
| **`INT-01`** | **Cloud OCR / Vision-LLM Provider** (`D-05`) | Outbound/Async | Tiered adapter (standard OCR first, VLM fallback) behind circuit breaker | **V1.0** | Manual side-by-side entry (`J-09`) |
| **`INT-02`** | **Inbound Email Forwarding** | Inbound | Dedicated per-tenant address (`docs@<slug>...`) via SMTP/webhook parser | **V1.0** | Web/mobile direct upload (`FR-DOC-01`) |
| **`INT-03`** | **Identity SSO (Google / Microsoft)** | Auth | OAuth 2.0 / OIDC | **V1.0** | Email + Password + TOTP MFA |
| **`INT-04`** | **Accounting Systems (Zoho, QBO, Xero, Tally Bridge)** | Bi-directional / Import | OAuth 2.0 REST APIs + local Tally XML Bridge (`D-06`) | **V1.5** | CSV/PDF PO & Supplier import + CSV export |
| **`INT-05`** | **Consented Bank / Payment Feeds (RBI AA, Plaid, Razorpay/Stripe)** | Inbound | Consented Open Banking APIs & webhook settlement parsers | **V2.0** | CSV/OFX statement upload (`FR-FIN-04`) |

---

## 21. Data Requirements

| Data ID | Requirement | Specification |
|---|---|---|
| **`DATA-01`** | **Evidence Chain Graph (M:N)** | Data model must support **many-to-many** links (`Blanket PO ↔ N Challans ↔ N Invoices ↔ N Credit Notes ↔ N Payments`) from Day 1 (`T-07`), even where V1 UI defaults to 1:1. |
| **`DATA-02`** | **Immutable Original Blob** | Raw files stored in encrypted object storage with `SHA-256` checksum and `tenant_id` prefix; never overwritten (`BR-01`). |
| **`DATA-03`** | **Append-Only Extraction Versions** | Structured extractions stored as versioned JSON (`v1, v2...`) with per-field confidence and bounding-box coordinates (`FR-DOC-06`). |
| **`DATA-04`** | **Fixed-Point Monetary Precision** | All amounts, quantities, tax rates, and FX values stored using exact decimal types (e.g., `DECIMAL(18,4)`), never IEEE-754 float (`NFR-INT-02`). |
| **`DATA-05`** | **Master Entity & Alias Registry** | Canonical `Entity` records linked to `EntityAlias` array (trade names, GSTINs, UPI VPAs, bank narration tokens) scoped per tenant (`FR-PRC-01`). |
| **`DATA-06`** | **Append-Only Audit Log** | Chronological event stream (`actor_id`, `role`, `action`, `target_id`, `before`, `after`, `utc_timestamp`, `correlation_id`) with zero `UPDATE/DELETE` paths (`BR-02`). |
| **`DATA-07`** | **Data Residency & Retention** | Tenant data pinned per region (`D-07`); statutory retention (`D-10`, e.g., 7–8 yrs) with resumable offboarding archive export (`J-20`). |

---

## 22. Security Requirements

Consolidated from `P00-013` §1.5, §1.7, §1.8:
* **`SEC-01`:** `TLS 1.2+` (`TLS 1.3` preferred) in transit; `AES-256` at rest for DB, object storage, and backups (`NFR-SEC-01`).
* **`SEC-02`:** Argon2id/bcrypt password hashing; mandatory MFA for `Owner`, `Org Admin`, and `Finance Manager` (`NFR-SEC-02`).
* **`SEC-03`:** Server-side RBAC + field-level masking (`BR-13` Blind Receiving) + rate limiting (`NFR-SEC-03`).
* **`SEC-04`:** Strict multi-tenant isolation (`tenant_id` enforced in DB/RLS, cache, and object keys — `NFR-TNT-01`).
* **`SEC-05`:** Upload malware/MIME validation and password-PDF quarantine (`FR-DOC-02`).
* **`SEC-06`:** Time-bound, revocable, read-only external Auditor links (`ROLE-10`, `J-19`).

---

## 23. Privacy Requirements

* **`PRV-01`:** Zero unsupervised scraping of private email/WhatsApp or storage of raw bank credentials (`BR-14`, `NFR-PRV-01`).
* **`PRV-02`:** PII and monetary amounts scrubbed from application operational logs (`NFR-OBS-01`).
* **`PRV-03`:** Third-party OCR/VLM providers (`INT-01`) must operate under zero-data-retention / no-training enterprise terms.
* **`PRV-04`:** Regional data residency compliance (India DPDP Act / GDPR / US) per `D-07` (`NFR-PRV-02`).

---

## 24. Accessibility Requirements

* **`ACC-01`:** Full **WCAG 2.1 Level AA** conformance across core web workflows (`NFR-ACC-01`).
* **`ACC-02`:** Non-color-only status signaling (icons + text labels alongside green/yellow/red badges).
* **`ACC-03`:** Keyboard-first navigation (`Approve / Next / Flag` shortcuts for bookkeepers `PER-07`), visible focus rings, and ≥44px mobile touch targets for shop-floor/warehouse capture (`PER-01`, `PER-04`).

---

## 25. MVP Specifications

Detailed in [P00-014](./P00-014-MVP-Definition-Feature-Prioritization.md):
* **Segment:** Wholesale/Distribution & Multi-Supplier Retail (5–50 employees) + Bookkeepers.
* **Workflow:** Single end-to-end AP Evidence Loop (`PO + Delivery Photo/GRN + Supplier Invoice + Bank CSV → Match/Discrepancy → Approval → Audit ZIP`).
* **Exclusions:** No AR/O2C, no multi-industry rule builder, no live accounting OAuth sync (CSV/PDF fallback), no PDF bank statement OCR, no native mobile apps, no multi-currency FX.

---

## 26. Future Roadmap

Detailed in [P00-015](./P00-015-Future-Product-Versions-Expansion-Roadmap.md):
* **V1.0 (MVP):** Beachhead AP Evidence Chain + CSV Bank/UPI + Audit Vault.
* **V1.5 (Near-Term):** Partial fulfillment/returns/TDS/1:N splits, AR/O2C, Multi-Entity CA Practice Switcher, Tally/Zoho/QBO/Xero connectors, PDF bank OCR, NL discrepancy explanations.
* **V2.0 (Medium-Term):** Industry Packs (Construction/Hospitality/E-Com), Multi-Currency & Multi-Location, Native Mobile Apps, Consented Open Banking/RBI AA, ML Anomaly Detection, Public API.
* **V3.0+ (Speculative):** Magic-link Supplier/Customer Portals, Predictive Cash BI, Mid-Market ERPs (NetSuite/SAP B1/Odoo), Visual Workflow Builder, Enterprise SAML SSO/SIEM.

---

## 27. Dependencies

1. **External Decisions (`D-01`–`D-16`):** Target geography, OCR vendor, data residency, and deployment model must be locked before Phase 01 infra provisioning.
2. **Internal Engineering Sequence (`P00-014` §6):** `Auth/Tenant/RBAC → Immutable Vault → Classification & OCR → Entity Resolution & Dedup + PO/Delivery → N-Way Match Engine → Discrepancy/Approval → Audit Export/Dashboard`.
3. **Third-Party Providers:** Cloud OCR/VLM (`INT-01`), Email Inbound (`INT-02`), Managed Multi-AZ DB & Object Storage.

---

## 28. Assumptions

All 14 assumptions (`A-01`–`A-14` from `P00-001`) remain tagged `[ASSUMPTION]` until validated in pilot discovery (`InvoiceTruth_Open_Decisions.md` §5). Critical ones: SMBs adopt alongside accounting software (`A-08`), <500 tx/month (`A-02`), user-initiated forwarding works (`A-03`), CSV/OFX bank exports are accessible in V1 (`A-06`), and progressive AI trust builds over time (`A-14`).

---

## 29. Risks

| Risk ID | Risk Description | Severity | Mitigation |
|---|---|---|---|
| **RSK-01** | **OCR/LLM unit cost exceeds India SMB ARPU** (`T-04`) | High | Tiered extraction (deterministic XML/PDF text first; VLM only for messy images) + volume-capped plans (`NFR-CST-01`). |
| **RSK-02** | **Blurry/handwritten delivery challans cause low extraction accuracy** (`T-05`) | High | Preserve raw photo as evidence; side-by-side manual quantity entry fallback (`J-09`, `J-11`). |
| **RSK-03** | **Low user trust in automated financial matching** (`T-02`) | Medium-High | Progressive trust (`BR-06`), bounding-box evidence preview (`FR-DOC-05`), and Full-Review default option. |
| **RSK-04** | **Scope creep into accounting/ERP/multi-industry in V1** (`T-01`) | High | Enforce V1 scope boundary (`P00-014` §5) and anti-scope (`P00-003` §13). |
| **RSK-05** | **Bookkeeper/CA resistance if Tally/Zoho sync is absent** (`T-06`) | Medium-High | Clean CSV import/export in V1; prioritize Tally Bridge & OAuth connectors in V1.5. |

---

## 30. Success Metrics

| Metric | V1 Pilot Target `[HYPOTHESIS]` | Measurement |
|---|---|---|
| **Time-to-First-Reconciled-Chain** | `≤ 10 minutes` | Funnel telemetry (`J-01 → J-14`) |
| **Auto + Assisted Match Rate** | `≥ 75%` of uploaded invoices | Match engine telemetry |
| **Leakage / Discrepancy Catch** | `≥ 1` real duplicate or price/qty variance caught per pilot in 30 days | Discrepancy logs + pilot survey |
| **Week-4 Retention** | `≥ 60%` weekly active Owner/Bookkeeper | Cohort analytics |
| **Gross Margin Unit Economics** | `≥ 70%` | Infra/OCR cost per tenant |

---

## 31. Release Criteria

V1.0 ships to pilot only when all 5 gates (`P00-014` §7.2) pass:
1. Automated E2E Golden Path (`Register → Upload PO + Delivery Photo + Invoice + Bank CSV → 3-Way Match → Catch Price Variance + Duplicate → Approve Waiver → Export Audit ZIP`).
2. `100%` pass on cross-tenant isolation (`AC-07`), Blind-Receiving RBAC masking (`AC-06`), and immutable `SHA-256` storage (`AC-01`).
3. OCR outage circuit-breaker chaos test (`AC-08`) with `0` dropped uploads.
4. `0` critical/serious WCAG 2.1 AA violations (`AC-10`).
5. `≥ 4 / 5` pilot users complete onboarding + discrepancy resolution unassisted.

---

## 32. Open Questions

All 16 Open Decisions (`D-01`–`D-16`), 7 Strategic Tensions (`T-01`–`T-07`), and 8 Open Questions (`OQ-01`–`OQ-08`) are consolidated in [InvoiceTruth_Open_Decisions.md](./InvoiceTruth_Open_Decisions.md) for stakeholder sign-off prior to Phase 01 Architecture.

---

*End of Document `InvoiceTruth_PRD_v1.0.md`*

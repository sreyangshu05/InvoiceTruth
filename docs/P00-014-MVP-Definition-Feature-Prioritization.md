# P00-014 — MVP Definition & Feature Prioritization

**Document ID:** P00-014  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — Product Management & Release Strategy  
**Prerequisites:**  
- [P00-004 — Global & Regional Market Research](./P00-004-Global-Regional-Market-Research.md)  
- [P00-008 — Market Gap & Product Differentiation](./P00-008-Market-Gap-Product-Differentiation.md)  
- [P00-010 — User Persona Development](./P00-010-User-Persona-Development.md)  
- [P00-012 — Functional Requirements Specification](./P00-012-Functional-Requirements-Specification.md)  
- [P00-013 — Non-Functional Requirements Specification](./P00-013-Non-Functional-Requirements-Specification.md)

---

> [!IMPORTANT]
> **MVP Guiding Principle.**  
> Do **not** build every industry workflow in V1. The MVP must deliver **one complete, reliable, and testable end-to-end business outcome** for a focused beachhead segment — proving InvoiceTruth's core promise: *"Does what I was billed for match what I ordered, what I received, and what I paid?"*

---

## Table of Contents

1. [MVP Product Specification](#1-mvp-product-specification)
2. [Evaluation of the 11 Core Capability Areas for MVP](#2-evaluation-of-the-11-core-capability-areas-for-mvp)
3. [Prioritized Feature Backlog (MoSCoW + Impact vs. Effort)](#3-prioritized-feature-backlog-moscow--impact-vs-effort)
4. [Third-Party Integrations vs. Manual Fallbacks](#4-third-party-integrations-vs-manual-fallbacks)
5. [MVP Scope Boundary & Explicit Exclusions](#5-mvp-scope-boundary--explicit-exclusions)
6. [MVP Dependency Map](#6-mvp-dependency-map)
7. [MVP Success Metrics & Release Criteria](#7-mvp-success-metrics--release-criteria)

---

## 1. MVP Product Specification

### 1.1 Primary User Problem
Small product/trade businesses lose cash and hours every month because **supplier invoices, purchase orders, delivery challans (often phone photos), and bank debits live in disconnected channels** (`P00-002`: `RC-01`, `RC-06`, `RC-07`). As a result, duplicate bills (`F-010`), silent price hikes (`F-007`), and unverified deliveries (`F-003`) go undetected until month-end or never.

### 1.2 Beachhead Customer Segment (Evidence-Backed)
Grounded in `P00-004` (§4, §7.2), `P00-009` (§2), and `P00-010` (§4):
* **Primary Business Verticals:** **Wholesale/Distribution** (`PER-02`: Rajesh) and **Multi-Supplier Product Retail** (`PER-01`: Priya) — 5 to 50 employees, 100–600 monthly purchase transactions, high frequency of physical goods deliveries + POs + supplier PDFs/photos.
* **Primary Daily Operator:** **Bookkeeper / Accountant** (`PER-07`: Meera) working alongside the **Business Owner**.
* **Why This Segment First:** Highest density of 3-way matching pain (`PO ↔ Delivery Challan ↔ Invoice ↔ Bank`), acute duplicate/price-hike leakage, and clear companion pricing fit (`₹499–₹1,999/mo` India / `$19–$49/mo` Global).

### 1.3 Smallest Complete Reconciliation Workflow (MVP End-to-End Loop)

```mermaid
flowchart LR
    A["1. Upload / Forward\nPO, Delivery Photo,\nSupplier Invoice"] --> B["2. Auto-Classify\n& Extract Line Items\n(with Manual Fix)"]
    B --> C["3. Resolve Supplier\n& Check Duplicates\n(Hash + Semantic)"]
    C --> D["4. 2-Way / 3-Way\nMatch Engine\n(PO ↔ Deliv ↔ Inv)"]
    D --> E["5. Import Bank CSV\n& Match Payment\n(incl. UPI/UTR ref)"]
    E --> F{"6. Outcome"}
    F -->|"Clean Match"| G["✅ Reconciled\n+ Audit Trail"]
    F -->|"Variance / Dup / Gap"| H["🔴 Discrepancy Queue\n→ Investigate & Approve/Reject"]
    H --> G
```

This single **Accounts Payable (Procure-to-Pay) Evidence Loop** demonstrates the full InvoiceTruth differentiation end-to-end without requiring AR/O2C, multi-currency, or complex industry rule builders.

---

## 2. Evaluation of the 11 Core Capability Areas for MVP

| # | Capability Area | Include in MVP? | MVP Scope & Rationale |
|---|---|---|---|
| **1** | **Organization management** | **Yes (Minimal)** | `FR-ORG-01/02/04/05/06`: Single-entity registration, basic business profile (1 wholesale/retail preset), team invites, and 4 essential roles (`Owner`, `Bookkeeper`, `Receiver/Capture-Only`, `Auditor Read-Only`). **Defer:** Full multi-entity CA billing/consolidation (`FR-ORG-03`). |
| **2** | **Document uploads** | **Yes (Mandatory)** | `FR-DOC-01/02/05/06/08`: Web drag-and-drop, mobile-responsive camera upload, email forwarding (`docs@...`), SHA-256 immutable storage, side-by-side preview, and search. |
| **3** | **OCR extraction** | **Yes (Mandatory)** | `FR-DOC-03/04`: Auto-classification + header/line-item OCR + internal arithmetic check + append-only manual correction (`v1 → v2`). |
| **4** | **Supplier identification** | **Yes (Mandatory)** | `FR-PRC-01`, `FR-INT-01`: Master Supplier Registry with Tax ID + fuzzy name + bank narration alias learning. |
| **5** | **Invoice processing** | **Yes (Mandatory)** | `FR-PRC-03`, `FR-DOC-07`, `FR-INT-04`: Inbound Supplier Invoices + Credit Note linking (`FR-FIN-08` basic) + Cross-channel Duplicate Detection. |
| **6** | **Purchase order matching** | **Yes (Mandatory)** | `FR-PRC-02`, `FR-PRC-05`: PO import via PDF/CSV (accounting OAuth sync optional/post-MVP fallback) + automated line-item 2-way (`PO ↔ Inv`) and 3-way (`PO ↔ Deliv ↔ Inv`) matching. |
| **7** | **Delivery evidence matching** | **Yes (Mandatory — Core Wedge)** | `FR-DLV-01`, `FR-DLV-05`, `FR-PRC-04`: Delivery challan/POD photo upload + quantity verification (`Billed Qty ≤ Delivered Qty`). **Defer:** Multi-batch partial fulfillment UI (`FR-DLV-03`) and complex returns workflow (`FR-DLV-04`) to V1.5. |
| **8** | **Payment reconciliation** | **Yes (Focused AP + CSV)** | `FR-FIN-01/03/04/05`: Bank statement **CSV/OFX import** + UPI/UTR narration parser + 1:1 payment-to-invoice matching. **Defer:** PDF bank statement OCR, AR/O2C (`FR-FIN-02`), 1-to-N combination splits (`FR-FIN-07`), and automated TDS rules (`FR-FIN-06`) to V1.5. |
| **9** | **Discrepancy management** | **Yes (Mandatory)** | `FR-INT-02/03/05/06`, `FR-GOV-01`: Confidence-based routing, Exception Queue (Price, Qty, Tax, Duplicate, Missing Delivery), side-by-side resolution + waiver/approval with mandatory reason. |
| **10** | **Audit trails** | **Yes (Mandatory)** | `FR-GOV-02/04`: Append-only chronological audit log + 1-click single-chain PDF/ZIP evidence export. |
| **11** | **Dashboard and reports** | **Yes (Minimal)** | `FR-GOV-05`: Core Reconciliation Health Dashboard (Matched / Discrepant / Unmatched / Ready-to-Pay totals + Exception Aging) + CSV export. **Defer:** Scheduled email digests and Tax-Verified GSTR-2B registers to V1.5. |

---

## 3. Prioritized Feature Backlog (MoSCoW + Impact vs. Effort)

### 3.1 MoSCoW Classification Across All Functional Requirements

| MoSCoW Tier | Definition | Included Requirements (`P00-012` IDs) | Count |
|---|---|---|---|
| **Must Have (MVP Core)** | Cannot ship MVP without these; directly executes the AP Evidence Loop or secures tenant data. | `FR-ORG-01, 02, 04, 05, 06`; `FR-DOC-01..08`; `FR-PRC-01..05`; `FR-DLV-01, 05`; `FR-FIN-01, 03, 04, 05`; `FR-INT-01..06`; `FR-GOV-01, 02, 03, 04 (basic), 05 (basic)` | **33 FRs** |
| **Should Have (V1.5 Fast-Follow)** | High value for wholesale/retail depth, CA scale, and AR; deferred from MVP to keep V1 testable and fast to ship. | `FR-ORG-03` (Multi-entity Practice Switcher); `FR-DLV-02` (Outbound POD), `03` (Partial Fulfillment Ledger), `04` (Returns); `FR-FIN-02` (AR), `06` (Partials/TDS), `07` (1:N Splits), `08` (Credit Notes full), `09` (Debit Notes); Accounting API Sync (`S-06`) | **9 FRs** |
| **Could Have (V2 Expansion)** | Valuable enhancements once core retention is proven. | Native iOS/Android apps (`P-01`), Multi-currency FX (`P-02`), Industry Rule Builder (`IH-08` full), Scheduled Digests | **—** |
| **Won't Have (Excluded)** | Permanent product boundaries (`P00-003` §13) + MVP exclusions. | General Ledger, Payment Execution, Tax Return Filing, Inventory/ERP, Direct Bank/WhatsApp Scraping | **—** |

### 3.2 Impact-vs-Effort Prioritization Matrix

```mermaid
quadrantChart
    title MVP Feature Prioritization: Customer Impact vs. Implementation Effort
    x-axis "Higher Effort" --> "Lower Effort"
    y-axis "Lower Impact" --> "Higher Impact"
    quadrant-1 "Quick Wins / Must-Have Core"
    quadrant-2 "Strategic Must-Have (Manage Scope)"
    quadrant-3 "Defer to V1.5 / V2"
    quadrant-4 "Nice-to-Have"
    "SHA-256 + Semantic Dup Shield": [0.85, 0.94]
    "Side-by-Side Preview & v1/v2 Fix": [0.80, 0.88]
    "Discrepancy Queue & Audit Log": [0.78, 0.90]
    "Bank CSV + UPI/UTR Matcher": [0.72, 0.82]
    "Entity Resolution + Alias Learn": [0.68, 0.86]
    "2-Way / 3-Way Match Engine": [0.60, 0.95]
    "Multi-Channel Upload + OCR/VLM": [0.42, 0.92]
    "Multi-Entity CA Switcher": [0.45, 0.68]
    "Accounting OAuth Sync (Tally/QBO)": [0.25, 0.72]
    "AR / O2C + 1:N Split Match": [0.35, 0.62]
    "Native Mobile App": [0.15, 0.55]
```

---

## 4. Third-Party Integrations vs. Manual Fallbacks

To ensure the MVP never blocks a pilot customer when an integration is unavailable or fails (`P00-013` §3):

| Capability | Third-Party Integration (Optional / Target) | Mandatory MVP Manual Fallback |
|---|---|---|
| **OCR & Line-Item Extraction** | Cloud OCR / Vision-LLM API (`D-05`) | Side-by-side manual form entry (`J-09`) if OCR fails or confidence is low. |
| **Email Forwarding Intake** | Inbound SMTP/Webhook parser (e.g., Postmark/SES) | Direct web drag-and-drop & mobile browser upload (`FR-DOC-01`). |
| **Purchase Orders & Suppliers** | Accounting OAuth sync (Zoho/QBO/Xero/Tally) | **CSV/PDF PO & Supplier upload** or on-the-fly creation from invoice (`J-04`, `J-10`). |
| **Bank Transactions** | Accounting bank-feed sync | **Standard CSV/OFX bank statement upload** with interactive column mapper (`FR-FIN-04`). |
| **Supplier Dispute Follow-Up** | Transactional email API | One-click **"Copy Discrepancy Summary"** / downloadable PDF for owner to send via email/WhatsApp (`J-16`). |
| **Authentication** | Google / Microsoft SSO | Email + Password + TOTP MFA (`NFR-SEC-02`). |

> [!TIP]
> **De-Risking MVP Launch:** By making **PDF/CSV upload** the universal baseline for POs, Invoices, Delivery Photos, and Bank Statements, InvoiceTruth can onboard **any** wholesale or retail SMB on Day 1 — regardless of whether they use TallyPrime, Zoho Books, QuickBooks, or Excel.

---

## 5. MVP Scope Boundary & Explicit Exclusions

### 5.1 What IS in MVP (V1)
- Single-organization tenant + 4 RBAC roles (`Owner`, `Bookkeeper`, `Receiver`, `Auditor Link`).
- User-initiated ingestion: Web upload, mobile-responsive camera upload, email forwarding.
- Classification + Line-item OCR + Immutable SHA-256 storage + Append-only `v1 → v2` corrections.
- Master Supplier Registry + Alias learning + Cross-channel duplicate detection.
- AP 2-Way (`PO ↔ Invoice`) & 3-Way (`PO ↔ Delivery Challan/GRN ↔ Invoice`) verification.
- Bank CSV/OFX import + UPI/UTR parser + 1:1 payment matching.
- Discrepancy Queue + Side-by-side investigation + Approval/Waiver audit trail + Single-chain Evidence ZIP export + Core Reconciliation Dashboard.

### 5.2 Explicit MVP Exclusions (What Is NOT in V1)
1. **No Accounts Receivable (O2C) / Customer Invoice Matching** — V1 focuses 100% on AP (supplier spend verification).
2. **No Multi-Industry Rule Builder** — V1 ships with a single clean Wholesale/Retail AP workflow (configurable tolerances only).
3. **No Live Bi-Directional Accounting Sync** — V1 uses CSV/PDF import and clean CSV/Audit-ZIP export; live Tally/Zoho/QBO/Xero OAuth connectors move to V1.5.
4. **No PDF Bank Statement OCR** — V1 requires CSV/OFX bank downloads (eliminating PDF row-parsing risk in MVP).
5. **No Partial Fulfillment Ledger or 1:N Payment Splits** — V1 handles 1:1 chains cleanly and flags partials for simple manual allocation.
6. **No Native iOS/Android Apps** — Mobile-responsive web upload (`< 3 taps`) covers warehouse/store photo capture in V1.
7. **No Multi-Currency FX Engine** — Single base currency per organization in V1 (`P00-001` `A-13`).
8. **No Accounting GL, Payment Execution, or Tax Filing** — Permanent anti-scope (`P00-003` §13).

---

## 6. MVP Dependency Map

```mermaid
flowchart TD
    F1["1. Auth, Tenant & RBAC\n(FR-ORG-01/02/04/05/06)"] --> F2["2. Immutable Upload & Vault\n(FR-DOC-01/02/05/06)"]
    F2 --> F3["3. Classification & OCR\n(FR-DOC-03/04)"]
    F3 --> F4["4. Supplier Entity & Dedup\n(FR-PRC-01, FR-INT-01/04)"]
    F3 --> F5["5. PO & Delivery Verification\n(FR-PRC-02/04, FR-DLV-01/05)"]
    F4 --> F6["6. N-Way Match Engine\n(FR-PRC-05, FR-INT-02/03)"]
    F5 --> F6
    F2 --> F7["7. Bank CSV & UPI Parser\n(FR-FIN-03/04/05)"]
    F7 --> F6
    F6 --> F8["8. Discrepancy & Approval\n(FR-INT-05/06, FR-GOV-01)"]
    F8 --> F9["9. Audit Trail, Export & Dashboard\n(FR-GOV-02/04/05)"]
```

**Critical Engineering Sequence:** `1 (Auth/Vault) → 2/3 (Upload/OCR) → 4/5 (Entities & PO/Delivery) → 6 (Match Engine) → 8/9 (Exceptions & Audit)`.

---

## 7. MVP Success Metrics & Release Criteria

### 7.1 MVP Success Metrics (Pilot Cohort Targets `[HYPOTHESIS]`)

| Metric | Target | Measurement Method |
|---|---|---|
| **Time-to-First-Reconciled-Chain** | `≤ 10 minutes` from signup | Funnel telemetry (`J-01 → J-14`) |
| **Auto-Match + Assisted Match Rate** | `≥ 75%` of uploaded invoices linked to PO/Delivery/Bank | Match engine outcomes |
| **Duplicate / Variance Catch Value** | `≥ 1` real duplicate or price/qty discrepancy caught per pilot customer in first 30 days | Pilot customer feedback + Discrepancy logs |
| **Weekly Active Bookkeeper/Owner Retention** | `≥ 60%` active at Week 4 | Cohort retention analytics |
| **Variable OCR/AI Cost per Document** | Fits within `≥ 70%` gross margin at target tier (`NFR-CST-01`) | Billing telemetry per tenant |

### 7.2 MVP Release Criteria (Go / No-Go Gates)
The MVP is **not** ready for external pilot release until **all** of the following pass:
1. **End-to-End Testability:** An automated E2E suite executes the full golden path (`Register → Upload PO + Delivery Photo + Invoice + Bank CSV → 3-Way Match → Catch 1 Price Variance + 1 Duplicate → Approve Waiver → Export Audit ZIP`) with `0` failures.
2. **Security & Isolation Gate:** Cross-tenant isolation tests (`QAS-02`), server-side RBAC/Blind-Receiving masking tests (`BR-13`), and SHA-256 original immutability tests (`BR-01`) pass `100%`.
3. **Reliability Gate:** OCR outage circuit-breaker test (`QAS-04`) confirms `0` dropped uploads when external OCR is unavailable.
4. **Accessibility Gate:** `0` WCAG 2.1 Level AA critical/serious violations on core upload, review, and exception screens (`NFR-ACC-01`).
5. **Pilot Usability Gate:** `≥ 4 of 5` pilot bookkeepers/owners complete first-document upload and discrepancy resolution without live engineering assistance.

---

*End of Document P00-014*

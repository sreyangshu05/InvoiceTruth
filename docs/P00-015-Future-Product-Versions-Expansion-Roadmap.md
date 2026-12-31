# P00-015 — Future Product Versions & Expansion Roadmap

**Document ID:** P00-015  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — Platform Evolution & Product Strategy  
**Prerequisites:**  
- [P00-003 — Proposed Solution Definition](./P00-003-Proposed-Solution-Definition.md)  
- [P00-004 — Global & Regional Market Research](./P00-004-Global-Regional-Market-Research.md)  
- [P00-012 — Functional Requirements Specification](./P00-012-Functional-Requirements-Specification.md)  
- [P00-014 — MVP Definition & Feature Prioritization](./P00-014-MVP-Definition-Feature-Prioritization.md)

---

> [!NOTE]
> **Horizon Discipline.**  
> This roadmap strictly separates:
> - **Committed / Near-Term (`V1.0` & `V1.5`)** — Directly validated by `P00-002`–`P00-014` research and required for commercial product-market fit.  
> - **Medium-Term Platform Scale (`V2.0`)** — Contingent on V1/V1.5 retention and unit-economics validation.  
> - **Speculative Long-Term Opportunities (`V3.0+`)** — High-ambition ecosystem plays that must **not** distract V1/V1.5 execution and still respect InvoiceTruth's anti-scope (`P00-003` §13: never become a general ledger, ERP, or payment processor).

---

## Table of Contents

1. [Version 1.0 Roadmap (MVP Foundation)](#1-version-10-roadmap-mvp-foundation)
2. [Version 1.5 Roadmap (Commercial Depth & CA Channel)](#2-version-15-roadmap-commercial-depth--ca-channel)
3. [Version 2.0 Roadmap (Platform, AI & Multi-Industry Scale)](#3-version-20-roadmap-platform-ai--multi-industry-scale)
4. [Long-Term Product Vision (V3.0+ Speculative Horizon)](#4-long-term-product-vision-v30-speculative-horizon)
5. [Comprehensive Expansion Evaluation Matrix (All 28 Capabilities)](#5-comprehensive-expansion-evaluation-matrix-all-28-capabilities)
6. [Feature Dependency Timeline](#6-feature-dependency-timeline)

---

## 1. Version 1.0 Roadmap (MVP Foundation)

**Theme:** *Prove the AP Evidence Chain for Wholesale & Retail SMBs.*  
**Target Segments:** Wholesalers (`PER-02`), Multi-Supplier Retailers (`PER-01`), and their Bookkeepers (`PER-07`).

| Workstream | Core Deliverables (from `P00-014`) | Exit Goal |
|---|---|---|
| **Core Platform & RBAC** | Single-tenant workspace, 4 roles (`Owner`, `Bookkeeper`, `Receiver`, `Auditor Link`), MFA | Secure multi-role operation with Blind Receiving (`BR-13`) |
| **Intake & Immutable Vault** | Web/mobile-browser upload, email forwarding (`docs@...`), SHA-256 vault, `v1→v2` corrections | Zero lost documents; 100% audit provenance |
| **Intelligence & Matching** | Auto-classification, line-item OCR, Supplier Registry + alias learning, Cross-channel Duplicate Shield, 2-way/3-way AP matching | ≥75% match rate; catches price/qty/duplicate leaks |
| **Bank & Exception Ops** | CSV/OFX bank import + UPI/UTR parser, Discrepancy Queue, Approval/Waiver log, Core Dashboard + Audit ZIP export | Complete end-to-end AP reconciliation loop |

---

## 2. Version 1.5 Roadmap (Commercial Depth & CA Channel)

**Theme:** *Unlock High-Volume Wholesale/Construction Edge Cases, AR Cash Application & Accountant Distribution.*  
**Confidence Level:** **Realistic Near-Term** — Addresses `Should Have` requirements from `P00-012`/`P00-014` without architectural rewrites.

### Key V1.5 Initiatives
1. **Advanced AP & AR Automation (Partials, Splits & O2C):**
   - **PO Fulfillment Ledger (`FR-DLV-03`):** Track cumulative partial deliveries and returned goods (`FR-DLV-04`) across blanket POs.
   - **Partial Payments, Advances & TDS (`FR-FIN-06`, `FR-FIN-07`):** 1-to-N combination payment splits, unapplied advances, Credit/Debit Note netting (`FR-FIN-08/09`), and Indian TDS/early-pay discount rules.
   - **Accounts Receivable (AR) Reconciliation (`FR-FIN-02`):** Match outbound customer invoices + PODs (`FR-DLV-02`) against incoming bank credits to reduce DSO (`PER-09`).
2. **Accountant / CA Multi-Entity Practice Portal (`FR-ORG-03`):**
   - Single-login **Practice Switcher** allowing external CAs/bookkeepers (`PER-07`) to manage 20–100+ SMB client workspaces, plus **Tax-Verified Purchase Register** exports (`FR-GOV-05`, `BR-12`).
3. **Core Accounting & Bank CSV/PDF Integrations:**
   - Bi-directional OAuth sync for **Zoho Books, QuickBooks Online, Xero**, plus a local **TallyPrime XML/Bridge connector** (`P00-005` `CMP-10`).
   - Balance-continuity-checked **PDF Bank Statement OCR** (`FR-FIN-04`) for banks lacking clean CSV/OFX exports.
4. **AI Assisted Recommendations & Explanations (Near-Term):**
   - Natural-language **Automated Discrepancy Explanations** (e.g., *"INV-301 is ₹2,360 higher than PO-445 due to ₹20/unit price increase on Widget-A + 18% GST"*) and **Assisted Match Suggestions** with one-click learn-from-feedback.

---

## 3. Version 2.0 Roadmap (Platform, AI & Multi-Industry Scale)

**Theme:** *Expand Across Industries, Geographies, Mobile Field Ops & Ecosystem APIs.*  
**Confidence Level:** **Medium-Term Growth** — Sequenced after V1.5 proves retention and unit economics.

### Key V2.0 Initiatives
1. **Product Expansion:**
   - **Industry-Specific Workflow Packs (`IH-08`):** Turnkey presets for **Construction** (site-level retention holdbacks, milestone billing), **Hospitality** (no-PO daily produce bundling + aggregator fee reconciliation), and **E-Commerce** (3PL weight-slab & marketplace settlement matching).
   - **Multi-Currency Reconciliation (`P-02`):** Support cross-border invoices for small exporters/importers (`P00-009` §2 #8) with realized/unrealized FX variance tracking.
   - **Advanced Supplier Management (`P-04`):** Vendor reliability scorecards (% on-time delivery, % error-free invoices, average dispute resolution time).
   - **Multi-Location Operations:** Branch/warehouse-level budgets, approval routing, and consolidated group reporting.
2. **AI Expansion:**
   - **Improved Document Understanding:** Layout-adaptive extraction for handwritten regional challans and multi-page consolidated statements (`IH-02` Phase 2).
   - **Statistical & ML Anomaly Detection (`S-02`):** Detect subtle price drift across months, unusual billing frequency, split-invoice threshold evasion, and phantom-vendor bank-account changes.
3. **Integrations & Platform:**
   - **Native Mobile Applications (iOS & Android):** Offline-capable field capture for drivers/warehouse/site staff + push notifications for Owner approvals.
   - **Open Banking / Account Aggregator (AA) Feeds:** Consented, read-only bank transaction feeds (India RBI Account Aggregator, UK Open Banking, US Plaid/Finicity) — always opt-in, never credential-scraping.
   - **E-Commerce & Inventory Integrations:** Connectors for **Shopify, Amazon/Flipkart settlements, Razorpay/Stripe**, and **Zoho Inventory / Cin7**.
   - **Public Developer APIs & Webhooks (`P-06`):** OAuth 2.0 REST APIs for custom internal workflows and third-party add-ons.

---

## 4. Long-Term Product Vision (V3.0+ Speculative Horizon)

**Theme:** *The Financial Evidence Ecosystem for Small Businesses.*  
**Confidence Level:** **Speculative** — Requires validated V2.0 scale; must never compromise V1 simplicity (`T-01`).

1. **Zero-Friction Supplier & Customer Portals:**
   - Magic-link collaborative portals (`P-05`) where suppliers view open discrepancy threads, upload missing credit notes/PODs, and track payment-readiness status — and customers download verified `Invoice + POD` bundles.
2. **Customer Financial Intelligence & Predictive Cash Flow:**
   - Forecast cash-in/cash-out (`P-03`) using historical payment delays, open PO commitments, and customer payment behavior scoring.
3. **Mid-Market ERP Connectors & Enterprise Governance:**
   - Connectors for **NetSuite, SAP Business One, Odoo, Microsoft Dynamics**; custom drag-and-drop workflow builder, granular attribute-based permissions, SOC 2 / ISO 27001 enterprise compliance packs, and multi-entity consolidated audit reporting.
4. **Partner Ecosystem & Accountant Marketplace:**
   - Certified CA/Bookkeeper directory, industry template marketplace, and embedded compliance-partner connectors (e.g., ClearTax/Avalara evidence handoff).

---

## 5. Comprehensive Expansion Evaluation Matrix (All 28 Capabilities)

> Rating Scale: **Low / Medium / High / Very High**. Stages: `V1.5` (Near-term), `V2.0` (Medium-term), `V3.0+` (Speculative).

### 5.1 Product Expansion

| Capability | Customer Value | Technical Complexity | Infra Cost | Dependencies | Security Implications | Market Opportunity | Stage |
|---|---|---|---|---|---|---|---|
| **Advanced AP & AR Automation** (Partials, 1:N Splits, O2C) | **High** | Medium | Low | `FR-FIN-01/03`, `FR-PRC-03` | Atomic allocation integrity | Unlocks Wholesale & B2B Services | **V1.5** |
| **Multi-Entity Business Mgmt** (CA Practice Switcher) | **High** | Medium | Low | `FR-ORG-01`, `NFR-TNT-01` | Strict cross-tenant isolation | Unlocks CA distribution channel | **V1.5** |
| **Multi-Currency Reconciliation** | **Medium-High** | Medium-High | Low | FX rate feed + base currency model | Rounding/FX audit precision | Unlocks Exporters/Importers & SaaS | **V2.0** |
| **Advanced Supplier Management** (Scorecards) | **Medium** | Low-Medium | Low | 6+ months historical discrepancy data | Supplier data privacy | Retention & procurement stickiness | **V2.0** |
| **Customer Financial Intelligence** (Cash Forecasting) | **Medium** | High | Medium | AR history + PO commitments | Financial PII sensitivity | Executive upsell tier | **V3.0+** *(Speculative)* |
| **Industry-Specific Workflows** (Construction/Hosp/Ecom) | **High** | Medium-High | Low | Core rule engine (`C-08`) | Industry-specific compliance rules | Expands TAM beyond Wholesale/Retail | **V2.0** |

### 5.2 AI Expansion

| Capability | Customer Value | Technical Complexity | Infra Cost | Dependencies | Security Implications | Market Opportunity | Stage |
|---|---|---|---|---|---|---|---|
| **Improved Doc Understanding** (Handwriting/Multi-page) | **High** | High | **High** (VLM GPU/API) | `FR-DOC-04`, tiered routing (`NFR-CST-01`) | Zero third-party AI training on customer PII | Solves India challans & messy receipts | **V2.0** |
| **Intelligent Entity Resolution** (Graph + Alias ML) | **High** | Medium | Low-Medium | `FR-INT-01` + user feedback loop | Prevent false auto-merges across entities | Core differentiator vs. QBO/Xero | **V1.5 / V2.0** |
| **Anomaly Detection** (Price Drift / Phantom Vendors) | **High** | High | Medium | Sufficient historical baseline per tenant | Alert fatigue vs. fraud-risk liability | Strong differentiator for Owners/Auditors | **V2.0** |
| **Automated Discrepancy Explanations** (NL Summaries) | **Medium-High** | Low-Medium | Low | `FR-INT-03` structured diff | Prompt-injection / hallucination guardrails | Cuts bookkeeper investigation time | **V1.5** |
| **Assisted Reconciliation Recommendations** | **High** | Medium | Low-Medium | `FR-INT-02` confidence model | Must remain human-confirmed (`BR-06`) | Boosts match rate from 75% → 90%+ | **V1.5** |

### 5.3 Integrations

| Capability | Customer Value | Technical Complexity | Infra Cost | Dependencies | Security Implications | Market Opportunity | Stage |
|---|---|---|---|---|---|---|---|
| **Accounting Platforms** (Zoho, QBO, Xero, Tally Bridge) | **Very High** | High (Tally desktop) | Low | `FR-PRC-01/02/03`, OAuth | OAuth token vaulting; least-privilege scopes | Essential to eliminate CSV friction | **V1.5** |
| **Banking Data Providers** (RBI AA, Open Banking, Plaid) | **High** | High | Medium | Regulatory/aggregator approval | Explicit consent; zero credential storage | Real-time bank recon | **V2.0** |
| **Payment Providers** (Razorpay, Stripe Settlement Sync) | **High** | Medium | Low | `FR-FIN-03/07` | Webhook signature verification | Unlocks D2C & Online SMBs | **V2.0** |
| **Inventory Management Systems** (Zoho Inv, Cin7) | **Medium-High** | Medium | Low | `FR-PRC-04`, `FR-DLV-01` | SKU/cost data protection | Deepens Wholesale/Retail 3-way match | **V2.0** |
| **E-Commerce Systems** (Shopify, Amazon/Flipkart) | **Medium-High** | High | Medium | `FR-FIN-02/07` | Marketplace API compliance | High-volume seller segment | **V2.0** |
| **ERP Platforms** (NetSuite, SAP B1, Odoo) | **Medium** *(Mid-mkt)* | Very High | Medium | Multi-entity & custom workflows | Enterprise SSO & SOX audit readiness | Up-market ACV expansion | **V3.0+** *(Speculative)* |

### 5.4 Platform Expansion

| Capability | Customer Value | Technical Complexity | Infra Cost | Dependencies | Security Implications | Market Opportunity | Stage |
|---|---|---|---|---|---|---|---|
| **Accountant Portal** (Multi-Client Practice Hub) | **Very High** | Medium | Low | `FR-ORG-03` | Strict client-to-client isolation | #1 B2B2B growth engine | **V1.5** |
| **Mobile Applications** (iOS & Android Native) | **High** | High | Low-Medium | Offline queue + REST API | Device biometrics; local cache encryption | Warehouse, Construction & Restaurant UX | **V2.0** |
| **Developer APIs & Webhooks** | **Medium-High** | Medium | Low | `NFR-IOP-01`, rate limiting | API key scoping; OAuth 2.0 | Enables custom & agency workflows | **V2.0** |
| **Supplier Portal** (Magic-Link Dispute & Upload) | **Medium** | Medium-High | Low | `FR-INT-06`, external auth | Strict single-transaction isolation | Faster dispute closure | **V3.0+** *(Speculative)* |
| **Customer Portal** (Shared Invoice + POD View) | **Low-Medium** | Medium | Low | `FR-FIN-02`, `FR-DLV-02` | External link expiry & scoping | Reduces AR collection friction | **V3.0+** *(Speculative)* |
| **Partner Ecosystem** (App/Template Marketplace) | **Low-Medium** | High | Medium | Public API + Partner billing | Third-party app vetting | Long-term platform moat | **V3.0+** *(Speculative)* |

### 5.5 Enterprise Expansion

| Capability | Customer Value | Technical Complexity | Infra Cost | Dependencies | Security Implications | Market Opportunity | Stage |
|---|---|---|---|---|---|---|---|
| **Multi-Location Operations** (Branch Budgets/Routing) | **Medium-High** | Medium | Low | `FR-ORG-03/06` | Branch-level RBAC | Multi-outlet Retail & Hospitality | **V2.0** |
| **Advanced Permissions** (Attribute-Based / Custom Roles) | **Medium** | Medium | Low | `FR-ORG-06`, `FR-GOV-03` | Complex policy testing to prevent leaks | Larger 50–250 person SMBs | **V3.0+** *(Speculative)* |
| **Custom Workflows** (Visual Rule Builder) | **Medium** | High | Medium | Industry rule engine (`IH-08`) | Misconfigured rules bypassing controls | Mid-market customization | **V3.0+** *(Speculative)* |
| **Advanced Audit Controls** (SAML SSO, SIEM, WORM Legal Hold) | **Medium** *(Enterprise)* | High | Medium | `FR-GOV-02` | Enterprise compliance (SOC 2 Type II / ISO) | Required for mid-market procurement | **V3.0+** *(Speculative)* |
| **Enterprise Reporting** (Cross-Entity Consolidated BI) | **Medium** | Medium-High | Medium | Multi-entity + Multi-currency | Consolidated financial PII | Multi-subsidiary groups | **V3.0+** *(Speculative)* |

---

## 6. Feature Dependency Timeline

```mermaid
flowchart LR
    subgraph V1["V1.0 — MVP (Beachhead AP)"]
        A1["AP Evidence Chain\n(2/3-Way + Dup Shield)"]
        A2["CSV/OFX Bank + UPI\n1:1 Recon"]
        A3["Basic RBAC + Audit Vault"]
    end

    subgraph V15["V1.5 — Commercial Depth (Near-Term)"]
        B1["Partial Deliveries,\nTDS & 1:N Splits"]
        B2["AR / O2C Matching"]
        B3["CA Multi-Entity\nAccountant Portal"]
        B4["Accounting Sync\n(Tally/Zoho/QBO/Xero)"]
        B5["NL Explanations &\nAssisted Match"]
    end

    subgraph V2["V2.0 — Platform & Industry Scale"]
        C1["Industry Packs\n(Const/Hosp/Ecom)"]
        C2["Multi-Currency &\nMulti-Location"]
        C3["Native Mobile Apps\n& Open Banking/AA"]
        C4["Anomaly Detection &\nHandwriting VLM"]
        C5["Public Developer API\n& Payment/Inv Sync"]
    end

    subgraph V3["V3.0+ — Speculative Ecosystem"]
        D1["Supplier & Customer\nMagic-Link Portals"]
        D2["ERP Connectors &\nCustom Rule Builder"]
        D3["Predictive Cash BI &\nEnterprise SSO/Audit"]
    end

    A1 --> B1
    A2 --> B2
    A3 --> B3
    A1 --> B4
    A1 --> B5

    B1 --> C1
    B2 --> C2
    B3 --> C2
    B4 --> C5
    B5 --> C4
    A2 --> C3

    C1 --> D2
    C2 --> D3
    C5 --> D1
```

---

*End of Document P00-015*

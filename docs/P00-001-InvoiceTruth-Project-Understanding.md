# P00-001 — InvoiceTruth: Complete Project Understanding & Product Deconstruction

**Document ID:** P00-001  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — Strategy & Architecture  

---

> [!NOTE]
> Throughout this document, every statement is tagged with one of three evidence levels:
> - **[CONFIRMED]** — Explicitly stated in the project brief.
> - **[ASSUMPTION]** — Reasonable inference not yet validated with stakeholders.
> - **[HYPOTHESIS]** — Speculative interpretation requiring deliberate investigation.

---

## Table of Contents

1. [Project Definition Document](#1-project-definition-document)
2. [Product Vision Document](#2-product-vision-document)
3. [Problem Statement](#3-problem-statement)
4. [Product Capability Map](#4-product-capability-map)
5. [Stakeholder Overview](#5-stakeholder-overview)
6. [Document Taxonomy](#6-document-taxonomy)
7. [Workflow Overview](#7-workflow-overview)
8. [Assumptions Register](#8-assumptions-register)
9. [Open Decisions Register](#9-open-decisions-register)
10. [Product Scope Statement](#10-product-scope-statement)

---

## 1. Project Definition Document

### 1.1 Product Name

**InvoiceTruth**

### 1.2 Plain-Language Explanation

InvoiceTruth is a software platform that helps small businesses answer one deceptively simple question: **"Does what I was billed for match what I ordered, what I received, and what I paid?"**

Today, a small business owner might receive an invoice from a supplier, compare it against a purchase order filed in a spreadsheet, check a delivery receipt kept in a WhatsApp photo, verify the bank debit on a statement downloaded as a PDF, and then try to match all of these against their accounting ledger. Each document lives in a different system, format, and channel. The owner — or a part-time bookkeeper — does this manually, repeatedly, across dozens of transactions per week.

InvoiceTruth intends to:
1. **Collect** financial documents from wherever they currently live (email, messaging apps, paper scans, accounting software, bank portals).
2. **Read** those documents using intelligent extraction (OCR, parsing, structured import).
3. **Understand** what each document represents (invoice, receipt, PO, delivery note, credit note, bank entry).
4. **Match** related documents together — linking the invoice to its purchase order, delivery evidence, payment, and bank debit.
5. **Flag** discrepancies — price mismatches, missing deliveries, duplicate charges, unmatched payments.
6. **Provide confidence** — give the business owner a clear, trustworthy picture of their financial position.

### 1.3 Central Operational Problem

**[CONFIRMED]** Businesses cannot reliably reconcile invoices, purchase orders, delivery evidence, receipts, supplier records, customer payments, and bank transactions distributed across disconnected channels.

This is not merely a technology problem. It is a **trust and visibility** problem. The business owner today operates with partial information, delayed verification, and no systematic way to detect errors, fraud, or leakage until it is too late.

The problem has four dimensions:

| Dimension | Description |
|---|---|
| **Fragmentation** | Documents are scattered across email, paper, WhatsApp, portals, accounting systems, bank sites. |
| **Format Heterogeneity** | Invoices come as PDFs, photos, emails, structured XML, or printed paper. No common schema exists. |
| **Temporal Misalignment** | A PO might be created in January, the delivery in February, the invoice in March, and the payment in April. Matching across time is hard. |
| **Volume vs. Capacity** | Small businesses lack dedicated staff for reconciliation, so errors accumulate silently. |

### 1.4 Target Market

**[CONFIRMED]** Small businesses across multiple industries.

**[ASSUMPTION]** This likely includes but is not limited to:
- Retail and e-commerce
- Wholesale and distribution
- Hospitality and food service
- Construction and trades
- Professional services
- Manufacturing (small-scale)
- Healthcare practices
- Agriculture and farm operations

> [!IMPORTANT]
> The brief explicitly states that not all industries require identical workflows. This means InvoiceTruth must be designed with **workflow variability** as a first-class architectural concern, not an afterthought.

---

## 2. Product Vision Document

### 2.1 Vision Statement

**[CONFIRMED]** Build an intelligent financial evidence and reconciliation ecosystem for small businesses across multiple industries.

### 2.2 Vision Decomposition

The vision contains five embedded promises:

| Word | Implication |
|---|---|
| **Intelligent** | The system must go beyond simple data storage. It must infer, suggest, learn, and detect. It implies ML/AI capabilities. |
| **Financial evidence** | Documents are not merely records — they are *evidence*. This implies provenance tracking, immutability, auditability, and chain-of-custody semantics. |
| **Reconciliation** | The act of systematically proving (or disproving) that two or more records agree. This is the core value proposition. |
| **Ecosystem** | Not a single tool, but a connected system of capabilities, integrations, and potentially third-party extensions. |
| **Multiple industries** | The platform must accommodate domain-specific variations in documents, terminology, workflows, compliance, and business logic. |

### 2.3 Strategic Positioning

```mermaid
flowchart LR
    subgraph Current["Current State (Pain)"]
        A["Manual matching"] --> B["Missed discrepancies"]
        B --> C["Cash leakage"]
        C --> D["Tax/audit risk"]
    end
    subgraph Future["Future State (InvoiceTruth)"]
        E["Automated capture"] --> F["Intelligent matching"]
        F --> G["Proactive alerts"]
        G --> H["Financial confidence"]
    end
    Current -->|"InvoiceTruth bridges"| Future
```

### 2.4 Value Proposition (by Persona)

| Persona | Core Value |
|---|---|
| Business Owner | "I know exactly what I owe, what I'm owed, and whether everything adds up — without chasing paper." |
| Bookkeeper / Accountant | "Reconciliation that used to take days now takes minutes, and nothing falls through the cracks." |
| Auditor / Compliance Officer | "Every financial claim has a traceable chain of evidence." |
| Supplier / Vendor | "Disputes are resolved faster because both sides can see the same evidence." |

---

## 3. Problem Statement

### 3.1 Formal Problem Statement

> Small businesses across multiple industries face a systematic inability to reconcile financial documents — invoices, purchase orders, delivery evidence, receipts, supplier records, customer payments, and bank transactions — because these documents are:
>
> 1. Created and stored in **disconnected channels** (email, paper, messaging, portals, accounting software).
> 2. Represented in **heterogeneous formats** (PDF, image, structured data, free-text).
> 3. Linked by **implicit relationships** that require human judgment to establish.
> 4. Spread across **different time horizons**, making temporal matching difficult.
>
> As a result, businesses experience undetected billing errors, duplicate payments, missing deliveries, cash-flow opacity, audit exposure, and an inability to systematically trust their own financial records.

### 3.2 Problem Layers

```mermaid
flowchart TD
    P1["Layer 1: Document Capture\n'I can't get all my documents into one place'"]
    P2["Layer 2: Document Understanding\n'I can't read/extract data from all formats'"]
    P3["Layer 3: Entity Resolution\n'I can't tell which supplier, item, or transaction a document refers to'"]
    P4["Layer 4: Matching & Reconciliation\n'I can't systematically prove documents agree'"]
    P5["Layer 5: Exception Management\n'When things don't match, I don't know what to do'"]
    P6["Layer 6: Insight & Confidence\n'I can't see the big picture or trust my numbers'"]
    P1 --> P2 --> P3 --> P4 --> P5 --> P6
```

Each layer depends on the one above it. A failure at Layer 2 (extraction) cascades into incorrect matching at Layer 4.

---

## 4. Product Capability Map

### 4.1 Core vs. Supporting Capabilities

> [!IMPORTANT]
> Core capabilities are those without which InvoiceTruth ceases to be InvoiceTruth. Supporting capabilities enhance the product but are not the defining value proposition.

#### Core Capabilities (Must Build)

| ID | Capability | Description |
|---|---|---|
| **C-01** | **Document Ingestion** | Accept financial documents from multiple channels (email, upload, scan, API) and multiple formats (PDF, image, structured data). |
| **C-02** | **Intelligent Data Extraction** | Use OCR and intelligent parsing to extract structured fields (amounts, dates, line items, parties, references) from unstructured documents. |
| **C-03** | **Document Classification** | Automatically identify document type (invoice, PO, receipt, delivery note, credit note, bank statement, etc.). |
| **C-04** | **Entity Resolution** | Identify and link business entities across documents — match "ABC Supplies Ltd" in an invoice to "ABC Supplies" in a PO, to "ABCSUP" in a bank statement. |
| **C-05** | **Financial Reconciliation Engine** | Systematically compare related documents to establish agreement or discrepancy: PO ↔ Invoice ↔ Delivery ↔ Payment ↔ Bank. |
| **C-06** | **Discrepancy Detection & Alerting** | Identify mismatches (price, quantity, date, party, amount) and surface them proactively with severity classification. |
| **C-07** | **Evidence Linking & Provenance** | Maintain an immutable, auditable chain linking every document to the transaction it supports. |
| **C-08** | **Multi-Industry Workflow Adaptation** | Support domain-specific variations in reconciliation logic, document types, and business rules. |

#### Supporting Capabilities (Should Build)

| ID | Capability | Description |
|---|---|---|
| **S-01** | **Workflow Automation** | Automate repetitive reconciliation steps, approval routing, and follow-up actions. |
| **S-02** | **Anomaly Detection** | Use statistical and ML-based methods to detect unusual patterns — duplicate invoices, price drift, phantom vendors. |
| **S-03** | **Business Intelligence & Reporting** | Provide dashboards, trend analysis, cash-flow projections, and reconciliation health metrics. |
| **S-04** | **Supplier/Customer Management** | Maintain a master registry of trading partners with cross-document identity consolidation. |
| **S-05** | **Bank Integration** | Import bank statements and transaction feeds for automated payment matching. |
| **S-06** | **Accounting System Integration** | Sync with QuickBooks, Xero, Tally, Zoho Books, and similar platforms. |
| **S-07** | **Communication Trail** | Log and link emails, messages, and notes related to a transaction for dispute resolution context. |
| **S-08** | **Compliance & Audit Support** | Generate audit-ready evidence packages and compliance reports (GST, VAT, tax authority formats). |

#### Peripheral Capabilities (Could Build Later)

| ID | Capability | Description |
|---|---|---|
| **P-01** | **Mobile Capture** | Camera-based document capture with on-device preprocessing. |
| **P-02** | **Multi-Currency & Multi-Language** | Handle invoices in different currencies, languages, and regional formats. |
| **P-03** | **Predictive Cash Flow** | Forecast payment timing and cash position based on historical patterns. |
| **P-04** | **Supplier Scoring** | Rate suppliers on reliability, accuracy, and payment behaviour. |
| **P-05** | **Collaborative Portal** | Allow suppliers and customers to view shared evidence and resolve disputes online. |
| **P-06** | **API Marketplace** | Enable third-party integrations via a public API. |

### 4.2 Capability Dependency Map

```mermaid
flowchart TD
    C01["C-01: Document Ingestion"] --> C02["C-02: Data Extraction"]
    C01 --> C03["C-03: Document Classification"]
    C02 --> C04["C-04: Entity Resolution"]
    C03 --> C04
    C04 --> C05["C-05: Reconciliation Engine"]
    C02 --> C05
    C05 --> C06["C-06: Discrepancy Detection"]
    C05 --> C07["C-07: Evidence Linking"]
    C08["C-08: Multi-Industry Adaptation"] -.->|"Configures"| C05
    C08 -.->|"Configures"| C03
    C08 -.->|"Configures"| C06

    S01["S-01: Workflow Automation"] --> C05
    S02["S-02: Anomaly Detection"] --> C06
    S03["S-03: BI & Reporting"] --> C05
    S05["S-05: Bank Integration"] --> C01
    S06["S-06: Accounting Integration"] --> C01
    S04["S-04: Supplier/Customer Mgmt"] --> C04

    style C01 fill:#2d6a4f,color:#fff
    style C02 fill:#2d6a4f,color:#fff
    style C03 fill:#2d6a4f,color:#fff
    style C04 fill:#2d6a4f,color:#fff
    style C05 fill:#2d6a4f,color:#fff
    style C06 fill:#2d6a4f,color:#fff
    style C07 fill:#2d6a4f,color:#fff
    style C08 fill:#2d6a4f,color:#fff
    style S01 fill:#40916c,color:#fff
    style S02 fill:#40916c,color:#fff
    style S03 fill:#40916c,color:#fff
    style S04 fill:#40916c,color:#fff
    style S05 fill:#40916c,color:#fff
    style S06 fill:#40916c,color:#fff
```

---

## 5. Stakeholder Overview

### 5.1 Participating Business Entities

| Entity | Role in Ecosystem | Key Documents Generated/Consumed |
|---|---|---|
| **Business Owner / Operator** | Primary user. Seeks financial clarity and confidence. | Consumes dashboards, alerts, reconciliation reports. |
| **Bookkeeper / Accountant** | Operational user. Performs and reviews reconciliation. | Generates journal entries; consumes all document types. |
| **Supplier / Vendor** | External party. Sends invoices, delivery notes, credit notes. | Generates invoices, delivery notes, quotes, credit notes. |
| **Customer / Client** | External party. Receives invoices, makes payments. | Generates purchase orders, payment confirmations. |
| **Bank / Financial Institution** | External system. Provides statements and transaction feeds. | Generates bank statements, transaction notifications. |
| **Tax Authority / Regulator** | External stakeholder. Requires compliance evidence. | Consumes tax returns, audit evidence packages. |
| **Auditor (Internal/External)** | Verification role. Reviews evidence chains. | Consumes reconciliation reports, evidence trails. |
| **Delivery / Logistics Provider** | External party. Provides delivery proof. | Generates delivery receipts, proof-of-delivery photos, waybills. |
| **Accounting Software** | External system. Source-of-truth for ledger data. | Generates/consumes chart of accounts, journal entries, trial balance. |
| **Payment Processor** | External system. Processes card/digital payments. | Generates payment confirmations, settlement reports. |

### 5.2 Stakeholder Influence & Interest Matrix

```mermaid
flowchart LR
    subgraph HighInfluence["High Influence"]
        A["Business Owner"]
        B["Accountant/Bookkeeper"]
    end
    subgraph MedInfluence["Medium Influence"]
        C["Supplier"]
        D["Customer"]
        E["Tax Authority"]
    end
    subgraph LowInfluence["Low Influence"]
        F["Bank"]
        G["Auditor"]
        H["Logistics Provider"]
    end
```

> **[ASSUMPTION]** The primary user is the business owner or their bookkeeper. Suppliers, customers, and banks are external data sources — they interact with InvoiceTruth indirectly through the documents they produce.

---

## 6. Document Taxonomy

### 6.1 Major Document Categories

| Category | Document Type | Source | Format(s) | Key Fields |
|---|---|---|---|---|
| **Procurement** | Purchase Order (PO) | Business (outbound) | PDF, structured, email | PO number, supplier, line items, quantities, prices, date, terms |
| **Procurement** | Quotation / Estimate | Supplier (inbound) | PDF, email | Quote number, supplier, line items, prices, validity |
| **Procurement** | Goods Received Note (GRN) | Business (internal) | Paper scan, app | GRN number, PO ref, items received, quantities, condition, date |
| **Billing** | Invoice (Supplier) | Supplier (inbound) | PDF, image, email, XML/EDI | Invoice number, supplier, line items, amounts, tax, PO ref, due date |
| **Billing** | Invoice (Customer) | Business (outbound) | PDF, structured | Invoice number, customer, line items, amounts, tax, due date |
| **Billing** | Credit Note | Either party | PDF, email | Credit note number, original invoice ref, amount, reason |
| **Billing** | Debit Note | Either party | PDF, email | Debit note number, original invoice ref, amount, reason |
| **Delivery** | Delivery Note / Challan | Supplier or logistics | Paper, PDF, photo | Delivery number, items, quantities, receiver signature, date |
| **Delivery** | Proof of Delivery (POD) | Logistics provider | Photo, PDF, app | Delivery ID, timestamp, GPS, signature, photo |
| **Payment** | Payment Receipt | Supplier (inbound) | PDF, email | Receipt number, invoice ref, amount paid, date, mode |
| **Payment** | Payment Voucher | Business (outbound) | Paper, PDF | Voucher number, payee, amount, purpose, authorization |
| **Banking** | Bank Statement | Bank | PDF, CSV, OFX, MT940 | Account, date range, transactions (date, description, amount, balance) |
| **Banking** | Bank Transaction Alert | Bank | SMS, email, push | Account, amount, date, narration |
| **Tax** | Tax Invoice (GST/VAT) | Either party | PDF, structured XML | GSTIN/VAT ID, HSN/SAC codes, tax breakdowns, place of supply |
| **Tax** | TDS Certificate | Payer | PDF | TAN, PAN, deductee, amount, section |
| **Contract** | Service Agreement | Either party | PDF, Word | Parties, scope, payment terms, duration, penalties |
| **Internal** | Expense Report | Employee | App, spreadsheet | Employee, items, amounts, receipts, approval |
| **Internal** | Petty Cash Voucher | Business | Paper | Amount, purpose, authorized by, date |

### 6.2 Document Relationship Model

```mermaid
erDiagram
    PURCHASE_ORDER ||--o{ INVOICE : "fulfilled by"
    PURCHASE_ORDER ||--o{ DELIVERY_NOTE : "delivered against"
    INVOICE ||--o{ CREDIT_NOTE : "adjusted by"
    INVOICE ||--o{ DEBIT_NOTE : "adjusted by"
    INVOICE ||--o{ PAYMENT : "settled by"
    PAYMENT ||--|| BANK_TRANSACTION : "reflected in"
    DELIVERY_NOTE ||--o| PROOF_OF_DELIVERY : "confirmed by"
    QUOTATION ||--o| PURCHASE_ORDER : "accepted as"
    INVOICE ||--o| TAX_FILING : "reported in"
    SERVICE_AGREEMENT ||--o{ INVOICE : "billed under"
```

### 6.3 Document Lifecycle States

**[ASSUMPTION]** Each document progresses through lifecycle states that affect its reconciliation eligibility:

`Received → Queued → Extracting → Extracted → Classified → Matched → Reconciled → Archived`

Branch states: `Extraction Failed`, `Unmatched`, `Disputed`, `Void/Cancelled`

---

## 7. Workflow Overview

### 7.1 All Identified Financial and Operational Workflows

#### Primary Workflows (Revenue & Reconciliation)

| ID | Workflow | Description | Key Trigger |
|---|---|---|---|
| **W-01** | **Procure-to-Pay (P2P) Reconciliation** | Match PO → Invoice → Delivery → Payment → Bank debit. The classic three-way (or N-way) match. | Invoice received |
| **W-02** | **Order-to-Cash (O2C) Reconciliation** | Match Customer PO → Outbound Invoice → Delivery → Customer Payment → Bank credit. | Payment received or overdue |
| **W-03** | **Bank Reconciliation** | Match every bank transaction to a corresponding business document (invoice, payment, expense, transfer). | Bank statement imported |
| **W-04** | **Expense Reconciliation** | Match expense claims to receipts, approvals, and bank debits. | Expense report submitted |
| **W-05** | **Credit/Debit Note Reconciliation** | Match credit/debit notes to original invoices and verify adjusted payment amounts. | Credit/debit note received |

#### Supporting Workflows

| ID | Workflow | Description |
|---|---|---|
| **W-06** | **Document Ingestion & Triage** | Receive documents from all channels, extract data, classify, and route to the appropriate reconciliation workflow. |
| **W-07** | **Entity Resolution & Master Data Management** | Continuously resolve and consolidate entity identities (suppliers, customers, items) across documents. |
| **W-08** | **Discrepancy Investigation** | When a mismatch is detected, present evidence to the user, capture resolution decisions, and update records. |
| **W-09** | **Duplicate Detection** | Identify and flag potential duplicate invoices, payments, or deliveries. |
| **W-10** | **Approval & Authorization** | Route high-value or exception transactions for review and approval before reconciliation is finalized. |
| **W-11** | **Anomaly Investigation** | When statistical anomalies are detected (unusual amounts, frequency changes, new payees), trigger investigation workflows. |
| **W-12** | **Audit Trail Generation** | Continuously build and maintain an immutable evidence chain for every reconciliation decision. |
| **W-13** | **Reporting & Dashboard Refresh** | Aggregate reconciliation status, exception rates, cash-flow positions, and other KPIs for real-time dashboards. |

#### Industry-Specific Workflow Variations **[HYPOTHESIS]**

| Industry | Variation |
|---|---|
| **Retail** | High-volume, low-value transactions; return/refund reconciliation; POS integration. |
| **Construction** | Progress billing; retention holdbacks; milestone-based POs; material delivery tracking. |
| **Hospitality** | Daily revenue reconciliation; tip pooling; multi-outlet consolidation; perishable goods GRN. |
| **Professional Services** | Time-based billing; retainer reconciliation; milestone invoicing against SOWs. |
| **Wholesale/Distribution** | Bulk POs with partial deliveries; volume discounts; trade credit management. |
| **Healthcare** | Insurance claim matching; co-pay reconciliation; regulatory billing codes. |

### 7.2 Workflow Dependency Map

```mermaid
flowchart TD
    W06["W-06: Document Ingestion"] --> W07["W-07: Entity Resolution"]
    W06 --> W09["W-09: Duplicate Detection"]
    W07 --> W01["W-01: P2P Reconciliation"]
    W07 --> W02["W-02: O2C Reconciliation"]
    W07 --> W03["W-03: Bank Reconciliation"]
    W07 --> W04["W-04: Expense Reconciliation"]
    W07 --> W05["W-05: Credit/Debit Reconciliation"]
    W01 --> W08["W-08: Discrepancy Investigation"]
    W02 --> W08
    W03 --> W08
    W04 --> W08
    W05 --> W08
    W08 --> W10["W-10: Approval & Authorization"]
    W01 --> W12["W-12: Audit Trail"]
    W02 --> W12
    W03 --> W12
    W08 --> W12
    W12 --> W13["W-13: Reporting & Dashboards"]
    W01 --> W11["W-11: Anomaly Investigation"]
    W02 --> W11
    W03 --> W11
    W11 --> W08

    style W06 fill:#1b4332,color:#fff
    style W07 fill:#1b4332,color:#fff
    style W01 fill:#2d6a4f,color:#fff
    style W02 fill:#2d6a4f,color:#fff
    style W03 fill:#2d6a4f,color:#fff
    style W04 fill:#40916c,color:#fff
    style W05 fill:#40916c,color:#fff
    style W08 fill:#52b788,color:#000
    style W09 fill:#52b788,color:#000
    style W10 fill:#52b788,color:#000
    style W11 fill:#52b788,color:#000
    style W12 fill:#74c69d,color:#000
    style W13 fill:#74c69d,color:#000
```

**Critical dependency chain:** W-06 → W-07 → W-01/02/03 → W-08 → W-12

If Document Ingestion (W-06) or Entity Resolution (W-07) fails, **all downstream reconciliation is blocked**.

---

## 8. Assumptions Register

> [!WARNING]
> These assumptions must be validated with stakeholders before architecture decisions are made. An incorrect assumption at this stage can cascade into expensive rework.

| ID | Assumption | Risk if Wrong | Validation Method |
|---|---|---|---|
| **A-01** | The primary user is the business owner or a bookkeeper, not a finance team. | UI complexity and workflow design may be wrong; enterprise-grade features may be needed. | Stakeholder interviews. |
| **A-02** | Most small businesses have fewer than 500 reconcilable transactions per month. | System sizing, pricing, and performance targets may be incorrect. | Market research; early user surveys. |
| **A-03** | Documents arrive primarily via email, file upload, and camera scan. | If significant volume comes from EDI, API, or messaging (WhatsApp), ingestion architecture must change. | Channel usage survey. |
| **A-04** | The business already has some form of accounting software (QuickBooks, Xero, Tally, etc.). | If not, InvoiceTruth may need basic ledger capabilities, expanding scope significantly. | Market survey. |
| **A-05** | Reconciliation rules differ by industry but share a common underlying model. | If reconciliation logic is fundamentally different per industry, a rules engine may be insufficient; per-industry modules may be needed. | Industry workflow analysis. |
| **A-06** | Bank statement data can be obtained in machine-readable formats (CSV, OFX, MT940). | If only PDF statements are available, bank reconciliation depends heavily on OCR accuracy. | Integration research by geography. |
| **A-07** | Tax compliance requirements (GST, VAT, etc.) vary by jurisdiction. | A single tax model will not work. Localization is a first-class concern. | Regulatory analysis. |
| **A-08** | Users are willing to adopt a new tool alongside (not replacing) their accounting software. | If users expect InvoiceTruth to replace their accounting software, scope changes dramatically. | User interviews. |
| **A-09** | Multi-tenancy is required from day one (SaaS model). | If single-tenant or on-premises deployment is needed, infrastructure architecture differs. | Business model validation. |
| **A-10** | English is the primary language for V1; other languages are future scope. | If initial target markets include non-English regions, OCR and NLP must be multilingual from the start. | Market strategy review. |
| **A-11** | Internet connectivity is reliably available to users. | Offline-first architecture requirements change the technology approach significantly. | Target market infrastructure assessment. |
| **A-12** | A single document belongs to exactly one reconciliation transaction. | If documents are reused across transactions (e.g., blanket POs), the matching model must support many-to-many. | Domain expert review. |
| **A-13** | The system handles documents in a single base currency per business, with foreign currency as an exception. | If multi-currency is common, exchange rate management and currency reconciliation become core. | Market analysis. |
| **A-14** | Users will trust AI-driven extraction and matching after a learning period. | If trust is low, the system may need a prolonged "human-in-the-loop" phase, affecting automation ROI. | User testing. |

---

## 9. Open Decisions Register

> [!CAUTION]
> These decisions are unresolved and will directly shape architecture, cost, timeline, and market positioning. They should be resolved before detailed design begins.

### 9.1 Strategic Decisions

| ID | Decision | Options Under Consideration | Impact | Owner |
|---|---|---|---|---|
| **D-01** | **Target geography for V1** | (a) India-first (b) US/UK-first (c) Geography-agnostic | Tax compliance, currency, language, bank integration, regulatory requirements. | Product/Business |
| **D-02** | **Deployment model** | (a) Cloud SaaS (b) On-premises (c) Hybrid | Infrastructure, security, data residency, pricing, ops complexity. | Product/Engineering |
| **D-03** | **Pricing model** | (a) Per-user (b) Per-document/transaction (c) Tiered plans (d) Freemium | Revenue model, feature gating, growth strategy. | Business |
| **D-04** | **Industry prioritization for V1** | Which 1-2 industries to target first? | Workflow design, document templates, go-to-market, partnerships. | Product/Business |
| **D-05** | **Build vs. buy for OCR/extraction** | (a) Build custom models (b) Use cloud APIs (Google Vision, AWS Textract, Azure DI) (c) Hybrid | Cost, accuracy, latency, vendor lock-in, differentiation. | Engineering |
| **D-06** | **Relationship to accounting software** | (a) Complement (read-only integration) (b) Partial replacement (write-back capability) (c) Full replacement | Scope, competitive positioning, integration complexity. | Product |
| **D-07** | **Data residency and sovereignty** | Where is financial data stored? Per-country requirements? | Compliance, infrastructure, multi-region architecture. | Legal/Engineering |

### 9.2 Product Decisions

| ID | Decision | Options | Impact |
|---|---|---|---|
| **D-08** | **Matching confidence model** | (a) Binary match/no-match (b) Probabilistic confidence score (c) Tiered (auto/review/reject) | UX, trust, automation rate. |
| **D-09** | **Human-in-the-loop threshold** | At what confidence level does auto-reconciliation occur vs. human review? | Accuracy vs. efficiency tradeoff. |
| **D-10** | **Document retention policy** | How long are documents stored? Who owns the data? | Storage costs, compliance, data governance. |
| **D-11** | **Multi-entity support** | Can one user manage multiple businesses? How are they isolated? | Data model, permissions, billing. |
| **D-12** | **Offline capability** | Must the system work without internet? | Architecture (PWA, local-first, sync). |
| **D-13** | **Supplier/customer collaboration** | Do external parties get access? Limited or full? | Security model, UX, pricing. |
| **D-14** | **Notification channels** | Email, SMS, in-app, WhatsApp, push? | Integration complexity, cost per notification. |
| **D-15** | **Historical data migration** | Does V1 need to import years of historical documents? | Ingestion pipeline capacity, onboarding complexity. |
| **D-16** | **API-first or UI-first** | Is the product primarily an API platform with a UI, or a UI product with an API? | Architecture, developer experience, extensibility. |

### 9.3 Potential Contradictions & Tensions

| ID | Tension | Description |
|---|---|---|
| **T-01** | **Simplicity vs. Multi-industry** | The product targets small businesses (who want simplicity) across multiple industries (which demand complexity and variability). These pull in opposite directions. |
| **T-02** | **Intelligence vs. Trust** | AI-driven extraction and matching is a core value proposition, but small business owners may distrust automated financial decisions. |
| **T-03** | **Evidence immutability vs. Error Correction** | If documents are treated as immutable evidence, how are extraction errors corrected without breaking the audit trail? |
| **T-04** | **Ecosystem ambition vs. MVP scope** | The vision describes an "ecosystem," but V1 must ship with focused, achievable scope. |
| **T-05** | **Multi-channel ingestion vs. Quality control** | Accepting documents from anywhere (WhatsApp photos, email attachments, scanned paper) maximizes convenience but minimizes input quality. |
| **T-06** | **Real-time reconciliation vs. Batch economics** | Users want instant answers, but some reconciliation (bank statements, batch payments) is inherently periodic. |

---

## 10. Product Scope Statement

### 10.1 What InvoiceTruth IS

| Scope Area | Description |
|---|---|
| A **reconciliation platform** | Its core function is matching and verifying financial documents against each other. |
| A **document evidence system** | It captures, stores, and links financial documents as auditable evidence. |
| An **intelligent extraction tool** | It reads unstructured documents and converts them to structured, matchable data. |
| A **discrepancy detection system** | It proactively identifies mismatches, anomalies, and gaps in financial records. |
| A **multi-industry adaptable platform** | It supports workflow variation across industries through configurable rules, not hard-coding. |
| A **small-business-first product** | Its UX, pricing, and complexity are calibrated for businesses with limited finance staff. |

### 10.2 What InvoiceTruth Must NOT Attempt to Become

> [!CAUTION]
> These are explicit scope exclusions. Drifting into these areas would dilute the product, expand timelines, and confuse positioning.

| Anti-Scope | Reason |
|---|---|
| **A full accounting system** (general ledger, chart of accounts, journal entries, financial statements) | Competing with QuickBooks/Xero/Tally is a different business. InvoiceTruth complements, not replaces. |
| **An ERP system** (inventory management, production planning, HR, CRM) | ERP is an enterprise product category. InvoiceTruth is a focused reconciliation tool. |
| **A payment gateway or payment processor** | InvoiceTruth tracks payments, it does not process them. |
| **A banking application** | It consumes bank data, it does not provide banking services. |
| **A tax filing platform** | It provides evidence for tax compliance, it does not file returns. |
| **An e-invoicing compliance platform** (like ClearTax, Avalara) | It may integrate with such platforms but should not replicate their compliance engines. |
| **A document management system (DMS)** in the general sense | It manages *financial* documents for *reconciliation*, not all business documents for all purposes. |
| **An enterprise audit platform** | It supports audit readiness for small businesses, not SOX/COSO compliance for enterprises. |

### 10.3 Product Boundaries Diagram

```mermaid
flowchart TD
    subgraph InScope["✅ InvoiceTruth Scope"]
        I1["Document Ingestion & Extraction"]
        I2["Classification & Entity Resolution"]
        I3["N-Way Reconciliation"]
        I4["Discrepancy & Anomaly Detection"]
        I5["Evidence Trail & Audit Support"]
        I6["Dashboards & BI"]
        I7["Workflow Automation"]
        I8["Multi-Industry Rule Engine"]
    end

    subgraph Adjacent["⚠️ Integration Zone (Connect, Don't Build)"]
        A1["Accounting Software"]
        A2["Bank Feeds"]
        A3["Tax Filing"]
        A4["Payment Processors"]
        A5["E-Invoicing Platforms"]
    end

    subgraph OutOfScope["❌ Out of Scope"]
        O1["General Ledger"]
        O2["Inventory / ERP"]
        O3["Payment Processing"]
        O4["Banking Services"]
        O5["Tax Return Filing"]
        O6["Enterprise Audit / SOX"]
    end

    InScope <-->|"Integrates with"| Adjacent
    Adjacent -.-|"Does NOT build"| OutOfScope
```

### 10.4 V1 Scope Hypothesis **[HYPOTHESIS]**

Based on the brief, a reasonable V1 scope might focus on:

1. **Single industry** (e.g., retail/wholesale or professional services — pending D-04).
2. **Core P2P reconciliation** (W-01): PO ↔ Invoice ↔ Delivery ↔ Payment ↔ Bank.
3. **Document ingestion** via upload and email (not all channels).
4. **OCR extraction** for PDFs and images.
5. **Basic entity resolution** (supplier matching).
6. **Manual + assisted reconciliation** (confidence scoring with human review).
7. **Simple discrepancy alerting** (mismatch flagging, not predictive anomaly detection).
8. **Basic dashboard** (reconciliation status, outstanding items).

> This hypothesis must be validated against business priorities (decisions D-01, D-04, D-06).

---

## Appendix A: Glossary

| Term | Definition |
|---|---|
| **N-Way Match** | Comparing N related documents (e.g., 3-way match: PO ↔ Invoice ↔ GRN) to verify agreement. |
| **Entity Resolution** | The process of determining that two references in different documents refer to the same real-world entity. |
| **Reconciliation** | The systematic process of verifying that two or more sets of records agree. |
| **Discrepancy** | A specific, identified difference between matched documents (e.g., invoice price ≠ PO price). |
| **Anomaly** | A statistical outlier or unusual pattern that may or may not indicate a problem. |
| **Evidence Chain** | The linked set of documents that collectively prove a financial transaction occurred correctly. |
| **OCR** | Optical Character Recognition — converting images of text into machine-readable text. |
| **GRN** | Goods Received Note — internal document confirming receipt of goods against a purchase order. |
| **POD** | Proof of Delivery — evidence (signature, photo, GPS) that goods were delivered. |

---

## Appendix B: Next Steps

This document establishes **shared understanding**. The following phases should follow:

| Phase | Purpose | Key Input |
|---|---|---|
| **P01: Discovery & Validation** | Validate assumptions A-01 through A-14 with real users and domain experts. | This document + user interviews. |
| **P02: Strategic Decision Resolution** | Resolve decisions D-01 through D-16 with business stakeholders. | This document + market research. |
| **P03: Domain Modeling** | Define the core data model, entity relationships, and reconciliation rules. | Validated assumptions + resolved decisions. |
| **P04: Architecture Vision** | Select technology approach, deployment model, and system architecture. | Domain model + resolved D-02, D-05, D-07, D-16. |
| **P05: MVP Scope Finalization** | Lock the V1 feature set and acceptance criteria. | All of the above. |

---

*End of Document P00-001*

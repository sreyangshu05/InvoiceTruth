# P00-003 — Proposed Solution Definition

**Document ID:** P00-003  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — Product Strategy & Architecture  
**Prerequisites:**  
- [P00-001 — Project Understanding](./P00-001-InvoiceTruth-Project-Understanding.md)  
- [P00-002 — Root Cause Investigation](./P00-002-Root-Cause-Operational-Problem-Investigation.md)

---

> [!NOTE]
> **Evidence Framework.** Every claim is tagged:
> - **[CONFIRMED]** — Directly grounded in the project brief.
> - **[ASSUMPTION]** — Reasonable inference; not yet validated.
> - **[HYPOTHESIS]** — Speculative; requires deliberate investigation.
>
> **Constraint Compliance.** This document does not:
> - Claim InvoiceTruth replaces accounting software.
> - Assume automatic/unsupervised access to bank accounts or private messaging data.
> - Promise that OCR/AI can independently verify real-world physical delivery.

---

## Table of Contents

1. [Solution Definition](#1-solution-definition)
2. [Complete Business Operating Mechanism](#2-complete-business-operating-mechanism)
3. [Unified Evidence Reconciliation Concept](#3-unified-evidence-reconciliation-concept)
4. [Accounts Payable Functionality](#4-accounts-payable-functionality)
5. [Accounts Receivable Functionality](#5-accounts-receivable-functionality)
6. [Procurement Verification](#6-procurement-verification)
7. [Delivery Verification](#7-delivery-verification)
8. [Payment Reconciliation](#8-payment-reconciliation)
9. [Discrepancy Investigation](#9-discrepancy-investigation)
10. [Financial Evidence Management](#10-financial-evidence-management)
11. [Capability Boundary Matrix](#11-capability-boundary-matrix)
12. [Human Approval Boundaries](#12-human-approval-boundaries)
13. [Product Exclusions](#13-product-exclusions)
14. [End-to-End Business Scenarios](#14-end-to-end-business-scenarios)
15. [Initial Product Differentiation Hypotheses](#15-initial-product-differentiation-hypotheses)

---

## 1. Solution Definition

### 1.1 What InvoiceTruth Is

**InvoiceTruth is a financial evidence and reconciliation layer** that sits between a small business's existing tools — their email, their bank, their accounting software, their paper files — and provides one thing none of those tools provide: **systematic proof that what was ordered, delivered, billed, and paid all agree.**

It is **not** an accounting system. It is **not** a payment processor. It is **not** a document management system in the general sense.

It is an **evidence orchestrator** — it gathers financial documents from wherever they live, extracts their meaning, links them into transaction chains, and flags every place where the chain is broken, weak, or contradictory.

### 1.2 Solution Statement

> InvoiceTruth solves the reconciliation problem by creating a **unified evidence layer** that:
>
> 1. **Ingests** financial documents from user-initiated channels (upload, email forwarding, camera capture, file import) — never by unsupervised access to private accounts.
> 2. **Extracts** structured data from unstructured documents using OCR and intelligent parsing.
> 3. **Classifies** each document by type (invoice, PO, delivery note, receipt, bank entry, credit note, etc.).
> 4. **Resolves** entity identities — linking name variations, abbreviations, and trading names to canonical supplier/customer records.
> 5. **Links** related documents into **evidence chains** — connecting a PO to its invoice, to its delivery note, to its payment, to its bank transaction.
> 6. **Reconciles** linked documents by comparing amounts, quantities, dates, and terms — producing a confidence assessment for each match.
> 7. **Flags** discrepancies, anomalies, and gaps — routing them to the appropriate human for investigation and resolution.
> 8. **Tracks** the lifecycle of every document and every reconciliation decision, maintaining an immutable audit trail.
> 9. **Reports** reconciliation health, exception aging, cash-flow exposure, and compliance readiness.

### 1.3 How InvoiceTruth Addresses Each Root Cause

| Root Cause (from P00-002) | InvoiceTruth's Solution |
|---|---|
| **RC-01:** No centralized document-to-payment linking | The Evidence Chain (§3) links every document to every related document within a transaction. |
| **RC-02:** No payment-to-document reference protocol | Payment Reconciliation (§8) matches payments to documents using amount, date, entity, and user-confirmed references. |
| **RC-03:** No exception management workflow | Discrepancy Investigation (§9) provides structured investigation workflows with aging, escalation, and resolution tracking. |
| **RC-04:** No document lifecycle state management | Financial Evidence Management (§10) tracks every document through intake → extraction → classification → matching → reconciliation → archival. |
| **RC-05:** No real-time financial commitment visibility | The Operating Model (§2) provides a live reconciliation dashboard showing committed, pending, and confirmed amounts. |
| **RC-06:** No standardized document intake process | Document Ingestion (§2.2) standardizes intake across channels into a single processing pipeline. |
| **RC-07:** No entity resolution capability | Entity Resolution (§2.3) consolidates supplier/customer identities across all documents. |

### 1.4 Solution Architecture — Conceptual Overview

```mermaid
flowchart TD
    subgraph Inputs["📥 Document Inputs (User-Initiated)"]
        I1["Email Forwarding"]
        I2["File Upload\n(PDF, image, CSV)"]
        I3["Camera Capture\n(mobile scan)"]
        I4["Accounting Software\nExport/Sync"]
        I5["Bank Statement\nImport"]
    end

    subgraph Core["⚙️ InvoiceTruth Core"]
        C1["Extraction Engine\n(OCR + Intelligent Parsing)"]
        C2["Classification Engine"]
        C3["Entity Resolution"]
        C4["Evidence Chain Builder"]
        C5["Reconciliation Engine"]
        C6["Discrepancy Detector"]
        C7["Lifecycle State Manager"]
    end

    subgraph Outputs["📤 Outputs"]
        O1["Reconciliation Status\nDashboard"]
        O2["Discrepancy Alerts\n& Investigation Queue"]
        O3["Audit-Ready\nEvidence Packages"]
        O4["Financial Health\nReports"]
        O5["Sync-Back to\nAccounting Software"]
    end

    Inputs --> C1
    C1 --> C2 --> C3 --> C4 --> C5
    C5 --> C6
    C5 --> C7
    C6 --> O2
    C7 --> O1
    C5 --> O3
    C5 --> O4
    C5 --> O5

    style Core fill:#1b4332,color:#fff
```

---

## 2. Complete Business Operating Mechanism

### 2.1 The InvoiceTruth Operating Loop

InvoiceTruth operates on a continuous cycle, not a monthly batch:

```mermaid
flowchart LR
    subgraph Daily["Daily / Continuous"]
        A["Documents arrive"] --> B["Ingested & extracted"]
        B --> C["Classified & entity-resolved"]
        C --> D["Linked to evidence chain"]
        D --> E["Auto-matched where\nconfidence is high"]
        E --> F["Discrepancies flagged\nfor human review"]
    end

    subgraph Periodic["Periodic"]
        G["Bank statement imported"] --> H["Bank transactions\nmatched to evidence chains"]
        H --> I["Unmatched items\nsurfaced"]
    end

    subgraph OnDemand["On Demand"]
        J["Reconciliation report\ngenerated"]
        K["Audit evidence\npackage exported"]
        L["Supplier statement\ncomparison"]
    end

    Daily --> Periodic --> OnDemand
```

### 2.2 Document Ingestion — The Front Door

InvoiceTruth accepts documents through **user-initiated channels only**:

| Channel | How It Works | User Action Required | Evidence Level |
|---|---|---|---|
| **Email forwarding** | User forwards invoices/receipts to a dedicated InvoiceTruth email address (e.g., `docs@<business>.invoicetruth.app`). | Forward the email. | **[ASSUMPTION]** |
| **File upload** | Drag-and-drop or browse upload via web/mobile UI. Accepts PDF, JPEG, PNG, CSV, Excel, XML. | Select and upload files. | **[CONFIRMED]** |
| **Camera capture** | Mobile app opens camera; user photographs a paper document. On-device preprocessing (crop, deskew, enhance). | Take a photo. | **[ASSUMPTION]** |
| **Accounting software sync** | Authorized API connection to QuickBooks, Xero, Tally, Zoho Books. Imports invoices, bills, payments, contacts. | One-time OAuth authorization. | **[ASSUMPTION]** |
| **Bank statement import** | User downloads bank statement (CSV, OFX, PDF) and uploads it. No direct bank account access. | Download from bank portal, then upload. | **[CONFIRMED]** |
| **Bulk import** | Upload a ZIP or folder of historical documents for batch processing. | Select and upload. | **[HYPOTHESIS]** |

> [!IMPORTANT]
> InvoiceTruth does **not** connect to email accounts, messaging apps, or bank accounts directly. The user **chooses** what to send to InvoiceTruth. This is a deliberate privacy and trust boundary.

### 2.3 Entity Resolution — The Identity Backbone

Entity resolution runs continuously as documents are ingested. It maintains a **Master Entity Registry**:

```mermaid
flowchart TD
    subgraph Incoming["Incoming Identity Fragments"]
        F1["Invoice: 'Sharma & Sons Pvt. Ltd.'"]
        F2["PO: 'Sharma and Sons'"]
        F3["Bank stmt: 'NEFT-SHARMASNS'"]
        F4["GRN: 'S&S Pvt Ltd'"]
    end

    subgraph Resolution["Entity Resolution Engine"]
        R1["Name normalization"]
        R2["Fuzzy matching"]
        R3["Tax ID matching\n(GSTIN, PAN, VAT)"]
        R4["Bank account matching"]
        R5["Historical linkage\nlearning"]
    end

    subgraph Output["Master Entity Record"]
        M1["Canonical Name:\n'Sharma & Sons Pvt. Ltd.'"]
        M2["Known Aliases:\n'Sharma and Sons', 'S&S Pvt Ltd'"]
        M3["Tax IDs:\nGSTIN: 27AAACS1234A1Z5"]
        M4["Bank Details:\nAcc: 12345678, IFSC: SBIN0001234"]
        M5["Linked Documents:\nINV-301, PO-445, GRN-112"]
    end

    Incoming --> Resolution --> Output
```

**Resolution confidence levels:**

| Confidence | Action | Example |
|---|---|---|
| **High (> 90%)** | Auto-link. Log the decision. | GSTIN matches exactly. |
| **Medium (60–90%)** | Suggest link. Require human confirmation. | Name fuzzy-matches but no tax ID available. |
| **Low (< 60%)** | Present as potential match. No auto-action. | Only partial name overlap; could be a different entity. |

### 2.4 The Reconciliation Dashboard — The Nerve Centre

**[ASSUMPTION]** The primary interface is a dashboard showing reconciliation health at a glance:

| Dashboard Section | What It Shows |
|---|---|
| **Transaction Pipeline** | Documents in each lifecycle stage: Ingested → Extracted → Classified → Matched → Reconciled |
| **Match Status** | Fully matched ✅, Partially matched ⚠️, Unmatched ❌, Discrepancy 🔴 |
| **Exception Queue** | Open discrepancies sorted by age, severity, and amount |
| **Financial Summary** | Total payables, total receivables, matched vs. unmatched amounts, aging buckets |
| **Reconciliation Rate** | Percentage of transactions fully reconciled this period (target: > 95%) |
| **Recent Activity** | Last 10 documents ingested, last 5 matches made, last 3 discrepancies flagged |

---

## 3. Unified Evidence Reconciliation Concept

### 3.1 What Is an Evidence Chain?

An **evidence chain** is the central data structure in InvoiceTruth. It is the set of linked documents that collectively prove (or disprove) that a financial transaction occurred correctly.

```mermaid
flowchart LR
    PO["📄 Purchase Order\nPO-445\n₹50,000"] --> INV["📄 Invoice\nINV-301\n₹50,000"]
    INV --> DEL["📄 Delivery Note\nDN-887\n100 units"]
    INV --> PAY["💳 Payment\nPAY-209\n₹50,000"]
    PAY --> BANK["🏦 Bank Transaction\nNEFT-20261128\n₹50,000"]
    DEL --> GRN["📋 GRN\nGRN-112\n100 units"]

    style PO fill:#2d6a4f,color:#fff
    style INV fill:#2d6a4f,color:#fff
    style DEL fill:#40916c,color:#fff
    style PAY fill:#40916c,color:#fff
    style BANK fill:#40916c,color:#fff
    style GRN fill:#52b788,color:#000
```

This is a **fully reconciled** evidence chain — every link is present and amounts agree.

### 3.2 Evidence Chain States

| State | Meaning | Visual Indicator |
|---|---|---|
| **Complete & Matched** | All expected documents are present. All amounts, quantities, and entities agree. | ✅ Green |
| **Complete & Discrepant** | All expected documents are present, but one or more fields disagree (e.g., price mismatch). | 🔴 Red |
| **Incomplete — Awaiting Documents** | Some documents are present but others are expected and not yet received (e.g., PO exists, invoice not yet received). | ⏳ Yellow |
| **Incomplete — Evidence Gap** | A document should exist but may never arrive (e.g., no delivery note was created for this delivery). | ⚠️ Orange |
| **Orphaned** | A document exists but cannot be linked to any transaction (e.g., an invoice with no matching PO and no recognizable context). | ❓ Grey |

### 3.3 N-Way Matching Model

InvoiceTruth does not assume a fixed matching pattern. The matching model is configurable:

| Match Type | Documents Compared | When Used |
|---|---|---|
| **2-way match** | Invoice ↔ PO | Service purchases where delivery is implicit. |
| **3-way match** | Invoice ↔ PO ↔ GRN/Delivery Note | Physical goods where delivery must be verified. |
| **4-way match** | Invoice ↔ PO ↔ GRN ↔ Payment | Full procure-to-pay verification. |
| **N-way match** | Invoice ↔ PO ↔ GRN ↔ Payment ↔ Bank Transaction ↔ Credit Note (if any) | Complete evidence chain with all available documents. |
| **Standalone match** | Invoice ↔ Payment (no PO) | Recurring expenses, utility bills, subscriptions — no PO was created. |
| **Bank-first match** | Bank Transaction → (find the matching invoice/expense) | Starting from the bank statement and working backwards. |

### 3.4 Match Field Comparison Rules

| Field | Comparison Logic | Tolerance |
|---|---|---|
| **Amount (total)** | Exact match after normalization (currency, rounding) | Configurable tolerance (e.g., ± ₹1 for rounding) |
| **Amount (line item)** | Line-by-line comparison when available; total comparison as fallback | Per-line tolerance configurable |
| **Quantity** | GRN quantity vs. invoice quantity vs. PO quantity | Zero tolerance on quantity (mismatch always flagged) |
| **Date** | Invoice date vs. PO date vs. delivery date — sequencing validation (PO before invoice before payment) | Sequence violation flagged; date proximity scored |
| **Entity (supplier/customer)** | Resolved entity ID must match across all documents | No tolerance — entity must match or be manually confirmed |
| **Tax** | Tax rate × taxable amount = tax amount. Cross-document tax rate consistency. | Arithmetic tolerance ± ₹1. Rate mismatch always flagged. |
| **Reference numbers** | PO number on invoice matches actual PO. Invoice number on payment matches actual invoice. | Fuzzy match for format variations (INV-301 vs INV/301 vs 301) |

---

## 4. Accounts Payable Functionality

### 4.1 Scope Within InvoiceTruth

InvoiceTruth manages the **evidence and reconciliation layer** of Accounts Payable. It does **not** manage the ledger, the chart of accounts, or the payment execution.

| AP Function | InvoiceTruth's Role | External System's Role |
|---|---|---|
| **Invoice receipt & capture** | ✅ Owns — ingests, extracts, classifies | — |
| **Invoice validation** | ✅ Owns — matches against PO, checks arithmetic, verifies entity | — |
| **Three-way match** | ✅ Owns — PO ↔ Invoice ↔ GRN comparison | — |
| **Approval routing** | ✅ Owns — routes exceptions and high-value items for human approval | — |
| **Payment scheduling** | ❌ Does not own | Accounting software or manual decision |
| **Payment execution** | ❌ Does not own | Bank, payment processor |
| **Payment recording** | 🔄 Shared — receives payment confirmation (import/sync); links to invoice | Accounting software records the ledger entry |
| **Aging analysis** | ✅ Owns — tracks unpaid invoices by age bucket | Accounting software may also provide this |

### 4.2 AP Workflow in InvoiceTruth

```mermaid
flowchart TD
    A["Supplier invoice\narrives"] --> B["Ingested &\nextracted"]
    B --> C{"PO exists\nfor this supplier?"}
    C -->|Yes| D["Match invoice\nto PO"]
    C -->|No| E["Flag as\nnon-PO invoice"]
    D --> F{"GRN/Delivery\nevidence exists?"}
    F -->|Yes| G["3-way match:\nPO ↔ Invoice ↔ GRN"]
    F -->|No| H["2-way match:\nPO ↔ Invoice\n(flag missing delivery)"]
    E --> I["Route for\nhuman review"]
    G --> J{"Match\nresult?"}
    H --> J
    J -->|"Full match\n(high confidence)"| K["Mark READY\nTO PAY"]
    J -->|"Partial match\nor discrepancy"| L["Route to\nDiscrepancy\nInvestigation"]
    I --> M{"Human\ndecision"}
    M -->|Approve| K
    M -->|Reject| N["Mark REJECTED\n/ RETURN TO SUPPLIER"]
    L --> O["Investigation\nworkflow (§9)"]
    K --> P["Await payment\nconfirmation"]
    P --> Q["Payment imported /\nsynced"]
    Q --> R["Link payment\nto invoice in\nevidence chain"]
    R --> S["Bank transaction\nmatched"]
    S --> T["✅ FULLY\nRECONCILED"]

    style T fill:#2d6a4f,color:#fff
    style N fill:#d62828,color:#fff
```

---

## 5. Accounts Receivable Functionality

### 5.1 Scope Within InvoiceTruth

AR in InvoiceTruth focuses on **tracking whether the business has been paid for what it sold and delivered.**

| AR Function | InvoiceTruth's Role | External System's Role |
|---|---|---|
| **Invoice creation** | ❌ Does not own (or 🔄 imports from accounting software) | Accounting software generates the invoice |
| **Invoice dispatch** | ❌ Does not own | Email, portal, or manual |
| **Delivery confirmation** | ✅ Owns — captures and links delivery evidence for outbound shipments | — |
| **Payment tracking** | ✅ Owns — matches incoming bank credits to outstanding customer invoices | — |
| **Customer follow-up** | ⚠️ Assists — surfaces overdue invoices and suggests follow-up | Accounting software or manual action for actual communication |
| **Credit note issuance** | ❌ Does not own | Accounting software |
| **Credit note reconciliation** | ✅ Owns — links credit note to original invoice and adjusted payment | — |

### 5.2 AR Workflow in InvoiceTruth

```mermaid
flowchart TD
    A["Outbound invoice\ncreated in accounting\nsoftware"] --> B["Synced/imported\ninto InvoiceTruth"]
    B --> C["Linked to\ncustomer entity"]
    C --> D["Monitor for\npayment"]
    D --> E{"Payment\nreceived?"}
    E -->|"Bank credit matches\ninvoice amount"| F["Auto-match\npayment to invoice"]
    E -->|"Partial payment\nreceived"| G["Match partial amount;\ntrack remainder"]
    E -->|"No payment by\ndue date"| H["Surface as\nOVERDUE"]
    F --> I["✅ FULLY\nRECONCILED"]
    G --> J["⏳ PARTIALLY\nRECONCILED"]
    H --> K["Flag for\ncustomer follow-up"]

    L["Credit note issued\nfor returns/adjustments"] --> M["Link credit note\nto original invoice"]
    M --> N["Adjust expected\npayment amount"]
    N --> D

    style I fill:#2d6a4f,color:#fff
    style H fill:#d62828,color:#fff
```

---

## 6. Procurement Verification

### 6.1 What InvoiceTruth Verifies

Procurement verification answers: **"Did the supplier bill us for what we actually ordered?"**

### 6.2 Verification Checks

| Check | What It Compares | Pass Condition | Fail Action |
|---|---|---|---|
| **PO existence** | Does a PO exist for this invoice? | PO reference on invoice matches a PO in the system. | Flag as non-PO purchase. Route to human. |
| **Line item match** | Do invoice line items match PO line items? | Same items, same descriptions (fuzzy match allowed). | Flag mismatched/extra/missing items. |
| **Quantity match** | Does invoiced quantity match ordered quantity? | Invoice qty ≤ PO qty (within tolerance). | Flag over-billing. |
| **Price match** | Does unit price on invoice match PO price? | Invoice price = PO price (± configurable tolerance). | Flag price variance with amount. |
| **Terms match** | Do payment terms on invoice match PO terms? | Same payment window, same discount terms. | Flag terms change. Alert user. |
| **Tax rate match** | Does the tax rate applied match the expected rate for this product/service? | Invoice tax rate = expected rate for HSN/SAC code. | Flag tax rate discrepancy. |
| **Arithmetic verification** | Do the invoice's internal calculations add up? | Qty × Price = Line Total. Sum(Line Totals) + Tax = Grand Total. | Flag calculation error. |

### 6.3 Procurement Verification Output

For every invoice, InvoiceTruth produces a **Procurement Verification Summary:**

| Field | Status | Detail |
|---|---|---|
| PO Match | ✅ Matched to PO-445 | — |
| Line Items | ⚠️ 1 extra item | "Packing charges ₹500" on invoice, not on PO |
| Quantities | ✅ All match | — |
| Prices | 🔴 1 variance | Item "Widget A": PO ₹500/unit, Invoice ₹520/unit |
| Tax | ✅ Correct | 18% GST applied correctly |
| Arithmetic | ✅ Correct | All calculations verified |
| **Overall** | **⚠️ Review Required** | 2 issues found |

---

## 7. Delivery Verification

### 7.1 What InvoiceTruth Can and Cannot Do

> [!WARNING]
> **InvoiceTruth cannot independently verify that physical delivery occurred in the real world.** It can only verify that **documentary evidence of delivery** exists and is consistent with the invoice and PO. The distinction is critical.

| InvoiceTruth CAN | InvoiceTruth CANNOT |
|---|---|
| Verify that a GRN/delivery note **document** exists and is linked to the invoice | Verify that goods **physically** arrived at the warehouse |
| Compare GRN quantities to invoice quantities | Inspect goods for quality or count them |
| Check that delivery date is before or on invoice date | Verify that the timestamp on a delivery photo is authentic |
| Flag invoices with **no** delivery evidence attached | Determine whether the absence of evidence means non-delivery or just missing documentation |
| Accept and store proof-of-delivery photos/documents | Authenticate signatures on delivery notes |

### 7.2 Delivery Verification Checks

| Check | What It Compares | Pass Condition | Fail Action |
|---|---|---|---|
| **Delivery evidence exists** | Is there a GRN, delivery note, or POD linked to this PO/invoice? | At least one delivery document is present. | Flag as "Missing delivery evidence." Severity depends on industry configuration. |
| **Quantity received vs. invoiced** | GRN quantity vs. invoice quantity | GRN qty ≥ invoice qty | Flag shortfall or overbilling. |
| **Quantity received vs. ordered** | GRN quantity vs. PO quantity | GRN qty ≤ PO qty (accounting for partial deliveries) | Flag excess delivery or update partial delivery tracker. |
| **Delivery date sequence** | PO date → Delivery date → Invoice date | Dates in correct chronological order | Flag sequence violation (e.g., invoice before delivery). |
| **Delivery entity match** | Supplier on GRN matches supplier on PO and invoice | Resolved entity IDs match | Flag entity mismatch. |

### 7.3 Partial Delivery Tracking

InvoiceTruth maintains a **fulfillment ledger** for each PO:

| PO-445 Fulfillment Ledger | | |
|---|---|---|
| **Ordered** | 200 units | PO-445, dated 2026-10-01 |
| **Delivery 1** | 120 units | GRN-110, dated 2026-10-15 |
| **Delivery 2** | 50 units | GRN-118, dated 2026-11-01 |
| **Total Delivered** | 170 units | |
| **Remaining** | 30 units | ⏳ Awaiting delivery |
| **Invoiced So Far** | 170 units | INV-301 (120), INV-315 (50) |
| **Invoiced vs. Delivered** | ✅ Match | |
| **Invoiced vs. Ordered** | ⏳ Partial | 30 units not yet invoiced |

---

## 8. Payment Reconciliation

### 8.1 How Payments Enter InvoiceTruth

Payments are **not initiated** by InvoiceTruth. They enter the system through:

| Source | Mechanism | Data Quality |
|---|---|---|
| **Bank statement import** | User uploads CSV/OFX/PDF. InvoiceTruth extracts transactions. | Structured (CSV/OFX) or OCR-dependent (PDF). |
| **Accounting software sync** | Payments recorded in QuickBooks/Xero/Tally synced via API. | Structured; includes invoice references if available. |
| **Manual entry** | User records a payment against a specific invoice. | High quality but labour-intensive. |
| **Bank transaction alert** | User forwards SMS/email bank alerts. InvoiceTruth extracts amount, date, narration. | Low quality; narration is cryptic. |

### 8.2 Payment Matching Strategy

```mermaid
flowchart TD
    P["Payment enters\nInvoiceTruth"] --> S1{"Explicit invoice\nreference in\npayment data?"}
    S1 -->|Yes| M1["Direct match\nby reference"]
    S1 -->|No| S2{"Amount matches\na single open\ninvoice exactly?"}
    S2 -->|Yes| M2["Amount-based\nmatch\n(suggest to user)"]
    S2 -->|No| S3{"Amount matches\na combination of\nopen invoices?"}
    S3 -->|Yes| M3["Combination\nmatch\n(suggest to user)"]
    S3 -->|No| S4{"Entity resolved\nfrom bank\nnarration?"}
    S4 -->|Yes| M4["Entity + date\nproximity match\n(suggest to user)"]
    S4 -->|No| M5["Unmatched\npayment →\nmanual resolution"]

    M1 --> C1["High confidence\nauto-link"]
    M2 --> C2["Medium confidence\nuser confirms"]
    M3 --> C2
    M4 --> C3["Low confidence\nuser confirms"]
    M5 --> C4["Added to\nunmatched queue"]

    style M5 fill:#d62828,color:#fff
    style C1 fill:#2d6a4f,color:#fff
```

### 8.3 Payment Matching Complications

| Complication | How InvoiceTruth Handles It |
|---|---|
| **One payment → multiple invoices** | Combination matching. User confirms the split allocation. System records the allocation. |
| **Multiple payments → one invoice** | Partial payment tracking. Each payment is linked. Remaining balance tracked. |
| **Payment with TDS/withholding** | User configures TDS rate per vendor or per transaction type. System expects (Invoice Amount − TDS) and treats the deduction as a known adjustment, not a shortfall. |
| **Payment with early-payment discount** | User configures discount terms. System calculates expected discounted amount and matches accordingly. |
| **Advance payment (before invoice)** | Advance recorded as "unapplied payment." When invoice arrives, system suggests applying the advance. |
| **Refund / credit note adjustment** | Credit note reduces expected payment. System recalculates the net payable and matches the reduced payment. |
| **Foreign currency payment** | Exchange rate applied at payment date. System records both original currency and converted amount. |

### 8.4 Bank Reconciliation

Bank reconciliation is a special case of payment reconciliation that works from the bank's perspective:

| Bank Transaction | InvoiceTruth Action |
|---|---|
| **Debit matching an invoice payment** | Link to the invoice's evidence chain. Mark payment as "bank-confirmed." |
| **Credit matching a customer payment** | Link to the AR invoice. Mark customer payment as received. |
| **Debit with no invoice match** | Classify as expense (if recognizable) or add to unmatched queue. |
| **Credit with no AR match** | Classify as income (if recognizable) or add to unmatched queue. |
| **Bank charges / interest** | Auto-classify based on narration patterns. No invoice expected. |
| **Inter-account transfer** | Identify corresponding credit in another account statement (if available). Do not classify as expense or income. |

---

## 9. Discrepancy Investigation

### 9.1 Discrepancy Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Detected: Reconciliation engine\nfinds mismatch
    Detected --> Classified: Severity &\ntype assigned
    Classified --> Queued: Added to\ninvestigation queue
    Queued --> InProgress: User begins\ninvestigation
    InProgress --> AwaitingResponse: Sent query\nto supplier/team
    InProgress --> Resolved: User resolves\nwith evidence
    AwaitingResponse --> InProgress: Response\nreceived
    AwaitingResponse --> Escalated: No response\nafter deadline
    Escalated --> InProgress: Escalation\ntriggers action
    Resolved --> Closed: Resolution\napproved
    Closed --> [*]
    InProgress --> Waived: User accepts\ndiscrepancy
    Waived --> Closed: Waiver\nlogged with reason
```

### 9.2 Discrepancy Types and Severity

| ID | Discrepancy Type | Auto-Detected? | Default Severity | Example |
|---|---|---|---|---|
| **DSC-01** | Price variance | ✅ Yes | High | PO: ₹500/unit, Invoice: ₹520/unit |
| **DSC-02** | Quantity variance | ✅ Yes | High | PO: 100 units, Invoice: 110 units |
| **DSC-03** | Tax rate mismatch | ✅ Yes | High | Expected 12% GST, Invoice charges 18% |
| **DSC-04** | Arithmetic error on invoice | ✅ Yes | Medium | Qty × Price ≠ Line Total |
| **DSC-05** | Missing delivery evidence | ✅ Yes | Medium–High (configurable) | Invoice present, no GRN or delivery note linked |
| **DSC-06** | Potential duplicate invoice | ✅ Yes | Critical | Same supplier, same amount, same date range, different invoice number |
| **DSC-07** | Entity mismatch | ✅ Yes | Medium | Invoice entity doesn't match PO entity after resolution |
| **DSC-08** | Date sequence violation | ✅ Yes | Low–Medium | Invoice dated before PO |
| **DSC-09** | Payment amount mismatch | ✅ Yes | High | Payment ≠ Invoice total (after adjustments) |
| **DSC-10** | Unmatched bank transaction | ✅ Yes | Medium | Bank debit with no corresponding invoice |
| **DSC-11** | Unmatched document (orphan) | ✅ Yes | Low | Document cannot be linked to any evidence chain |
| **DSC-12** | Terms violation | ✅ Yes | Low | Payment made outside agreed terms window |

### 9.3 Investigation Tools

For each discrepancy, InvoiceTruth provides:

| Tool | Description |
|---|---|
| **Side-by-side comparison** | Show the two (or more) documents that disagree, with differing fields highlighted. |
| **Evidence chain view** | Show all documents in the transaction chain, with the discrepant link highlighted. |
| **Resolution actions** | Accept invoice (override PO), reject invoice (return to supplier), create credit note request, waive discrepancy (with reason), adjust PO (if authorized). |
| **Communication log** | Record notes, emails, and messages related to the investigation. |
| **Audit trail** | Every investigation step is logged: who viewed it, what action was taken, what evidence was considered. |

---

## 10. Financial Evidence Management

### 10.1 Document Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> Received: Document enters\nthe system
    Received --> Queued: Added to\nprocessing queue
    Queued --> Extracting: OCR/parser\nstarted
    Extracting --> Extracted: Structured\ndata produced
    Extracting --> ExtractionFailed: OCR/parser\nfailed
    ExtractionFailed --> ManualEntry: User enters\ndata manually
    ManualEntry --> Extracted
    Extracted --> Classified: Document type\nidentified
    Classified --> EntityResolved: Supplier/customer\nidentified
    EntityResolved --> Matched: Linked to\nevidence chain
    EntityResolved --> Unmatched: No matching\ntransaction found
    Matched --> Reconciled: All fields\nverified
    Matched --> Discrepant: Mismatch\ndetected
    Discrepant --> Reconciled: Discrepancy\nresolved
    Unmatched --> Matched: Match found\nlater
    Reconciled --> Archived: Retention\nperiod begins
    Unmatched --> Archived: Written off\nor resolved

    Received --> Void: Duplicate\nor cancelled
```

### 10.2 Evidence Integrity Principles

| Principle | Implementation |
|---|---|
| **Immutable original** | The original document (PDF, image) is stored as-is and never modified. All extracted/corrected data is stored separately as metadata. |
| **Correction without mutation** | If OCR extraction was wrong, the correction is stored as a **new version of extracted data**, not an overwrite. Both versions are retained. |
| **Audit trail for every decision** | Every match, every discrepancy resolution, every human override is logged with timestamp, user identity, and reason. |
| **Chain of custody** | Every document records: who submitted it, when, via which channel, and every system and human that touched it thereafter. |
| **Tamper evidence** | **[HYPOTHESIS]** A content hash (SHA-256) of the original file is computed at ingestion. Any subsequent alteration would change the hash. |

### 10.3 Document Storage Model

| Layer | What Is Stored | Mutability |
|---|---|---|
| **Original blob** | The raw file (PDF, JPEG, PNG, CSV, etc.) exactly as received | Immutable |
| **Extracted data (v1, v2, …)** | Structured JSON of extracted fields. Each extraction or correction is a new version. | Append-only |
| **Classification** | Document type, confidence score, classification method (auto/manual) | Append-only (reclassification creates a new entry) |
| **Entity links** | Which master entity this document is linked to, with confidence and method | Append-only |
| **Evidence chain membership** | Which evidence chain(s) this document belongs to, link type, link confidence | Append-only |
| **Lifecycle state** | Current state + full state transition history with timestamps | Append-only |
| **Reconciliation decisions** | Match result, discrepancy details, resolution actions, approvals | Append-only |
| **User annotations** | Notes, tags, comments added by users | Mutable (but history retained) |

---

## 11. Capability Boundary Matrix

### 11.1 What InvoiceTruth Owns vs. What Requires External Systems

| Capability | InvoiceTruth Owns Independently | Requires External System | Shared Responsibility |
|---|---|---|---|
| Document ingestion & storage | ✅ | — | — |
| OCR & intelligent extraction | ✅ | — | — |
| Document classification | ✅ | — | — |
| Entity resolution | ✅ | — | — |
| Evidence chain building | ✅ | — | — |
| N-way reconciliation matching | ✅ | — | — |
| Discrepancy detection | ✅ | — | — |
| Discrepancy investigation workflow | ✅ | — | — |
| Document lifecycle management | ✅ | — | — |
| Audit trail & provenance | ✅ | — | — |
| Reconciliation dashboards & reports | ✅ | — | — |
| Invoice creation (outbound) | — | ✅ Accounting software | — |
| General ledger / chart of accounts | — | ✅ Accounting software | — |
| Journal entries / bookkeeping | — | ✅ Accounting software | — |
| Financial statements (P&L, balance sheet) | — | ✅ Accounting software | — |
| Payment execution | — | ✅ Bank / payment processor | — |
| Tax return filing | — | ✅ Tax software / CA | — |
| Bank account access | — | ✅ User downloads and imports manually | — |
| Contact / supplier master | — | — | ✅ InvoiceTruth maintains its own entity registry; syncs with accounting software if connected |
| Payment recording | — | — | ✅ InvoiceTruth imports payment data; accounting software is the ledger of record |
| Invoice status tracking | — | — | ✅ InvoiceTruth tracks reconciliation status; accounting software tracks accounting status |
| Aging reports | — | — | ✅ Both can produce aging reports from their own perspective |

### 11.2 Integration Points

```mermaid
flowchart LR
    subgraph InvoiceTruth["InvoiceTruth (Owns)"]
        IT1["Evidence Management"]
        IT2["Reconciliation Engine"]
        IT3["Entity Resolution"]
        IT4["Discrepancy Management"]
    end

    subgraph Accounting["Accounting Software"]
        AC1["Ledger"]
        AC2["Invoice Generation"]
        AC3["Payment Records"]
        AC4["Contact Master"]
    end

    subgraph Bank["Bank"]
        BK1["Statements"]
        BK2["Transaction Alerts"]
    end

    subgraph Tax["Tax Platform"]
        TX1["GST/VAT Returns"]
    end

    IT1 <-->|"Sync invoices,\npayments, contacts"| AC1
    IT2 -->|"Reconciliation\nstatus"| AC1
    IT3 <-->|"Supplier/customer\ndata"| AC4
    BK1 -->|"User imports"| IT1
    BK2 -->|"User forwards"| IT1
    IT4 -->|"Evidence packages\nfor compliance"| TX1
    AC2 -->|"Outbound invoices"| IT1
    AC3 -->|"Payment records"| IT2

    style InvoiceTruth fill:#1b4332,color:#fff
```

### 11.3 Dependency Risk Assessment

| External Dependency | Risk if Unavailable | Mitigation |
|---|---|---|
| **Accounting software integration** | Cannot auto-import outbound invoices or payment records. User must enter manually or upload. | InvoiceTruth must function fully without any accounting software connection — integration is an enhancement, not a requirement. |
| **Bank statement availability** | Cannot perform bank reconciliation. Payment matching limited to manual entry. | Clearly communicate to user that bank reconciliation requires statement import. Provide CSV/OFX templates. |
| **OCR/extraction accuracy** | Low-quality inputs (phone photos, faded paper) may produce inaccurate extractions. | Always present extracted data for user verification. Never auto-reconcile based solely on low-confidence extraction. |
| **Internet connectivity** | Cloud-based system unavailable offline. | **[OPEN DECISION — D-12 from P00-001]** If offline support is required, architecture must change. |

---

## 12. Human Approval Boundaries

### 12.1 The Automation–Human Spectrum

> [!IMPORTANT]
> InvoiceTruth follows a principle of **progressive trust**: the system starts with more human involvement and gradually automates as it learns the business's patterns and the user gains confidence.

```mermaid
flowchart LR
    subgraph FullyAutomated["🤖 Fully Automated"]
        FA1["Document ingestion"]
        FA2["OCR extraction"]
        FA3["Document classification\n(high confidence)"]
        FA4["Arithmetic verification"]
        FA5["Duplicate detection"]
        FA6["Date sequence checking"]
    end

    subgraph SuggestConfirm["🤖+👤 System Suggests, Human Confirms"]
        SC1["Entity resolution\n(medium confidence)"]
        SC2["Evidence chain linking"]
        SC3["Payment-to-invoice\nmatching"]
        SC4["Discrepancy classification"]
    end

    subgraph HumanDecides["👤 Human Decides"]
        HD1["Accept or reject\na discrepancy"]
        HD2["Approve payment\nreadiness"]
        HD3["Waive a discrepancy\n(with reason)"]
        HD4["Confirm entity merge"]
        HD5["Override a system\nmatching decision"]
        HD6["Write off an\nunresolved item"]
    end

    subgraph NeverAutomated["🚫 Never Automated"]
        NA1["Payment execution"]
        NA2["Invoice creation"]
        NA3["Tax filing decisions"]
        NA4["Supplier communication"]
        NA5["Deletion of evidence"]
    end
```

### 12.2 Confidence-Based Routing Rules

| Confidence Level | System Behaviour | User Experience |
|---|---|---|
| **≥ 95%** | Auto-match. Log the decision. User can review in batch. | "InvoiceTruth matched 23 invoices today. Review →" |
| **80–94%** | Suggest match. Highlight in dashboard. Require one-click confirmation. | "Invoice INV-301 looks like it matches PO-445. Confirm?" |
| **60–79%** | Present as candidate. Show comparison side-by-side. Require active review. | "We found a possible match for INV-301. Please review." |
| **< 60%** | Add to unmatched queue. No suggestion. | "INV-301 is unmatched. Add a matching document?" |

### 12.3 Configurable Approval Policies

**[ASSUMPTION]** Different businesses will want different levels of human control:

| Policy | Description | Best For |
|---|---|---|
| **Full review** | Every match requires human confirmation. No auto-reconciliation. | New users building trust. High-value businesses. Regulated industries. |
| **Exception-only** | Auto-reconcile high-confidence matches. Only exceptions go to humans. | Established users. High-volume businesses. |
| **Threshold-based** | Auto-reconcile below ₹X amount. Human review above ₹X. | Medium businesses balancing efficiency and control. |
| **Supplier-based** | Auto-reconcile for trusted suppliers. Human review for new or flagged suppliers. | Businesses with a mix of established and new suppliers. |

---

## 13. Product Exclusions

### 13.1 Explicit Exclusions (What InvoiceTruth Will Not Do)

| Exclusion | Rationale | What To Use Instead |
|---|---|---|
| **General ledger / double-entry bookkeeping** | This is accounting, not reconciliation. Building it would make InvoiceTruth an accounting software competitor. | QuickBooks, Xero, Tally, Zoho Books |
| **Invoice generation / billing** | Creating and sending invoices is an upstream process. InvoiceTruth works with invoices after they exist. | Accounting software, dedicated invoicing tools |
| **Payment execution** | Processing payments introduces financial liability, banking regulations, and PCI compliance. | Bank apps, payment gateways, accounting software |
| **Direct bank account access** | Accessing bank accounts directly raises security, privacy, and regulatory concerns. Users must import data manually. | Bank's own portal; Open Banking APIs (future possibility with explicit consent) |
| **Direct access to private messaging (WhatsApp, etc.)** | Accessing private messages without user action violates privacy expectations. Users forward documents explicitly. | User manually forwards/exports from messaging apps |
| **Tax return preparation and filing** | Tax compliance is jurisdiction-specific, heavily regulated, and requires professional expertise. | ClearTax, Avalara, TaxJar, chartered accountants |
| **Inventory management** | Tracking stock levels, reorder points, and warehouse locations is ERP territory. | Dedicated inventory/ERP systems |
| **Payroll processing** | Employee salary, benefits, and tax deductions are a separate domain. | Payroll software (Gusto, ADP, etc.) |
| **Physical delivery verification** | InvoiceTruth verifies that delivery **documents** exist and are consistent, not that **physical goods** arrived. | On-site inspection, IoT sensors, logistics provider POD systems |
| **Fraud investigation** | InvoiceTruth can flag anomalies, but it does not investigate intent or determine fraud. | Forensic auditors, law enforcement |
| **Customer/supplier communication** | InvoiceTruth does not send emails or messages to suppliers/customers on behalf of the business. | Email, phone, supplier portals |
| **Multi-entity consolidation** | Consolidating financials across separate legal entities (subsidiaries) is an enterprise accounting function. | Enterprise accounting / ERP |

### 13.2 Boundaries Diagram — Revised with Solution Context

```mermaid
flowchart TD
    subgraph Owns["✅ InvoiceTruth Owns"]
        O1["Evidence ingestion & storage"]
        O2["OCR & intelligent extraction"]
        O3["Document classification"]
        O4["Entity resolution"]
        O5["Evidence chain management"]
        O6["N-way reconciliation"]
        O7["Discrepancy detection & investigation"]
        O8["Lifecycle state management"]
        O9["Audit trail & provenance"]
        O10["Reconciliation dashboards"]
    end

    subgraph Integrates["🔄 Integrates With (Doesn't Own)"]
        I1["Accounting software\n(invoice import, payment sync)"]
        I2["Bank statements\n(user-imported)"]
        I3["Tax platforms\n(evidence export)"]
    end

    subgraph Excludes["❌ Explicitly Excluded"]
        E1["Ledger / bookkeeping"]
        E2["Payment execution"]
        E3["Invoice creation"]
        E4["Tax filing"]
        E5["Inventory / ERP"]
        E6["Direct bank access"]
        E7["Messaging access"]
        E8["Physical verification"]
    end
```

---

## 14. End-to-End Business Scenarios

### 14.1 Scenario 1: Routine Purchase — Wholesale Distributor

> **Industry:** Wholesale distribution  
> **Transaction:** Purchasing 500 units of Widget-A from "Sharma & Sons Pvt. Ltd."

**Step-by-step walkthrough:**

| Step | Actor | Action | InvoiceTruth's Role |
|---|---|---|---|
| 1 | Business owner | Creates PO-445 for 500 units of Widget-A at ₹200/unit = ₹1,00,000 + 18% GST = ₹1,18,000 total. PO created in Tally. | Syncs PO from Tally. Creates evidence chain EC-0771. Status: ⏳ Awaiting invoice. |
| 2 | Supplier | Delivers 500 units. Warehouse worker signs the delivery challan. | — (InvoiceTruth is not aware yet) |
| 3 | Bookkeeper | Photographs the signed delivery challan and uploads to InvoiceTruth. | Ingests photo. OCR extracts: supplier, 500 units Widget-A, date 2026-11-20. Classifies as "Delivery Note." Resolves entity to "Sharma & Sons Pvt. Ltd." Links to EC-0771. |
| 4 | Supplier | Emails invoice INV-301 (PDF) for ₹1,18,000. | Bookkeeper forwards email to `docs@mybiz.invoicetruth.app`. Ingests PDF. Extracts all fields. Classifies as "Supplier Invoice." Resolves entity. Links to EC-0771. |
| 5 | InvoiceTruth | Performs 3-way match: PO-445 ↔ INV-301 ↔ Delivery challan. | **Result: ✅ Full match.** Quantities match (500 units). Prices match (₹200/unit). Tax matches (18% GST). Total matches (₹1,18,000). Status: READY TO PAY. |
| 6 | Business owner | Approves payment in Tally. Transfers ₹1,18,000 via NEFT. | — (Payment execution outside InvoiceTruth) |
| 7 | Bookkeeper | Downloads bank statement at week-end. Uploads CSV to InvoiceTruth. | Extracts bank transactions. Finds NEFT debit of ₹1,18,000 to "SHARMASNS." Entity resolves to "Sharma & Sons Pvt. Ltd." Amount matches INV-301. Auto-links to EC-0771. |
| 8 | InvoiceTruth | Evidence chain EC-0771 is complete. | **Status: ✅ FULLY RECONCILED.** PO ↔ Delivery ↔ Invoice ↔ Payment ↔ Bank. All fields verified. |

**Time from invoice receipt to full reconciliation: Same day** (vs. month-end in manual process).

---

### 14.2 Scenario 2: Price Discrepancy — Retail Shop

> **Industry:** Retail  
> **Transaction:** Monthly supply of cleaning products from "CleanCo Supplies."

| Step | Actor | Action | InvoiceTruth's Role |
|---|---|---|---|
| 1 | Shop owner | PO-510 for 20 units of Floor Cleaner at ₹150/unit + 10 units of Glass Cleaner at ₹200/unit = ₹5,000 + 12% GST = ₹5,600. | PO ingested. EC-0802 created. |
| 2 | Supplier | Delivers goods and sends invoice INV-412 by WhatsApp. | Owner uploads WhatsApp photo. OCR extracts: Floor Cleaner 20 × **₹165**/unit + Glass Cleaner 10 × ₹200/unit = ₹5,300 + 12% GST = ₹5,936. |
| 3 | InvoiceTruth | 2-way match (no separate delivery note in this scenario). | **🔴 Discrepancy detected.** Floor Cleaner price: PO ₹150, Invoice ₹165. Variance: ₹15/unit × 20 = ₹300. Total invoice exceeds PO by ₹336 (incl. GST). |
| 4 | InvoiceTruth | Creates discrepancy DSC-2026-0415 (Type: Price Variance, Severity: Medium). | Added to investigation queue. Owner notified. |
| 5 | Shop owner | Opens discrepancy. Sees side-by-side comparison. | InvoiceTruth shows: "Floor Cleaner: PO ₹150/unit vs. Invoice ₹165/unit. Difference: ₹336 total." |
| 6 | Shop owner | Calls supplier. Supplier says price increased on Nov 1. Owner didn't get the notification. | Owner adds note: "Supplier confirmed price increase. Accepting new price." |
| 7 | Shop owner | Selects "Accept invoice amount" and confirms. | InvoiceTruth resolves discrepancy DSC-2026-0415. Updates PO-510 as "superseded by invoice pricing." Logs the decision with reason and timestamp. Status: READY TO PAY. |
| 8 | Shop owner | Pays ₹5,936 via UPI. Uploads payment screenshot. | Payment matched to INV-412. EC-0802 status: ✅ RECONCILED (with noted price acceptance). |

**Value delivered:** Without InvoiceTruth, the ₹336 difference would have gone unnoticed. The owner now has a decision record and can renegotiate or find alternative suppliers.

---

### 14.3 Scenario 3: Partial Delivery & Partial Payment — Construction

> **Industry:** Construction  
> **Transaction:** Purchasing 1,000 bags of cement from "BuildRight Materials."

| Step | What Happens | InvoiceTruth State |
|---|---|---|
| 1 | PO-600 created: 1,000 bags × ₹350 = ₹3,50,000 + 28% GST = ₹4,48,000. Payment terms: 50% advance, 50% on delivery. | EC-0900 created. Fulfillment ledger: 0/1,000 delivered. |
| 2 | Advance payment of ₹2,24,000 made. Bank statement uploaded. | Advance linked to EC-0900 as "unapplied payment." |
| 3 | Delivery 1: 600 bags delivered. GRN uploaded. | Fulfillment: 600/1,000. Advance partially applied (₹2,10,000 worth of goods at PO price + GST). |
| 4 | Invoice 1 (INV-501): 600 bags × ₹350 = ₹2,10,000 + GST = ₹2,68,800. | 3-way match: PO ↔ INV-501 ↔ GRN. ✅ Match for 600 bags. Payment: ₹2,24,000 advance covers ₹2,68,800 partially. Remaining: ₹44,800 due. |
| 5 | Business pays ₹44,800 balance. | Linked to INV-501. Invoice 1: FULLY PAID. ✅ |
| 6 | Delivery 2: 400 bags delivered. GRN uploaded. | Fulfillment: 1,000/1,000. ✅ Complete. |
| 7 | Invoice 2 (INV-520): 400 bags × ₹350 = ₹1,40,000 + GST = ₹1,79,200. | 3-way match: PO ↔ INV-520 ↔ GRN. ✅ Match. No advance remaining. Full ₹1,79,200 due. |
| 8 | Business pays ₹1,79,200. Bank statement uploaded. | Linked to INV-520. EC-0900: ✅ FULLY RECONCILED. 1,000/1,000 bags delivered, 2 invoices paid, 3 payments matched. |

**Value delivered:** The fulfillment ledger tracks cumulative delivery against a single PO. Partial payments and advances are correctly applied. The 8-step transaction is fully traceable.

---

### 14.4 Scenario 4: Duplicate Invoice Detection — Professional Services

> **Industry:** Professional services (IT consulting)  
> **Transaction:** Monthly retainer with "TechServe Solutions."

| Step | What Happens | InvoiceTruth State |
|---|---|---|
| 1 | November retainer invoice INV-TS-1123 arrives by email (PDF). ₹2,00,000 + 18% GST = ₹2,36,000. | Ingested. Classified. Entity resolved. Linked to retainer agreement. |
| 2 | Three days later, same invoice arrives again — supplier resent it thinking the first wasn't received. File name differs. | Ingested. During classification, **duplicate detection triggers**. Same supplier, same amount, same month, similar date. |
| 3 | InvoiceTruth flags: **"Potential duplicate: INV-TS-1123 may already exist in the system."** | DSC-2026-0430 created. Type: Potential Duplicate. Severity: Critical. |
| 4 | Bookkeeper reviews. Sees side-by-side: same content, same invoice number, different file name. Confirms duplicate. | Duplicate marked as VOID. Original retained. Discrepancy closed. |
| 5 | Original invoice processed normally. | READY TO PAY → Paid → Bank matched → ✅ RECONCILED. |

**Value delivered:** ₹2,36,000 duplicate payment prevented. The P00-002 investigation identified this as a **Critical** severity failure (F-010). InvoiceTruth directly eliminates it.

---

### 14.5 Scenario 5: Missing Delivery Evidence — Hospitality

> **Industry:** Hospitality (restaurant)  
> **Transaction:** Daily produce delivery from "Fresh Farms."

| Step | What Happens | InvoiceTruth State |
|---|---|---|
| 1 | Fresh Farms delivers vegetables every morning. No formal delivery note is issued — goods are just dropped at the kitchen door. | — |
| 2 | Weekly invoice INV-FF-2211 arrives: ₹18,500 for 6 days of produce. | Ingested. Classified. Entity resolved. No PO exists (standing arrangement). |
| 3 | InvoiceTruth performs standalone match (no PO, no delivery note). | **⚠️ Evidence gap: No delivery evidence.** No PO to compare against. Invoice accepted on trust alone. |
| 4 | InvoiceTruth flags: "Invoice INV-FF-2211 has no supporting delivery evidence. Consider capturing daily delivery photos." | DSC-2026-0445 created. Type: Missing Delivery Evidence. Severity: Medium. |
| 5 | Restaurant owner decides to start taking a phone photo of each delivery going forward. | Photos uploaded daily. InvoiceTruth stores them as delivery evidence and links to the weekly invoice. |
| 6 | Next week, invoice says "10 kg Tomatoes ₹600." Photo shows only 3 crates (typically 7–8 kg). Owner disputes. | Discrepancy raised. Photo serves as evidence for the dispute. |

**Value delivered:** InvoiceTruth doesn't claim to verify that tomatoes arrived — it creates the **habit and evidence infrastructure** that allows the business owner to verify for themselves.

---

## 15. Initial Product Differentiation Hypotheses

### 15.1 Competitive Landscape Overview

**[HYPOTHESIS]** InvoiceTruth sits in a space adjacent to but distinct from several existing product categories:

| Category | Examples | How InvoiceTruth Differs |
|---|---|---|
| **Accounting software** | QuickBooks, Xero, Tally, Zoho Books | They manage ledgers. InvoiceTruth manages evidence and reconciliation. Complementary, not competitive. |
| **AP automation** | Tipalti, Bill.com, Coupa | They target mid-to-large enterprises. InvoiceTruth targets small businesses. They focus on payment workflows. InvoiceTruth focuses on evidence and matching. |
| **Expense management** | Expensify, Zoho Expense, Fyle | They manage employee expenses. InvoiceTruth manages all financial documents across the full P2P and O2C lifecycle. |
| **OCR/extraction tools** | Veryfi, Rossum, Nanonets | They extract data from documents. InvoiceTruth extracts **and** reconciles — extraction is an ingredient, not the product. |
| **Bank reconciliation tools** | AutoEntry, Dext (Receipt Bank) | They match bank transactions to receipts. InvoiceTruth matches across the **full evidence chain** (PO → Invoice → Delivery → Payment → Bank). |
| **E-invoicing / compliance** | ClearTax, Avalara, Zoho Invoice | They manage tax compliance. InvoiceTruth provides the evidence foundation that feeds compliance, not the compliance itself. |

### 15.2 Differentiation Hypotheses

| ID | Hypothesis | Validation Method |
|---|---|---|
| **DH-01** | **Evidence chain, not just matching.** No existing small-business tool links PO → Invoice → Delivery → Payment → Bank as a unified evidence chain. This is InvoiceTruth's unique structural insight. | Competitive analysis. User interviews. |
| **DH-02** | **Reconciliation-first, not accounting-first.** Existing tools treat reconciliation as a feature of accounting. InvoiceTruth treats it as the **primary product** and accounting as an integration. | Market positioning test. |
| **DH-03** | **Small-business-accessible N-way matching.** N-way matching exists in enterprise AP automation (Coupa, SAP) but is inaccessible to small businesses. InvoiceTruth makes it accessible. | Pricing and UX comparison. |
| **DH-04** | **Industry-aware, not industry-generic.** Unlike generic accounting tools, InvoiceTruth adapts its matching rules, document expectations, and severity levels to the specific industry. | Industry-specific pilot testing. |
| **DH-05** | **Progressive trust model.** Unlike tools that are either fully manual or fully automated, InvoiceTruth starts with human oversight and gradually earns the right to auto-reconcile based on demonstrated accuracy. | User behavior tracking. |
| **DH-06** | **Discrepancy as a first-class concept.** Most tools treat mismatches as errors to be fixed. InvoiceTruth treats them as **investigation objects** with lifecycle, ownership, and resolution history. | User feedback on discrepancy workflow. |

### 15.3 Positioning Statement (Draft)

> **For** small business owners and bookkeepers **who** struggle to verify that their invoices, deliveries, and payments all agree,  
> **InvoiceTruth is** a financial evidence and reconciliation platform  
> **that** automatically links purchase orders, invoices, delivery notes, payments, and bank transactions into a single verifiable evidence chain,  
> **unlike** accounting software (which manages ledgers but not evidence) or AP automation tools (which are built for enterprises),  
> **InvoiceTruth** gives small businesses the confidence that every rupee spent or received is accounted for, verified, and audit-ready.

---

## Appendix A: Solution-to-Problem Traceability Matrix

| P00-002 Failure | Failure Description | P00-003 Solution Component | Section |
|---|---|---|---|
| F-001 | Invoice received but never recorded | Document ingestion standardization | §2.2 |
| F-002 | Invoice not matched to PO | Automated PO-Invoice matching | §6 |
| F-003 | Delivery not verified | Delivery verification checks | §7 |
| F-004 | Payment not recorded against invoice | Payment reconciliation | §8 |
| F-005 | Document lost after receipt | Immutable original storage | §10.2 |
| F-006 | Quantity mismatch undetected | Procurement verification (quantity check) | §6.2 |
| F-007 | Price variance undetected | Procurement verification (price check) | §6.2 |
| F-008 | Partial payment treated as full | Partial payment tracking | §8.3 |
| F-009 | Payment allocated to wrong invoice | Entity resolution + payment matching | §2.3, §8.2 |
| F-010 | Duplicate invoice processed | Duplicate detection | §9.2 (DSC-06) |
| F-011 | Bank transaction unmatched | Bank reconciliation | §8.4 |
| F-012 | Cheque not presented | Lifecycle state tracking | §10.1 |
| F-013 | Bank charges not anticipated | Bank transaction classification | §8.4 |
| F-014 | Transfer treated as expense | Bank transaction classification | §8.4 |
| F-015 | Tax credit claimed on unverified invoice | Lifecycle state management (only reconciled invoices for tax) | §10.1 |
| F-016 | Wrong GSTIN on invoice | Entity resolution (tax ID matching) | §2.3 |
| F-017 | TDS not accounted for | TDS-aware payment matching | §8.3 |
| F-018 | Credit note not in tax return | Evidence chain includes credit notes | §3.1 |
| F-019 | Payment not acknowledged by supplier | Payment confirmation tracking | §9 |
| F-020 | Disputed amount never resolved | Discrepancy investigation workflow | §9 |
| F-021 | Duplicate vendor record | Entity resolution with merge | §2.3 |

**Coverage: 21/21 failures addressed (100%).**

---

## Appendix B: Open Questions for Next Phase

| ID | Question | Relates To | Needed For |
|---|---|---|---|
| **OQ-01** | What specific accounting software integrations are needed for V1? | §11.2 | Architecture design |
| **OQ-02** | What bank statement formats are most common in the target geography? | §8.1 | Extraction engine design |
| **OQ-03** | Should the confidence threshold for auto-matching be globally configured or per-supplier? | §12.2 | Product design |
| **OQ-04** | Should InvoiceTruth store extracted data only, or should it also enable search across original documents? | §10.3 | Storage architecture |
| **OQ-05** | What is the expected document volume per customer? This determines storage, processing, and pricing. | §2.2 | Infrastructure sizing |
| **OQ-06** | Is there demand for a supplier-facing portal where suppliers can submit invoices directly? | §13.1 | Scope for V2 |
| **OQ-07** | How should InvoiceTruth handle multi-currency transactions in V1? | §8.3 | Data model design |
| **OQ-08** | What industry should the first pilot target, and what industry-specific rules does it need? | §3.3 | Go-to-market |

---

*End of Document P00-003*

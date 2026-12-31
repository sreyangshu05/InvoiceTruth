# P00-002 — Root Cause & Operational Problem Investigation

**Document ID:** P00-002  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — Operations Research  
**Prerequisite:** [P00-001 — Project Understanding](./P00-001-InvoiceTruth-Project-Understanding.md)

---

> [!NOTE]
> **Evidence Framework.** Every claim in this document is tagged:
> - **[CONFIRMED]** — Directly stated in the project brief or logically entailed by it.
> - **[ASSUMPTION]** — Reasonable inference from domain knowledge; not yet validated with users.
> - **[HYPOTHESIS]** — Speculative interpretation requiring deliberate investigation.
>
> No failure statistics have been manufactured. Where illustrative ranges appear, they are labelled as domain estimates, not measured data.

---

## Table of Contents

1. [The Existing Manual Reconciliation Process](#1-the-existing-manual-reconciliation-process)
2. [Document Fragmentation Across Channels](#2-document-fragmentation-across-channels)
3. [Inconsistent Document Formats](#3-inconsistent-document-formats)
4. [Duplicate Invoices & Duplicate Payments](#4-duplicate-invoices--duplicate-payments)
5. [Partial Deliveries & Partial Payments](#5-partial-deliveries--partial-payments)
6. [Missing Delivery Evidence](#6-missing-delivery-evidence)
7. [Supplier & Customer Identity Mismatches](#7-supplier--customer-identity-mismatches)
8. [Invoice Field Discrepancies](#8-invoice-field-discrepancies)
9. [Delayed Payment Confirmations](#9-delayed-payment-confirmations)
10. [Human Errors & Operational Bottlenecks](#10-human-errors--operational-bottlenecks)
11. [Five Whys Report](#11-five-whys-report)
12. [Fishbone / Ishikawa Analysis](#12-fishbone--ishikawa-analysis)
13. [Stakeholder Impact Matrix](#13-stakeholder-impact-matrix)
14. [Cause-and-Effect Diagrams](#14-cause-and-effect-diagrams)
15. [Symptoms vs. Root Causes](#15-symptoms-vs-root-causes)
16. [Operational Failure Catalogue](#16-operational-failure-catalogue)
17. [Problem Severity Assessment](#17-problem-severity-assessment)

---

## 1. The Existing Manual Reconciliation Process

### 1.1 How Small Businesses Reconcile Today

**[ASSUMPTION]** The typical manual reconciliation process in a small business follows this pattern:

```mermaid
flowchart TD
    A["Invoice arrives\n(email, paper, WhatsApp)"] --> B["Owner/bookkeeper\nopens the document"]
    B --> C["Manually searches for\nmatching PO or order"]
    C --> D{"PO\nfound?"}
    D -->|Yes| E["Compare line items,\nprices, quantities by eye"]
    D -->|No| F["Set aside or\npay from memory"]
    E --> G{"Delivery\nconfirmed?"}
    G -->|Yes| H["Compare delivery qty\nvs. invoice qty"]
    G -->|No / Unknown| I["Assume delivered\nor chase warehouse"]
    H --> J["Schedule payment\nor pay immediately"]
    I --> J
    F --> J
    J --> K["Wait for bank debit\nto appear"]
    K --> L["Manually check bank\nstatement at month-end"]
    L --> M{"Everything\nmatches?"}
    M -->|Yes| N["Mark as done\nin spreadsheet"]
    M -->|No| O["Investigate — often\nabandoned due to time"]
    O --> P["Unresolved item\nrolls forward"]

    style F fill:#d62828,color:#fff
    style I fill:#d62828,color:#fff
    style O fill:#d62828,color:#fff
    style P fill:#d62828,color:#fff
```

The red nodes represent **failure points** — moments where the process breaks down and errors enter the system silently.

### 1.2 Why This Process Fails

| Characteristic of Manual Process | Why It Fails |
|---|---|
| **Memory-dependent** | The owner "knows" they ordered something but can't locate the PO. Matching depends on recall, not records. |
| **Batch-oriented by necessity** | Reconciliation happens at month-end (or quarter-end, or tax-filing time) because there's no time to do it daily. By then, context is lost. |
| **Tolerance of ambiguity** | When a match isn't obvious, the default action is to pay anyway or ignore the discrepancy. The cost of investigation exceeds the perceived cost of the error. |
| **Single point of failure** | One person (owner or bookkeeper) holds all the context. If they're sick, on leave, or quit, reconciliation stops entirely. |
| **No feedback loop** | Errors discovered late are rarely traced back to their root cause. The same supplier sends the same wrong invoice next month. |

### 1.3 Time & Cost Burden

**[HYPOTHESIS]** Domain estimates suggest:

| Metric | Estimated Range | Source |
|---|---|---|
| Time spent on manual reconciliation per month | 8–40 hours | Industry surveys (SMB accounting literature) |
| Percentage of invoices with at least one discrepancy | 5–15% | AP automation industry benchmarks |
| Duplicate payment rate without controls | 0.1–0.5% of total spend | Financial operations research |
| Average time to resolve a single discrepancy | 30–120 minutes | Practitioner estimates |

> These are **domain estimates**, not InvoiceTruth-specific measurements. They must be validated through user research.

---

## 2. Document Fragmentation Across Channels

### 2.1 The Problem

**[CONFIRMED]** Financial documents are distributed across disconnected channels.

### 2.2 Channel Inventory

**[ASSUMPTION]** A typical small business receives and stores documents across these channels:

| Channel | Document Types Typically Found | Searchability | Structural Quality |
|---|---|---|---|
| **Email (inbox)** | Invoices (PDF attachments), payment confirmations, quotes, POs | Moderate (text search) | Variable — PDF, image, inline text |
| **Email (sent)** | Outbound POs, customer invoices, payment instructions | Moderate | Usually structured |
| **WhatsApp / Messaging** | Delivery photos, informal quotes, payment screenshots, invoice photos | Very Low (no metadata) | Very Poor — photos, voice notes |
| **Paper / Physical files** | Original invoices, delivery challans, signed receipts, petty cash vouchers | None (until scanned) | Unstructured |
| **Accounting software** | Ledger entries, journal entries, some invoices | High (within the tool) | Structured |
| **Bank portal / App** | Statements, transaction history, debit/credit alerts | High (within the portal) | Structured but siloed |
| **Supplier portals** | Invoices, delivery status, credit notes, statements of account | Moderate | Structured but varied per supplier |
| **Cloud storage (Drive, Dropbox)** | Scanned invoices, contracts, miscellaneous | Low (file-name search) | Variable |
| **Desktop / Local folders** | Downloaded PDFs, screenshots, exported CSVs | Very Low | Variable |
| **SMS** | Bank transaction alerts, OTPs, payment reminders | Very Low | Unstructured text |

### 2.3 The Fragmentation Effect

```mermaid
flowchart LR
    subgraph Transaction["Single Purchase Transaction"]
        PO["PO sent via Email"]
        INV["Invoice received via WhatsApp"]
        DEL["Delivery photo in Phone Gallery"]
        PAY["Payment made via Bank App"]
        STMT["Bank statement downloaded as PDF"]
        RCPT["Receipt filed in Paper Drawer"]
    end

    PO ~~~ INV ~~~ DEL ~~~ PAY ~~~ STMT ~~~ RCPT

    MATCH["Manual matching\nrequires accessing\n6 different locations"]

    PO --> MATCH
    INV --> MATCH
    DEL --> MATCH
    PAY --> MATCH
    STMT --> MATCH
    RCPT --> MATCH

    style MATCH fill:#d62828,color:#fff
```

**Root cause:** No single system acts as the **document of record** for all financial evidence related to a transaction.

### 2.4 Business Consequences

| Consequence | Explanation |
|---|---|
| **Documents are lost** | A WhatsApp photo of a delivery note is deleted when the phone is changed. A paper receipt fades or is misfiled. |
| **Documents are orphaned** | An invoice arrives by email but its PO was verbal. No linkage exists. |
| **Reconciliation is deferred** | The effort to gather all documents from all channels exceeds the available time, so reconciliation is postponed indefinitely. |
| **Audit trails are incomplete** | When an auditor or tax authority asks for evidence, the owner must reconstruct it from memory and scattered sources. |

---

## 3. Inconsistent Document Formats

### 3.1 The Problem

**[CONFIRMED]** Documents arrive in heterogeneous formats with no common schema.

### 3.2 Format Variability Matrix

| Dimension | Variations Encountered |
|---|---|
| **File format** | PDF (text-based), PDF (scanned image), JPEG/PNG photo, Excel/CSV, XML (e-invoice), HTML email body, plain text, Word document |
| **Layout** | Every supplier has a unique invoice template. No two look alike. Field positions, labels, and structures vary completely. |
| **Terminology** | "Invoice No." vs. "Bill No." vs. "Tax Invoice" vs. "Ref #". "Amount Due" vs. "Total Payable" vs. "Net Amount" vs. "Grand Total". |
| **Number formats** | 1,00,000.00 (Indian) vs. 100,000.00 (US) vs. 100.000,00 (European). Leading zeros, dashes, slashes in invoice numbers. |
| **Date formats** | DD/MM/YYYY vs. MM/DD/YYYY vs. YYYY-MM-DD vs. "15 Nov 2026" vs. "Nov 15, 2026" |
| **Tax structure** | CGST+SGST+IGST (India), VAT (UK/EU), Sales Tax (US states), HST (Canada), no tax (exempt goods/services) |
| **Currency symbols** | ₹, $, £, €, AED — sometimes absent, sometimes ambiguous |
| **Language** | English, Hindi, regional languages, bilingual invoices |

### 3.3 Why This Matters for Reconciliation

| Impact | Explanation |
|---|---|
| **Extraction accuracy drops** | OCR and parsing models must handle unlimited template variations. A model trained on one layout fails on another. |
| **Field mapping is ambiguous** | Is "Amount" the pre-tax amount, post-tax amount, or the line-item amount? Context determines meaning, but context varies. |
| **Automated matching requires normalization** | Before two amounts can be compared, they must be in the same format, currency, and semantic meaning. This normalization is itself error-prone. |
| **Manual comparison is exhausting** | A human comparing an Indian-format invoice against a US-format PO must mentally convert number formats, date formats, and tax structures. |

---

## 4. Duplicate Invoices & Duplicate Payments

### 4.1 The Problem

**[CONFIRMED]** Duplicate invoices and duplicate payments are a recognized risk in AP/AR processes.

### 4.2 How Duplicates Occur

```mermaid
flowchart TD
    subgraph Sources["Sources of Duplicate Invoices"]
        S1["Supplier resends invoice\n(thinks first was lost)"]
        S2["Invoice arrives via\nmultiple channels\n(email + WhatsApp + post)"]
        S3["Supplier generates\nnew invoice number for\nsame order (correction)"]
        S4["Invoice forwarded internally\n(owner → bookkeeper)\ntreated as new"]
        S5["Monthly statement includes\nalready-received invoices"]
    end

    subgraph Causes["Why Duplicates Aren't Caught"]
        C1["No centralized\ninvoice register"]
        C2["Invoice numbers differ\n(revised invoice vs. original)"]
        C3["Different file names\nfor same document"]
        C4["Reconciliation is monthly;\nduplicate paid before check"]
        C5["Different people process\nthe same invoice"]
    end

    Sources --> Causes
    Causes --> EFFECT["DUPLICATE PAYMENT"]

    style EFFECT fill:#d62828,color:#fff
```

### 4.3 Duplicate Detection Challenges

| Challenge | Explanation |
|---|---|
| **Near-duplicates** | Supplier sends a revised invoice with a different number but identical line items. Is it a duplicate or a legitimate replacement? |
| **Partial duplicates** | An invoice covers 10 items. A second invoice covers 8 of the same items plus 2 new ones. Overlap is partial. |
| **Cross-channel duplicates** | The same invoice arrives as an email PDF and a WhatsApp photo. File hashes differ. Visual content is the same. |
| **Timing gaps** | Invoice received in January, forgotten, resent in March. The January instance was never logged. |

### 4.4 Business Consequences

| Consequence | Severity |
|---|---|
| Direct cash loss from paying twice | **High** — money leaves the business |
| Recovery effort (requesting refunds from suppliers) | **Medium** — time-consuming, relationship strain |
| Distorted accounts payable balances | **Medium** — financial reports become unreliable |
| Tax over-reporting (claiming input credit twice, then correcting) | **High** — compliance risk |

---

## 5. Partial Deliveries & Partial Payments

### 5.1 The Problem

**[ASSUMPTION]** Many industries routinely deal with split deliveries and staggered payments, but reconciliation tools assume 1:1 relationships.

### 5.2 Partial Delivery Scenarios

| Scenario | Reconciliation Complexity |
|---|---|
| **PO for 100 units; 60 delivered now, 40 later** | The invoice may be for 100 (full PO) or 60 (delivered quantity). Which is correct depends on trade terms. |
| **PO for 100 units; 95 delivered, 5 damaged** | GRN records 95 accepted. Invoice is for 100. Credit note expected for 5. Three documents must reconcile. |
| **Multiple POs consolidated into one delivery** | Delivery note references PO-101, PO-102, PO-103. Invoice also consolidates. Matching is many-to-one. |
| **Blanket PO with periodic deliveries** | One PO covers an entire quarter. Deliveries and invoices arrive weekly. Tracking cumulative fulfillment is required. |

### 5.3 Partial Payment Scenarios

| Scenario | Reconciliation Complexity |
|---|---|
| **Invoice paid in installments** | ₹1,00,000 invoice paid as ₹50,000 + ₹30,000 + ₹20,000 over three months. Each payment must map to the same invoice. |
| **Advance payment against future invoices** | ₹2,00,000 paid upfront. Invoices of ₹60,000, ₹80,000, ₹60,000 arrive later and must debit against the advance. |
| **Payment covers multiple invoices** | One bank transfer of ₹3,50,000 settles invoices INV-201 (₹1,50,000), INV-205 (₹1,00,000), INV-210 (₹1,00,000). |
| **Payment with TDS/withholding deduction** | Invoice is ₹1,00,000. Payment is ₹98,000 (₹2,000 TDS withheld). The difference is not a discrepancy — it's a tax deduction. |
| **Payment with early-payment discount** | Invoice is ₹1,00,000 with 2% discount if paid within 10 days. Payment is ₹98,000. Legitimate but looks like a shortfall. |

### 5.4 Why Manual Tracking Fails

**[ASSUMPTION]** Small businesses track partial deliveries and payments in spreadsheets, sticky notes, or memory. These methods:

1. **Don't update automatically** when a new delivery or payment occurs.
2. **Can't link back** to the original PO/invoice without manual cross-referencing.
3. **Lose history** — once the spreadsheet row is "closed," the intermediate steps vanish.
4. **Don't distinguish** between intentional partial payment (installment plan), legitimate deduction (TDS), and actual shortfall (underpayment).

---

## 6. Missing Delivery Evidence

### 6.1 The Problem

**[CONFIRMED]** Delivery evidence is identified as a key document type, but its availability is unreliable.

### 6.2 Why Delivery Evidence Goes Missing

| Cause | Explanation | Evidence Level |
|---|---|---|
| **Delivery never formally documented** | Small suppliers hand over goods at the counter. No challan, no signature, no record. | **[ASSUMPTION]** |
| **Proof exists only on a phone** | Delivery driver took a photo. It's on their personal phone, not in any business system. | **[ASSUMPTION]** |
| **Paper challan lost or damaged** | Handwritten delivery notes get wet, torn, misfiled, or thrown away after goods are shelved. | **[ASSUMPTION]** |
| **Verbal confirmation only** | Warehouse worker tells the owner "goods arrived." No document is created. | **[HYPOTHESIS]** |
| **Delivery and invoice are treated as one** | In some industries, the invoice serves as the delivery note. Separate delivery evidence doesn't exist. | **[ASSUMPTION]** |
| **Returns/rejections not documented** | Goods are sent back but no return note or credit request is generated. The original delivery note still shows "delivered." | **[ASSUMPTION]** |

### 6.3 Downstream Effects

```mermaid
flowchart TD
    MISSING["Missing Delivery Evidence"]
    MISSING --> E1["Cannot verify invoice\nquantities against received quantities"]
    MISSING --> E2["Cannot dispute\noverbilling"]
    MISSING --> E3["Cannot prove receipt\nfor insurance claims"]
    MISSING --> E4["Cannot trace quality\nissues to specific deliveries"]
    MISSING --> E5["Audit trail has a\npermanent gap"]

    E1 --> PAY["Business pays for\ngoods not received"]
    E2 --> PAY
    E5 --> AUDIT["Audit failure /\ntax penalty risk"]

    style MISSING fill:#d62828,color:#fff
    style PAY fill:#d62828,color:#fff
    style AUDIT fill:#d62828,color:#fff
```

---

## 7. Supplier & Customer Identity Mismatches

### 7.1 The Problem

**[CONFIRMED]** Entity resolution — identifying that two records refer to the same real-world entity — is a core challenge.

### 7.2 How Identity Mismatches Arise

| Source of Mismatch | Example | Why It's Hard to Catch |
|---|---|---|
| **Name variations** | "Sharma & Sons Pvt. Ltd." vs. "Sharma and Sons" vs. "S&S Pvt Ltd" | Humans abbreviate inconsistently; no canonical form exists. |
| **Trading name vs. legal name** | Invoice says "Fresh Farm Produce." PO says "Agri Innovations LLP." Same company. | The business deals with the trading name; the invoice uses the legal name. |
| **Bank narration truncation** | Bank statement shows "NEFT-FRESHFARM-2611" for a payment to Fresh Farm Produce Pvt Ltd. | Banks truncate payee names to 15–20 characters with arbitrary abbreviation rules. |
| **Multiple branches / locations** | "ABC Electronics — Mumbai" vs. "ABC Electronics — Delhi." Same company, different GSTINs, different bank accounts. | Treated as one supplier operationally, but legally distinct for tax and payment. |
| **Subsidiaries and group companies** | "TechCorp Solutions" (services arm) and "TechCorp Hardware" (product arm) are both part of TechCorp Group. | Invoices come from different entities; the owner thinks of them as "TechCorp." |
| **Spelling errors** | "Rajeev Enterprises" vs. "Rajiv Enterprises" | Typo in one document propagates as a "new" supplier. |
| **Changed names** | Supplier rebranded from "Quick Deliveries" to "SpeedShip Logistics" | Historical records reference the old name; new invoices use the new name. |
| **Customer self-identification** | Customer PO says "Ravi Traders." Payment comes from "R. K. Trading Co." Bank shows "RKTRADING." | Same customer, three different identities across three documents. |

### 7.3 Why This Breaks Reconciliation

If the system (or human) cannot determine that two documents refer to the same supplier/customer, **the documents cannot be matched**. They sit in separate silos as unreconciled items. The business may:

- Create duplicate supplier records.
- Fail to apply a payment against the correct invoice.
- Miss volume discounts that depend on aggregating purchases under one supplier.
- Report incorrect creditor/debtor balances.

---

## 8. Invoice Field Discrepancies

### 8.1 The Problem

**[CONFIRMED]** Differences in invoice numbers, dates, taxes, and amounts are explicitly identified as an investigation target.

### 8.2 Discrepancy Types

| Field | Discrepancy Type | Example | Root Cause |
|---|---|---|---|
| **Invoice Number** | PO reference on invoice doesn't match actual PO number | Invoice says "Against PO-445." Business has "PO-445A" (revised PO). | Supplier used the original PO number, not the amended one. |
| **Invoice Number** | Invoice number format changed mid-year | "INV-2026-001" becomes "2026/INV/001" | Supplier changed their invoicing software. |
| **Date** | Invoice date vs. delivery date mismatch | Invoice dated Nov 1; goods delivered Oct 28 | Invoice generated after delivery — normal but confuses date-based matching. |
| **Date** | Invoice date vs. PO date — large gap | PO dated Aug 15; invoice dated Nov 20 | Supplier delayed billing. Business forgot the PO existed. |
| **Tax** | Tax rate on invoice differs from expected | Invoice charges 18% GST. PO assumed 12% GST. | Tax rate changed, or wrong HSN code applied. |
| **Tax** | Tax calculation arithmetic error | Taxable value ₹10,000. GST 18% shown as ₹1,900 (should be ₹1,800) | Rounding, calculation error, or different tax base. |
| **Amount** | Line item price differs from PO | PO says ₹500/unit. Invoice says ₹520/unit. | Price increase not communicated, or old price list used for PO. |
| **Amount** | Total doesn't match sum of line items | Line items sum to ₹47,500. Invoice total says ₹48,000. | Hidden charges (packing, transport, handling) not broken out. |
| **Quantity** | Invoiced quantity differs from delivered | Invoice for 100 units. GRN shows 95 received. | Partial delivery, breakage, or counting error. |
| **Currency** | Invoice in USD, PO in INR | Supplier invoices in their home currency | Exchange rate must be applied; which rate? Which date? |

### 8.3 The Cascading Effect of Field Discrepancies

```mermaid
flowchart TD
    D1["Single field mismatch\n(e.g., price differs)"]
    D1 --> D2["Total amount changes"]
    D2 --> D3["Tax amount changes\n(calculated on new total)"]
    D3 --> D4["Payment amount must change"]
    D4 --> D5["Bank transaction won't match\noriginal expected amount"]
    D5 --> D6["Bank reconciliation fails"]
    D6 --> D7["Month-end close delayed"]

    style D1 fill:#e76f51,color:#fff
    style D7 fill:#d62828,color:#fff
```

A single ₹20/unit price difference on 100 units = ₹2,000 difference → ₹360 tax difference → ₹2,360 total difference → bank debit won't match → reconciliation breaks across **four documents**.

---

## 9. Delayed Payment Confirmations

### 9.1 The Problem

**[ASSUMPTION]** There is a temporal gap between when a payment is initiated and when it is confirmed and visible across all systems.

### 9.2 Payment Confirmation Timeline

| Event | Typical Delay | Evidence Available |
|---|---|---|
| Payment initiated (bank transfer / cheque) | T+0 | Payment voucher (internal) |
| Bank debits the payer's account | T+0 to T+1 | Bank transaction alert (SMS/email) |
| Payee's bank credits the amount | T+0 to T+3 (cheque: T+3 to T+7) | Payee's bank statement |
| Supplier acknowledges receipt | T+1 to T+14 (or never) | Payment receipt (if issued) |
| Payment appears in bank statement download | T+1 to T+30 (depending on download frequency) | Bank statement (PDF/CSV) |
| Payment reflected in accounting software | T+1 to T+60 (depends on data entry cadence) | Ledger entry |

### 9.3 Why Delays Cause Reconciliation Failures

| Failure Mode | Explanation |
|---|---|
| **"Paid but unconfirmed" limbo** | The business paid, but the bank statement hasn't been downloaded yet. The invoice still shows as "unpaid" in the reconciliation view. |
| **Double payment risk** | A supplier sends a payment reminder. The owner doesn't see the payment in their records (statement not yet imported). They pay again. |
| **Cash flow miscalculation** | The bank balance shows ₹5,00,000 but ₹1,50,000 in cheques haven't cleared yet. The *actual* available balance is ₹3,50,000. |
| **Supplier dispute** | Business says "we paid on the 5th." Supplier says "we received on the 12th." Both are right, but the reconciliation dates don't match. |

---

## 10. Human Errors & Operational Bottlenecks

### 10.1 Error Taxonomy

| Error Category | Specific Errors | Root Cause |
|---|---|---|
| **Data Entry Errors** | Wrong amount typed into accounting software. Invoice number transposed (INV-1234 entered as INV-1243). Wrong supplier selected from dropdown. | Manual data entry from paper/PDF into digital systems is inherently error-prone. |
| **Classification Errors** | Expense categorized under wrong head. Capital expenditure treated as operating expense. Personal expense mixed with business expense. | Bookkeeper lacks accounting expertise; categories are ambiguous. |
| **Omission Errors** | Invoice received but never entered. Payment made but not recorded. Delivery note discarded before data captured. | No systematic intake process; documents handled ad-hoc. |
| **Timing Errors** | Transaction recorded in wrong month. Invoice dated December but entered in January. Cash payment not recorded until bank statement forces it. | Batch processing and backlog accumulation. |
| **Matching Errors** | Payment allocated to wrong invoice. Two suppliers with similar names confused. Partial payment applied as full settlement. | No systematic matching; relies on human judgment and memory. |

### 10.2 Operational Bottlenecks

| Bottleneck | Description | Impact |
|---|---|---|
| **Single-person dependency** | One bookkeeper or the owner handles all financial reconciliation. | Illness, vacation, or turnover halts the process entirely. |
| **Month-end crunch** | All reconciliation deferred to the last week of the month when the accountant visits. | Errors discovered 30 days after they occurred; resolution context is lost. |
| **Tax-filing panic** | GST/VAT filing deadlines force rapid, unverified reconciliation. | Errors in tax returns, missed input credits, penalties. |
| **Supplier follow-up backlog** | Discrepancies requiring supplier contact pile up because no one has time to call/email. | Disputes age out; the business absorbs the loss silently. |
| **Bank statement lag** | Statements downloaded monthly (or less frequently). | 30-day blind spot in payment verification. |
| **Tool fragmentation** | Reconciliation uses a combination of Tally/QuickBooks, Excel, email search, and memory. | No single view of reconciliation status. |

---

## 11. Five Whys Report

### 11.1 Thread 1: Undetected Duplicate Payments

| Level | Question & Answer |
|---|---|
| **Symptom** | A business discovers it paid the same invoice twice. |
| **Why 1** | Because the invoice was processed for payment a second time. |
| **Why 2** | Because there was no record that the first payment had been made against that specific invoice. |
| **Why 3** | Because invoices are not tracked in a central register with payment status. |
| **Why 4** | Because the business relies on memory and email search to know what has been paid. |
| **Why 5 (Root Cause)** | **Because there is no single system that links every invoice to its payment status and prevents re-processing.** |

### 11.2 Thread 2: Unreconciled Bank Transactions at Month-End

| Level | Question & Answer |
|---|---|
| **Symptom** | At month-end, 30+ bank transactions cannot be matched to any invoice or expense. |
| **Why 1** | Because no one knows which business document each bank transaction relates to. |
| **Why 2** | Because bank narrations are truncated/cryptic and don't contain invoice or PO references. |
| **Why 3** | Because the business does not embed reference numbers in payment instructions consistently. |
| **Why 4** | Because there is no enforced process for including structured references when making payments. |
| **Why 5 (Root Cause)** | **Because the business has no payment-to-document linking protocol, and bank systems discard the metadata that would enable automated matching.** |

### 11.3 Thread 3: Disputed Invoice Goes Unresolved for Months

| Level | Question & Answer |
|---|---|
| **Symptom** | A ₹45,000 discrepancy between an invoice and PO remains open for 4 months. |
| **Why 1** | Because no one followed up with the supplier after the initial discrepancy was noticed. |
| **Why 2** | Because the discrepancy was noted on a sticky note that was lost. |
| **Why 3** | Because there is no system to track open discrepancies, assign owners, or set deadlines. |
| **Why 4** | Because discrepancy management is not treated as a process — it is treated as an interruption. |
| **Why 5 (Root Cause)** | **Because the business has no exception management workflow — discrepancies are noticed but never systematically resolved.** |

### 11.4 Thread 4: Incorrect Tax Filing

| Level | Question & Answer |
|---|---|
| **Symptom** | GST return shows input credit for invoices that were never actually received/paid. |
| **Why 1** | Because the tax preparer included all invoices in the system without verifying payment status. |
| **Why 2** | Because the system does not distinguish between "invoice received" and "invoice verified and paid." |
| **Why 3** | Because invoice lifecycle status is not tracked. |
| **Why 4** | Because the invoice storage system is a folder of PDFs with no metadata. |
| **Why 5 (Root Cause)** | **Because documents are stored as files without lifecycle state management — there is no distinction between received, verified, matched, paid, and reconciled.** |

### 11.5 Thread 5: Cash Flow Surprise

| Level | Question & Answer |
|---|---|
| **Symptom** | Business owner discovers the bank balance is ₹3,00,000 less than expected. |
| **Why 1** | Because several large payments were made but not reflected in the owner's mental model of cash position. |
| **Why 2** | Because the owner checks the bank balance directly but doesn't track outstanding commitments (approved but unpaid invoices, upcoming installments). |
| **Why 3** | Because there is no consolidated view of "committed but unspent" funds. |
| **Why 4** | Because invoices, POs, and payment schedules live in separate systems with no aggregation. |
| **Why 5 (Root Cause)** | **Because the business has no real-time visibility into its financial commitments across the procure-to-pay lifecycle.** |

### 11.6 Summary of Root Causes (Five Whys)

| ID | Root Cause | Threads |
|---|---|---|
| **RC-01** | No centralized invoice-to-payment linking system | Thread 1, 2 |
| **RC-02** | No payment-to-document reference protocol | Thread 2 |
| **RC-03** | No exception management workflow | Thread 3 |
| **RC-04** | No document lifecycle state management | Thread 4 |
| **RC-05** | No real-time financial commitment visibility | Thread 5 |

---

## 12. Fishbone / Ishikawa Analysis

### 12.1 Primary Fishbone: "Why Can't Small Businesses Reconcile Financial Documents?"

```mermaid
flowchart LR
    EFFECT["Cannot reliably\nreconcile financial\ndocuments"]

    subgraph People["👤 People"]
        P1["Single-person dependency"]
        P2["Lack of accounting expertise"]
        P3["No dedicated reconciliation role"]
        P4["Staff turnover loses context"]
    end

    subgraph Process["⚙️ Process"]
        PR1["No standardized intake process"]
        PR2["Batch reconciliation (monthly)"]
        PR3["No exception escalation path"]
        PR4["No feedback loop to suppliers"]
        PR5["No document naming/filing convention"]
    end

    subgraph Data["📄 Data / Documents"]
        D1["Documents in multiple channels"]
        D2["Inconsistent formats"]
        D3["Missing delivery evidence"]
        D4["No unique transaction reference across docs"]
        D5["Bank narrations are cryptic"]
    end

    subgraph Tools["🔧 Tools / Technology"]
        T1["No reconciliation software"]
        T2["Accounting software lacks matching"]
        T3["No OCR or extraction capability"]
        T4["No duplicate detection"]
        T5["No bank feed integration"]
    end

    subgraph External["🌐 External / Environment"]
        E1["Supplier invoice quality varies"]
        E2["Bank truncates payment references"]
        E3["Tax rules change frequently"]
        E4["Delivery providers don't issue formal PODs"]
        E5["Customers pay without referencing invoice #"]
    end

    subgraph Measurement["📊 Measurement"]
        M1["No KPIs for reconciliation health"]
        M2["Errors measured only at audit time"]
        M3["No aging analysis for unmatched items"]
        M4["Cash position based on bank balance only"]
    end

    People --> EFFECT
    Process --> EFFECT
    Data --> EFFECT
    Tools --> EFFECT
    External --> EFFECT
    Measurement --> EFFECT
```

### 12.2 Cause Category Weighting

**[HYPOTHESIS]** Based on domain analysis, the relative contribution of each cause category:

| Category | Relative Weight | Rationale |
|---|---|---|
| **Data / Documents** | ★★★★★ | The fundamental input problem. If documents were standardized and centralized, most other issues diminish. |
| **Process** | ★★★★☆ | No process exists to reconcile systematically. Even with perfect data, ad-hoc processes would fail. |
| **Tools / Technology** | ★★★★☆ | The absence of purpose-built tooling forces manual processes. This is the gap InvoiceTruth fills. |
| **People** | ★★★☆☆ | Small teams lack specialization, but the problem isn't people — it's that people are asked to do what systems should do. |
| **External** | ★★★☆☆ | Suppliers, banks, and logistics providers create friction, but the business can't control them. |
| **Measurement** | ★★☆☆☆ | Lack of measurement is a symptom of lacking tools and process, not an independent cause. |

---

## 13. Stakeholder Impact Matrix

### 13.1 Impact by Stakeholder and Problem

| Problem | Business Owner | Bookkeeper / Accountant | Supplier | Customer | Auditor | Tax Authority |
|---|---|---|---|---|---|---|
| **Document fragmentation** | High — can't find documents when needed | High — must search multiple places | Low | Low | High — can't verify claims | Medium |
| **Format inconsistency** | Low — doesn't deal with extraction | High — must manually re-key data | Medium — their format causes the issue | Low | Medium | Medium — standardized formats expected |
| **Duplicate payments** | **Critical** — direct cash loss | High — responsible for catching them | Low — benefit from receiving extra payment | Low | High — material misstatement | Medium |
| **Partial deliveries/payments** | High — cash flow confusion | **Critical** — complex tracking burden | Medium — must track their side too | Medium | High — complex evidence chain | Medium |
| **Missing delivery evidence** | High — can't dispute overbilling | High — can't complete matching | Medium — may be asked to re-prove delivery | Low | **Critical** — evidence gap | Medium |
| **Identity mismatches** | Medium — thinks of suppliers by nickname | **Critical** — must resolve before matching | Low — unaware of the problem | Low — unaware | High — entity confusion in reports | High — wrong GSTIN/TIN |
| **Field discrepancies** | High — doesn't know whom to trust | **Critical** — must investigate every one | Medium — may need to issue corrections | Medium — may overpay | High — accuracy of records | High — tax base affected |
| **Delayed payment confirmation** | High — cash flow surprise | High — can't close reconciliation | Medium — thinks payment is late | Low | Medium | Low |
| **Human errors** | High — absorbs the financial cost | **Critical** — often the source of errors | Low | Low | High — errors distort financial picture | High — errors in filings |

### 13.2 Aggregate Stakeholder Pain Score

| Stakeholder | Total Pain Score (sum of severities) | Primary Pain Driver |
|---|---|---|
| **Bookkeeper / Accountant** | **Highest** | They bear the operational burden of every problem. Every failure lands on their desk. |
| **Business Owner** | **High** | They bear the financial consequences — cash loss, audit risk, compliance penalties. |
| **Auditor** | **High** | They cannot trust the evidence they're given because the trail is incomplete and inconsistent. |
| **Tax Authority** | **Medium-High** | Incorrect filings, missed credits, wrong entity references — all trace back to reconciliation failures. |
| **Supplier** | **Medium** | They experience delayed payments and dispute friction, but they don't bear the reconciliation burden. |
| **Customer** | **Low** | Mostly insulated from the business's internal reconciliation problems. |

---

## 14. Cause-and-Effect Diagrams

### 14.1 Master Cause-and-Effect Chain

```mermaid
flowchart TD
    subgraph RootCauses["ROOT CAUSES"]
        RC1["RC-01: No centralized\ndocument-to-payment\nlinking system"]
        RC2["RC-02: No payment-to-document\nreference protocol"]
        RC3["RC-03: No exception\nmanagement workflow"]
        RC4["RC-04: No document\nlifecycle state management"]
        RC5["RC-05: No real-time financial\ncommitment visibility"]
        RC6["RC-06: No standardized\ndocument intake process"]
        RC7["RC-07: No entity\nresolution capability"]
    end

    subgraph Intermediate["INTERMEDIATE EFFECTS"]
        IE1["Documents can't be\nmatched to payments"]
        IE2["Discrepancies are noticed\nbut never resolved"]
        IE3["Duplicate documents\ngo undetected"]
        IE4["Supplier identities\ncan't be consolidated"]
        IE5["Invoice status is\nunknown (paid? verified?)"]
        IE6["Financial commitments\nare invisible"]
    end

    subgraph Symptoms["VISIBLE SYMPTOMS"]
        SY1["Duplicate payments"]
        SY2["Unreconciled bank\ntransactions"]
        SY3["Month-end close\ntakes weeks"]
        SY4["Tax filing errors"]
        SY5["Cash flow surprises"]
        SY6["Supplier disputes\nlast months"]
        SY7["Audit failures"]
        SY8["Silent cash leakage"]
    end

    subgraph Consequences["BUSINESS CONSEQUENCES"]
        BC1["Direct financial loss"]
        BC2["Compliance penalties"]
        BC3["Relationship damage\nwith suppliers"]
        BC4["Decision-making on\nflawed data"]
        BC5["Owner stress and\ntime drain"]
    end

    RC1 --> IE1
    RC2 --> IE1
    RC6 --> IE3
    RC4 --> IE5
    RC7 --> IE4
    RC3 --> IE2
    RC5 --> IE6

    IE1 --> SY1
    IE1 --> SY2
    IE3 --> SY1
    IE2 --> SY6
    IE5 --> SY4
    IE4 --> SY2
    IE4 --> SY4
    IE6 --> SY5
    IE5 --> SY3
    IE2 --> SY3

    SY1 --> BC1
    SY2 --> BC5
    SY3 --> BC5
    SY4 --> BC2
    SY5 --> BC4
    SY6 --> BC3
    SY7 --> BC2
    SY8 --> BC1

    style RC1 fill:#1b4332,color:#fff
    style RC2 fill:#1b4332,color:#fff
    style RC3 fill:#1b4332,color:#fff
    style RC4 fill:#1b4332,color:#fff
    style RC5 fill:#1b4332,color:#fff
    style RC6 fill:#1b4332,color:#fff
    style RC7 fill:#1b4332,color:#fff
    style SY1 fill:#e76f51,color:#fff
    style SY8 fill:#e76f51,color:#fff
    style BC1 fill:#d62828,color:#fff
    style BC2 fill:#d62828,color:#fff
```

### 14.2 Feedback Loops (Vicious Cycles)

```mermaid
flowchart TD
    A["Reconciliation takes\ntoo long"] --> B["Deferred to month-end"]
    B --> C["Context lost over\n30 days"]
    C --> D["Resolution becomes\nharder"]
    D --> A

    E["Error found but\ntoo old to dispute"] --> F["Business absorbs\nthe loss"]
    F --> G["No feedback\nto supplier"]
    G --> H["Supplier repeats\nthe same error"]
    H --> E

    style A fill:#e76f51,color:#fff
    style E fill:#e76f51,color:#fff
```

These are **self-reinforcing failure loops**. Without intervention, they worsen over time.

---

## 15. Symptoms vs. Root Causes

> [!WARNING]
> Building product features that address **symptoms** without fixing **root causes** will result in a product that treats pain without curing disease. InvoiceTruth must target root causes.

### 15.1 Separation Table

| ID | Observable Symptom | Underlying Root Cause | Why the Distinction Matters |
|---|---|---|---|
| SY-01 | "We paid the same invoice twice" | **RC-01:** No centralized invoice-to-payment linking | Building a "duplicate alert" treats the symptom. Building a document-payment linking system prevents it. |
| SY-02 | "We have 50 unmatched bank transactions every month" | **RC-02:** No payment reference protocol + **RC-07:** No entity resolution | Building better bank import treats the symptom. Establishing reference protocols + entity resolution prevents it. |
| SY-03 | "Month-end close takes 2 weeks" | **RC-06:** No standardized intake + **RC-04:** No lifecycle state tracking | Hiring more bookkeepers treats the symptom. Automated intake + state management prevents it. |
| SY-04 | "Our GST return had errors; we got a notice" | **RC-04:** No document lifecycle state management | A tax report generator treats the symptom. Ensuring only verified, reconciled invoices enter tax reports prevents it. |
| SY-05 | "We didn't know we were running out of cash" | **RC-05:** No financial commitment visibility | A cash balance dashboard treats the symptom. Tracking committed-but-unpaid obligations prevents it. |
| SY-06 | "The supplier says we owe ₹2,00,000 but we think it's ₹1,70,000" | **RC-03:** No exception management + **RC-07:** No entity resolution | A dispute tracker treats the symptom. Systematic reconciliation with evidence linking prevents the dispute from arising. |
| SY-07 | "The auditor couldn't verify our purchase records" | **RC-04:** No lifecycle state + **RC-01:** No evidence linking | An audit report generator treats the symptom. Maintaining evidence chains from day one prevents the gap. |
| SY-08 | "We're losing money but we don't know where" | **All root causes combined** | No single feature addresses this. It requires the **entire reconciliation ecosystem**. |

### 15.2 Root Cause Prioritization

| Root Cause | Symptoms It Drives | Frequency | Financial Impact | Priority |
|---|---|---|---|---|
| **RC-01:** No document-to-payment linking | SY-01, SY-02, SY-07, SY-08 | Very High | High | **P0 — Critical** |
| **RC-07:** No entity resolution | SY-02, SY-04, SY-06 | High | Medium-High | **P0 — Critical** |
| **RC-04:** No lifecycle state management | SY-03, SY-04, SY-07 | High | Medium | **P1 — High** |
| **RC-06:** No standardized intake | SY-03, SY-08 | Very High | Medium | **P1 — High** |
| **RC-03:** No exception management | SY-06, SY-08 | Medium | Medium | **P1 — High** |
| **RC-05:** No financial commitment visibility | SY-05, SY-08 | Medium | High | **P2 — Medium** |
| **RC-02:** No payment reference protocol | SY-02 | High | Low-Medium | **P2 — Medium** |

---

## 16. Operational Failure Catalogue

> Every identified failure includes: explanation, cause, affected stakeholder(s), and potential business consequence.

### 16.1 Document Lifecycle Failures

| ID | Failure | Explanation | Root Cause | Affected Stakeholders | Business Consequence |
|---|---|---|---|---|---|
| **F-001** | Invoice received but never recorded | Document arrives via email or WhatsApp and is not entered into any tracking system. | RC-06: No standardized intake | Owner, Bookkeeper | Goods/services consumed but never paid; or paid late with penalties. |
| **F-002** | Invoice recorded but never matched to PO | Invoice exists in the system but no one links it to the original purchase order. | RC-01: No linking system | Bookkeeper, Auditor | Cannot verify that the purchase was authorized. Audit risk. |
| **F-003** | Invoice matched but delivery not verified | Invoice and PO match, but no one confirms whether goods were actually received. | Missing delivery evidence | Owner, Bookkeeper | Business pays for goods it may not have received. |
| **F-004** | Payment made but not recorded against invoice | Money is transferred but the invoice is not marked as paid. | RC-01: No linking system | Bookkeeper, Supplier | Invoice appears unpaid; supplier sends reminders; potential duplicate payment. |
| **F-005** | Document lost after receipt | Paper document discarded, file deleted, phone changed, email archived. | RC-06: No intake process | Owner, Auditor | Evidence permanently lost. Audit trail broken. |

### 16.2 Matching & Reconciliation Failures

| ID | Failure | Explanation | Root Cause | Affected Stakeholders | Business Consequence |
|---|---|---|---|---|---|
| **F-006** | PO-to-Invoice quantity mismatch undetected | Invoice bills for 100 units; PO was for 80. No one catches the difference. | RC-01: No linking + manual process | Owner, Bookkeeper | Overpayment of 20 units. |
| **F-007** | Price variance undetected | Supplier raised prices; new invoice reflects higher prices than the PO. | RC-01 + RC-03 | Owner | Paying more than agreed without negotiation. |
| **F-008** | Partial payment treated as full settlement | ₹70,000 paid against ₹1,00,000 invoice. The ₹30,000 balance is forgotten. | RC-04: No lifecycle state | Bookkeeper, Supplier | Supplier not fully paid; aging payable grows silently. |
| **F-009** | Payment allocated to wrong invoice | Payment of ₹50,000 credited against INV-301 instead of INV-305. | RC-07: Entity resolution + human error | Bookkeeper | INV-301 shows overpaid; INV-305 shows unpaid. Both records are wrong. |
| **F-010** | Duplicate invoice processed as new | Same invoice arrives via email and post. Both are entered. Both are paid. | RC-06: No intake dedup | Owner, Bookkeeper | Direct cash loss from double payment. |

### 16.3 Bank Reconciliation Failures

| ID | Failure | Explanation | Root Cause | Affected Stakeholders | Business Consequence |
|---|---|---|---|---|---|
| **F-011** | Bank transaction unmatched | Bank debit of ₹35,000 cannot be linked to any invoice or expense. | RC-02 + RC-07 | Bookkeeper | Unknown spend; books don't balance; auditor raises concern. |
| **F-012** | Cheque issued but not presented | Cheque for ₹1,20,000 hasn't been cashed for 60 days. | RC-04: No lifecycle state | Owner, Bookkeeper | Cash reserved but not deducted from bank; inflated apparent balance. |
| **F-013** | Bank charges not anticipated | Bank debits service charges, interest, or penalties not reflected in business records. | No bank integration | Bookkeeper | Small recurring discrepancies accumulate to material amounts. |
| **F-014** | Inter-account transfers treated as expenses | Transfer from current account to savings is recorded as an expense. | Classification error | Bookkeeper | Expenses overstated; profit understated; tax miscalculation. |

### 16.4 Tax & Compliance Failures

| ID | Failure | Explanation | Root Cause | Affected Stakeholders | Business Consequence |
|---|---|---|---|---|---|
| **F-015** | Input tax credit claimed on unverified invoices | GST credit claimed for invoices that haven't been matched to actual purchases. | RC-04: No lifecycle state | Owner, Tax Authority | Incorrect GST return; potential penalty if supplier didn't file their return. |
| **F-016** | Wrong GSTIN on invoice | Supplier invoices under wrong GSTIN (branch vs. HQ). | RC-07: Entity resolution | Bookkeeper, Tax Authority | Input credit rejected on GSTN mismatch; notice from tax authority. |
| **F-017** | TDS not accounted for in payment matching | ₹1,00,000 invoice; ₹98,000 paid (₹2,000 TDS withheld). System shows ₹2,000 "shortfall." | RC-01: No linking system | Bookkeeper, Auditor | False discrepancy; wasted investigation time; or TDS not deposited. |
| **F-018** | Credit note not reflected in tax return | Supplier issues credit note of ₹15,000. It's filed physically but never entered into tax calculations. | RC-06: No intake process | Tax Authority, Bookkeeper | Input credit overstated; tax liability understated. |

### 16.5 Supplier Relationship Failures

| ID | Failure | Explanation | Root Cause | Affected Stakeholders | Business Consequence |
|---|---|---|---|---|---|
| **F-019** | Legitimate payment not acknowledged | Business paid the supplier, but the supplier's records don't show it (bank delay, wrong reference). | RC-02: No reference protocol | Owner, Supplier | Strained relationship; wasted time proving payment. |
| **F-020** | Disputed amount never resolved | ₹25,000 discrepancy identified in January. No follow-up. December arrives; both sides have forgotten the context. | RC-03: No exception workflow | Owner, Supplier | Business absorbs the loss or writes it off. |
| **F-021** | Supplier creates duplicate vendor record | Same supplier exists as "ABC Supplies" and "A.B.C. Supplies Pvt Ltd" in the system. | RC-07: Entity resolution | Bookkeeper | Purchase history fragmented; volume discounts missed; payment split across two records. |

---

## 17. Problem Severity Assessment

### 17.1 Severity Framework

| Severity | Financial Impact | Frequency | Detection Difficulty | Recovery Effort |
|---|---|---|---|---|
| **Critical** | Direct cash loss > 1% of revenue | Occurs weekly or more | Unlikely to be caught without automation | Requires external party cooperation |
| **High** | Indirect cost or risk > 0.5% of revenue | Occurs monthly | Caught eventually but after damage done | Requires significant investigation |
| **Medium** | Operational inefficiency; time wasted | Occurs monthly | Usually caught during month-end close | Resolvable internally with effort |
| **Low** | Minor inconvenience | Occasional | Usually obvious when it occurs | Quick fix |

### 17.2 Problem Severity Matrix

| Problem Area | Severity | Justification |
|---|---|---|
| **Duplicate payments** | **Critical** | Direct cash loss. Often undetected for months. Recovery requires supplier cooperation. |
| **Missing delivery evidence** | **Critical** | Prevents three-way matching entirely. Unrecoverable if evidence never existed. |
| **Entity resolution failures** | **High** | Breaks matching across the board. Silently fragments financial records. |
| **Invoice field discrepancies** | **High** | High frequency. Each one requires manual investigation. Cascading effect on amounts, tax, payment. |
| **Document fragmentation** | **High** | Foundational problem. Every other problem is amplified when documents can't be found. |
| **Partial delivery/payment tracking** | **High** | Creates long-lived open reconciliation items that become "noise" in the system. |
| **Delayed payment confirmations** | **Medium** | Causes false alarms and cash flow miscalculation but is usually self-correcting with time. |
| **Format inconsistency** | **Medium** | Major pain for extraction/automation but doesn't directly cause financial loss if humans compensate. |
| **Human data entry errors** | **Medium** | Frequent but individually small. Aggregate effect can be large. |
| **Month-end bottleneck** | **Medium** | Time and stress cost, not direct financial cost. |

### 17.3 Severity Heat Map

```mermaid
flowchart TD
    subgraph Critical["🔴 CRITICAL"]
        C1["Duplicate payments\n(F-010, F-004)"]
        C2["Missing delivery evidence\n(F-003, F-005)"]
    end

    subgraph High["🟠 HIGH"]
        H1["Entity resolution failures\n(F-009, F-016, F-021)"]
        H2["Invoice field discrepancies\n(F-006, F-007)"]
        H3["Document fragmentation\n(F-001, F-005)"]
        H4["Partial delivery/payment\n(F-008)"]
    end

    subgraph Medium["🟡 MEDIUM"]
        M1["Delayed payment confirmation\n(F-012, F-019)"]
        M2["Format inconsistency"]
        M3["Human data entry errors\n(F-009, F-014)"]
        M4["Month-end bottleneck"]
    end

    subgraph Low["🟢 LOW"]
        L1["Bank charges not anticipated\n(F-013)"]
    end
```

### 17.4 InvoiceTruth's Response to Each Severity Level

| Severity | InvoiceTruth's Strategic Response |
|---|---|
| **Critical** | These problems define InvoiceTruth's core value. The reconciliation engine and evidence linking system must **eliminate** these failures in V1. |
| **High** | These problems are primary use cases. InvoiceTruth must **significantly reduce** their frequency through automation and intelligent matching. |
| **Medium** | These problems are addressed as natural side effects of solving Critical and High problems. Dedicated features are **nice-to-have** for V1. |
| **Low** | These problems can be addressed in later versions or through integration with external tools. |

---

## Appendix A: Root Cause Summary Table

| ID | Root Cause | Category | Symptoms Driven | InvoiceTruth Capability that Addresses It |
|---|---|---|---|---|
| **RC-01** | No centralized document-to-payment linking | Process / Tool gap | SY-01, SY-02, SY-07, SY-08 | C-05: Reconciliation Engine + C-07: Evidence Linking |
| **RC-02** | No payment-to-document reference protocol | Process gap | SY-02 | S-05: Bank Integration + process guidance |
| **RC-03** | No exception management workflow | Process gap | SY-06, SY-08 | S-01: Workflow Automation + C-06: Discrepancy Detection |
| **RC-04** | No document lifecycle state management | Tool gap | SY-03, SY-04, SY-07 | C-01: Document Ingestion + C-03: Classification |
| **RC-05** | No real-time financial commitment visibility | Tool gap | SY-05, SY-08 | S-03: BI & Reporting |
| **RC-06** | No standardized document intake process | Process gap | SY-03, SY-08 | C-01: Document Ingestion |
| **RC-07** | No entity resolution capability | Tool gap | SY-02, SY-04, SY-06 | C-04: Entity Resolution |

> Capability IDs (C-xx, S-xx) reference the Product Capability Map in P00-001.

---

## Appendix B: Investigation Methodology

| Technique | Purpose | Sections Applied |
|---|---|---|
| **Process Walkthrough** | Understand the current manual reconciliation workflow step by step | §1 |
| **Channel Mapping** | Identify where documents live and why they're fragmented | §2 |
| **Format Analysis** | Catalog the variations that make extraction and matching hard | §3 |
| **Scenario Analysis** | Investigate specific failure scenarios (duplicates, partials, missing evidence, identity, discrepancies, delays) | §4–§9 |
| **Error Taxonomy** | Classify human errors and operational bottlenecks by type | §10 |
| **Five Whys** | Trace visible symptoms back to root causes through iterative questioning | §11 |
| **Fishbone / Ishikawa** | Organize all contributing causes into structured categories | §12 |
| **Stakeholder Impact Matrix** | Assess which stakeholders are most affected by which problems | §13 |
| **Cause-and-Effect Diagrams** | Visualize causal chains and feedback loops | §14 |
| **Symptom-Cause Separation** | Ensure the product targets root causes, not just symptoms | §15 |
| **Failure Cataloguing** | Create a comprehensive registry of every identified failure mode | §16 |
| **Severity Assessment** | Prioritize problems by financial impact, frequency, detection difficulty, and recovery effort | §17 |

---

## Appendix C: Cross-Reference to P00-001

| P00-002 Root Cause | P00-001 Assumption Validated/Challenged | P00-001 Open Decision Informed |
|---|---|---|
| RC-01: No linking system | A-12: Document belongs to one transaction (challenged — many-to-many is common) | D-08: Matching confidence model |
| RC-02: No reference protocol | A-06: Bank data in machine-readable formats (challenged — narrations are still cryptic) | D-05: Build vs. buy for OCR |
| RC-03: No exception workflow | A-01: Primary user is owner/bookkeeper (confirmed — they have no time for exception management) | D-09: Human-in-the-loop threshold |
| RC-04: No lifecycle state | A-08: Users adopt alongside accounting software (supported — the accounting software doesn't track lifecycle) | D-06: Relationship to accounting software |
| RC-05: No commitment visibility | A-02: < 500 transactions/month (needs validation — even 100 creates visibility problems) | D-16: API-first or UI-first |
| RC-06: No intake process | A-03: Documents arrive via email/upload/scan (confirmed and expanded — WhatsApp is a major channel) | D-14: Notification channels |
| RC-07: No entity resolution | A-04: Business has accounting software (supported — but accounting software doesn't resolve entities well) | D-04: Industry prioritization |

---

*End of Document P00-002*

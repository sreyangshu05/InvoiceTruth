# P00-009 — Target Audience & Stakeholder Investigation

**Document ID:** P00-009  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — UX Research & Product Strategy  
**Prerequisites:**  
- [P00-001 — Project Understanding](./P00-001-InvoiceTruth-Project-Understanding.md)  
- [P00-003 — Proposed Solution Definition](./P00-003-Proposed-Solution-Definition.md)  
- [P00-004 — Global & Regional Market Research](./P00-004-Global-Regional-Market-Research.md)  
- [P00-008 — Market Gap & Product Differentiation](./P00-008-Market-Gap-Product-Differentiation.md)

---

> [!NOTE]
> **Key Design Principle (No Forced Accounts).**  
> Not every participant in a financial transaction needs — or wants — an InvoiceTruth login. A supplier sending an invoice via email, a customer paying via bank transfer, or a warehouse helper snapping a delivery challan photo can participate through **zero-account or external-link mechanisms** (email forwarding, shared read-only audit packages, or lightweight capture links).  
> Statements are tagged `[ASSUMPTION]` or `[HYPOTHESIS]` where drawn from domain research pending direct user interviews.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Industry Segmentation (12 SME Categories)](#2-industry-segmentation-12-sme-categories)
3. [Stakeholder Register (All 11 Roles)](#3-stakeholder-register-all-11-roles)
4. [Primary, Secondary & Indirect User Classification](#4-primary-secondary--indirect-user-classification)
5. [Stakeholder Interaction Matrix](#5-stakeholder-interaction-matrix)
6. [User Permission & Access Requirements (RBAC Matrix)](#6-user-permission--access-requirements-rbac-matrix)
7. [Key UX & Onboarding Implications](#7-key-ux--onboarding-implications)

---

## 1. Executive Summary

Across small and medium businesses, financial evidence flows through **three distinct circles of participants**:

1. **Core Operators (Require Full/Role-Scoped Accounts):** Bookkeepers, Accountants (internal & external CAs/CPAs), Finance Managers, Business Owners, Procurement Officers, and Organization Admins.
2. **First-Mile Contributors (Need Zero-Friction Capture, Often No Full Dashboard Account):** Warehouse Employees and Store Managers who only need to submit delivery proofs, GRNs, or counter receipts.
3. **External Counterparties (Should NOT Require Platform Accounts in V1):** Suppliers, Customers, and External Auditors — who interact via emailed documents, dispute summaries, or time-bound read-only evidence exports.

Industry-wise, **Wholesalers, Distributors, Multi-Supplier Retailers, Construction Firms, and Small Exporters/Importers** exhibit the highest density of multi-document reconciliation pain (`PO + Delivery Proof + Invoice + Bank/Forex`), whereas **Professional Service Agencies** have simpler 2-way needs (`Contract/SOW + Invoice + Payment`).

---

## 2. Industry Segmentation (12 SME Categories)

| # | Business Category | Core Reconciliation Workflow | Typical Document Volume `[ASSUMPTION]` | Key Document Pain Points | V1 Fit & Priority |
|---|---|---|---|---|---|
| **1** | **Wholesalers** | P2P 3-way (`PO ↔ Challan/GRN ↔ Invoice ↔ Credit Note ↔ Bank`) + O2C | Medium–High (150–1,000+/mo) | Partial deliveries, damaged-goods credit notes, trade discounts, WhatsApp challans | **🥇 Tier 1 (Primary)** |
| **2** | **Distributors** | Bulk P2P + multi-outlet/sub-dealer O2C + scheme rebates | High (300–2,000+/mo) | Volume rebates, batch/expiry claims, multi-PO consolidated invoices, bank NEFT matching | **🥇 Tier 1 (Primary)** |
| **3** | **Retailers** | Multi-supplier P2P + daily POS/UPI/card settlement vs. bank | High (200–1,500+/mo) | Frequent supplier price hikes, missing counter delivery slips, gateway/POS settlement fees | **🥇 Tier 1 (Primary)** |
| **4** | **Construction Businesses** | Project/Site P2P (`Material PO ↔ Site Photo POD ↔ Progress Bill ↔ Retention`) | Medium (50–400/mo, high value) | Site delivery photos stuck on WhatsApp, retention holdbacks (5%–10%), milestone billing | **🥈 Tier 2 (High Pain, Field UX)** |
| **5** | **Manufacturers (Small-Scale)** | Raw material BOM POs + GRNs + job-work challans + GST/tax invoices | Medium–High (100–800/mo) | Subcontractor/job-work reconciliation, partial raw-material receipts, freight bills | **🥈 Tier 2** |
| **6** | **E-Commerce Businesses** | Upstream supplier P2P + Marketplace O2C (`Orders ↔ Settlement ↔ Fees/Returns ↔ Bank`) | Very High (500–10,000+/mo) | Marketplace commission/TCS/TDS deductions, return/RTO mismatches, payment gateway splits | **🥈 Tier 2 (Needs Settlement Sync)** |
| **7** | **Restaurants & Hospitality** | Daily perishable P2P (produce/beverages) + aggregator payouts (Swiggy/Zomato/UberEats) | High (150–800/mo, many small bills) | No formal POs for daily produce, missing delivery notes, food-aggregator commission deductions | **🥈 Tier 2** |
| **8** | **Small Exporters & Importers** | Cross-border PO + Commercial Invoice + Packing List + Bill of Lading + Customs/CHA + Forex Bank | Low–Medium (30–300/mo, high complexity) | Multi-currency FX differences, freight/CHA pass-through bills, bank remittance advice matching | **🥉 Tier 3 (V2 Multi-Currency)** |
| **9** | **Logistics Businesses** | Fleet fuel/toll/maintenance expenses + Waybill/POD ↔ Freight Invoice ↔ Client Payment | High (200–1,500/mo) | Proof-of-Delivery (POD) delays blocking customer billing, driver cash/UPI advances | **🥉 Tier 3** |
| **10** | **Independent Traders** | Informal/semi-formal buy-sell (`WhatsApp quote ↔ Bill ↔ UPI/NEFT`) | Low–Medium (30–200/mo) | Zero formal POs, heavy WhatsApp reliance, high price-sensitivity | **🥉 Tier 3 (Price-Sensitive)** |
| **11** | **Professional Service Agencies** | SOW/Retainer ↔ Time/Milestone Invoice ↔ TDS/Withholding ↔ Bank Credit + SaaS Expenses | Low (20–150/mo) | Retainer drawdown tracking, TDS deductions (10% in India) appearing as payment shortfalls | **🥉 Tier 3 (2-Way Only)** |
| **12** | **Other SMEs (Healthcare Clinics, Pharmacies, Agri-Input)** | Clinics/Pharmacies: high-SKU distributor P2P + insurance/TPA claims; Agri: seasonal credit & mandi/dealer bills | Medium–High | High-frequency distributor credit notes (expired stock), delayed insurance settlements | **Opportunistic / V2** |

---

## 3. Stakeholder Register (All 11 Roles)

### ROLE-01: Business Owners / Founders / Proprietors
* **Responsibilities:** Overall P&L, cash-flow health, vendor negotiations, final approval on large payouts and dispute write-offs.
* **Existing Software Usage:** Banking apps, WhatsApp, email, occasional read-only view of Tally/QBO/Xero/Zoho.
* **Financial Workflows:** Approving payments, checking daily bank balance, resolving escalated supplier disputes.
* **Operational Challenges:** Cash-flow blind spots (`RC-05`), discovering duplicate payments or supplier price hikes months too late, time lost chasing staff/accountants for proof.
* **Information Requirements:** High-level dashboard: *What is reconciled? What is discrepant? How much cash is committed vs. free? Who overcharged us?*
* **Permission Requirements:** **Full Admin / Owner** (or Executive Approver) — read all, approve/waive discrepancies, manage billing/users.
* **Account Needed?** **Yes** (Executive web/mobile dashboard + email/WhatsApp alert summaries).
* **Expected Benefits:** Financial confidence, zero duplicate-payment leakage, 5-minute daily visibility.
* **Adoption Barriers:** Zero patience for complex accounting jargon or manual data entry; fear of cloud security breaches.

---

### ROLE-02: Finance Managers / Controllers
* **Responsibilities:** Enforcing internal controls, managing AP/AR aging, cash-flow forecasting, overseeing month-end close, managing bookkeepers. *(Present in larger small/mid-sized firms, 25–150+ staff).*
* **Existing Software Usage:** Zoho Books, QBO/Xero, Excel, banking portals, approval tools.
* **Financial Workflows:** Reviewing exception queues, authorizing high-value vendor payouts, reconciling bank/gateway settlements, preparing management reports.
* **Operational Challenges:** Month-end bottlenecks (`P00-002` §10.2), lack of Segregation of Duties (SoD), manual tracking of partial deliveries/advances.
* **Information Requirements:** Exception aging reports, confidence-score audit logs, PO fulfillment ledgers, cash commitment schedules.
* **Permission Requirements:** **Manager / Controller** — configure matching tolerances & approval thresholds, approve/reject discrepancies, export audit packages, cannot delete original evidence.
* **Account Needed?** **Yes** (Full operational account).
* **Expected Benefits:** Faster month-end close, enforceable maker-checker controls, clear accountability.
* **Adoption Barriers:** Resistance if InvoiceTruth doesn't sync cleanly with their existing ERP/accounting ledger.

---

### ROLE-03: Accountants (Internal & External CAs / CPAs)
* **Responsibilities:** Statutory compliance (GST/VAT/Income Tax), ledger accuracy, Input Tax Credit (ITC) verification, period-end adjustments, audit preparation.
* **Existing Software Usage:** TallyPrime, Zoho Books, QuickBooks, Xero, ClearTax, Excel.
* **Financial Workflows:** Verifying tax rates/GSTINs, matching purchase registers against tax portals (GSTR-2B), checking TDS deductions, finalizing books.
* **Operational Challenges:** Clients dumping disorganized PDFs/WhatsApp photos days before tax deadlines; missing invoices causing disallowed ITC; unrecorded credit notes.
* **Information Requirements:** Tax-verified invoice lists, GSTIN/tax-rate mismatch flags, TDS-adjusted payment links, downloadable audit-ready evidence bundles.
* **Permission Requirements:** **Accountant / Practice Collaborator** — view all documents & evidence chains, verify/correct extracted tax fields (versioned), sync to accounting ledger, export audit packs.
* **Account Needed?** **Yes** (Multi-client Practice/Advisor view for external CAs; full operational view for internal accountants).
* **Expected Benefits:** 70%–80% less time chasing clients for missing bills (`[HYPOTHESIS]`); clean, pre-reconciled data ready for tax filing.
* **Adoption Barriers:** Fear that automation will make mistakes on tax classifications; reluctance to learn another UI unless it saves time across *all* clients.

---

### ROLE-04: Bookkeepers
* **Responsibilities:** Day-to-day recording of bills, expenses, payments, and bank reconciliations. *(Bears the highest operational pain in `P00-002` §13.2).*
* **Existing Software Usage:** TallyPrime, QBO, Xero, Zoho Books, Excel, Dext, email, WhatsApp Web.
* **Financial Workflows:** Opening incoming PDFs/photos, checking against POs, keying into accounting software, downloading bank CSVs, matching payments.
* **Operational Challenges:** Manual re-keying errors, cryptic bank narrations, chasing warehouse staff for delivery confirmation, tracking partial payments.
* **Information Requirements:** Side-by-side document viewer vs. extracted fields, suggested entity/invoice matches, clear "to-review" queue.
* **Permission Requirements:** **Operator / Preparer** — upload/ingest docs, edit extracted metadata (append-only), link evidence chains, propose matches, flag discrepancies. *(Restricted from waiving high-value discrepancies if SoD is enabled).*
* **Account Needed?** **Yes** (Primary daily power-user account).
* **Expected Benefits:** Eliminates manual data entry and month-end hunting; turns days of matching into minutes.
* **Adoption Barriers:** Cultural inertia ("I already know my Excel/Tally shortcuts"); fear of job displacement if framed as "replacing bookkeepers."

---

### ROLE-05: Procurement Officers / Purchasing Managers
* **Responsibilities:** Vendor sourcing, price negotiation, issuing Purchase Orders (POs), tracking supplier fulfillment and price compliance.
* **Existing Software Usage:** Accounting PO module, Excel, email, WhatsApp, inventory software.
* **Financial Workflows:** Creating POs, amending POs, following up on short deliveries or supplier price hikes.
* **Operational Challenges:** Suppliers billing higher unit prices than the agreed PO (`F-007`), billing for unordered items, or failing to issue credit notes for damaged goods.
* **Information Requirements:** PO fulfillment status (ordered vs. delivered vs. invoiced), price/quantity variance alerts by supplier, supplier discrepancy history.
* **Permission Requirements:** **Procurement Scope** — upload/sync POs, view matched invoices & GRNs for their POs, comment/investigate price & quantity discrepancies. *(No access to bank balances or payroll/sensitive GL).*
* **Account Needed?** **Yes** (Scoped account in mid-sized SMBs; often combined with Owner/Manager in micro-SMBs).
* **Expected Benefits:** Immediate visibility when suppliers breach negotiated prices or short-deliver.
* **Adoption Barriers:** Extra step if PO creation is already done elsewhere — must sync POs automatically from accounting/inventory tools.

---

### ROLE-06: Store Managers (Retail / Restaurant / Branch)
* **Responsibilities:** Daily store operations, receiving local deliveries, managing counter/petty-cash receipts, closing daily POS/UPI/card tills.
* **Existing Software Usage:** POS system, WhatsApp, mobile camera, paper registers.
* **Financial Workflows:** Signing vendor delivery challans at the store, photographing receipts, reporting daily till totals.
* **Operational Challenges:** Paper receipts fade or get lost; head-office accountant constantly calls asking *"What was this ₹4,200 delivery?"*
* **Information Requirements:** Simple confirmation that uploaded delivery proof/receipt was received and linked. *(Does not need company-wide P&L or bank statements).*
* **Permission Requirements:** **Capture-Only / Branch Scope** — upload photos/PDFs tagged to their branch, view status of their own uploads.
* **Account Needed?** **Optional / Lightweight** — can use a **scoped mobile upload account** or **zero-login branch email/upload link**.
* **Expected Benefits:** Stops repeated phone calls from head-office finance; 10-second photo upload replaces paper filing.
* **Adoption Barriers:** Any complex login, multi-field form, or desktop-only UI will be ignored during busy store hours.

---

### ROLE-07: Warehouse Employees / Receiving Staff
* **Responsibilities:** Unloading shipments, counting physical units, inspecting for damage, signing delivery challans / creating GRNs.
* **Existing Software Usage:** Paper clipboards, WhatsApp groups, basic inventory scanner (in larger SMBs).
* **Financial Workflows:** None directly — they generate the **physical delivery evidence** (`GRN / Signed Challan / POD photo`) that unlocks 3-way matching.
* **Operational Challenges:** Zero visibility into what was ordered on the PO (or afraid to expose prices); paper challans get dirty/lost before reaching the office.
* **Information Requirements:** Open PO list with **quantities only** (prices masked if confidential) to verify incoming counts, plus instant upload confirmation.
* **Permission Requirements:** **Blind-Receiving Capture Scope** — upload delivery photos/GRNs, log received quantities/damage notes. *(Strictly no access to pricing, invoices, or bank data).*
* **Account Needed?** **No full account required** (or ultra-simple mobile capture/QR upload link tied to warehouse ID).
* **Expected Benefits:** Fast mobile snap-and-send replaces carrying paper slips to the accounts office.
* **Adoption Barriers:** Language barriers, low digital literacy, poor warehouse Wi-Fi/connectivity.

---

### ROLE-08: Suppliers / Vendors
* **Responsibilities:** Fulfilling POs, delivering goods/services, issuing tax invoices, delivery notes, and credit notes, collecting payments.
* **Existing Software Usage:** Their own billing/ERP software (Tally, Zoho, SAP, Word/PDF), email, WhatsApp.
* **Financial Workflows:** Sending invoices, answering discrepancy queries, reconciling payment receipts against their AR ledger.
* **Operational Challenges:** Delayed payments due to missing PO references or lost invoices; long email/phone back-and-forth over disputed quantities or TDS deductions.
* **Information Requirements:** Clear discrepancy summary (e.g., *"PO-445 says ₹500/unit, INV-301 says ₹520/unit — please issue credit note or confirm"*) and remittance advice.
* **Permission Requirements:** **None (External)** in V1 — receives structured dispute emails/PDFs. *(V2 optional: zero-signup magic link to upload missing invoice/credit note or view dispute status).*
* **Account Needed?** **No.** Forcing suppliers to create accounts kills adoption (`P00-006` §5.1).
* **Expected Benefits:** Faster dispute resolution and fewer "we never received your invoice" payment delays.
* **Adoption Barriers:** Refusal to learn or log into yet another customer portal.

---

### ROLE-09: Customers / Clients
* **Responsibilities:** Ordering goods/services, receiving shipments, paying outbound AR invoices, deducting TDS/withholding (where applicable), issuing debit/credit claims.
* **Existing Software Usage:** Their own AP/accounting tools, banking portals, email, WhatsApp.
* **Financial Workflows:** Sending POs, making NEFT/UPI/card/cheque payments, requesting copies of PODs or invoices.
* **Operational Challenges:** Receiving payment reminders for invoices they already paid (due to delayed bank reconciliation by the seller) or lacking POD proof to release payment.
* **Information Requirements:** Accurate invoice + POD bundle and clear payment allocation/balance statement.
* **Permission Requirements:** **None (External)** — interacts via existing email/payment channels.
* **Account Needed?** **No.**
* **Expected Benefits:** Fewer erroneous payment-chasing calls; instant proof of delivery when requested.
* **Adoption Barriers:** Zero willingness to create an account just to pay a vendor.

---

### ROLE-10: External Auditors
* **Responsibilities:** Independent verification of financial statements, sampling transactions, validating internal controls and tax compliance.
* **Existing Software Usage:** Audit workpaper tools, Excel, PDF readers, read-only accounting exports.
* **Financial Workflows:** Selecting sample transactions and demanding complete documentary proof (`PO → Delivery Proof → Invoice → Approval → Bank Debit`).
* **Operational Challenges:** Waiting days/weeks for clients to assemble scattered evidence; discovering altered or missing files; unclear approval histories.
* **Information Requirements:** Tamper-evident original documents (with SHA-256/timestamps), immutable approval & correction logs, complete evidence-chain export packages (PDF/ZIP).
* **Permission Requirements:** **Read-Only Time-Bound Auditor** — view/download evidence chains, original files, and audit trails for the audited fiscal period. *(Zero edit/create/delete rights).*
* **Account Needed?** **Optional / Time-Bound Read-Only Link** (or temporary Auditor seat during audit window).
* **Expected Benefits:** Audit sampling takes hours instead of weeks; complete confidence in provenance.
* **Adoption Barriers:** Skepticism toward non-standard tools unless evidence exports are self-contained and clearly timestamped.

---

### ROLE-11: Organization Administrators
* **Responsibilities:** Managing user seats, configuring RBAC permissions, connecting accounting/email integrations, setting approval policies and data retention rules. *(Often the Business Owner or Finance Manager in smaller SMBs; IT/Ops lead in 50+ person SMBs).*
* **Existing Software Usage:** Admin consoles (Google Workspace, Microsoft 365, Zoho/QBO settings).
* **Financial Workflows:** Onboarding team members, revoking access on staff turnover, reviewing security/activity logs.
* **Operational Challenges:** Staff turnover leaving orphaned credentials; accidental over-permissioning (e.g., warehouse staff seeing executive salaries/bank balances).
* **Information Requirements:** User access logs, integration sync health, storage/document usage metrics, security settings.
* **Permission Requirements:** **System Admin** — manage users, roles, integrations, and organization settings. *(Can optionally be separated from financial approval rights for Segregation of Duties).*
* **Account Needed?** **Yes.**
* **Expected Benefits:** Clean onboarding/offboarding; confidence that sensitive financial data is compartmentalized.
* **Adoption Barriers:** Complex setup; needs sensible default role templates out of the box.

---

## 4. Primary, Secondary & Indirect User Classification

| Tier | Classification | Roles Included | Platform Account Required? | Design Priority |
|---|---|---|---|---|
| **Tier 1** | **Primary Users** (Daily / Weekly Core Operators) | Bookkeepers, Internal/External Accountants (CAs/CPAs), Business Owners, Finance Managers | **Yes** (Full / Role-scoped web & mobile accounts) | **P0 — Design core UX around them** |
| **Tier 2** | **Secondary Users** (Task-Specific Internal Contributors) | Procurement Officers, Store Managers, Warehouse Employees, Organization Admins | **Scoped or Capture-Only** (Warehouse/Store can use lightweight capture links or mobile-only roles) | **P1 — Zero-friction capture & scoped views** |
| **Tier 3** | **Indirect / External Participants** (No Platform Account) | Suppliers, Customers, External Auditors | **No Account** (Email forwarding, dispute summaries, time-bound read-only audit exports/links) | **P1/P2 — Seamless external artifacts** |

---

## 5. Stakeholder Interaction Matrix

> Legend: **Owns / Primary Action** | **Reviews / Approves** | **Contributes Data** | **Consumes Output** | **— No Interaction**

| Capability Area | Business Owner | Finance Mgr | Accountant / CA | Bookkeeper | Procurement | Store Mgr / Warehouse | Supplier / Customer | External Auditor | Org Admin |
|---|---|---|---|---|---|---|---|---|---|
| **Document Ingestion (Upload/Email)** | Reviews | Reviews | Contributes | **Owns** | Contributes | **Contributes (Photos/GRN)** | **Contributes (via Email/Chat)** | — | Configures |
| **OCR & Field Verification** | — | — | Reviews | **Owns** | — | — | — | — | — |
| **Entity Resolution (Aliases)** | — | Approves | Reviews | **Owns** | Contributes | — | — | — | — |
| **N-Way Matching & Recon** | Consumes | Reviews | Reviews | **Owns** | Reviews POs | — | — | Consumes | — |
| **Discrepancy Investigation** | **Approves / Waives** | **Owns / Escalates** | Reviews | **Prepares** | Investigates Price/Qty | Clarifies Delivery | Responds via Email | Consumes Log | — |
| **Bank Statement Import & Match** | Consumes | Reviews | Reviews | **Owns** | — | — | — | Consumes | — |
| **Dashboards & Cash Exposure** | **Consumes** | **Consumes** | Consumes | Consumes | — | — | — | — | — |
| **Audit Package Export** | Consumes | Generates | **Generates** | Prepares | — | — | — | **Consumes** | — |
| **Users, Roles & Integrations** | Approves | Requests | — | — | — | — | — | — | **Owns** |

---

## 6. User Permission & Access Requirements (RBAC Matrix)

To prevent data leaks and enforce Segregation of Duties (SoD) without overwhelming small teams, InvoiceTruth should ship with **6 default role templates** plus **zero-account external mechanisms**:

| Role Template | Ingest Docs | View Bank & Cash Data | Edit Extracted Data (Versioned) | Link / Match Docs | Approve / Waive Discrepancies | Export Audit Vault | Manage Users & Sync |
|---|---|---|---|---|---|---|---|
| **1. Owner / Executive** | ✅ | ✅ | ✅ | ✅ | ✅ (Full) | ✅ | ✅ |
| **2. Finance Manager** | ✅ | ✅ | ✅ | ✅ | ✅ (Up to threshold) | ✅ | 🔄 (Limited) |
| **3. Bookkeeper / Preparer** | ✅ | ✅ | ✅ | ✅ | ❌ (Proposes only if SoD on) | ✅ | ❌ |
| **4. Accountant / CA (Advisor)** | ✅ | ✅ | ✅ | ✅ | 🔄 (Tax/coding only) | ✅ | ❌ |
| **5. Procurement Officer** | ✅ (POs/Inv) | ❌ (Masked) | 🔄 (PO fields) | 🔄 (PO↔Inv) | 🔄 (Price/Qty notes) | ❌ | ❌ |
| **6. Receiver (Store / Warehouse)** | ✅ (Photos/GRN) | ❌ (Masked) | ❌ | ❌ (Qty count only) | ❌ | ❌ | ❌ |
| **External: Auditor (Read-Only Link)** | ❌ | ✅ (Period-scoped) | ❌ | ❌ | ❌ | ✅ (Read-only) | ❌ |
| **External: Supplier / Customer** | 🔄 (Via Email/Magic Link) | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |

> [!IMPORTANT]
> **Micro-Business Simplification:** For a 1–3 person business (Owner + part-time Bookkeeper), the Owner starts with full permissions and does not need to configure RBAC; role templates only activate as additional team members or external CAs are invited.

---

## 7. Key UX & Onboarding Implications

1. **Design Three Distinct Surfaces, Not One Bloated App:**
   - **Operator Workspace (Web):** Built for Bookkeepers, Accountants, and Finance Managers — dense side-by-side comparison, keyboard shortcuts, exception queue.
   - **Mobile Capture Surface (Mobile Web / App):** Built for Store Managers, Warehouse Staff, and Owners on the move — 2-tap photo capture of delivery challans/receipts, zero accounting jargon.
   - **Executive Digest & External Exports:** Built for Owners (daily/weekly reconciliation & cash-commitment summary) and External Auditors/Suppliers (clean, self-contained PDF/ZIP evidence packs with no login wall).
2. **Respect Warehouse & Store Confidentiality:** Warehouse employees verifying delivery quantities should **not** automatically see supplier pricing, profit margins, or company bank balances (`ROLE-07` blind-receiving).
3. **Treat External CAs/Bookkeepers as a Growth Channel:** A multi-client **Practice Switcher** (`ROLE-03`) lets one CA manage 20–100+ SMEs from a single login, directly turning accountants into InvoiceTruth's primary distribution engine.

---

*End of Document P00-009*

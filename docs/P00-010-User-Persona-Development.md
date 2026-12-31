# P00-010 — User Persona Development

**Document ID:** P00-010  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — UX Research & Product Design  
**Prerequisites:**  
- [P00-002 — Root Cause Investigation](./P00-002-Root-Cause-Operational-Problem-Investigation.md)  
- [P00-004 — Global & Regional Market Research](./P00-004-Global-Regional-Market-Research.md)  
- [P00-006 — Indirect Competitor Investigation](./P00-006-Indirect-Competitor-Alternative-Solution-Investigation.md)  
- [P00-009 — Target Audience & Stakeholder Investigation](./P00-009-Target-Audience-Stakeholder-Investigation.md)

---

> [!NOTE]
> **Evidence & Validation Status.**  
> Each persona is explicitly classified as:
> - **Research-Supported [RS]** — Grounded in documented market/industry patterns (`P00-004`–`P00-009`: e.g., NASSCOM/OECD SMB adoption barriers, Tally/Zoho/QBO/Xero workflows, DBT/SBA/MSME sector profiles).
> - **Provisional Hypothesis [PH]** — Constructed from domain synthesis; requires validation through direct user interviews in Phase P01.
>
> Representative names and company details are fictional composites designed to anchor UX and architecture decisions.

---

## Table of Contents

1. [Executive Summary & Persona Architecture](#1-executive-summary--persona-architecture)
2. [Persona Catalogue (All 10 Personas)](#2-persona-catalogue-all-10-personas)
3. [Persona Comparison Matrix](#3-persona-comparison-matrix)
4. [Primary User Prioritization](#4-primary-user-prioritization)
5. [User Needs Register](#5-user-needs-register)

---

## 1. Executive Summary & Persona Architecture

Rather than creating cosmetic variations of "an SMB user," these **10 personas** represent fundamentally different **operational realities, authority boundaries, transaction structures, and technical constraints**:

| # | Persona | Representative | Validation Status | Core Differentiating Axis |
|---|---|---|---|---|
| **PER-01** | Small Retail Business Owner | **Priya Nair** | **[RS]** | High-SKU counter deliveries, price-hike sensitivity, mobile-first time poverty |
| **PER-02** | Wholesale Business Owner | **Rajesh Agarwal** | **[RS]** | Bulk POs, partial challan deliveries, credit notes, Tally + WhatsApp chaos |
| **PER-03** | Manufacturing Finance Manager | **Vikram Deshmukh** | **[PH]** | Multi-stage BOM/job-work GRNs, strict SoD approvals, audit-ready controls |
| **PER-04** | Restaurant Operator | **Marco Rossi** | **[PH]** | Daily perishable produce without POs, aggregator payout deductions, shift chaos |
| **PER-05** | E-Commerce Business Operator | **Ananya Kapoor** | **[RS]** | High-volume marketplace settlements, gateway fees/returns vs. supplier AP |
| **PER-06** | Procurement Manager | **David Chen** | **[PH]** | Negotiated rate-card enforcement, blind receiving coordination, vendor scorecards |
| **PER-07** | Accountant / Bookkeeper | **Meera Joshi** | **[RS]** | Multi-client/daily reconciliation bottleneck, GST ITC/tax accuracy, Tally/Xero sync |
| **PER-08** | Supplier (External Counterparty) | **Suresh Patel** | **[PH]** | Zero-login external sender; wants fast dispute clarity & on-time payment |
| **PER-09** | Accounts Receivable Manager | **Sarah Jenkins** | **[PH]** | O2C cash application, lump-sum customer payments, TDS/discount shortfalls, DSO |
| **PER-10** | Platform Administrator | **Arjun Menon** | **[PH]** | RBAC governance, integration health, staff offboarding, data retention & security |

---

## 2. Persona Catalogue (All 10 Personas)

### PER-01: Small Retail Business Owner
* **Representative Name:** Priya Nair
* **Validation Status:** **Research-Supported [RS]** *(Retail/wholesale concentration in UK DBT/India MSME data `P00-004`; NASSCOM SMB barriers).*
* **Business Type:** Multi-supplier neighborhood supermarket / specialty retail store (2 outlets).
* **Organization Size Assumption:** 8–12 employees; ~₹2.5 Cr annual turnover; ~250–350 supplier invoices/month.
* **Job Responsibilities:** Purchasing stock, negotiating supplier margins, managing store cash/UPI tills, approving vendor payouts, overseeing 2 store supervisors.
* **Technical Familiarity:** Moderate — fluent with WhatsApp, UPI/banking apps, and POS dashboard; uncomfortable with complex accounting setups or Excel macros.
* **Current Workflow:** Suppliers drop goods with paper bills; store supervisor snaps a photo and drops it in a WhatsApp group; Priya pays via NEFT/UPI at week-end and hands a bundle of papers to her part-time bookkeeper once a month.
* **Daily Challenges:** Constant interruptions on the shop floor; faded thermal receipts; no time to cross-check whether unit prices crept up since last month.
* **Financial Pain Points:** Silent supplier price hikes (₹10–₹20/unit unnoticed across 40 SKUs), duplicate bills sent via both WhatsApp and paper, cash-vs-bank mismatch at month-end.
* **Desired Outcomes:** Immediate red flag when a supplier bills higher than last agreed price or sends a duplicate; 5-minute mobile evening summary of what is verified and ready to pay.
* **Software Adoption Concerns:** *"Will my store staff actually use it, or will it slow down receiving at the counter?"* Also sensitive to recurring SaaS fees.
* **Feature Expectations:** 2-tap mobile photo upload, automatic duplicate & price-hike alerts, simple green/red status (`Ready to Pay` vs. `Check Needed`).
* **Security Expectations:** Store supervisors must only upload photos — never see store profit margins or bank balances.
* **Accessibility Needs:** Large touch targets for quick mobile use on the shop floor; high-contrast alerts; simple plain-language labels (no accounting jargon like "accrual" or "credit memo").
* **Typical Usage Scenarios:**
  1. Evening review (10 mins): Opens mobile dashboard, sees 1 price-variance alert on cooking oil, calls supplier before releasing payment.
  2. Counter upload: Supervisor photographs a signed delivery slip at 11 AM; InvoiceTruth auto-links it to the evening PDF invoice.

---

### PER-02: Wholesale Business Owner
* **Representative Name:** Rajesh Agarwal
* **Validation Status:** **Research-Supported [RS]** *(Dominant TallyPrime + WhatsApp + GST B2B pattern `P00-004`, `P00-005`).*
* **Business Type:** Industrial & electrical goods wholesale distributor.
* **Organization Size Assumption:** 18–25 employees; ~₹12 Cr annual turnover (above ₹5 Cr mandatory GST e-invoicing threshold); ~400–600 transactions/month.
* **Job Responsibilities:** Managing bulk vendor POs, overseeing warehouse dispatches, extending 30–60 day trade credit to retailers, protecting working capital.
* **Technical Familiarity:** Low-to-Moderate — relies heavily on TallyPrime (operated by his accountant) and WhatsApp Web; prefers phone calls over dashboards.
* **Current Workflow:** Issues POs in Tally or Word/PDF; suppliers deliver in 2–3 partial batches with paper challans; invoices arrive by email; credit notes for damaged items arrive weeks later; accountant reconciles Tally vs. bank vs. GSTR-2B at month-end.
* **Daily Challenges:** Losing track of how much of a bulk PO has actually been delivered and billed; forgetting to deduct pending credit notes before paying a supplier.
* **Financial Pain Points:** Overpaying when partial deliveries don't match full-PO invoices; disallowed GST Input Tax Credit (ITC) due to missing/unmatched supplier invoices; paying twice on consolidated monthly statements.
* **Desired Outcomes:** Live PO fulfillment ledger (`Ordered vs. Delivered vs. Invoiced vs. Paid`), automatic credit-note offset reminders, clean sync with TallyPrime.
* **Software Adoption Concerns:** Refuses to abandon TallyPrime; worried about exposing sensitive supplier rates or customer lists on an unfamiliar cloud tool.
* **Feature Expectations:** TallyPrime sync, partial delivery tracking, credit-note linking, Indian GSTIN/TDS-aware matching, WhatsApp-to-upload forwarding.
* **Security Expectations:** Indian data residency, strict access control so warehouse boys cannot see purchase rates, clear audit log for CA.
* **Accessibility Needs:** Clean desktop web view with large readable Indian currency formatting (`₹1,25,000.00`), optional Hindi/regional-friendly UI simplicity.
* **Typical Usage Scenarios:**
  1. Checking a ₹4.5L cement/cable PO: Sees 60% delivered across 2 challans, 40% pending — blocks an invoice billing 100%.
  2. Before Friday vendor payout run: Checks that ₹18,000 damaged-goods credit note is deducted from the net payable.

---

### PER-03: Manufacturing Finance Manager
* **Representative Name:** Vikram Deshmukh
* **Validation Status:** **Provisional Hypothesis [PH]** *(Small-scale manufacturing workflow inferred; requires pilot validation).*
* **Business Type:** Precision auto-components / contract manufacturing SME.
* **Organization Size Assumption:** 65 employees; ~₹35 Cr annual turnover; ~600–1,000 PO/GRN/invoice documents/month.
* **Job Responsibilities:** Managing working capital, enforcing 3-way match controls, overseeing 2 junior accounts executives, coordinating statutory & ISO/internal audits.
* **Technical Familiarity:** High — daily user of Zoho Books / Tally / Excel pivot tables and banking corporate portals.
* **Current Workflow:** Procurement raises POs; stores team writes manual GRNs; accounts team manually staples PO + GRN + Transporter LR + Supplier Invoice before Vikram signs a physical payment voucher.
* **Daily Challenges:** Month-end close takes 10–12 days; chasing stores for missing GRNs; reconciling job-work (subcontractor) challans against returnable material.
* **Financial Pain Points:** Unauthorized price/freight surcharges slipping through manual checks; audit queries on missing transport/delivery proofs; slow close delaying bank credit-line renewals.
* **Desired Outcomes:** Enforced 3-way match (`PO ↔ GRN ↔ Invoice`) with configurable tolerance (e.g., ±0.5% weight variance), Segregation of Duties (maker-checker), one-click audit evidence pack.
* **Software Adoption Concerns:** Must support multi-role approvals without forcing him to buy an expensive $50k ERP; needs reliable API/export to his accounting system.
* **Feature Expectations:** Configurable tolerance rules, maker-checker approval matrix, discrepancy aging queue, immutable SHA-256 audit vault.
* **Security Expectations:** Role-based access control (RBAC), MFA, immutable audit logs (MCA Edit Log / SOX-style traceability), encrypted storage.
* **Accessibility Needs:** Keyboard-navigable dense data tables, bulk CSV/ZIP export, clear status badges for rapid review.
* **Typical Usage Scenarios:**
  1. Reviewing the weekly exception queue: Approves 42 auto-matched 3-way bills in 5 minutes; drills into 3 freight-surcharge variances side-by-side.
  2. Statutory audit week: Generates a single ZIP/PDF evidence pack for 25 sampled high-value transactions in under 2 minutes.

---

### PER-04: Restaurant Operator
* **Representative Name:** Marco Rossi
* **Validation Status:** **Provisional Hypothesis [PH]** *(Hospitality daily-produce & aggregator pattern from `P00-002`/`P00-003`; needs direct validation).*
* **Business Type:** Casual dining restaurant & cloud-kitchen brand (2 locations).
* **Organization Size Assumption:** 22 employees; ~₹3 Cr / ~$600k equivalent turnover; ~300–450 small invoices/receipts/month.
* **Job Responsibilities:** Menu costing, kitchen inventory, daily vendor ordering (produce, dairy, meat, beverages), staff scheduling, reconciling dine-in POS + delivery aggregator payouts.
* **Technical Familiarity:** Low-to-Moderate — comfortable with POS, food-delivery tablets, and smartphone camera; avoids desktop spreadsheets until forced.
* **Current Workflow:** Chefs order vegetables/meat via morning WhatsApp voice/text; crates arrive at 6 AM with handwritten slips; weekly supplier bills arrive on Monday; aggregator payouts (DoorDash/UberEats/Zomato/Swiggy) hit the bank net of commissions and ad fees.
* **Daily Challenges:** Zero formal POs for daily perishables; handwritten slips get wet/lost in the kitchen; supplier weight/price fluctuates weekly.
* **Financial Pain Points:** Paying weekly produce bills blindly without knowing if 10 kg of tomatoes actually arrived; aggregator commission/penalty deductions hard to verify against daily orders.
* **Desired Outcomes:** Kitchen staff snap a photo of every morning crate + slip in 5 seconds; system flags if Monday's weekly invoice exceeds the sum of morning slips or shows an unexpected price jump.
* **Software Adoption Concerns:** *"My kitchen team won't type anything into a form at 6 AM."* Must work purely from photos and simple voice/note tags.
* **Feature Expectations:** Ultra-fast mobile photo capture, "no-PO" weekly statement-to-daily-slip bundling, price-drift alerts across weeks (e.g., dairy +12% vs. last month).
* **Security Expectations:** Kitchen staff can only snap & upload delivery photos; zero access to restaurant revenue, payroll, or bank accounts.
* **Accessibility Needs:** One-handed mobile web/app capture, works in dim kitchen lighting, minimal text entry.
* **Typical Usage Scenarios:**
  1. 6:15 AM kitchen receiving: Sous-chef snaps photo of crate + handwritten weight slip on phone; takes 10 seconds.
  2. Monday afternoon: Marco reviews weekly supplier invoice against the 6 captured delivery photos and catches a duplicate Tuesday charge.

---

### PER-05: E-Commerce Business Operator
* **Representative Name:** Ananya Kapoor
* **Validation Status:** **Research-Supported [RS]** *(E-commerce settlement & multi-gateway pain documented in `P00-006` `ALT-07`/`ALT-09`).*
* **Business Type:** D2C & multi-marketplace skincare/consumer brand (Shopify + Amazon + Flipkart).
* **Organization Size Assumption:** 14 employees; ~₹6 Cr annual turnover; ~1,000+ orders/month + ~120 supplier/agency/logistics bills/month.
* **Job Responsibilities:** Performance marketing, inventory replenishment, marketplace growth, cash-flow management across ad spend, 3PL logistics, and contract manufacturers.
* **Technical Familiarity:** High — digital-native; uses Shopify, Razorpay/Stripe, Zoho Books/QBO, Google Sheets, Slack.
* **Current Workflow:** Exports CSVs from Razorpay/Stripe and Amazon Seller Central; struggles to match net bank payouts (gross minus MDR fees, GST on fees, COD remittances, and RTO returns) to invoices, while separately managing packaging/3PL vendor bills.
* **Daily Challenges:** High volume of small deductions (shipping weight discrepancies, gateway fees, return adjustments) silently eroding margins.
* **Financial Pain Points:** Unreconciled COD/marketplace settlements hiding delayed payouts; 3PL logistics invoices billing wrong weight slabs; duplicate SaaS/agency invoices.
* **Desired Outcomes:** Clean matching of bank credits to gateway/marketplace settlement statements + automated verification of 3PL/packaging supplier bills against rate cards/POs.
* **Software Adoption Concerns:** Expects modern API-first UX, CSV/webhook automation, and zero manual PDF uploading for digital bills.
* **Feature Expectations:** Gateway/marketplace CSV reconciliation, email auto-forwarding for SaaS/agency PDFs, API/Zoho/QBO sync, anomaly detection on recurring vendor charges.
* **Security Expectations:** OAuth 2.0 integrations, MFA, SOC 2-aligned cloud security, read-only bank statement imports.
* **Accessibility Needs:** Fast web app with dark/light clarity, bulk CSV import, Slack/email exception alerts.
* **Typical Usage Scenarios:**
  1. Weekly cash check: Imports bank CSV + Razorpay settlement CSV; InvoiceTruth flags a ₹24,000 uncredited COD batch.
  2. 3PL bill audit: Flags that logistics invoice charged ₹18,500 more than quoted rate card.

---

### PER-06: Procurement Manager
* **Representative Name:** David Chen
* **Validation Status:** **Provisional Hypothesis [PH]** *(Inferred from mid-sized SMB procurement role in `P00-009` & 3-way match benchmarks `P00-005`).*
* **Business Type:** Multi-site commercial construction / MEP contractor.
* **Organization Size Assumption:** 45 employees; ~$8M annual revenue; ~250–400 POs/month across 4 active job sites.
* **Job Responsibilities:** Sourcing materials, issuing site-specific POs, enforcing negotiated vendor pricing, resolving delivery shortages, managing vendor performance.
* **Technical Familiarity:** Moderate-High — uses QuickBooks Online / Xero POs, Excel bid tabs, Procore/project tools, email.
* **Current Workflow:** Emails POs to vendors; site supervisors text/WhatsApp photos of packing slips; accounts team pays bills without asking David if the site actually got all the copper pipe or if the unit price matched his quote.
* **Daily Challenges:** Vendors slipping in unapproved "fuel/handling" surcharges; site supervisors losing packing slips; being blamed by finance when budgets overrun.
* **Financial Pain Points:** Price creep vs. negotiated POs; paying for short-shipped materials; inability to prove vendor unreliability during annual contract renewals.
* **Desired Outcomes:** Automatic price & quantity variance alerts routed directly to him *before* finance pays; job/site-level PO fulfillment tracking.
* **Software Adoption Concerns:** Doesn't want to re-enter POs twice — expects POs created in QBO/Xero or uploaded PDFs to sync automatically.
* **Feature Expectations:** Line-item price/qty comparison (`PO vs. Invoice`), site/project tagging, discrepancy comment thread with evidence, vendor discrepancy scorecard.
* **Security Expectations:** Access scoped to POs, delivery proofs, and vendor invoices — does not need access to company bank accounts or executive GL.
* **Accessibility Needs:** Mobile notifications for urgent price mismatches while visiting job sites; side-by-side PDF comparison on tablet/laptop.
* **Typical Usage Scenarios:**
  1. Site visit alert: Receives notification that Vendor X billed $22/ft instead of $19.50/ft on PO-882; rejects bill with annotated PO screenshot.
  2. Quarterly vendor review: Pulls report showing Vendor Y had 7 short deliveries in Q3.

---

### PER-07: Accountant / Bookkeeper
* **Representative Name:** Meera Joshi
* **Validation Status:** **Research-Supported [RS]** *(Highest pain score in `P00-002` §13.2; CA/Bookkeeper channel insight in `P00-004`, `P00-006`).*
* **Business Type:** Independent Accounting & GST Practice (serving 35 SMB clients across retail, wholesale, and services) — *also represents in-house senior bookkeepers*.
* **Organization Size Assumption:** 4-person accounting practice managing 35 SMBs (each with 50–500 docs/month).
* **Job Responsibilities:** Monthly bookkeeping, bank reconciliation, GST GSTR-2B / VAT matching, TDS verification, preparing audit-ready trial balances.
* **Technical Familiarity:** High in accounting domain (TallyPrime, Zoho Books, Xero, QBO, Excel power user); skeptical of "black-box AI."
* **Current Workflow:** Spends the 1st–15th of every month chasing clients on WhatsApp/email for missing invoices, bank statements, and explanations for mystery NEFT debits; manually keys data into Tally/Zoho.
* **Daily Challenges:** Clients send blurry WhatsApp photos; bank narrations are truncated; partial payments and TDS deductions cause endless false mismatches.
* **Financial Pain Points:** Unbillable hours wasted on manual document chasing; risk of client tax penalties if unverified invoices are claimed for Input Tax Credit.
* **Desired Outcomes:** Clients forward docs directly into a pre-reconciled workspace; AI extracts & pre-links `PO ↔ Delivery ↔ Invoice ↔ Bank` with confidence scores; Meera reviews exceptions in 15 minutes per client and exports clean entries to Tally/Zoho/Xero.
* **Software Adoption Concerns:** **Explainability & control** — refuses to trust an AI that auto-posts wrong ledger entries without showing the source PDF and confidence score.
* **Feature Expectations:** Multi-client Practice Switcher, keyboard-driven review queue, side-by-side PDF vs. extracted data, versioned manual overrides (without mutating originals), Tally/Zoho/Xero/QBO export.
* **Security Expectations:** Strict client-to-client data isolation, immutable audit trails, compliance with professional data confidentiality.
* **Accessibility Needs:** High-density desktop workspace, keyboard shortcuts (`Approve / Next / Flag`), batch actions, crisp dual-pane document zoom.
* **Typical Usage Scenarios:**
  1. Monthly GST close for Client #12: Opens Practice Switcher, filters "Matched & Verified" invoices, spots 2 missing delivery proofs and 1 wrong GSTIN before filing.
  2. Bank recon cleanup: Reviews 18 suggested matches between cryptic NEFT narrations and open invoices; confirms 16 in two clicks.

---

### PER-08: Supplier (External Counterparty)
* **Representative Name:** Suresh Patel
* **Validation Status:** **Provisional Hypothesis [PH]** *(External counterparty friction from `P00-002` §16.5 & `P00-009` §3).*
* **Business Type:** Regional packaging & corrugated-box manufacturer supplying 40+ SMB buyers.
* **Organization Size Assumption:** 15 employees; sends 10–30 invoices/month per buyer.
* **Job Responsibilities:** Manufacturing boxes, dispatching via local transport with challans, emailing tax invoices, following up on overdue receivables.
* **Technical Familiarity:** Low-to-Moderate — uses basic billing software + email + WhatsApp.
* **Current Workflow:** Emails PDF invoice; driver gets paper challan signed at buyer's gate; 45 days later, buyer's accounts clerk claims *"We never got the invoice"* or *"Quantity was short, we cut ₹4,000"* without specifics.
* **Daily Challenges:** Payment delays caused by lost buyer documents or vague disputes; buyers ignoring emails until Suresh calls repeatedly.
* **Financial Pain Points:** Working capital trapped in 60–90 day disputed receivables.
* **Desired Outcomes:** When a buyer flags a discrepancy, Suresh receives a clear, exact summary (which PO, which line item, what proof is missing) so he can resolve it in one email and get paid on time.
* **Software Adoption Concerns:** **Will NOT create an account or pay for a buyer's portal.**
* **Feature Expectations (Zero-Account):** Clear, structured discrepancy notification emails with side-by-side reference details; optional one-time secure reply/upload link for missing credit notes or PODs.
* **Security Expectations:** Sees **only** the specific transaction/dispute relevant to him — zero visibility into the buyer's other suppliers or internal notes.
* **Accessibility Needs:** Mobile-readable email / lightweight web view; no app download required.
* **Typical Usage Scenarios:**
  1. Receives automated/bookkeeper-sent discrepancy email: *"INV-902 lists 500 boxes; GRN-114 recorded 470 boxes (30 damaged)."* Suresh replies with a ₹1,800 credit note PDF, unlocking payment for the remaining 470 boxes.

---

### PER-09: Accounts Receivable (AR) Manager
* **Representative Name:** Sarah Jenkins
* **Validation Status:** **Provisional Hypothesis [PH]** *(O2C / AR workflow role derived from `P00-003` §5 & `P00-004` §2.2).*
* **Business Type:** B2B SaaS / Commercial Equipment & Maintenance Provider.
* **Organization Size Assumption:** 35 employees; ~$4M annual revenue; ~200–400 outbound B2B invoices/month.
* **Job Responsibilities:** Tracking customer receivables, cash application (matching incoming bank credits/ACH/wires to open invoices), resolving customer short-pays, reducing Days Sales Outstanding (DSO).
* **Technical Familiarity:** High — uses Xero/QBO, Stripe/payment portals, bank CSV exports, Excel aging sheets.
* **Current Workflow:** Customers send one lump-sum wire covering 4 invoices minus a 2% early-pay discount or withholding tax, without sending remittance advice. Sarah spends hours guessing which invoices were paid.
* **Daily Challenges:** Unapplied cash sitting on the books; accidentally sending dunning reminders to customers who already paid (damaging relationships); customers claiming *"We never got delivery proof"* to delay payment.
* **Financial Pain Points:** Inflated DSO; bad-debt write-offs from aged unresolved deductions; manual cash-application backlog.
* **Desired Outcomes:** Automated combination matching (`1 bank credit → N open customer invoices`), instant POD attachment to prove delivery on overdue accounts, clear tracking of partial payments & TDS/discount deductions.
* **Software Adoption Concerns:** Needs clean two-way status sync with outbound invoices in Xero/QBO/Zoho so sales and finance see the same paid status.
* **Feature Expectations:** Combination payment matching, customer alias resolution (`"R.K. Trading"` vs. `"NEFT-RKTRADING"`), POD-to-invoice linking, overdue + unapplied-cash dashboard.
* **Security Expectations:** RBAC, SOC 2-aligned data handling, audit log of all payment allocations.
* **Accessibility Needs:** Fast search/filter across customer aging, split-screen bank credit vs. open invoices.
* **Typical Usage Scenarios:**
  1. Morning bank import: $14,210 wire arrives from "ACME CORP." InvoiceTruth suggests matching INV-101 ($8,000) + INV-104 ($6,500) minus 2% early-pay discount ($290). Sarah confirms in 1 click.
  2. Collection call: Customer claims goods weren't delivered; Sarah downloads the linked POD + Invoice evidence pack in 10 seconds and emails it.

---

### PER-10: Platform Administrator
* **Representative Name:** Arjun Menon
* **Validation Status:** **Provisional Hypothesis [PH]** *(IT/Org Admin governance role from `P00-009` §3).*
* **Business Type:** Multi-branch trading & distribution group (3 locations / 30 employees).
* **Organization Size Assumption:** 30 employees (8–10 platform users across finance, procurement, and warehouse); 1–3 entities.
* **Job Responsibilities:** Provisioning/revoking user accounts, enforcing RBAC & MFA, connecting accounting/email integrations, monitoring sync health, managing subscription & retention policies.
* **Technical Familiarity:** Very High — IT Ops / Operations Lead / Tech-savvy Founder; comfortable with OAuth, DNS/email forwarding setup, API keys, CSV logs.
* **Current Workflow:** Manually shares accounting logins or manages spreadsheets with password-protected tabs; struggles to revoke access cleanly when a store manager or bookkeeper leaves.
* **Daily Challenges:** Staff asking for password resets; integration tokens expiring silently; auditors asking *"Who approved this change?"*
* **Financial Pain Points:** Indirect — compliance/fraud exposure from shared logins, or duplicate SaaS seat waste.
* **Desired Outcomes:** 5-minute onboarding with pre-built role templates, instant one-click offboarding, automated integration health alerts, full user activity audit logs.
* **Software Adoption Concerns:** Refuses tools that require IT tickets to add users or lack MFA/audit logs.
* **Feature Expectations:** Role templates (`Owner, Finance Mgr, Bookkeeper, Procurement, Receiver, Auditor`), MFA enforcement, integration health monitor, exportable access logs, multi-entity workspace isolation.
* **Security Expectations:** Encryption at rest/in transit, least-privilege RBAC, session management, GDPR/DPDP compliance, immutable admin audit trail.
* **Accessibility Needs:** Clean admin console with search, bulk user invite, and clear error diagnostics for failed syncs.
* **Typical Usage Scenarios:**
  1. Staff turnover: Junior bookkeeper resigns; Arjun deactivates their account in 10 seconds while all historical evidence chains and audit logs remain intact.
  2. External audit prep: Creates a 14-day read-only Auditor link scoped strictly to FY 2025–26.

---

## 3. Persona Comparison Matrix

| Persona | Validation | Primary Domain | Account Type | Tech Comfort | Primary Input Channel | Top Pain Point |
|---|---|---|---|---|---|---|
| **PER-01: Priya (Retail Owner)** | **[RS]** | P2P + Store Cash | Full (Mobile-first) | Moderate | Mobile photo + WhatsApp forward | Silent price hikes & duplicates |
| **PER-02: Rajesh (Wholesale Owner)** | **[RS]** | Bulk P2P + GST | Full (Exec + Tally) | Low-Mod | Tally sync + Email + Photos | Partial challans & credit notes |
| **PER-03: Vikram (Mfg Finance Mgr)** | **[PH]** | 3-Way P2P + Controls | Full (Manager) | High | Accounting sync + GRN + Bank CSV | Month-end lag & audit gaps |
| **PER-04: Marco (Restaurant Op)** | **[PH]** | Perishable AP + Aggregators | Exec + Kitchen Capture | Low-Mod | Kitchen photo snaps | Missing slips & aggregator fees |
| **PER-05: Ananya (E-Com Op)** | **[RS]** | Marketplace O2C + 3PL AP | Full (API/CSV) | High | Email + CSV/API exports | Gateway/COD/fee reconciliation |
| **PER-06: David (Procurement Mgr)** | **[PH]** | PO & Price Compliance | Scoped (PO/GRN) | Mod-High | PO sync + Site photos | Vendor price creep & short ships |
| **PER-07: Meera (Accountant / CA)** | **[RS]** | Multi-Client Recon & Tax | Practice / Operator | High | Client forwards + Bank CSV | Document chasing & ITC errors |
| **PER-08: Suresh (Supplier)** | **[PH]** | External Billing | **None (Email/Link)** | Low-Mod | Email PDF / Paper challan | Unexplained payment delays |
| **PER-09: Sarah (AR Manager)** | **[PH]** | O2C Cash Application | Full (AR/Bank) | High | Bank CSV + Outbound Invoices | Lump-sum wires & POD disputes |
| **PER-10: Arjun (Platform Admin)** | **[PH]** | Governance & Sync | System Admin | Very High | Admin Console / OAuth | Access control & sync failures |

---

## 4. Primary User Prioritization

To avoid building for 10 personas simultaneously in V1, personas are tiered by **V1 Commercial Impact, Frequency of Use, and Purchase Authority**:

### 🥇 Tier 1 — V1 Core Design Targets (Build For First)
1. **PER-07: Accountant / Bookkeeper (Meera Joshi)** — **Highest daily usage & highest operational pain.** Also acts as the multi-client distribution channel. If Meera loves the side-by-side verification & exception queue, adoption sticks.
2. **PER-02: Wholesale Business Owner (Rajesh Agarwal)** & **PER-01: Small Retail Owner (Priya Nair)** — **Economic buyers** with acute multi-supplier, partial-delivery, and WhatsApp/paper fragmentation pain (`P00-004` Tier-1 industries).

### 🥈 Tier 2 — V1.5 Expansion Targets (Support Scoped Workflows Next)
3. **PER-03: Manufacturing Finance Manager (Vikram)** & **PER-06: Procurement Manager (David)** — Require deeper configurable tolerance rules, multi-site POs, and formal SoD approvals.
4. **PER-09: AR Manager (Sarah)** & **PER-05: E-Com Operator (Ananya)** — Unlock O2C combination matching and marketplace/gateway settlement reconciliation.
5. **PER-10: Platform Admin (Arjun)** — Covered by sensible default RBAC templates in V1; full multi-entity admin console matures in V1.5.

### 🥉 Tier 3 — Specialized / Zero-Account Surfaces
6. **PER-04: Restaurant Operator (Marco)** — High volume, low ticket size; served once mobile photo capture is ultra-fast (V1.5/V2).
7. **PER-08: Supplier (Suresh)** — **Never forced to log in**; served via clean, structured discrepancy emails generated from the Investigation Queue.

---

## 5. User Needs Register

| Need ID | User Need Statement | Primary Personas | Linked Capability (`P00-001` / `P00-003`) | Priority |
|---|---|---|---|---|
| **UN-01** | Forward supplier emails or upload WhatsApp/camera delivery photos in < 15 seconds without complex forms. | PER-01, PER-02, PER-04 | `C-01` Document Ingestion | **P0** |
| **UN-02** | Automatically extract line-item quantities, unit prices, taxes, and PO numbers from varied PDFs and photos. | PER-01, PER-02, PER-07 | `C-02` Intelligent Data Extraction | **P0** |
| **UN-03** | Automatically separate POs, delivery challans, invoices, credit notes, and bank statements. | PER-02, PER-07 | `C-03` Document Classification | **P0** |
| **UN-04** | Recognize that `"Sharma & Sons"`, `"S&S"`, and `"NEFT-SHARMASNS"` are the same supplier. | PER-02, PER-07, PER-09 | `C-04` Entity Resolution | **P0** |
| **UN-05** | Catch duplicate invoices even when one arrived by email PDF and another as a WhatsApp photo or revised number. | PER-01, PER-02, PER-07 | `S-02` / `DSC-06` Duplicate Detection | **P0** |
| **UN-06** | Verify `PO ↔ Delivery Proof ↔ Invoice` together and immediately highlight price or quantity variances. | PER-02, PER-03, PER-06 | `C-05` Reconciliation Engine | **P0** |
| **UN-07** | Inspect discrepancies side-by-side with source documents and log approval/waiver decisions with reasons. | PER-01, PER-03, PER-06, PER-07 | `C-06` Discrepancy Investigation | **P0** |
| **UN-08** | Keep original uploaded files 100% immutable while allowing versioned corrections to OCR mistakes. | PER-03, PER-07, PER-10 | `C-07` Evidence Linking & Vault | **P0** |
| **UN-09** | Sync POs, invoices, and contacts with existing TallyPrime, Zoho Books, QBO, or Xero without switching ledgers. | PER-02, PER-03, PER-07 | `S-06` Accounting Integration | **P1** |
| **UN-10** | Track cumulative partial deliveries, partial payments, advances, and TDS/discount deductions against one PO/Invoice. | PER-02, PER-05, PER-09 | `C-05` Fulfillment Ledger | **P1** |
| **UN-11** | Match imported bank CSV/PDF statements (including 1 payment → N invoices) back to verified evidence chains. | PER-05, PER-07, PER-09 | `S-05` Bank Reconciliation | **P1** |
| **UN-12** | Switch smoothly across multiple client businesses from a single Accountant/CA login. | PER-07 | Multi-Entity Practice View | **P1** |
| **UN-13** | Mask supplier pricing and bank balances from warehouse/store staff who only upload delivery photos. | PER-01, PER-02, PER-10 | Role-Based Access Control (RBAC) | **P0/P1** |
| **UN-14** | Send clear, self-contained discrepancy summaries to suppliers without forcing them to create an account. | PER-06, PER-08 | External Dispute Artifacts | **P1** |
| **UN-15** | Export a one-click, timestamped audit evidence bundle (PDF/ZIP) for external auditors or tax scrutiny. | PER-03, PER-07, PER-10 | `S-08` Compliance & Audit Support | **P1** |

---

*End of Document P00-010*

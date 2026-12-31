# P00-011 — User Journey & Business Workflow Mapping

**Document ID:** P00-011  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — UX Design & Workflow Architecture  
**Prerequisites:**  
- [P00-003 — Proposed Solution Definition](./P00-003-Proposed-Solution-Definition.md)  
- [P00-009 — Target Audience & Stakeholder Investigation](./P00-009-Target-Audience-Stakeholder-Investigation.md)  
- [P00-010 — User Persona Development](./P00-010-User-Persona-Development.md)

---

> [!NOTE]
> **Design Completeness Standard.**  
> Every one of the **20 core journeys (`J-01` through `J-20`)** documents: Objective, Starting Conditions, Normal Path (User Actions + System Responses), Alternative Paths, Data Exchanged, Decision Points, Failure Scenarios, Notifications, and Completion State — explicitly incorporating **partial deliveries, partial payments, returns, credit notes, and duplicate records**.

---

## Table of Contents

1. [End-to-End Master Workflow Diagram](#1-end-to-end-master-workflow-diagram)
2. [User Journey Maps: Onboarding & Master Data (J-01 to J-05)](#2-user-journey-maps-onboarding--master-data-j-01-to-j-05)
3. [User Journey Maps: Document Intake & Extraction (J-06 to J-09)](#3-user-journey-maps-document-intake--extraction-j-06-to-j-09)
4. [User Journey Maps: Procurement, Delivery & Payment (J-10 to J-14)](#4-user-journey-maps-procurement-delivery--payment-j-10-to-j-14)
5. [User Journey Maps: Discrepancy, Approval & Governance (J-15 to J-20)](#5-user-journey-maps-discrepancy-approval--governance-j-15-to-j-20)
6. [Business Process Documentation: Complex Edge Cases](#6-business-process-documentation-complex-edge-cases)
7. [Exception Workflow Catalogue](#7-exception-workflow-catalogue)
8. [User Interaction Dependencies](#8-user-interaction-dependencies)

---

## 1. End-to-End Master Workflow Diagram

```mermaid
flowchart TD
    subgraph Setup["Phase 1: Setup & Entities"]
        J01["J-01: Org Registration"] --> J02["J-02: Business Setup"]
        J02 --> J03["J-03: Team Invitations"]
        J02 --> J04["J-04: Supplier Reg"]
        J02 --> J05["J-05: Customer Reg"]
    end

    subgraph Intake["Phase 2: Document Intake & Understanding"]
        J06["J-06: Invoice / Doc Upload"] --> J07["J-07: Doc Classification"]
        J07 --> J08["J-08: OCR Processing"]
        J08 -->|"Low confidence / error"| J09["J-09: Data Correction"]
        J09 --> J14
    end

    subgraph Evidence["Phase 3: PO, Delivery & Payment"]
        J10["J-10: PO Create/Import"] --> J11["J-11: Delivery Evidence"]
        J11 --> J12["J-12: Goods Receipt Verify"]
        J13["J-13: Payment Ingestion"] --> J14["J-14: Invoice-to-Payment & N-Way Match"]
        J08 --> J14
        J12 --> J14
    end

    subgraph Resolution["Phase 4: Exceptions & Governance"]
        J14 -->|"Mismatch / Dup / Gap"| J15["J-15: Discrepancy ID"]
        J15 --> J16["J-16: Discrepancy Investigation"]
        J16 --> J17["J-17: Approval / Rejection"]
        J14 -->|"Clean Match"| J17
        J17 --> J18["J-18: Financial Reports"]
        J17 --> J19["J-19: Audit History"]
        J19 -.->|"Exit"| J20["J-20: Org Closure & Export"]
    end
```

---

## 2. User Journey Maps: Onboarding & Master Data (J-01 to J-05)

### J-01: Organization Registration
* **User Objective:** Create a secure InvoiceTruth workspace for a business (or CA practice) in under 2 minutes.
* **Starting Conditions:** Unauthenticated visitor (Owner `PER-01/02`, Admin `PER-10`, or CA `PER-07`) arrives on signup page.
* **Normal Path (User Actions → System Responses):**
  1. User enters email/phone, full name, and business legal name → System validates uniqueness and sends verification OTP/magic link.
  2. User verifies OTP and sets password + optional MFA → System provisions isolated tenant workspace, assigns `Owner / Org Admin` role, generates unique intake forwarding email (`docs@<slug>.invoicetruth.app`), and logs creation event.
* **Alternative Paths:**
  * *SSO Sign-up:* User authenticates via Google/Microsoft OAuth → skips password creation; proceeds directly to org naming.
  * *CA Practice Mode:* Accountant selects "I manage multiple client businesses" → provisions Practice parent shell.
* **Data Exchanged:** Email/phone, password hash/OAuth token, business name, country/region, timestamps, tenant ID.
* **Decision Points:** Individual business vs. Multi-client Practice; MFA enabled now vs. later.
* **Failure Scenarios:**
  * *Duplicate domain/email:* System prompts login or password reset instead of creating a duplicate tenant.
  * *OTP timeout/delivery failure:* System offers resend after 30s or fallback verification channel.
* **Notifications:** Welcome email containing the dedicated document forwarding address (`docs@...`).
* **Completion State:** Authenticated user lands on `J-02` Business Setup wizard with an active, isolated tenant.

---

### J-02: Initial Business Setup
* **User Objective:** Configure industry rules, tax defaults, currency, matching tolerances, and optional accounting sync.
* **Starting Conditions:** Newly registered tenant (`J-01`).
* **Normal Path:**
  1. User selects Industry Preset (e.g., *Wholesale/Distribution*, *Retail*, *Construction*, *Services*) → System pre-loads default matching mode (2-way vs. 3-way) and delivery evidence rules.
  2. User enters Tax ID (e.g., GSTIN/VAT/EIN), base currency, and fiscal year start → System validates Tax ID format.
  3. User sets reconciliation policy (e.g., *Full Review* vs. *Auto-match ≥ 95%*, rounding tolerance ±₹1/$0.05) and optionally connects Tally/Zoho/QBO/Xero via OAuth → System triggers initial contact/PO sync.
* **Alternative Paths:**
  * *Skip Accounting Sync:* User chooses "Standalone Mode (Upload/CSV only)" → System configures manual/CSV-based PO & payment intake.
* **Data Exchanged:** Industry code, Tax ID, currency, fiscal calendar, tolerance thresholds, OAuth tokens (if connected).
* **Decision Points:** 2-way vs. 3-way default; accounting integration vs. standalone; approval policy (full review vs. exception-only).
* **Failure Scenarios:**
  * *Invalid Tax ID checksum:* System highlights format error inline and blocks invalid save.
  * *Accounting OAuth failure/timeout:* System saves local setup and marks integration as `Pending Retry` without blocking onboarding.
* **Notifications:** In-app checklist completion badge; email confirmation if accounting sync succeeds.
* **Completion State:** Workspace is configured and ready for team invites (`J-03`) and document intake (`J-06`).

---

### J-03: Team Invitations
* **User Objective:** Invite internal staff (bookkeeper, procurement, store/warehouse) or external CA/auditor with least-privilege roles.
* **Starting Conditions:** Org Admin (`PER-10`) or Owner (`PER-01/02`) is authenticated in Settings → Team.
* **Normal Path:**
  1. Admin enters invitee email/phone and selects Role Template (`Finance Manager`, `Bookkeeper`, `Accountant/CA`, `Procurement`, `Receiver/Store`, `Auditor Read-Only`) → System previews exact permissions (e.g., *Receiver: Upload photos only, bank data masked*).
  2. Admin clicks Send Invite → System generates time-limited (72-hr) invite token and dispatches email/SMS.
  3. Invitee clicks link, sets credentials, and accepts → System activates role-scoped session and logs audit entry.
* **Alternative Paths:**
  * *Zero-Login Capture Link (Warehouse/Store):* Admin generates a branch-scoped QR/upload link so warehouse staff can submit delivery photos without managing passwords.
  * *Time-Bound Auditor Access:* Admin sets an expiry date (e.g., 14 days) on a read-only Auditor invite.
* **Data Exchanged:** Invitee email/phone, role ID, branch/warehouse scope, expiry timestamp, invite token.
* **Decision Points:** Full account vs. capture-only link; Segregation of Duties (SoD) toggle (separating preparer from approver).
* **Failure Scenarios:**
  * *Expired invite token:* Invitee sees "Link expired" with a "Request new invite" button alerting Admin.
  * *Seat limit reached:* System prompts plan upgrade before issuing invite.
* **Notifications:** Email/SMS to invitee; in-app notification to Admin when invitee joins.
* **Completion State:** Team member has active, role-restricted access; RBAC audit log updated.

---

### J-04: Supplier Registration
* **User Objective:** Create or consolidate a canonical supplier record with known aliases and tax/bank identifiers so incoming documents auto-resolve.
* **Starting Conditions:** User in Suppliers registry, OR triggered inline during OCR/Entity Resolution (`J-08`/`J-14`).
* **Normal Path:**
  1. User enters canonical supplier name, Tax ID (GSTIN/TIN/VAT), optional bank account/IFSC/routing, default TDS/discount rules, and known aliases (e.g., `"S&S"`, `"SHARMASNS"`) → System checks for existing near-matches to prevent duplicate vendor creation.
  2. System saves Master Entity record and retroactively links any matching orphaned documents.
* **Alternative Paths:**
  * *Auto-Imported from Accounting Sync:* Suppliers imported from Tally/Zoho/QBO/Xero during `J-02`.
  * *On-the-Fly Creation:* Bookkeeper clicks "+ Create Supplier from Invoice" while reviewing an extracted PDF (`J-08`).
* **Data Exchanged:** Canonical name, alias array, Tax ID, bank identifiers, payment terms, TDS rate, contact email.
* **Decision Points:** Merge into existing supplier vs. create new; configure supplier-specific tolerance or TDS rate.
* **Failure Scenarios:**
  * *Duplicate Tax ID / Name detected:* System blocks duplicate creation and offers "Merge as Alias" workflow.
* **Notifications:** In-app toast confirming retroactive document re-matching count.
* **Completion State:** Canonical Supplier Entity exists in Master Registry and powers Entity Resolution.

---

### J-05: Customer Registration
* **User Objective:** Register customer identities and aliases for Accounts Receivable (O2C) invoice and bank-credit matching.
* **Starting Conditions:** Business uses AR tracking (`PER-09` or `PER-02`).
* **Normal Path:**
  1. User adds/imports Customer name, Tax ID, billing email, payment terms, and bank-narration aliases (e.g., `"RKTRADING"`) → System deduplicates and saves Customer Entity.
* **Alternative Paths:**
  * *Auto-created on Outbound Invoice Sync:* Synced from QBO/Xero/Zoho/Tally.
* **Data Exchanged:** Customer legal/trade name, aliases, Tax ID, credit terms, contact details.
* **Decision Points:** Merge with existing customer vs. create new.
* **Failure Scenarios:**
  * *Duplicate customer entity:* System flags potential duplicate and prompts merge.
* **Notifications:** Confirmation toast in UI.
* **Completion State:** Customer Entity ready for AR invoice & bank-credit matching (`J-14`).

---

## 3. User Journey Maps: Document Intake & Extraction (J-06 to J-09)

### J-06: Invoice Uploading (and Multi-Channel Document Intake)
* **User Objective:** Submit financial documents (invoices, POs, delivery notes, credit notes, receipts) into InvoiceTruth from wherever they arrived.
* **Starting Conditions:** Authenticated user (`PER-01/02/04/07`) or authorized capture link (`PER-06/07` warehouse).
* **Normal Path:**
  1. User drags-and-drops PDFs/images in web UI (or snaps photo on mobile) → System validates file type/size, computes **SHA-256 hash**, stores immutable original blob, assigns unique Document ID, and queues for `J-07` Classification & `J-08` OCR.
* **Alternative Paths:**
  * *Email Forwarding:* User forwards supplier email to `docs@<slug>.invoicetruth.app` → System extracts attachments (PDF/JPG/PNG) and email body metadata, discarding unrelated signature icons.
  * *Bulk ZIP Upload:* Accountant uploads ZIP of 50 monthly bills → System unpacks and queues asynchronously with progress bar.
  * *Exact File Duplicate:* SHA-256 hash matches an existing active document → System halts duplicate ingestion and alerts user immediately.
* **Data Exchanged:** Raw file binary, SHA-256 hash, uploader ID, timestamp, source channel (`web/mobile/email/sync`), optional user tag/branch ID.
* **Decision Points:** Single vs. bulk; exact hash match (block vs. force-keep as separate copy).
* **Failure Scenarios:**
  * *Corrupt / password-protected PDF:* System marks status `Extraction Blocked — Password Required` and prompts user for password or unencrypted file.
  * *Unsupported format / oversized file:* Immediate client-side validation error.
  * *Offline mobile capture:* Queues locally in browser/app storage and auto-uploads when connectivity returns.
* **Notifications:** Upload confirmation badge; email reply if forwarded email had no valid attachments.
* **Completion State:** Immutable original stored; Document state = `Received → Queued`.

---

### J-07: Document Classification
* **User Objective:** Automatically identify what type of financial document was uploaded so it enters the right matching workflow.
* **Starting Conditions:** Document is in `Queued` state (`J-06`).
* **Normal Path:**
  1. Classification engine analyzes layout, headers, and keywords → Assigns type (`Supplier Invoice`, `Customer Invoice`, `Purchase Order`, `Delivery Note/Challan`, `GRN`, `Credit Note`, `Debit Note`, `Payment Receipt`, `Bank Statement`) + confidence score.
  2. High-confidence docs route automatically to type-specific OCR schema (`J-08`).
* **Alternative Paths:**
  * *Multi-page PDF containing multiple invoices:* System detects page boundaries and offers to split into N separate documents.
  * *User pre-tagged at upload:* User selected "Delivery Photo" on mobile → boosts classification prior.
* **Data Exchanged:** Document ID, raw text/image features, predicted class, confidence score (0–100%).
* **Decision Points:** Confidence ≥ threshold (auto-route) vs. < threshold (route to `Needs Classification` queue).
* **Failure Scenarios:**
  * *Ambiguous / unreadable image (e.g., blurry photo of a box, not a document):* Marked `Unclassified — Manual Review Needed`.
  * *Non-financial document uploaded (e.g., marketing flyer):* User can mark `Non-Financial / Void` to remove from queue.
* **Notifications:** Batch summary if documents require manual classification.
* **Completion State:** Document state = `Classified`; routed to `J-08`.

---

### J-08: OCR Processing (Intelligent Data Extraction)
* **User Objective:** Convert unstructured PDFs/photos into structured header fields and line items for matching.
* **Starting Conditions:** Document is `Classified` (`J-07`).
* **Normal Path:**
  1. Extraction pipeline runs preprocessing (deskew, contrast) + OCR/VLM parsing → Extracts supplier/customer name, Tax ID, document number, dates, PO reference, currency, line items (description, qty, unit price, tax), and grand total.
  2. System runs **internal arithmetic check** (`Sum(Line Totals) + Tax == Grand Total`) and **cross-channel duplicate check** (`supplier + amount + date + inv#`).
  3. Extracted JSON saved as `Extraction v1` (immutable original untouched).
* **Alternative Paths:**
  * *Structured XML / JSON e-invoice (e.g., India IRN JSON):* Skips OCR; parses 100% deterministically with 100% field confidence.
* **Data Exchanged:** Structured JSON (`Extraction v1`), per-field confidence scores, bounding-box coordinates (for side-by-side UI highlighting), arithmetic pass/fail flag.
* **Decision Points:** All critical fields high-confidence + arithmetic passes → proceed to `J-14` Matching; low confidence or arithmetic mismatch → flag for `J-09` Data Correction.
* **Failure Scenarios:**
  * *OCR engine timeout/error:* Automatic retry (up to 3x); if persistent, status = `Extraction Failed` → routes to manual entry (`J-09`).
  * *Faded/handwritten thermal receipt:* Key fields flagged low-confidence (yellow highlight) for human verification.
* **Notifications:** In-app queue badge for `Needs Verification` items.
* **Completion State:** Document state = `Extracted` (or `Extraction Failed`); `Extraction v1` stored.

---

### J-09: Data Correction
* **User Objective:** Verify and fix any OCR misreads or missing fields without compromising the audit trail.
* **Starting Conditions:** Document flagged `Needs Verification` or user opens any extracted document (`PER-07`, `PER-01`).
* **Normal Path:**
  1. User opens side-by-side view (original PDF/image on left with bounding-box highlights; editable fields on right).
  2. User corrects misread field (e.g., changes qty `10` to `100` or fixes transposed invoice number) and clicks Save → System stores **`Extraction v2`** (append-only, preserving `v1` and logging user ID + timestamp), re-runs arithmetic & duplicate checks, and triggers matching (`J-14`).
* **Alternative Paths:**
  * *Mark Unreadable / Request Re-upload:* User flags document as illegible and triggers re-upload request note.
* **Data Exchanged:** Corrected field values, `v2` JSON payload, editor user ID, timestamp, optional correction reason.
* **Decision Points:** Correction resolves arithmetic mismatch vs. original document itself has an arithmetic error (user confirms *"Document itself is wrong"* → routes to `J-15` Discrepancy).
* **Failure Scenarios:**
  * *Concurrent edit by two users:* Optimistic locking warns second user before overwriting.
* **Notifications:** Re-matching result toast (`"Matched to PO-445 after correction"`).
* **Completion State:** `Extraction v2` saved; original file unchanged; document enters `J-14` matching.

---

## 4. User Journey Maps: Procurement, Delivery & Payment (J-10 to J-14)

### J-10: Purchase Order Creation or Import
* **User Objective:** Establish the "what we ordered" baseline for 2-way and 3-way reconciliation.
* **Starting Conditions:** Business uses POs (`PER-02`, `PER-03`, `PER-06`).
* **Normal Path:**
  1. POs auto-import from connected accounting/inventory software (Tally/Zoho/QBO/Xero) OR user uploads PO PDF/CSV → System extracts PO number, supplier, line items, quantities, agreed unit prices, tax rates, and terms, initializing an **Evidence Chain** and **Fulfillment Ledger** (`0 / N units delivered`).
* **Alternative Paths:**
  * *PO Amendment / Revision (`PO-445A`):* Updated PO links as a revision to `PO-445`, preserving prior version history.
  * *Blanket PO:* Marked as `Multi-Delivery / Standing PO` so cumulative partial deliveries and multiple invoices can link over time.
* **Data Exchanged:** PO number, supplier ID, line-item array (SKU/desc, qty, unit price, tax), delivery terms, expiry date.
* **Decision Points:** Standard 1:1 PO vs. Blanket/Partial PO; 2-way (no delivery doc required) vs. 3-way (delivery doc required).
* **Failure Scenarios:**
  * *PO uploaded without supplier match:* Queued for `J-04` entity confirmation.
  * *Duplicate PO number:* System asks whether it's an amendment (`v2`) or accidental re-upload.
* **Notifications:** Optional alert if an open PO remains unbilled past expected delivery date.
* **Completion State:** PO active in Evidence Chain; Fulfillment Ledger initialized.

---

### J-11: Delivery Evidence Submission
* **User Objective:** Capture proof that physical goods or services were delivered (challan, packing slip, POD photo, courier receipt).
* **Starting Conditions:** Goods arrive at store/warehouse/site (`PER-06`, `PER-07` warehouse, `PER-04`).
* **Normal Path:**
  1. Receiver opens mobile upload / capture link, snaps photo of signed delivery challan (or uploads PDF), optionally tags PO# or supplier → System stores immutable photo, extracts delivery date, supplier, and line quantities (`J-08`), and queues for `J-12` Verification.
* **Alternative Paths:**
  * *Partial Delivery:* Challan shows 60 of 100 ordered units → System logs partial delivery against PO Fulfillment Ledger (`60/100 delivered, 40 pending`).
  * *Damaged / Rejected Goods Return:* Receiver tags "5 units damaged/returned" and snaps photo of rejection note → System flags expected **Credit Note** on the Evidence Chain.
* **Data Exchanged:** Photo/PDF binary, timestamp, uploader ID, branch/warehouse ID, extracted item quantities, damage/return notes.
* **Decision Points:** Full delivery vs. partial delivery vs. damaged return.
* **Failure Scenarios:**
  * *Blurry / illegible handwritten challan:* System retains photo as raw evidence and prompts receiver/bookkeeper to key total quantity manually.
* **Notifications:** Instant upload confirmation to receiver; alert to bookkeeper/procurement if short or damaged.
* **Completion State:** Delivery Evidence stored and linked to `J-12`.

---

### J-12: Goods Receipt Verification
* **User Objective:** Confirm that documentary delivery evidence agrees with the Purchase Order (and/or Supplier Invoice).
* **Starting Conditions:** Delivery evidence (`J-11`) and PO (`J-10`) exist in the system.
* **Normal Path:**
  1. System compares Delivery Note quantities & supplier against open POs → If quantities ≤ remaining open PO qty and supplier matches, marks delivery as **Verified** and updates PO Fulfillment Ledger.
  2. If an Invoice is already waiting, triggers 3-way match (`J-14`).
* **Alternative Paths:**
  * *Blind Receiving Mode:* Warehouse user confirms counted quantities against a price-masked PO checklist, generating an internal digital GRN.
  * *No-PO Delivery (e.g., Restaurant daily produce):* Delivery evidence is verified against the supplier's weekly/monthly statement instead of a PO.
* **Data Exchanged:** PO ID, Delivery Doc ID, ordered qty vs. delivered qty vs. accepted qty, variance reason.
* **Decision Points:** Accepted qty == Ordered qty (Complete) vs. < Ordered qty (Partial) vs. > Ordered qty (Over-delivery discrepancy `J-15`).
* **Failure Scenarios:**
  * *Over-delivery (110 units delivered on 100-unit PO):* System blocks auto-verification and raises Quantity Variance (`J-15`).
  * *Wrong supplier on delivery note:* Entity mismatch flagged.
* **Notifications:** Alert to Procurement/Bookkeeper on short/damaged/over-deliveries.
* **Completion State:** PO Fulfillment Ledger updated; delivery link verified in Evidence Chain.

---

### J-13: Payment Record Ingestion
* **User Objective:** Bring payment confirmations and bank statement transactions into InvoiceTruth to prove money moved.
* **Starting Conditions:** Payments made/received via bank, UPI, cheque, or payment gateway.
* **Normal Path:**
  1. Bookkeeper (`PER-07`) or AR Manager (`PER-09`) uploads bank statement (CSV/OFX/PDF) or syncs payment records from accounting software → System parses date, amount, debit/credit direction, reference/UTR, and raw narration, deduplicating overlapping statement date ranges.
* **Alternative Paths:**
  * *Payment Gateway / Marketplace Settlement CSV:* User uploads Razorpay/Stripe/Amazon CSV → System parses gross, fee, tax-on-fee, refund, and net payout rows.
  * *Manual Payment Screenshot / Voucher:* Owner uploads UPI/NEFT confirmation screenshot → OCR extracts UTR, date, amount.
* **Data Exchanged:** Bank account ID, transaction date, value date, narration string, debit/credit amount, UTR/cheque #, running balance.
* **Decision Points:** Overlapping statement rows (skip duplicates via bank-tx hash/signature) vs. new transactions; bank charges/transfers (auto-classify) vs. vendor/customer payments.
* **Failure Scenarios:**
  * *Unrecognized bank CSV column format:* Interactive column-mapper UI lets user map Date / Narration / Debit / Credit once and saves template for that bank.
  * *PDF bank statement OCR row misalignment:* Balance-continuity check (`prev_balance ± tx == new_balance`) catches missing/misread rows immediately and highlights them.
* **Notifications:** Import summary (`"142 new transactions imported; 38 overlapping rows skipped"`).
* **Completion State:** Bank/payment transactions stored and queued for `J-14`.

---

### J-14: Invoice-to-Payment & N-Way Matching
* **User Objective:** Automatically link `PO ↔ Delivery ↔ Invoice ↔ Credit Note ↔ Payment ↔ Bank Transaction` and calculate reconciliation status.
* **Starting Conditions:** At least two related records exist (e.g., Invoice + PO, or Invoice + Bank Transaction).
* **Normal Path:**
  1. Matching engine runs Entity Resolution + Reference Matching + Amount/Quantity/Date Scoring → Computes overall **Match Confidence (0–100%)**.
  2. **High Confidence (≥ 95%) & Zero Variances:** Auto-links into Evidence Chain, marks `Reconciled ✅` (if payment confirmed) or `Ready to Pay ✅` (if awaiting payment).
  3. **Medium Confidence (60–94%):** Suggests candidate link in Review Queue for 1-click confirmation.
* **Alternative Paths (Complex Real-World Cases):**
  * *Partial Payment:* ₹50,000 paid against ₹1,00,000 invoice → Links payment, marks invoice `Partially Paid (₹50,000 remaining)`.
  * *1 Payment → N Invoices (Combination Match):* ₹3,50,000 bank debit matches sum of INV-201 + INV-205 + INV-210 → Suggests split allocation for user confirmation.
  * *TDS / Withholding / Early-Pay Discount:* ₹98,000 paid against ₹1,00,000 invoice with 2% TDS rule → Matches cleanly and records ₹2,000 `TDS Withheld` adjustment.
  * *Credit Note Offset:* ₹1,00,000 invoice − ₹15,000 linked credit note = ₹85,000 net payable → Matches ₹85,000 bank payment cleanly.
  * *Advance Payment Application:* Unapplied advance of ₹2,00,000 debits against incoming ₹60,000 invoice, leaving ₹1,40,000 unapplied advance.
* **Data Exchanged:** Evidence Chain ID, linked Document IDs, match confidence score, field-by-field comparison results, allocation amounts.
* **Decision Points:** Auto-reconcile vs. human confirmation; clean match vs. discrepancy (`J-15`).
* **Failure Scenarios:**
  * *Ambiguous tie (two open invoices of exact same ₹10,000 amount from same supplier):* System refuses to guess; routes both candidates to user.
  * *Orphaned transaction (no match after 30 days):* Escalated to `Unmatched Aging` alert.
* **Notifications:** Daily digest (`"23 matched automatically; 4 need confirmation; 2 discrepancies found"`).
* **Completion State:** Evidence Chain updated to `Reconciled ✅`, `Partially Reconciled ⏳`, `Unmatched ❓`, or `Discrepant 🔴` (`J-15`).

---

## 5. User Journey Maps: Discrepancy, Approval & Governance (J-15 to J-20)

### J-15: Discrepancy Identification
* **User Objective:** Surface every mismatch, duplicate, or missing evidence gap with clear financial impact and severity before money leaks.
* **Starting Conditions:** `J-08` (arithmetic/duplicate) or `J-14` (N-way match) detects a rule violation.
* **Normal Path:**
  1. System creates a tracked **Discrepancy Object** (`DSC-YYYY-NNNN`) with type (Price Variance, Qty Variance, Tax Mismatch, Potential Duplicate, Missing Delivery Proof, Payment Shortfall), severity (`Critical / High / Medium / Low`), financial variance amount, and conflicting document IDs.
  2. Places item in Exception Queue sorted by severity and dollar/rupee impact.
* **Alternative Paths:**
  * *Within Configured Tolerance:* ₹0.50 rounding difference within ±₹1 tolerance → Auto-waived and logged as `Auto-Adjusted (Rounding)`.
* **Data Exchanged:** Discrepancy ID, type, severity, variance amount, Evidence Chain ID, rule violated.
* **Decision Points:** Auto-waive within tolerance vs. open discrepancy; auto-assign owner (e.g., Price Variance → Procurement; Missing GRN → Warehouse/Bookkeeper).
* **Failure Scenarios:**
  * *Alert fatigue from missing delivery notes in service businesses:* Mitigated by Industry Presets (`J-02`) disabling GRN requirement for pure services.
* **Notifications:** Immediate push/email alert for `Critical` (Duplicate Invoice); batched daily summary for `Medium/Low`.
* **Completion State:** Discrepancy is `Open` in Exception Queue and assigned (`J-16`).

---

### J-16: Discrepancy Investigation
* **User Objective:** Understand *why* records disagree, gather context or supplier clarification, and choose a resolution action.
* **Starting Conditions:** User (`PER-07`, `PER-03`, `PER-06`, `PER-01`) opens an item from Exception Queue (`J-15`).
* **Normal Path:**
  1. System displays **Side-by-Side Comparison** (e.g., PO-445 vs. INV-301 vs. GRN-112) with differing fields highlighted in red.
  2. User adds internal note, attaches supporting email/photo if missing, or clicks **"Generate Supplier Query"** → System drafts structured discrepancy summary email/PDF for external supplier (`PER-08`) without requiring supplier login.
  3. Status moves to `Awaiting Supplier Response` with aging timer; once supplier sends credit note or confirmation, user links it and selects resolution (`Accept New Price`, `Request Credit Note`, `Mark Duplicate Void`, `Correct OCR`).
* **Alternative Paths:**
  * *Duplicate Confirmed:* User marks duplicate invoice as `Void / Duplicate`; original invoice remains active.
  * *Return / Credit Note Pending:* User accepts partial quantity for payment now and leaves ₹15,000 balance open awaiting credit note.
* **Data Exchanged:** Investigation notes, communication log, attached evidence, proposed resolution code, variance disposition.
* **Decision Points:** Resolve directly vs. query supplier vs. escalate to Owner/Finance Manager (`J-17`).
* **Failure Scenarios:**
  * *Supplier never responds after 14 days:* Aging escalation notifies Owner/Procurement (`J-15`/`J-17`).
* **Notifications:** Reminder notifications on aged `Awaiting Response` items (7/14/30 days).
* **Completion State:** Discrepancy moves to `Pending Approval` (`J-17`) or `Resolved` (if user has authority).

---

### J-17: Approval and Rejection
* **User Objective:** Enforce human accountability and Segregation of Duties (SoD) before marking discrepant or high-value transactions as reconciled/ready-to-pay.
* **Starting Conditions:** Transaction requires approval under org policy (`J-02`: high-value, medium-confidence match, or discrepancy waiver from `J-16`).
* **Normal Path:**
  1. Approver (`PER-01`, `PER-02`, `PER-03`) opens Approval Inbox (web or mobile), reviews Evidence Chain + Discrepancy summary + Bookkeeper's note.
  2. Approver clicks **Approve** (or **Waive Discrepancy with Reason**) → System logs approver ID, timestamp, and reason in immutable audit trail; updates Evidence Chain to `Reconciled / Ready to Pay` (and optionally syncs status to accounting ledger).
* **Alternative Paths:**
  * *Reject:* Approver clicks **Reject** with mandatory reason (e.g., *"Do not pay — goods returned"*) → Invoice marked `Rejected`, notification sent to Bookkeeper/Procurement.
  * *Auto-Approve Policy:* Clean 3-way matches ≥ 95% confidence under ₹50,000 auto-approve per `J-02` policy.
* **Data Exchanged:** Approval/rejection decision, approver ID, timestamp, mandatory reason (for waivers/rejections), policy rule ID.
* **Decision Points:** Approve vs. Reject vs. Request More Info.
* **Failure Scenarios:**
  * *Segregation of Duties violation:* Same user who uploaded/edited the bill attempts to approve a discrepancy above threshold → System blocks self-approval and routes to next-level approver.
  * *Approver unavailable:* Escalation/delegation rule routes to backup approver after configurable timeout.
* **Notifications:** Approval request alert to Approver; decision notification back to Preparer/Bookkeeper.
* **Completion State:** Transaction finalized (`Reconciled ✅` or `Rejected ❌`); audit log locked.

---

### J-18: Financial Report Generation
* **User Objective:** View or export actionable summaries of reconciliation health, cash commitments, open discrepancies, and tax-ready verified invoices.
* **Starting Conditions:** Authenticated user (`PER-01/02/03/07/09`) in Reports module.
* **Normal Path:**
  1. User selects report type (`Reconciliation Summary`, `Exception Aging`, `PO Fulfillment & Commitments`, `Bank Unmatched Items`, `Tax-Verified Purchase Register`) and date/entity filter → System aggregates live state data and renders interactive view.
  2. User exports to CSV, Excel, or formatted PDF.
* **Alternative Paths:**
  * *Scheduled Executive Digest:* Weekly PDF/email summary sent automatically to Owner every Monday morning.
* **Data Exchanged:** Filter parameters (date range, supplier, branch, status), aggregated metrics, exported file.
* **Decision Points:** Include only `Reconciled ✅` items vs. include `Pending/Discrepant` items (crucial for GST ITC claims!).
* **Failure Scenarios:**
  * *Large date-range timeout:* System switches to asynchronous background export and emails download link when ready.
* **Notifications:** Download-ready notification for async exports.
* **Completion State:** Report viewed or exported with generation timestamp and filter metadata.

---

### J-19: Audit History Inspection
* **User Objective:** Inspect or export the complete, tamper-evident proof chain and decision history for any transaction or audit sample.
* **Starting Conditions:** Accountant (`PER-07`), Finance Manager (`PER-03`), Owner, or time-bound External Auditor (`ROLE-10`) inspects a transaction.
* **Normal Path:**
  1. User searches by Invoice#, PO#, Supplier, or Amount and opens **Audit Timeline** → System displays chronological chain: `Original Upload (SHA-256) → OCR v1 → Manual Correction v2 (User/Time) → Entity Link → 3-Way Match Result → Discrepancy Waiver (Approver/Reason) → Bank Debit Match`.
  2. User clicks **"Export Audit Evidence Pack"** → System bundles original immutable PDFs/photos + chronological audit-log PDF into a signed ZIP.
* **Alternative Paths:**
  * *External Auditor Link:* Admin generates a 14-day read-only link scoped to FY 2025–26; Auditor inspects and downloads samples without creating a permanent account.
* **Data Exchanged:** Transaction/Chain ID, audit log events, SHA-256 hashes, ZIP/PDF evidence bundle.
* **Decision Points:** Single-transaction export vs. bulk period/sample export.
* **Failure Scenarios:**
  * *Expired Auditor link:* Auditor sees clear expiry notice directing them to contact the Org Admin.
* **Notifications:** Admin audit log records every external auditor view and export.
* **Completion State:** Audit verification completed with zero alteration to underlying evidence.

---

### J-20: Organization Closure and Data Export
* **User Objective:** Cleanly offboard from InvoiceTruth while retaining 100% of financial evidence and audit logs for statutory retention (e.g., 7–8 years).
* **Starting Conditions:** Owner / Org Admin (`PER-01/02/10`) requests workspace archival or account cancellation.
* **Normal Path:**
  1. Admin initiates **"Full Data Export & Closure"** → System requires MFA re-authentication and Owner confirmation.
  2. System generates a complete, self-contained **Archive Package** (all original documents organized by year/supplier + JSON/CSV metadata + full audit trails + SHA-256 manifest) and provides secure download links.
  3. After Admin confirms download (or grace period of 30–60 days elapses), workspace enters `Closed / Scheduled for Purge` and revokes active access tokens/integrations.
* **Alternative Paths:**
  * *Pause / Read-Only Archive Mode:* Business downgrades to low-cost "Archive Vault" instead of deleting data, preserving audit access.
* **Data Exchanged:** MFA verification, full tenant archive (originals + metadata + audit logs + hash manifest), closure confirmation.
* **Decision Points:** Full export + delete vs. Read-Only Archive tier.
* **Failure Scenarios:**
  * *Export interrupted due to large archive size:* Split into resumable multi-part ZIPs with checksum verification.
  * *Accidental closure attempt by non-Owner:* Blocked; strictly restricted to verified Owner + MFA.
* **Notifications:** Export-ready email; 7-day warning email before final data purge after grace period.
* **Completion State:** Owner possesses complete, portable financial evidence archive; tenant cleanly deprovisioned.

---

## 6. Business Process Documentation: Complex Edge Cases

### 6.1 Partial Deliveries & Partial Payments Flow

```mermaid
flowchart LR
    PO["PO-600: 1,000 units\n(₹4,48,000)"] --> D1["Delivery 1: 600 units\n(GRN-1)"]
    PO --> D2["Delivery 2: 400 units\n(GRN-2)"]
    D1 --> I1["INV-501: 600 units\n(₹2,68,800)"]
    D2 --> I2["INV-520: 400 units\n(₹1,79,200)"]
    ADV["Advance Paid:\n₹2,24,000"] -->|"Applied"| I1
    P2["Balance Paid:\n₹44,800"] -->|"Settles"| I1
    P3["Final Paid:\n₹1,79,200"] -->|"Settles"| I2

    style PO fill:#1b4332,color:#fff
    style I1 fill:#2d6a4f,color:#fff
    style I2 fill:#2d6a4f,color:#fff
```

**Process Rule:** InvoiceTruth never marks a PO closed until `Sum(Accepted GRNs) == PO Qty` AND `Sum(Net Invoices) == Sum(Applied Payments + Credit Notes)`.

### 6.2 Returns & Credit Notes Flow
1. Goods arrive damaged (`J-11`) → Receiver logs `Accepted: 95, Damaged/Rejected: 5`.
2. Supplier bills for `100` (`J-08`) → System flags Quantity Variance of `5` (`J-15`).
3. User clicks **"Request Credit Note"** (`J-16`) → Evidence Chain holds `₹1,00,000 Invoice` with `₹5,000 Pending Credit Note`.
4. Supplier emails Credit Note (`J-06`) → Classified (`J-07`), linked to original Invoice (`J-14`), net payable recalculated to `₹95,000`.
5. Bank payment of `₹95,000` matches cleanly (`J-14`) → Chain marked `Reconciled ✅`.

### 6.3 Cross-Channel Duplicate Handling
- **Level 1 (Exact File):** Same SHA-256 hash at upload (`J-06`) → Blocked before OCR cost is incurred.
- **Level 2 (Exact Metadata):** Same Supplier + Invoice# + Amount (`J-08`) → Flagged `Critical Duplicate` (`J-15`).
- **Level 3 (Semantic Near-Duplicate):** Different file format (Email PDF vs. WhatsApp Photo) or revised invoice# with matching `Supplier + Amount + Date (±7 days) + Line-Item Overlap` → Flagged for side-by-side comparison (`J-16`) to decide `Void Duplicate` vs. `Supersedes Original`.

---

## 7. Exception Workflow Catalogue

| Exception ID | Trigger Condition | Journey Source | System Action | Human Action Required |
|---|---|---|---|---|
| **EXC-01** | Password-protected / corrupt PDF | `J-06` | Quarantine file; prompt for password | Provide password or clean file |
| **EXC-02** | Low OCR confidence / illegible handwriting | `J-08` | Highlight low-confidence fields | Verify/correct in side-by-side UI (`J-09`) |
| **EXC-03** | Internal invoice arithmetic error (`Line sum ≠ Total`) | `J-08` | Flag `Arithmetic Mismatch` | Confirm OCR typo (`J-09`) or raise supplier dispute (`J-16`) |
| **EXC-04** | Exact or near-duplicate document | `J-06`/`J-08` | Halt auto-approval; raise `Critical` alert | Confirm `Void Duplicate` or `Supersedes` (`J-16`) |
| **EXC-05** | Non-PO invoice (no matching PO found) | `J-14` | Route as `Non-PO Spend` | Approve ad-hoc spend or link late PO (`J-17`) |
| **EXC-06** | Missing delivery evidence (3-way mode) | `J-12`/`J-14` | Hold `Ready to Pay`; flag `Evidence Gap` | Upload photo/GRN (`J-11`) or waive with reason (`J-17`) |
| **EXC-07** | Price or quantity variance > tolerance | `J-14` | Create `DSC` with exact ₹/$ variance | Investigate & query supplier or approve (`J-16`/`J-17`) |
| **EXC-08** | Entity ambiguity (new alias / truncated narration) | `J-04`/`J-14` | Suggest top 3 candidate entities | Confirm link & save alias (`J-04`) |
| **EXC-09** | Payment amount mismatch (TDS / discount / short-pay) | `J-14` | Check TDS/discount rules; else flag shortfall | Apply TDS/discount rule or mark `Partial Payment` |
| **EXC-10** | Bank CSV format unrecognized / PDF balance gap | `J-13` | Launch column mapper / highlight gap | Map columns once or re-upload clean CSV |
| **EXC-11** | Segregation of Duties (SoD) self-approval attempt | `J-17` | Block action; escalate to higher role | Secondary approver reviews & approves |
| **EXC-12** | Aged unmatched/disputed item (> 30 days) | `J-14`/`J-16` | Escalate to Owner/Finance Manager digest | Resolve, write off, or pursue supplier |

---

## 8. User Interaction Dependencies

```mermaid
flowchart LR
    J01["J-01 Reg"] --> J02["J-02 Setup"]
    J02 --> J03["J-03 Team"]
    J02 --> J04["J-04 Suppliers"]
    J02 --> J05["J-05 Customers"]
    J02 --> J06["J-06 Upload"]
    J06 --> J07["J-07 Classify"]
    J07 --> J08["J-08 OCR"]
    J08 --> J09["J-09 Correct"]
    J04 --> J14["J-14 Match"]
    J05 --> J14
    J08 --> J14
    J09 --> J14
    J10["J-10 PO"] --> J12["J-12 GRN Verify"]
    J11["J-11 Delivery"] --> J12
    J12 --> J14
    J13["J-13 Payment"] --> J14
    J14 --> J15["J-15 Discrepancy"]
    J15 --> J16["J-16 Investigate"]
    J16 --> J17["J-17 Approve/Reject"]
    J14 --> J17
    J17 --> J18["J-18 Reports"]
    J17 --> J19["J-19 Audit"]
    J19 --> J20["J-20 Export/Close"]
```

**Critical Path:** `J-01 → J-02 → J-06 → J-07 → J-08 → J-14 → J-17`.  
Everything else enriches accuracy (`J-04/05`, `J-10/11/12`, `J-13`), handles exceptions (`J-09`, `J-15/16`), or consumes outputs (`J-18/19/20`).

---

*End of Document P00-011*

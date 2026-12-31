# P00-012 — Complete Functional Requirements Engineering

**Document ID:** P00-012  
**Version:** 1.0  
**Date:** 2026-11-30  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — Requirements Engineering  
**Prerequisites:**  
- [P00-001 — Project Understanding](./P00-001-InvoiceTruth-Project-Understanding.md)  
- [P00-002 — Root Cause Investigation](./P00-002-Root-Cause-Operational-Problem-Investigation.md)  
- [P00-003 — Proposed Solution Definition](./P00-003-Proposed-Solution-Definition.md)  
- [P00-010 — User Persona Development](./P00-010-User-Persona-Development.md)  
- [P00-011 — User Journey & Business Workflow Mapping](./P00-011-User-Journey-Business-Workflow-Mapping.md)

---

> [!NOTE]
> **Requirements Standard.**  
> This specification defines **44 Functional Requirements** across **7 Domains (A–G)**. Every requirement includes its Unique ID, Description, Business Justification, Priority (`P0 = V1 Core`, `P1 = V1.5`, `P2 = V2 Scale`), Dependencies, User Role(s), Acceptance Criteria, and Failure Conditions.  
> Every requirement traces back to documented Root Causes (`RC-xx` from `P00-002`), User Needs (`UN-xx` from `P00-010`), and User Journeys (`J-xx` from `P00-011`).

---

## Table of Contents

1. [Functional Requirements: A. Organization Management](#1-a-organization-management)
2. [Functional Requirements: B. Document Management](#2-b-document-management)
3. [Functional Requirements: C. Procurement](#3-c-procurement)
4. [Functional Requirements: D. Delivery](#4-d-delivery)
5. [Functional Requirements: E. Financial Reconciliation](#5-e-financial-reconciliation)
6. [Functional Requirements: F. Intelligence](#6-f-intelligence)
7. [Functional Requirements: G. Governance](#7-g-governance)
8. [Feature Catalogue](#8-feature-catalogue)
9. [Requirement Traceability Matrix](#9-requirement-traceability-matrix)
10. [Business Rules Register](#10-business-rules-register)

---

## 1. A. Organization Management

### `FR-ORG-01` — Organization Registration
* **Description:** Allow a user to create an isolated tenant organization via email/phone OTP verification or SSO (Google/Microsoft), provisioning a dedicated intake forwarding email (`docs@<slug>.invoicetruth.app`).
* **Business Justification:** Multi-tenant isolation is foundational for SaaS financial data privacy (`P00-004` §5.2).
* **Priority:** **P0**
* **Dependencies:** None
* **User Role:** Business Owner, Org Admin, Accountant/CA
* **Acceptance Criteria:** Tenant is provisioned within <5s; duplicate email/org slug conflicts are prevented; unique intake email is active immediately; creation event logged.
* **Failure Conditions:** Unverified email/OTP timeout; duplicate registration attempt; failed tenant provisioning rolls back cleanly.

### `FR-ORG-02` — Business Profile & Industry Configuration
* **Description:** Capture legal name, trade name, Tax ID (GSTIN/VAT/EIN), base currency, fiscal year, industry preset (e.g., Wholesale, Retail, Construction, Services), and matching tolerances.
* **Business Justification:** Enables industry-aware workflow adaptation (`C-08`, `P00-001`) and tax-ID entity matching.
* **Priority:** **P0**
* **Dependencies:** `FR-ORG-01`
* **User Role:** Business Owner, Org Admin, Finance Manager
* **Acceptance Criteria:** Tax ID format validated against country rules; industry preset auto-configures default 2-way vs. 3-way matching and rounding tolerances.
* **Failure Conditions:** Invalid Tax ID checksum; missing required base currency blocks reconciliation rule initialization.

### `FR-ORG-03` — Multiple Business Entities
* **Description:** Allow a single user login (especially CAs/Accountants `PER-07` or multi-branch owners `PER-10`) to create, switch between, and manage multiple isolated business entities/ledgers.
* **Business Justification:** Essential for CA/bookkeeper distribution channel (`P00-004` §4.2) and multi-GSTIN businesses.
* **Priority:** **P1** (Core Practice Switcher for CA; full multi-entity billing in V1.5)
* **Dependencies:** `FR-ORG-01`, `FR-ORG-02`
* **User Role:** Accountant/CA, Org Admin, Business Owner
* **Acceptance Criteria:** Zero data leakage across entities; workspace switcher changes context cleanly; entity-level permissions remain isolated.
* **Failure Conditions:** Cross-tenant query leak; user switching entity mid-edit without unsaved-change warning.

### `FR-ORG-04` — Team Invitations
* **Description:** Invite internal staff or external advisors via time-bound (72-hr) email/SMS tokens, plus optional branch-scoped capture-only links for warehouse/store staff.
* **Business Justification:** Enables multi-role collaboration without forcing full accounts on first-mile receivers (`P00-009` §6).
* **Priority:** **P0**
* **Dependencies:** `FR-ORG-01`, `FR-ORG-06`
* **User Role:** Org Admin, Business Owner
* **Acceptance Criteria:** Invite token expires after 72h; invitee inherits exact assigned role upon acceptance; expired tokens allow one-click resend.
* **Failure Conditions:** Expired/tampered token; seat limit exceeded without upgrade prompt.

### `FR-ORG-05` — User Management
* **Description:** View active/pending users, deactivate/offboard users immediately, enforce MFA, and manage session revocation without altering historical audit records.
* **Business Justification:** Prevents orphaned access during staff turnover while preserving audit trail integrity (`PER-10`).
* **Priority:** **P0**
* **Dependencies:** `FR-ORG-01`, `FR-ORG-04`
* **User Role:** Org Admin, Business Owner
* **Acceptance Criteria:** Deactivated user's active sessions terminate within <60s; historical documents/approvals created by that user remain intact and attributed.
* **Failure Conditions:** Last remaining Owner/Admin attempts self-deactivation (must be blocked).

### `FR-ORG-06` — Role Management (RBAC)
* **Description:** Provide 6 default least-privilege role templates (`Owner`, `Finance Manager`, `Bookkeeper`, `Accountant/CA`, `Procurement`, `Receiver`) plus time-bound `Auditor (Read-Only)` links, with Segregation of Duties (SoD) controls.
* **Business Justification:** Prevents warehouse/store staff from seeing bank balances or supplier rates (`UN-13`, `P00-009`).
* **Priority:** **P0**
* **Dependencies:** `FR-ORG-01`
* **User Role:** Org Admin, Business Owner
* **Acceptance Criteria:** API & UI enforce role scopes server-side; `Receiver` role cannot query bank transactions or prices; `Auditor` role cannot mutate any record.
* **Failure Conditions:** Privilege escalation; missing server-side permission check on direct API calls.

---

## 2. B. Document Management

### `FR-DOC-01` — Document Ingestion (Multi-Channel)
* **Description:** Ingest PDFs, images (JPEG/PNG/HEIC), CSV/OFX, and structured XML/JSON via web drag-and-drop, mobile camera upload, bulk ZIP, dedicated email forwarding, and authorized accounting sync.
* **Business Justification:** Eliminates channel fragmentation (`RC-06`, `UN-01`) via strictly user-initiated intake.
* **Priority:** **P0**
* **Dependencies:** `FR-ORG-01`
* **User Role:** Bookkeeper, Owner, Accountant, Procurement, Receiver
* **Acceptance Criteria:** Every ingested file receives a unique Document ID, SHA-256 hash, timestamp, channel tag, and uploader ID; email forwarding strips inline signature icons.
* **Failure Conditions:** Unsupported MIME type; file exceeds size cap; forwarding email contains zero valid attachments (replies with clear error).

### `FR-DOC-02` — File Validation
* **Description:** Validate file integrity, MIME type, size limits, malware/virus scan, and PDF encryption status before storage and processing.
* **Business Justification:** Protects pipeline stability and flags unreadable/password-protected files immediately (`EXC-01`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-01`
* **User Role:** System (automated), Bookkeeper (resolves failures)
* **Acceptance Criteria:** Malware-infected or corrupt files are quarantined; password-protected PDFs enter `Extraction Blocked — Password Required` state with user prompt.
* **Failure Conditions:** Corrupt binary crashes OCR worker; encrypted PDF silently fails without user notification.

### `FR-DOC-03` — Document Classification
* **Description:** Automatically classify uploaded documents into `Supplier Invoice`, `Customer Invoice`, `Purchase Order`, `Delivery Note/Challan`, `GRN`, `Credit Note`, `Debit Note`, `Payment Receipt`, `Bank Statement`, or `Non-Financial`.
* **Business Justification:** Routes documents to the correct extraction schema and reconciliation workflow (`UN-03`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-01`, `FR-DOC-02`
* **User Role:** System (automated), Bookkeeper (overrides low-confidence)
* **Acceptance Criteria:** Assigns class + confidence score; multi-page PDFs with multiple invoices are detected for splitting; user can reclassify in 1 click.
* **Failure Conditions:** Blurry/non-financial image auto-forced into invoice workflow (must route to `Needs Classification` below threshold).

### `FR-DOC-04` — OCR Extraction
* **Description:** Extract header fields (supplier/customer name, Tax ID, doc#, dates, PO ref, currency, grand total) and line items (description, qty, unit price, tax rate/amount) from PDFs/images, and deterministically parse structured XML/JSON.
* **Business Justification:** Eliminates manual re-keying (`UN-02`) and enables line-item 3-way verification.
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-03`
* **User Role:** System (automated), Bookkeeper (verifies)
* **Acceptance Criteria:** Outputs `Extraction v1` JSON with per-field confidence scores and bounding-box coordinates; runs internal arithmetic check (`Sum(Lines) + Tax == Total`).
* **Failure Conditions:** OCR worker timeout (retries 3x then marks `Extraction Failed`); arithmetic mismatch silently ignored.

### `FR-DOC-05` — Document Preview
* **Description:** Render a fast side-by-side workspace showing the original PDF/image (with zoom, rotate, and extracted-field bounding-box highlights) alongside structured editable fields.
* **Business Justification:** Enables rapid human verification (`J-09`) and discrepancy inspection (`J-16`), building AI trust (`T-02`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-01`, `FR-DOC-04`
* **User Role:** Bookkeeper, Accountant, Finance Mgr, Owner, Procurement, Auditor
* **Acceptance Criteria:** Multi-page PDFs and rotated phone photos render cleanly; clicking an extracted field highlights its source region on the document.
* **Failure Conditions:** Image orientation wrong (EXIF rotation ignored); preview fails for valid PDF/PNG.

### `FR-DOC-06` — Version Management (Immutable Original + Append-Only Corrections)
* **Description:** Store original uploaded files immutably (WORM/SHA-256) and record every OCR extraction or human correction as a new append-only metadata version (`v1, v2, ...`).
* **Business Justification:** Resolves Tension `T-03` (Evidence immutability vs. Error correction) for audit compliance (`UN-08`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-01`, `FR-DOC-04`
* **User Role:** Bookkeeper, Accountant, Auditor (views history)
* **Acceptance Criteria:** Original binary is never overwritten; UI shows full diff between `v1` and `v2` with editor ID and timestamp; optimistic locking prevents silent overwrite.
* **Failure Conditions:** Human edit overwrites original OCR record in place; missing user attribution on edit.

### `FR-DOC-07` — Duplicate Detection (Document Level)
* **Description:** Detect exact file duplicates at intake via SHA-256 hash, and flag cross-channel/near-duplicates via perceptual image similarity and metadata tuple matching.
* **Business Justification:** Prevents `F-010` duplicate payments — rated **Critical** severity in `P00-002` (`UN-05`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-01`, `FR-DOC-04`
* **User Role:** System (flags), Bookkeeper / Owner (resolves)
* **Acceptance Criteria:** Exact SHA-256 match blocked at upload; cross-channel match (e.g., email PDF + WhatsApp photo) raises `Critical` duplicate alert before approval.
* **Failure Conditions:** Voided duplicate continues to block a legitimate re-upload; false negative on identical supplier + amount + date.

### `FR-DOC-08` — Document Search
* **Description:** Full-text and faceted search across document numbers, supplier/customer names, amounts, date ranges, lifecycle states, discrepancy flags, and line-item descriptions.
* **Business Justification:** Eliminates hours of hunting through email/WhatsApp/Drive (`P00-002` §2).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-04`
* **User Role:** All internal roles (scoped by RBAC)
* **Acceptance Criteria:** Search returns matching evidence chains and documents in <1s for typical SMB volumes; supports partial invoice# and amount range filters.
* **Failure Conditions:** Search leaks masked bank/pricing data to restricted `Receiver` role.

---

## 3. C. Procurement

### `FR-PRC-01` — Supplier Management
* **Description:** Maintain a canonical Master Supplier Registry storing legal name, trade aliases, Tax IDs (GSTIN/TIN/VAT), bank account/IFSC, payment terms, and default TDS/withholding rules.
* **Business Justification:** Solves `RC-07` (Entity identity fragmentation) and `F-021` (duplicate vendor records).
* **Priority:** **P0**
* **Dependencies:** `FR-ORG-02`
* **User Role:** Bookkeeper, Procurement, Finance Mgr, Accountant
* **Acceptance Criteria:** Prevents duplicate creation on matching Tax ID; supports merging duplicate supplier records while preserving linked document history.
* **Failure Conditions:** Merging suppliers breaks historical audit attribution; allows duplicate Tax IDs.

### `FR-PRC-02` — Purchase Orders (POs)
* **Description:** Import POs from connected accounting/inventory tools or ingest PO PDFs/CSVs; track PO revisions (`PO-445A`), blanket/standing POs, and line-item quantities/prices.
* **Business Justification:** Establishes the "what was ordered" baseline for 2-way/3-way matching (`J-10`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-04`, `FR-PRC-01`
* **User Role:** Procurement, Bookkeeper, Finance Mgr
* **Acceptance Criteria:** Supports standard 1:1 POs, Blanket POs (multiple deliveries/invoices), and versioned PO amendments; initializes Fulfillment Ledger.
* **Failure Conditions:** PO amendment overwrites original PO history; quantity ordered allows negative/zero invalid values.

### `FR-PRC-03` — Purchase Invoices (Supplier Bills)
* **Description:** Manage inbound supplier invoices through lifecycle states (`Received → Extracted → Matched → Ready to Pay → Paid → Reconciled`), linking each to POs, GRNs, credit notes, and payments.
* **Business Justification:** Central AP evidence object (`RC-04`, `P00-003` §4).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-04`, `FR-PRC-01`
* **User Role:** Bookkeeper, Accountant, Finance Mgr, Owner
* **Acceptance Criteria:** Tracks net payable (`Invoice Total − Credit Notes − TDS − Paid Amount`); prevents marking `Reconciled` if unresolved `Critical` discrepancies exist.
* **Failure Conditions:** Invoice double-counted in payables; state transitions bypass audit logging.

### `FR-PRC-04` — Goods Receipt Records (GRNs)
* **Description:** Record internal Goods Received Notes (either uploaded as scanned slips or created digitally via blind-receiving against an open PO).
* **Business Justification:** Enables true 3-way matching (`PO ↔ GRN ↔ Invoice`) missing in QBO/Xero/Tally (`P00-007`).
* **Priority:** **P0**
* **Dependencies:** `FR-PRC-02`, `FR-DLV-01`
* **User Role:** Receiver (Warehouse/Store), Procurement, Bookkeeper
* **Acceptance Criteria:** Links received quantities to specific PO line items; supports partial receipts and damage/rejection notes; masks unit prices in Blind-Receiving mode.
* **Failure Conditions:** GRN exposes confidential vendor pricing to restricted warehouse role; allows receiving against closed/cancelled PO without warning.

### `FR-PRC-05` — Purchase Reconciliation
* **Description:** Execute automated 2-way (`PO ↔ Invoice`) or 3-way (`PO ↔ GRN/Delivery ↔ Invoice`) line-item and header verification per industry/supplier configuration.
* **Business Justification:** Catches price variances (`F-007`), quantity overbilling (`F-006`), and missing deliveries (`F-003`) before payment.
* **Priority:** **P0**
* **Dependencies:** `FR-PRC-02`, `FR-PRC-03`, `FR-PRC-04`
* **User Role:** System (automated), Bookkeeper / Procurement / Finance Mgr (reviews)
* **Acceptance Criteria:** Compares unit prices, quantities, tax rates, and totals against configured tolerances; outputs itemized Match Summary (`Pass / Variance / Missing Proof`).
* **Failure Conditions:** 3-way match forced on pure-service industry preset where no GRN exists (must respect `FR-ORG-02` preset).

---

## 4. D. Delivery

### `FR-DLV-01` — Delivery Challans
* **Description:** Ingest and extract supplier delivery challans / packing slips (PDF or mobile photo), capturing challan number, date, supplier, PO reference, and item quantities.
* **Business Justification:** Bridges physical gate/store deliveries into the digital Evidence Chain (`UN-01`, `J-11`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-01`, `FR-DOC-04`
* **User Role:** Receiver (Store/Warehouse), Bookkeeper, Procurement
* **Acceptance Criteria:** Challan photo/PDF stored immutably; linked to supplier and PO/Invoice; supports multiple challans per PO.
* **Failure Conditions:** Challan orphaned with no supplier/date metadata; low-quality image discarded instead of saved as raw evidence.

### `FR-DLV-02` — Proof of Delivery (POD)
* **Description:** Capture and link courier/logistics PODs (signed waybills, crate photos, timestamped receipts) for both inbound purchases and outbound customer shipments.
* **Business Justification:** Resolves customer delivery disputes in AR (`PER-09`) and proves receipt for audits (`F-003`).
* **Priority:** **P1** (P0 for basic photo/PDF link; P1 for outbound AR POD bundles)
* **Dependencies:** `FR-DOC-01`, `FR-DLV-01`
* **User Role:** Receiver, AR Manager, Bookkeeper
* **Acceptance Criteria:** POD attaches to outbound Customer Invoice or inbound PO/Challan and is included in Audit Evidence Exports.
* **Failure Conditions:** POD timestamp/uploader metadata stripped on upload.

### `FR-DLV-03` — Partial Deliveries
* **Description:** Maintain a cumulative **PO Fulfillment Ledger** tracking `Ordered Qty`, `Delivered-to-Date Qty`, `Remaining Pending Qty`, and `Invoiced-to-Date Qty` across multiple partial challans.
* **Business Justification:** Prevents false discrepancies in Wholesale and Construction (`P00-002` §5.2).
* **Priority:** **P1** (P0 data model support; P1 full multi-batch ledger UI)
* **Dependencies:** `FR-PRC-02`, `FR-DLV-01`
* **User Role:** Procurement, Bookkeeper, Owner
* **Acceptance Criteria:** Multiple partial challans (e.g., 60 + 40) sum accurately against a 100-unit PO; PO stays `Partially Fulfilled` until 100% received or closed short.
* **Failure Conditions:** Second partial delivery overwrites first; cumulative sum exceeds PO without raising over-delivery flag.

### `FR-DLV-04` — Returned Goods
* **Description:** Record damaged, rejected, or returned quantities on a delivery/GRN and link the corresponding return note and expected supplier Credit Note.
* **Business Justification:** Prevents paying for damaged/returned stock (`P00-002` §6.2).
* **Priority:** **P1**
* **Dependencies:** `FR-DLV-01`, `FR-PRC-04`, `FR-FIN-08`
* **User Role:** Receiver, Procurement, Bookkeeper
* **Acceptance Criteria:** Rejected qty reduces `Accepted Qty` on Fulfillment Ledger and creates an `Awaiting Credit Note` tracker if supplier billed full qty.
* **Failure Conditions:** Returned goods remain counted as accepted in 3-way match.

### `FR-DLV-05` — Quantity Verification
* **Description:** Cross-check `Ordered Qty (PO)` vs. `Accepted Delivered Qty (Challan/GRN)` vs. `Billed Qty (Invoice)` and enforce zero-tolerance alerting on overbilling.
* **Business Justification:** Directly prevents overpayment for undelivered goods (`F-006`).
* **Priority:** **P0**
* **Dependencies:** `FR-PRC-02`, `FR-PRC-03`, `FR-DLV-01`
* **User Role:** System (automated), Procurement / Bookkeeper (reviews)
* **Acceptance Criteria:** If `Billed Qty > Accepted Delivered Qty`, system raises High-severity Quantity Variance (`DSC-02`) with exact unit & currency impact.
* **Failure Conditions:** Unit-of-Measure (UoM) mismatch (e.g., boxes vs. pieces) crashes comparison instead of flagging `UoM Mismatch — Review`.

---

## 5. E. Financial Reconciliation

### `FR-FIN-01` — Accounts Payable (AP) Reconciliation
* **Description:** Track all inbound supplier obligations, match them through `PO ↔ Delivery ↔ Invoice ↔ Credit Note ↔ Payment ↔ Bank Debit`, and surface `Ready to Pay`, `Discrepant`, and `Reconciled` states.
* **Business Justification:** Core AP value proposition (`P00-003` §4).
* **Priority:** **P0**
* **Dependencies:** `FR-PRC-05`, `FR-FIN-03`
* **User Role:** Bookkeeper, Finance Mgr, Owner, Accountant
* **Acceptance Criteria:** Real-time AP dashboard shows verified payables, unverified/discrepant payables, and aging buckets (`0-30, 31-60, 60+ days`).
* **Failure Conditions:** Paid invoice remains in `Ready to Pay` after linked bank debit is confirmed.

### `FR-FIN-02` — Accounts Receivable (AR) Reconciliation
* **Description:** Import/ingest outbound customer invoices and match them against customer POs, outbound PODs, credit notes, and incoming bank/gateway credits.
* **Business Justification:** Reduces DSO and eliminates false dunning reminders (`PER-09`, `P00-003` §5).
* **Priority:** **P1**
* **Dependencies:** `FR-DOC-04`, `FR-FIN-03`
* **User Role:** AR Manager, Bookkeeper, Finance Mgr
* **Acceptance Criteria:** Links incoming customer payments to open AR invoices; tracks remaining balance and unapplied cash; surfaces overdue accounts.
* **Failure Conditions:** Customer payment applied to wrong customer entity.

### `FR-FIN-03` — Payment Ingestion
* **Description:** Ingest payment records from bank statement imports, accounting software syncs, gateway/marketplace settlement CSVs, or manual payment screenshots/vouchers.
* **Business Justification:** Captures proof of money movement without requiring unsupervised bank logins (`P00-003` §8.1).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-01`
* **User Role:** Bookkeeper, AR Manager, Owner
* **Acceptance Criteria:** Records payment amount, date, direction (inbound/outbound), mode (NEFT/IMPS/RTGS/UPI/ACH/Card/Cheque), and reference/UTR.
* **Failure Conditions:** Duplicate payment record created when syncing both accounting payment and bank statement (must link, not double-count).

### `FR-FIN-04` — Bank Statement Processing
* **Description:** Parse uploaded bank statements (CSV, OFX, MT940, and PDF statements), deduplicate overlapping date ranges, and run balance-continuity validation (`Prev Balance ± Tx == Next Balance`).
* **Business Justification:** Eliminates 30-day bank blind spots (`F-011`) and catches PDF OCR row omissions (`J-13`).
* **Priority:** **P0** (CSV/OFX in V1; PDF bank statement OCR with balance check in V1/V1.5)
* **Dependencies:** `FR-DOC-01`, `FR-FIN-03`
* **User Role:** Bookkeeper, AR Manager
* **Acceptance Criteria:** Overlapping statement imports skip already-ingested transactions; interactive CSV column mapper saves bank templates; balance-continuity breaks are highlighted.
* **Failure Conditions:** Overlapping statement import duplicates bank transactions; silent row drop in PDF statement.

### `FR-FIN-05` — UPI Transaction References (and UTR/NEFT/ACH Parsers)
* **Description:** Parse India-specific UPI IDs, 12-digit UTR numbers, IMPS/NEFT/RTGS narrations (and global ACH/Wire refs) from bank narrations and payment screenshots to extract counterparty clues and reference IDs.
* **Business Justification:** Bank narrations are cryptic (`RC-02`); extracting structured UTR/UPI tokens unlocks automated entity and invoice matching (`P00-002` §7.2).
* **Priority:** **P0** (for India target market) / **P1** (region-specific parsers)
* **Dependencies:** `FR-FIN-04`, `FR-INT-01`
* **User Role:** System (automated), Bookkeeper (confirms)
* **Acceptance Criteria:** Extracts UTR/UPI VPA tokens cleanly from raw bank narration strings and matches against uploaded payment screenshots or supplier VPA aliases.
* **Failure Conditions:** Parser fails on non-standard bank narration delimiters (must gracefully fall back to fuzzy entity + amount matching).

### `FR-FIN-06` — Partial Payments (and Advances / TDS Offsets)
* **Description:** Support multiple partial payments against a single invoice, advance payments applied to future invoices, and configurable TDS/withholding or early-payment discount deductions.
* **Business Justification:** Solves `F-008` and `F-017` where legitimate TDS/installments look like shortfalls (`P00-002` §5.3).
* **Priority:** **P1** (Data model P0; full TDS/advance automation P1)
* **Dependencies:** `FR-PRC-03`, `FR-FIN-03`
* **User Role:** Bookkeeper, AR Manager, Accountant
* **Acceptance Criteria:** Invoice tracks `Gross − Credit Notes − TDS − Sum(Payments) = Balance Due`; 2% TDS deduction on a ₹1,00,000 invoice reconciles cleanly against ₹98,000 bank debit.
* **Failure Conditions:** Partial payment marks invoice `Fully Paid`; TDS deduction flagged as unresolved shortfall when TDS rule is enabled.

### `FR-FIN-07` — Multiple-Payment Allocation (1 Payment ↔ N Invoices & N Payments ↔ 1 Invoice)
* **Description:** Allow one lump-sum bank transaction to be split across multiple invoices (via combination-sum suggestions) and multiple payments to settle one invoice.
* **Business Justification:** Common in B2B wholesale and AR cash application (`P00-002` §5.3, `PER-09`).
* **Priority:** **P1**
* **Dependencies:** `FR-FIN-03`, `FR-FIN-06`
* **User Role:** Bookkeeper, AR Manager
* **Acceptance Criteria:** Sum of split allocations cannot exceed payment amount; each invoice's remaining balance updates atomically; unapplied remainder stays tracked as `Unapplied Credit/Advance`.
* **Failure Conditions:** Over-allocation (>100% of payment amount) allowed; partial failure leaves mismatched balances.

### `FR-FIN-08` — Credit Notes
* **Description:** Ingest, classify, and link inbound or outbound Credit Notes to original invoices/POs, reducing net payable/receivable and preserving GST/tax adjustment audit trails.
* **Business Justification:** Fixes `F-018` and prevents overpaying suppliers after returns (`P00-002` §16.4).
* **Priority:** **P0** (Ingestion & linking) / **P1** (Automated tax adjustment reporting)
* **Dependencies:** `FR-DOC-03`, `FR-PRC-03`
* **User Role:** Bookkeeper, Accountant, Procurement
* **Acceptance Criteria:** Credit note links to 1+ original invoices; net payable recalculates automatically; unapplied credit notes surface as `Available Vendor Credit` before payout.
* **Failure Conditions:** Credit note applied twice; credit note amount exceeds original invoice without warning.

### `FR-FIN-09` — Debit Notes
* **Description:** Ingest, classify, and link Debit Notes (issued for short deliveries, price overcharges, or supplier post-billing adjustments) to original invoices/discrepancies.
* **Business Justification:** Completes the commercial adjustment loop for Indian B2B and wholesale workflows.
* **Priority:** **P1**
* **Dependencies:** `FR-DOC-03`, `FR-PRC-03`, `FR-INT-03`
* **User Role:** Bookkeeper, Procurement, Accountant
* **Acceptance Criteria:** Debit note links to original invoice/discrepancy, adjusts net payable, and closes `Awaiting Adjustment` discrepancy state upon confirmation.
* **Failure Conditions:** Debit note treated as a payable supplier bill (wrong sign/direction!).

---

## 6. F. Intelligence

### `FR-INT-01` — Entity Matching (Entity Resolution)
* **Description:** Resolve supplier and customer identities across unstructured names, abbreviations, Tax IDs, UPI VPAs, and truncated bank narrations to canonical Master Entities, learning confirmed aliases over time.
* **Business Justification:** Directly solves `RC-07` (`UN-04`), enabling automated matching across disconnected channels.
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-04`, `FR-PRC-01`
* **User Role:** System (automated), Bookkeeper (confirms medium/low confidence)
* **Acceptance Criteria:** Exact Tax ID match yields ≥95% confidence; fuzzy name + bank narration matches suggest top candidates; user confirmation saves alias to Entity Registry.
* **Failure Conditions:** Auto-merges two distinct entities with similar names (e.g., `"ABC Traders"` vs. `"ABC Transport"`) without Tax ID or human confirmation.

### `FR-INT-02` — Confidence Scoring
* **Description:** Compute and display transparent confidence scores (0–100%) for OCR fields, document classification, entity resolution, and N-way match links, driving confidence-based routing.
* **Business Justification:** Operationalizes the **Progressive Trust** model (`P00-003` §12, `T-02`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-04`, `FR-INT-01`
* **User Role:** System (computes), Bookkeeper / Accountant (inspects)
* **Acceptance Criteria:** Routing follows configurable thresholds (e.g., ≥95% auto-link, 60–94% suggest, <60% manual); UI shows *why* a score was assigned (e.g., `"Amount exact + Entity fuzzy"`).
* **Failure Conditions:** Low-confidence (<60%) match auto-reconciles silently.

### `FR-INT-03` — Discrepancy Detection
* **Description:** Automatically detect mismatches across linked documents: price variance, quantity variance, tax rate mismatch, internal arithmetic error, missing delivery proof, date sequence violation, and payment shortfall.
* **Business Justification:** Core value proposition (`C-06`, `UN-06`).
* **Priority:** **P0**
* **Dependencies:** `FR-PRC-05`, `FR-FIN-01`
* **User Role:** System (detects), Bookkeeper / Procurement / Owner (resolves)
* **Acceptance Criteria:** Every mismatch beyond configured tolerance generates a tracked Discrepancy Object (`DSC-xxxx`) with exact monetary/quantity variance.
* **Failure Conditions:** Tolerance ignored (trivial ₹0.01 rounding creates noise) OR material variance suppressed.

### `FR-INT-04` — Duplicate Detection (Cross-Document & Semantic)
* **Description:** Beyond file hashing (`FR-DOC-07`), run semantic duplicate checks across `(Entity + Amount + Date Window ±14 days + Invoice# similarity + Line-item overlap)` to catch cross-channel resends and revised bills.
* **Business Justification:** Stops `F-010` duplicate payments across email PDFs and WhatsApp photos (`UN-05`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-04`, `FR-INT-01`
* **User Role:** System (flags), Bookkeeper / Owner (confirms)
* **Acceptance Criteria:** Flags potential duplicate with side-by-side comparison; blocks `Ready to Pay` status until human confirms `Void Duplicate` or `Not a Duplicate`.
* **Failure Conditions:** Legitimate recurring monthly retainer (same supplier, same amount, *different month/invoice#*) permanently blocked without an easy `"Mark Recurring / Legitimate"` action.

### `FR-INT-05` — Exception Categorization
* **Description:** Categorize detected discrepancies by type (`Price`, `Quantity`, `Tax`, `Duplicate`, `Missing Evidence`, `Entity`, `Payment`), assign default severity (`Critical / High / Medium / Low`), and route to the appropriate role owner.
* **Business Justification:** Prevents exception queues from becoming unmanageable noise (`RC-03`).
* **Priority:** **P0**
* **Dependencies:** `FR-INT-03`, `FR-INT-04`
* **User Role:** System (categorizes), Finance Mgr / Bookkeeper (triages)
* **Acceptance Criteria:** Queue supports filtering/sorting by Severity, Category, Variance Amount, and Age; Price/Qty exceptions can auto-route to `Procurement` if role exists.
* **Failure Conditions:** Critical duplicate buried below low-severity date-sequence warnings.

### `FR-INT-06` — Human Review & Resolution Workflow
* **Description:** Provide a side-by-side investigation workspace with resolution actions (`Accept/Waive with Reason`, `Reject`, `Request Credit Note`, `Correct OCR`, `Generate Supplier Query Email`) and aging escalation timers.
* **Business Justification:** Breaks the "no-feedback" and "month-end deferral" loops (`P00-002` §14.2, `UN-07`).
* **Priority:** **P0**
* **Dependencies:** `FR-INT-05`, `FR-DOC-05`
* **User Role:** Bookkeeper, Procurement, Finance Mgr, Owner
* **Acceptance Criteria:** Every resolution requires a disposition code (and mandatory text reason for waivers/rejections); supplier query generates clean email/PDF without requiring supplier login.
* **Failure Conditions:** Discrepancy closed without logging user, timestamp, or reason.

---

## 7. G. Governance

### `FR-GOV-01` — Approval Workflows
* **Description:** Support configurable approval policies (`Full Review`, `Exception-Only`, `Amount-Threshold`, `Supplier-Based`) with maker-checker Segregation of Duties (SoD) and backup escalation.
* **Business Justification:** Satisfies progressive trust (`P00-003` §12.3) and enterprise-grade internal controls for `PER-03` / `PER-10`.
* **Priority:** **P0** (Basic threshold & SoD) / **P1** (Multi-stage custom rules)
* **Dependencies:** `FR-ORG-06`, `FR-INT-06`
* **User Role:** Owner, Finance Mgr, Org Admin
* **Acceptance Criteria:** When SoD is enabled, the creator/uploader cannot approve their own discrepancy/high-value item; approval state transitions are atomic and logged.
* **Failure Conditions:** Self-approval succeeds when SoD is enabled; approval deadlock when single approver is deactivated (must allow Admin reassignment).

### `FR-GOV-02` — Audit History
* **Description:** Maintain an append-only, tamper-evident chronological audit trail of every ingestion (with SHA-256), extraction version, entity merge, match decision, discrepancy resolution, approval, and admin action.
* **Business Justification:** Core "Financial Evidence" promise (`P00-001`, `UN-08`, `PER-03`, `ROLE-10`).
* **Priority:** **P0**
* **Dependencies:** `FR-DOC-06`, `FR-INT-06`, `FR-GOV-01`
* **User Role:** Auditor (Read-Only), Accountant, Finance Mgr, Owner, Org Admin
* **Acceptance Criteria:** Audit records cannot be edited or deleted even by Org Admin; timeline renders complete provenance for any Evidence Chain.
* **Failure Conditions:** Any `UPDATE`/`DELETE` path exists on audit-log records; missing timestamp or actor ID.

### `FR-GOV-03` — Permissions (Server-Side Enforcement & Masking)
* **Description:** Enforce role-based and entity/branch-scoped permissions across all APIs, UI views, search results, and exports, including data masking for `Receiver` (no prices/bank data) and read-only `Auditor` links.
* **Business Justification:** Protects confidential supplier rates and bank balances (`UN-13`, `P00-009` §6).
* **Priority:** **P0**
* **Dependencies:** `FR-ORG-06`
* **User Role:** Org Admin, System (enforces)
* **Acceptance Criteria:** Unauthorized API calls return `403 Forbidden`; search/export endpoints strip masked fields for restricted roles; time-bound auditor links auto-expire cleanly.
* **Failure Conditions:** Client-side-only hiding of fields while API returns full JSON payload.

### `FR-GOV-04` — Data Exports (Audit Packs, Accounting Sync & Offboarding)
* **Description:** Export (1) single/bulk Audit Evidence Packs (original PDFs/photos + audit timeline PDF in ZIP), (2) accounting-ready CSV/API payloads (Tally XML/Zoho/QBO/Xero), and (3) full tenant offboarding archive (`J-20`).
* **Business Justification:** Prevents vendor lock-in (`P00-004` §5.2), accelerates audits (`UN-15`), and enables accounting integration (`UN-09`).
* **Priority:** **P0** (CSV/PDF Audit Pack) / **P1** (Full Accounting API sync & bulk async offboarding ZIP)
* **Dependencies:** `FR-GOV-02`, `FR-DOC-06`
* **User Role:** Accountant/CA, Finance Mgr, Owner, Org Admin, Auditor
* **Acceptance Criteria:** Audit ZIP includes a SHA-256 manifest verifying original file integrity; large exports run asynchronously and notify upon completion.
* **Failure Conditions:** Export times out on >500 documents; exported pack omits correction/approval logs.

### `FR-GOV-05` — Reports & Dashboards
* **Description:** Provide live operational dashboards and exportable reports: `Reconciliation Health Rate`, `Exception Aging`, `PO Fulfillment & Financial Commitments`, `Bank Unmatched Items`, and `Tax-Verified Purchase Register` (filtering only reconciled invoices).
* **Business Justification:** Solves `RC-05` (commitment visibility) and `F-015` (prevents claiming tax credit on unverified invoices).
* **Priority:** **P0** (Core Recon & Exception Dashboard) / **P1** (Full Commitment & Tax-Verified Reports + Scheduled Digest)
* **Dependencies:** `FR-FIN-01`, `FR-INT-05`
* **User Role:** Owner, Finance Mgr, Accountant/CA, Bookkeeper, AR Manager
* **Acceptance Criteria:** Dashboard metrics update within seconds of match/approval changes; `Tax-Verified` filter strictly excludes `Discrepant`, `Unmatched`, and `Void` invoices.
* **Failure Conditions:** Report includes `Void/Duplicate` invoices in payable/tax totals.

---

## 8. Feature Catalogue

| Feature ID | Feature Name | Included Functional Requirements | Target Release |
|---|---|---|---|
| **FEAT-01** | **Tenant Onboarding, Multi-Entity & RBAC** | `FR-ORG-01` to `FR-ORG-06`, `FR-GOV-03` | **V1** (Multi-entity Practice Switcher P1) |
| **FEAT-02** | **Multi-Channel Intake & Immutable Vault** | `FR-DOC-01`, `FR-DOC-02`, `FR-DOC-05`, `FR-DOC-06`, `FR-DOC-08` | **V1** |
| **FEAT-03** | **AI Classification & Line-Item Extraction** | `FR-DOC-03`, `FR-DOC-04` | **V1** |
| **FEAT-04** | **Master Entity & Alias Resolution** | `FR-PRC-01`, `FR-INT-01` | **V1** |
| **FEAT-05** | **Cross-Channel Duplicate Shield** | `FR-DOC-07`, `FR-INT-04` | **V1** |
| **FEAT-06** | **2-Way / 3-Way Procurement & Delivery Verification** | `FR-PRC-02` to `FR-PRC-05`, `FR-DLV-01`, `FR-DLV-05` | **V1** |
| **FEAT-07** | **Partial Fulfillment & Returns/Credit Ledger** | `FR-DLV-02`, `FR-DLV-03`, `FR-DLV-04`, `FR-FIN-08`, `FR-FIN-09` | **V1** (Credit Note link) / **V1.5** (Full partials & returns) |
| **FEAT-08** | **Bank, UPI & Payment Reconciliation** | `FR-FIN-01` to `FR-FIN-07` | **V1** (AP + CSV Bank + UPI parser) / **V1.5** (AR + Multi-alloc + TDS) |
| **FEAT-09** | **Discrepancy Investigation & Progressive Approvals** | `FR-INT-02`, `FR-INT-03`, `FR-INT-05`, `FR-INT-06`, `FR-GOV-01` | **V1** |
| **FEAT-10** | **Audit Trail, Exports & Commitment Reports** | `FR-GOV-02`, `FR-GOV-04`, `FR-GOV-05` | **V1** (Core) / **V1.5** (Full Sync & Digest) |

---

## 9. Requirement Traceability Matrix

| Source Need / Root Cause | Journey(s) | Feature(s) | Functional Requirement IDs |
|---|---|---|---|
| **UN-01** / **RC-06** (Multi-channel intake) | `J-06`, `J-11`, `J-13` | `FEAT-02` | `FR-DOC-01`, `FR-DOC-02`, `FR-DLV-01`, `FR-FIN-03` |
| **UN-02** (Line-item OCR) | `J-08`, `J-09` | `FEAT-03` | `FR-DOC-04`, `FR-DOC-05` |
| **UN-03** (Auto-classification) | `J-07` | `FEAT-03` | `FR-DOC-03` |
| **UN-04** / **RC-07** (Entity resolution) | `J-04`, `J-05`, `J-14` | `FEAT-04` | `FR-PRC-01`, `FR-INT-01`, `FR-FIN-05` |
| **UN-05** / **F-010** (Duplicate prevention) | `J-06`, `J-08`, `J-15` | `FEAT-05` | `FR-DOC-07`, `FR-INT-04` |
| **UN-06** / **RC-01** (N-way verification) | `J-10`, `J-11`, `J-12`, `J-14` | `FEAT-06` | `FR-PRC-02` to `FR-PRC-05`, `FR-DLV-05`, `FR-FIN-01` |
| **UN-07** / **RC-03** (Discrepancy investigation) | `J-15`, `J-16`, `J-17` | `FEAT-09` | `FR-INT-02`, `FR-INT-03`, `FR-INT-05`, `FR-INT-06`, `FR-GOV-01` |
| **UN-08** / **RC-04** (Immutable evidence & versions) | `J-09`, `J-19` | `FEAT-02`, `FEAT-10` | `FR-DOC-06`, `FR-GOV-02` |
| **UN-09** (Accounting sync & exports) | `J-02`, `J-18`, `J-20` | `FEAT-10` | `FR-GOV-04` |
| **UN-10** (Partials, advances, TDS, credits) | `J-11`, `J-14` | `FEAT-07`, `FEAT-08` | `FR-DLV-03`, `FR-DLV-04`, `FR-FIN-06`, `FR-FIN-08`, `FR-FIN-09` |
| **UN-11** / **RC-02** (Bank & AR matching) | `J-13`, `J-14` | `FEAT-08` | `FR-FIN-02`, `FR-FIN-04`, `FR-FIN-05`, `FR-FIN-07` |
| **UN-12** (Multi-entity CA workspace) | `J-01`, `J-03` | `FEAT-01` | `FR-ORG-03` |
| **UN-13** (RBAC & Blind Receiving) | `J-03`, `J-12` | `FEAT-01`, `FEAT-06` | `FR-ORG-04` to `FR-ORG-06`, `FR-PRC-04`, `FR-GOV-03` |
| **UN-14** (Zero-account supplier queries) | `J-16` | `FEAT-09` | `FR-INT-06` |
| **UN-15** / **RC-05** (Audit packs & commitment reports) | `J-18`, `J-19`, `J-20` | `FEAT-10` | `FR-GOV-02`, `FR-GOV-04`, `FR-GOV-05` |

---

## 10. Business Rules Register

| Rule ID | Rule Name | Rule Specification | Related FRs |
|---|---|---|---|
| **BR-01** | **Original File Immutability** | Raw uploaded binaries (PDF/images/CSVs) must never be modified or overwritten; corrections create append-only metadata versions (`v1, v2...`). | `FR-DOC-01`, `FR-DOC-06` |
| **BR-02** | **Audit Log Append-Only** | Audit trail entries cannot be edited or deleted by any user role, including Organization Admin and Owner. | `FR-GOV-02` |
| **BR-03** | **Exact Hash Deduplication** | Any upload matching an existing active document's SHA-256 hash within the same entity is blocked from re-processing. | `FR-DOC-07` |
| **BR-04** | **Zero Quantity Overbill Tolerance** | `Invoiced Qty > Accepted Delivered Qty` (or `Ordered Qty`) always triggers a Discrepancy (`DSC-02`) unless explicitly waived. | `FR-DLV-05`, `FR-INT-03` |
| **BR-05** | **Configurable Monetary Tolerance** | Total/tax rounding differences within configured tolerance (default ±₹1 / ±$0.05) auto-adjust as `Rounding`; variances above tolerance trigger Discrepancy. | `FR-ORG-02`, `FR-INT-03` |
| **BR-06** | **Confidence Threshold Gate** | Automated matching (`Reconciled` / `Ready to Pay`) is permitted only when extraction, entity, and match confidence all meet ≥95% (or user-configured threshold) and zero discrepancies exist. | `FR-INT-02` |
| **BR-07** | **Segregation of Duties (SoD)** | When SoD is enabled, the user who ingested or manually edited an invoice cannot approve a discrepancy waiver or high-value authorization on that same invoice. | `FR-ORG-06`, `FR-GOV-01` |
| **BR-08** | **PO Closure Condition** | A Purchase Order cannot auto-close while `Accepted Delivered Qty < Ordered Qty` or `Net Invoiced != Net Settled`. | `FR-PRC-02`, `FR-DLV-03` |
| **BR-09** | **Net Payable Formula** | `Net Payable = Invoice Grand Total − Linked Credit Notes − Applicable TDS/Withholding − Early-Pay Discounts − Applied Advances − Prior Partial Payments`. | `FR-PRC-03`, `FR-FIN-06`, `FR-FIN-08` |
| **BR-10** | **Debit Note Sign Rule** | Supplier-issued/buyer-issued Debit Notes must never be added to `AP Amount Owed` as a vendor bill; they adjust the linked transaction's net balance per direction. | `FR-FIN-09` |
| **BR-11** | **Bank Balance Continuity** | Imported PDF/CSV bank statements with running balances must verify `Row[i-1].Balance + Credit - Debit == Row[i].Balance`; breaks flag potential missing/misread rows. | `FR-FIN-04` |
| **BR-12** | **Tax-Verified Report Exclusion** | `Tax-Verified Purchase Register` exports must exclude `Void`, `Duplicate`, and unresolved `Discrepant` invoices to protect Input Tax Credit compliance. | `FR-GOV-05` |
| **BR-13** | **Blind-Receiving Masking** | Users with the `Receiver` role must never receive unit prices, invoice totals, or bank balances in UI payloads or API responses. | `FR-PRC-04`, `FR-GOV-03` |
| **BR-14** | **No Unsupervised External Access** | InvoiceTruth must never store bank credentials or scrape private messaging/email accounts; all ingestion is strictly user-initiated or OAuth-authorized. | `FR-DOC-01`, `FR-FIN-03` |

---

*End of Document P00-012*

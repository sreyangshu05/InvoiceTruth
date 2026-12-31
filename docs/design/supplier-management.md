# InvoiceTruth Supplier Management Screens

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-023 - Supplier & Customer Management Interface  
**Status:** Proposed screen specification; API contracts and RBAC policy remain authoritative  
**Date:** 2026-12-01  
**Release Scope:** **V1 Active** (Purchasing module)  

---

## 1. Scope, Access & Organizational Context Model

Supplier Management is a core **V1** capability (`FR-PRC-01`, `FR-INT-01`, `SUP-01`, `SUP-02`) located under **Purchasing > Suppliers** in the tenant workspace shell (`/t/:tenantSlug/suppliers*`).

- **Organizational Context Preservation:** All supplier screens operate inside the active `Organization` (`:tenantSlug`) and optional `BusinessEntity` (branch) filter. Breadcrumbs, page headers, and outbound links to Purchase Orders, Invoices, Documents, Payments, and Audit History retain `[Organization] > Purchasing > Suppliers > [Supplier Name]` context (using `returnTo` query parameters or contextual return links) so users never lose track of organizational or partner scope.
- **Role & Field Masking (`BR-13` / `authorization-matrix.md`):**
  - **Authorized (`Owner`, `Finance Manager`, `Bookkeeper`, `Accountant/CA`):** View full profile, tax identifiers (with audited reveal if masked), financial outstanding balances, invoices, and payment history (`partner.read` + `financial.read`).
  - **Scoped (`Procurement`):** View/edit supplier contact, business identifiers, addresses, aliases, POs, and delivery records (`partner.read` / `procurement.manage`). Invoice totals, supplier bank account hints, and payment/bank history are **omitted server-side** unless `financial.read` is explicitly granted.
  - **Restricted (`Receiver`, unauthorized `Org Admin`):** No default access to Supplier Directory or financial records (`403` / omitted from sidebar).
  - **Read-Only (`Auditor`):** View only explicitly shared supplier records/evidence within a time-bound audit grant; zero create/edit/merge affordances.
- **API Backing:** Backed by `/organizations/{organizationId}/suppliers` (`GET`, `POST`), `/organizations/{organizationId}/suppliers/{supplierId}` (`GET`, `PATCH` with `If-Match`), and related procurement/payment/document endpoints defined in [API Endpoint Catalogue](../architecture/api-endpoint-catalogue.md).

---

## 2. Screen Inventory (Supplier Domain)

| Screen ID | Screen Name | Route / Placement | Template / Components | Primary Capabilities |
|---|---|---|---|---|
| **SUP-01** | **Supplier List** | `/t/:tenantSlug/suppliers` | `T-List` + `BP-06` (dup alert) | Search, filter, inspect open items/balances, launch create or merge review |
| **SUP-02** | **Supplier Profile** *(Summary Tab)* | `/t/:tenantSlug/suppliers/:supplierId` | `T-Record` + `BP-01..BP-08` | Inspect canonical identity, aliases, contacts, addresses, tax IDs, balance summary, duplicate banner |
| **SUP-03** | **Supplier Creation** | `/t/:tenantSlug/suppliers/new` *(or medium/large drawer/modal for quick add)* | `T-Form` + `BP-03..BP-06` | Create canonical `Party` + `supplier` role with live duplicate/Tax-ID warning |
| **SUP-04** | **Supplier Editing** | `/t/:tenantSlug/suppliers/:supplierId/edit` *(or section edit mode)* | `T-Form` + `BP-02..BP-06` | Edit permitted fields with `If-Match` concurrency protection & audited change log |
| **SUP-05** | **Supplier Document History** | `/t/:tenantSlug/suppliers/:supplierId?tab=documents` | `BP-01` + `BP-09` | Inspect all immutable uploaded files (invoices, POs, challans, credit notes, statements) |
| **SUP-06** | **Supplier Invoice History** | `/t/:tenantSlug/suppliers/:supplierId?tab=invoices` | `BP-01` + `BP-08` + `BP-10` | Inspect purchase invoices, credit/debit notes, reconciliation status & adjustments |
| **SUP-07** | **Supplier Payment History** | `/t/:tenantSlug/suppliers/:supplierId?tab=payments` | `BP-01` + `BP-08` + `BP-10` | Inspect recorded payments, allocations, unapplied credits, bank links & statements |
| **SUP-08** | **Supplier Merge Review** | `/t/:tenantSlug/suppliers/merge?source=...&target=...` *(or 800px workspace)* | `BP-07` | Side-by-side duplicate resolution, survivorship selection, impact count & audited merge |

---

## 3. Detailed Screen Specifications

### 3.1 SUP-01 — Supplier List (`/t/:tenantSlug/suppliers`)

- **Objective:** Enable bookkeepers, procurement staff, and owners to locate any canonical supplier (including by alias or Tax ID), spot duplicate candidates, and inspect scoped payables/open activity.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| APP HEADER: [Org: Sharma Traders Pvt Ltd v] [Entity: All Branches v] [Search]    |
+--------------------+-------------------------------------------------------------+
| SIDEBAR            | Purchasing > Suppliers                                      |
|                    | Suppliers                        [Import CSV] [+ Add supplier]|
| - Dashboard        +-------------------------------------------------------------+
| - Documents        | [!] 2 possible duplicate supplier pairs detected  [Review]  |
| - Purchasing       +-------------------------------------------------------------+
|   > Suppliers      | [Search name, alias, tax ID, code...] [Status v] [Dup v]    |
|   - Purchase Orders+-------------------------------------------------------------+
|   - Invoices       | Supplier / Aliases | Tax ID* | Open POs | Net Due* | State  |
| - Deliveries       |--------------------+---------+----------+----------+--------|
| - Payments         | Sharma & Sons Pvt  | 27AAA.. | 2        | ₹1,18,000| Active |
| - Reconciliation   |  Aliases: S&S, SHAR| Format  |          |          | [Open] |
| - Exceptions       |--------------------+---------+----------+----------+--------|
| - Reports & Audit  | CleanCo Supplies   | —       | 1        | ₹5,936   | Active |
| - Settings         |  [!] Possible dup  |         |          |          | [Review|
+--------------------+-------------------------------------------------------------+
* Columns marked with asterisk omitted server-side when user lacks financial.read.
```

- **Columns & Data Rules:**
  - **Supplier & Aliases:** Canonical display name, legal name (if distinct), internal partner code, and up to 2–3 alias chips (`+N more`).
  - **Tax Identifier (`*`):** Primary jurisdiction Tax ID (masked per policy) + format status label (`Format valid` / `Not provided`).
  - **Open Items:** Count of open Purchase Orders (`PUR`) and open Discrepancies (`EXC`).
  - **Net Outstanding Payable (`*`):** Exact decimal with currency code (omitted if `financial.read` is absent; never shown as `₹0.00`).
  - **Status:** `Active`, `Inactive`, `Archived`, or `Duplicate Flagged`.
- **Actions:** Search (debounced server query across display name, legal name, normalized aliases, Tax ID, code); filter by Status, Has Open Discrepancy, or Has Duplicate Candidate; open `SUP-02`; create `SUP-03`; open `SUP-08` Merge Review.
- **States:**
  - *Loading:* 6-row table skeleton preserving column widths.
  - *Empty (First Run):* Explains suppliers can be added manually, imported via CSV (`ONB-SUPPLIERS`), or created during invoice review; provides `[+ Add supplier]` and `[Import CSV]` if authorized.
  - *No Search Results:* Shows query string + `"Clear filters"` + authorized `[+ Add supplier matching "..."]`.
  - *Error:* Inline retry banner preserving current search/filter query params.
- **Responsive (`≤ 480px`):** Each row renders as a stacked card showing Display Name, Primary Alias/Tax ID, Open Items, Net Payable (if authorized), Status badge, and `[Open]` button (`≥ 44px` target).

---

### 3.2 SUP-02 — Supplier Profile (`/t/:tenantSlug/suppliers/:supplierId`)

- **Objective:** Provide a single, authoritative workspace to inspect a supplier's identity, relationships, compliance identifiers, balances, and all related purchasing/financial records without losing organizational context.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders Pvt Ltd] > Purchasing > Suppliers > Sharma & Sons Pvt. Ltd. |
| Sharma & Sons Pvt. Ltd.  [Active]  Code: SUP-0042      [Upload Doc] [Edit*] [...] |
| Legal: Sharma & Sons Private Limited                                             |
+----------------------------------------------------------------------------------+
| [!] Possible duplicate: "S&S Electricals" shares email domain & bank hint [Review]|
+----------------------------------------------------------------------------------+
| FINANCIAL SUMMARY (As of 2026-12-01 13:30 IST • Authoritative)*                  |
| Total Billed: ₹4,85,000 | Paid Evidence: ₹3,67,000 | Credits: ₹0 | Due: ₹1,18,000|
+----------------------------------------------------------------------------------+
| Tabs: [Profile & Identity] [Documents (14)] [Invoices (6)] [Payments (5)] [POs]  |
+----------------------------------------------------------------------------------+
| LEFT COLUMN (Identity & Tax)         | RIGHT COLUMN (Contacts & Addresses)       |
| - Business Identifiers (BP-02)       | - Contacts (BP-04)                        |
|   Aliases: [Sharma and Sons] [S&S]   |   * Ramesh Sharma (Billing) [Primary]     |
|   Bank Hint*: HDFC ••••4821          |     billing@sharmasons.example            |
|   Payment Terms: Net 30 | TDS: 2%    |     +91-98200-00000                       |
| - Tax Identifiers (BP-03)            | - Addresses (BP-05)                       |
|   GSTIN: 27AAACS1234A1Z5 [Format OK] |   [Registered] Andheri East, Mumbai, MH   |
|   PAN: AAACS1234A                    |   [Dispatch] Bhiwandi Warehouse, MH       |
+----------------------------------------------------------------------------------+
| RECENT AUDIT ACTIVITY: Alias "SHARMASNS" confirmed by Meera Joshi (2026-11-28)   |
+----------------------------------------------------------------------------------+
```

- **Key Profile Sections (Profile & Identity Tab):**
  1. **Context Header (`BP-01`):** Breadcrumb with Org + Entity scope, Display/Legal names, status badge, quick actions (`Upload Document for Supplier`, `Edit` [`SUP-04`], `Deactivate/Archive`, `Merge with Another Supplier` [`SUP-08`]).
  2. **Duplicate Alert (`BP-06`):** Shown at top whenever candidate matches exist in the tenant (`exact_tax_id`, `normalized_name`, `shared_bank_hint`, or `shared_email_domain`).
  3. **Financial Summary Strip (`BP-08`, `financial.read` gated):** Displays Total Invoiced (`PurchaseInvoice`), Adjustments/Credit Notes (`InvoiceAdjustment`), Payment Evidence Recorded (`Payment`), Unapplied Supplier Credits, Net Amount Due, and Open Discrepancy count — each with exact currency and `asOf` freshness.
  4. **Business Identifiers & Entity Resolution (`BP-02`):** Internal code, registration numbers, learned aliases (tag badges showing `Manual`, `OCR-confirmed`, or `Bank narration` origin), default payment terms, default TDS/withholding rule (if applicable to jurisdiction), and masked bank account hints (`financial.read` gated).
  5. **Tax Identifiers (`BP-03`):** Multiple tax IDs supported (e.g., multi-state GSTINs, PAN, VAT, EIN) with explicit `"Format valid"` (not government-verified) indicator and audited reveal control.
  6. **Contacts (`BP-04`) & Addresses (`BP-05`):** Primary/secondary contacts and categorized addresses (`Registered`, `Billing`, `Dispatch`).
  7. **Partner Audit Snippet:** Recent identity/alias/edit events linking to full Audit History (`RPT-02` filtered by `partyId`).
- **States:** Loading; Merged (banner `"This supplier was merged into [Target Name] on [Date]"` with 1-click link); Not Found / Unauthorized (`404/403` without leaking cross-tenant existence).

---

### 3.3 SUP-03 — Supplier Creation (`/t/:tenantSlug/suppliers/new`)

- **Objective:** Create a clean canonical `Party` + `supplier` `BusinessPartnerRole` without accidentally creating duplicates.
- **Form Structure (`T-Form`, single-column / grouped sections):**
  1. **Core Identity:** Display Name *(required)*, Legal Name *(optional if same)*, Internal Partner Code *(optional)*, Initial Aliases *(comma/chip input)*.
  2. **Tax Identifiers (Jurisdiction-aware, optional):** Jurisdiction, Identifier Type (`GSTIN`, `PAN`, `VAT`, `EIN`), Value (inline format check + live **exact-match duplicate block** if Tax ID already exists in tenant).
  3. **Live Duplicate Check (`BP-06`):** As the user types Name, Tax ID, or Primary Email, debounced `GET /suppliers?duplicateCheck=...` surfaces existing tenant candidates inline (*"Possible match: Sharma & Sons Pvt. Ltd. — Open existing or Continue creating new"*).
  4. **Primary Contact (Optional):** Contact Name, Role/Title, Email, Phone.
  5. **Primary Address (Optional):** Address Kind, Country, Line 1/2, City, State/Province, Postal Code.
  6. **Commercial Defaults (Capability-gated):** Payment Terms (`Net 15/30/45/60`), Default Matching Mode Override (`Inherit Org Preset` / `2-Way` / `3-Way`), Optional TDS/Withholding Rate, Optional Bank Hint (last 4 digits / IFSC — never used as payment execution rail).
- **Actions:** `[Create supplier]` (idempotent submit lock), `[Cancel]` (warns if dirty).
- **Failure & Recovery:** Exact Tax ID collision blocks duplicate creation and offers *"Open existing supplier"* or *"Add alias to existing supplier"*. Network/unknown outcome queries recent creation before retrying.

---

### 3.4 SUP-04 — Supplier Editing (`/t/:tenantSlug/suppliers/:supplierId/edit`)

- **Objective:** Update supplier profile details safely with optimistic concurrency (`If-Match`) and full audit attribution.
- **Concurrency & Data Rules:**
  - Sends `PATCH /organizations/{organizationId}/suppliers/{supplierId}` with `If-Match` ETag header.
  - **Stale Version Conflict (`412`):** Displays side-by-side comparison of `"Your unsaved edits"` vs. `"Latest saved server values"` so no update is silently lost.
  - **Consequential Field Audit:** Changes to Legal Name, Tax Identifiers, Bank Hints, or Status require optional/mandatory reason note (per policy) and write an `AuditEvent` (`before` → `after`).
  - **Historical Integrity:** Editing a display name or payment terms **never** retroactively alters locked historical invoices or settled payments.
  - **Live Duplicate Warning (`BP-06`):** Editing Tax ID or Display Name re-runs duplicate detection; offers direct jump to `SUP-08` Merge Review if a conflict is discovered.

---

### 3.5 SUP-05 — Supplier Document History (`/t/:tenantSlug/suppliers/:supplierId?tab=documents`)

- **Objective:** Inspect every immutable uploaded source file (`Document` / `DocumentVersion`) tied to this supplier across channels.
- **Layout & Components:** Uses `BP-01` header + `BP-09` `PartnerDocumentHistoryPanel`.
- **Table / Card Columns:**
  - Document Name / File (`INV-301.pdf`, `challan_20nov.jpg`)
  - Document Type Badge (`Supplier Invoice`, `Purchase Order`, `Delivery Challan`, `Credit Note`, `Debit Note`, `Supplier Statement`, `Payment Receipt`)
  - Source Channel (`Email Forward`, `Web Upload`, `Mobile Camera`, `CSV Import`)
  - Upload Date & Uploader
  - Version & Integrity (`v2`, `SHA-256: 9f4a…`)
  - Extraction / Processing Status (`Verified`, `Pending review`, `Failed` — per [Status Colour Map](./status-colour-map.md))
  - Linked Business Record (`PO-445`, `INV-301`, or `Unlinked`)
  - Action: `[Preview Source]` (opens `Document Viewer` drawer/route without leaving supplier context).
- **Filters:** Document Type, Date Range (`BP` / `DateRange`), Channel, Processing State, Unlinked Only.
- **Action:** `[+ Upload Document for Supplier]` pre-tags the uploaded file with `supplierRoleId` while keeping full upload validation (`FR-DOC-02`).

---

### 3.6 SUP-06 — Supplier Invoice History (`/t/:tenantSlug/suppliers/:supplierId?tab=invoices`)

- **Objective:** Inspect all normalized AP billing documents (`PurchaseInvoice` with `document_kind` = Invoice, Credit Note, Debit Note) for this supplier, including line-item discrepancies, adjustments, and net balances.
- **Access:** Requires `financial.read` (tab hidden or redacted summary for roles without financial read access).
- **Summary Header (`BP-08`):** Scoped totals for filtered period (Gross Billed, Credit/Debit Adjustments, Allocated Payments, Net Outstanding).
- **Table Columns (`BP-10`):**
  - Supplier Doc # & Internal Ref (`INV-301` / `IT-INV-0089`)
  - Kind (`Invoice`, `Credit Note`, `Debit Note`)
  - Invoice Date & Due Date (highlights overdue textually, e.g., `"12 days overdue"`, not red text alone)
  - Currency & Gross Amount (exact decimal)
  - Adjustments / Paid (`-₹15,000 CN`, `₹50,000 Paid`)
  - **Net Amount Due** (exact decimal)
  - **Distinct Status Axes (`financial-data-components.md` §7):**
    - Match/Verification Axis (`3-Way Verified`, `Price Variance`, `Missing Delivery`, `Unmatched`)
    - Approval Axis (`Pending`, `Approved`, `Rejected`)
    - Settlement Axis (`Unpaid`, `Partially Paid`, `Payment Evidence Recorded`, `Settled`)
  - Action: `[Open Invoice]` (opens `/t/:tenantSlug/invoices/:invoiceId?returnTo=supplier/:id`) or `[Investigate Discrepancy]`.
- **Filters:** Kind, Date Range, Verification State, Overdue Only, Has Open Discrepancy.

---

### 3.7 SUP-07 — Supplier Payment History (`/t/:tenantSlug/suppliers/:supplierId?tab=payments`)

- **Objective:** Inspect all recorded outbound payments, refunds, bank statement matches, payment allocations, and imported supplier statements (`SupplierStatement`) for this supplier.
- **Access:** Strictly requires `financial.read`.
- **Sub-Views / Toggle within Tab:**
  1. **Recorded Payments & Allocations:**
     - Columns: Payment Date, Source Ref / UTR (`NEFT-20261128`), Kind (`Outbound Payment`, `Advance`, `Refund`), Mode (`Bank CSV`, `Manual Entry`, `UPI`), Amount & Currency, **Allocated Invoices** (expandable chips: `INV-301: ₹1,18,000`), **Unapplied Credit** (`₹0.00` or remaining advance), Bank Confirmation Status (`Bank Row Linked` vs. `No Bank Row`), Action (`[Open Payment]` / `[Allocate]`).
  2. **Supplier Statements (`SupplierStatement`):**
     - Lists imported supplier statements (`periodStart – periodEnd`, opening/closing balance, validation state `Balanced` vs. `Balance Break — Needs Review`, `[Open Statement Lines]`).
- **Guardrail:** Explicitly labels payment records as *"Imported/Recorded Payment Evidence"* — never implies InvoiceTruth initiated or executed the bank transfer (`status-colour-map.md` §2).

---

### 3.8 SUP-08 — Supplier Merge Review (`/t/:tenantSlug/suppliers/merge`)

- **Objective:** Resolve duplicate supplier records (`F-021`, `RC-07`) cleanly without breaking historical POs, invoices, allocations, or audit provenance.
- **Workflow (`BP-07`):**
  1. **Comparison Panel:** Shows Candidate A vs. Candidate B side-by-side (`Display Name`, `Legal Name`, `Tax IDs`, `Contacts`, `Addresses`, `Aliases`, `Bank Hints`).
  2. **Survivorship Selection:** User designates which record is the **Surviving Canonical Supplier**; the other becomes `Merged / Archived` and its name/identifiers automatically become searchable **Aliases** on the survivor.
  3. **Field Conflict Table:** Any differing values require explicit user choice; unchosen contacts/addresses can be **appended** rather than discarded.
  4. **Financial & Evidence Impact Banner:** *"Merging [Source] into [Target] will reassign: 3 Purchase Orders, 7 Invoices, 4 Payments, 12 Documents, and 1 Open Discrepancy."*
  5. **Confirmation & Safety:** Requires `partner.manage` (and elevated approval if policy requires when active balances exist), mandatory text reason, and `If-Match` concurrency check on both records.
- **Post-Merge Behavior:** Navigating to the old `:supplierId` renders a clear banner (*"Merged into Sharma & Sons Pvt. Ltd."*) with a redirect link, ensuring old bookmarks or audit logs never break.

---

## 4. Acceptance Criteria Verification (Supplier Management)

1. Users can search, create, edit, and view suppliers with full contact details, business identifiers, aliases, addresses, and tax identifiers.
2. Users can seamlessly inspect a supplier's **Document History**, **Invoice History**, and **Payment History** via persistent tabs inside `SUP-02` and drill into any linked PO/invoice/payment/document **while preserving `[Organization] > Purchasing > Suppliers > [Supplier]` context**.
3. Duplicate warnings trigger on creation, editing, and list/profile inspection; merge-review requires explicit human survivorship selection, impact review, concurrency check, and immutable audit logging — never silent fuzzy auto-merge.
4. Restricted roles (`Receiver`, `Procurement` without `financial.read`) never receive sensitive bank hints, invoice totals, or payment history in API responses or rendered UI.

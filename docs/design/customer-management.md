# InvoiceTruth Customer Management Screens

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-023 - Supplier & Customer Management Interface  
**Status:** Proposed **V1.5 (AR/O2C)** screen specification; **hidden and gated in V1**  
**Date:** 2026-12-01  
**Release Scope:** **V1.5 AR/O2C Release** (Unavailable in V1; see Release Gate in §1)  

---

## 1. Release Gate, V1 Availability & Organizational Context

Consistent with [Screen Inventory](./screen-inventory.md), [Screen Role Matrix](./screen-role-matrix.md), [Route Hierarchy](./route-hierarchy.md), and [Organization Management Screens](./organization-management-screens.md) (`ONB-CUSTOMERS`):

- **V1 Availability Guardrail:** Customer Management (`CUS-01`–`CUS-06`) is **disabled and omitted from V1 navigation** (`/t/:tenantSlug/customers*` is not active in V1). Direct requests to `/customers*` when AR/O2C is disabled render a safe feature-unavailable state without exposing tenant customer data or dangling empty workflows.
- **Activation Gate for V1.5:** Customer screens become visible only when (1) Product approves AR/O2C (`FR-FIN-02`, `FR-DLV-02`), (2) tenant feature flag/entitlement enables AR, and (3) the actor holds server-authorized `customer.read` / `customer.manage` + `financial.read` capabilities within the active `Organization` and `BusinessEntity`.
- **Canonical `Party` Reuse & Organizational Context:** Customers share the underlying `Party` model (`BusinessPartnerRole.role_kind = 'customer'`) via [Business Partner Components](./business-partner-components.md). If an organization trades with a business as both a supplier and a customer, `CUS-02` displays `BP-11` (`DualRoleCrossLinkChip`) linking to the supplier profile while keeping **AR Receivables** strictly separate from **AP Payables** and preserving `[Organization] > Receivables > Customers > [Customer Name]` breadcrumbs.

---

## 2. Screen Inventory (Customer Domain — V1.5)

| Screen ID | Screen Name | Candidate Route (V1.5) | Template / Components | Primary Capabilities |
|---|---|---|---|---|
| **CUS-01** | **Customer List** | `/t/:tenantSlug/customers` | `T-List` + `BP-06` | Search, filter, inspect AR outstanding/overdue balances, detect duplicates |
| **CUS-02** | **Customer Profile** *(Summary Tab)* | `/t/:tenantSlug/customers/:customerId` | `T-Record` + `BP-01..BP-08`, `BP-11` | Inspect identity, contacts, addresses, tax IDs, receivable balance summary, dual-role link |
| **CUS-03** | **Customer Creation** | `/t/:tenantSlug/customers/new` | `T-Form` + `BP-03..BP-06` | Create `Party` + `customer` role (or attach `customer` role to existing `Party`) |
| **CUS-04** | **Customer Editing** | `/t/:tenantSlug/customers/:customerId/edit` | `T-Form` + `BP-02..BP-06` | Edit permitted customer profile fields with `If-Match` concurrency & audit log |
| **CUS-05** | **Customer Receivables History** | `/t/:tenantSlug/customers/:customerId?tab=receivables` | `BP-01` + `BP-08` + `BP-10` | Inspect outbound invoices, credit notes, incoming payments/PODs, unapplied cash & aging |
| **CUS-06** | **Customer Merge Review** | `/t/:tenantSlug/customers/merge?source=...&target=...` | `BP-07` | Side-by-side duplicate resolution, AR impact preview & audited merge |

*(Additional `Documents` tab on `CUS-02` uses `BP-09` `PartnerDocumentHistoryPanel` to inspect customer POs, outbound invoices, signed PODs, credit notes, and remittance advices).*

---

## 3. Detailed Screen Specifications (V1.5)

### 3.1 CUS-01 — Customer List (`/t/:tenantSlug/customers`)

- **Objective:** Give AR Managers, Bookkeepers, Accountants, and Owners a searchable directory of customers with scoped receivable balances, overdue exposure, and duplicate warnings.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| APP HEADER: [Org: Sharma Traders Pvt Ltd v] [Entity: All Branches v] [Search]    |
+--------------------+-------------------------------------------------------------+
| SIDEBAR (V1.5)     | Receivables > Customers                                     |
| - Dashboard        | Customers                        [Import CSV] [+ Add customer]|
| - Documents        +-------------------------------------------------------------+
| - Purchasing       | [!] 1 possible duplicate customer pair detected   [Review]  |
| - Receivables      +-------------------------------------------------------------+
|   > Customers      | [Search name, alias, tax ID, code...] [Aging v] [Status v]  |
|   - Sales Invoices |-------------------------------------------------------------+
|   - Cash App       | Customer / Aliases | Tax ID* | Open Inv | Receivable* | State|
| - Payments         |--------------------+---------+----------+-------------+-----|
| - Reconciliation   | R.K. Trading Co.   | 27BBB.. | 3        | ₹1,42,000   |Active|
| - Exceptions       |  Aliases: RKTRADING| Format  | (1 over) |             |[Open|
| - Reports & Audit  |--------------------+---------+----------+-------------+-----|
| - Settings         | Acme Retail Ltd    | —       | 1        | ₹28,500     |Active|
+--------------------+-------------------------------------------------------------+
* Financial & sensitive tax columns omitted server-side without financial.read / customer.sensitive.read.
```

- **Columns & Rules:**
  - **Customer & Aliases:** Display Name, Legal Name (if distinct), internal customer code, and learned bank-narration aliases (`"RKTRADING"`, `"R K TRAD"`).
  - **Tax Identifier (`*`):** Masked per policy (`BP-03`), showing `"Format valid"` / `"Not provided"`.
  - **Open Invoices & Aging Indicator:** Count of open outbound invoices and overdue count (`"1 overdue"` in text, never color alone).
  - **Net Receivable Balance (`*`):** Exact decimal + currency (e.g., `₹1,42,000.00`) plus unapplied customer credit/advance indicator if non-zero.
  - **Status:** `Active`, `Inactive`, `Credit Hold` (informational policy flag only), `Archived`, or `Duplicate Flagged`.
- **States:** Feature-disabled in V1 (`"Customer & Receivables management is unavailable in this release"`); Loading skeleton; Empty authorized onboarding prompt; No results preserving query; Error with retry.
- **Responsive (`≤ 480px`):** Stacked cards showing Display Name, Aliases, Open/Overdue badge, Receivable Total (if authorized), and `[Open]` trigger.

---

### 3.2 CUS-02 — Customer Profile (`/t/:tenantSlug/customers/:customerId`)

- **Objective:** Provide complete visibility into a customer's canonical identity, business/tax identifiers, contacts, delivery/billing addresses, dual-role relationship (if also a supplier), receivable balance, and linked documents/transactions within the active organization.
- **Wireframe Layout:**

```text
+----------------------------------------------------------------------------------+
| [Org: Sharma Traders Pvt Ltd] > Receivables > Customers > R.K. Trading Co.       |
| R.K. Trading Co.  [Active]  Code: CUS-0118          [Upload Evidence] [Edit*]    |
| Legal: R.K. Trading Company LLP   |  [Also active as Supplier -> View AP Profile]|
+----------------------------------------------------------------------------------+
| [!] Possible duplicate: "Ravi Kumar Traders" shares GSTIN prefix & phone [Review]|
+----------------------------------------------------------------------------------+
| RECEIVABLES SUMMARY (As of 2026-12-01 13:30 IST • Authoritative)*                |
| Billed: ₹6,20,000 | Collected: ₹4,78,000 | Unapplied Cash: ₹12,000 | Due: ₹1,42k |
| Overdue (>30d): ₹45,000 | Open AR Discrepancies / Short-Pays: 1                  |
+----------------------------------------------------------------------------------+
| Tabs: [Profile & Identity] [Receivables History (9)] [Documents (16)] [Audit]    |
+----------------------------------------------------------------------------------+
| LEFT COLUMN (Identity & Tax)         | RIGHT COLUMN (Contacts & Addresses)       |
| - Business Identifiers (BP-02)       | - Contacts (BP-04)                        |
|   Aliases: [Ravi Traders] [RKTRADING]|   * Ravi Kumar (AP Contact) [Primary]     |
|   Credit Terms: Net 30               |     accounts@rktrading.example            |
|   Expected TDS Deduction: 0% / None  |     +91-98111-00000                       |
| - Tax Identifiers (BP-03)            | - Addresses (BP-05)                       |
|   GSTIN: 27BBBCR5678B1Z2 [Format OK] |   [Billing] Nariman Point, Mumbai, MH     |
|                                      |   [Delivery] Pune Distribution Hub, MH    |
+----------------------------------------------------------------------------------+
```

- **Key Sections (Profile & Identity Tab):**
  1. **Context Header (`BP-01` + `BP-11`):** Preserves `[Organization] > Receivables > Customers > [Customer]` breadcrumb and branch scope; shows `DualRoleCrossLinkChip` (`BP-11`) if the `Party` also has a `supplier` role (clicking switches context cleanly to `SUP-02` with clear role indicator).
  2. **Duplicate Banner (`BP-06`):** Alerts when another customer (or unlinked `Party`) shares Tax ID, normalized name, domain, or bank-narration tokens.
  3. **Receivables Summary Bar (`BP-08`, `financial.read` gated):** Total Outbound Billed, Collected/Settled Evidence, Credit Notes Issued, **Unapplied Customer Cash** (lump-sum wires/advances awaiting allocation), **Net Receivable Due**, and **Overdue Exposure** — with `asOf` timestamp and explicit separation of `Payment Evidence Recorded` vs. `Settled`.
  4. **Business Identifiers (`BP-02`):** Internal customer code, learned remittance/bank-narration aliases (e.g., `"NEFT-RKTRADING"`), agreed payment terms, early-payment discount policy, and expected customer withholding/TDS policy (`PER-09`).
  5. **Tax Identifiers (`BP-03`):** Jurisdiction-aware Tax IDs (`GSTIN`, `VAT`, `EIN`) with masked display and `"Format valid"` labeling.
  6. **Contacts (`BP-04`) & Addresses (`BP-05`):** Accounts Payable contacts at the customer org + Billing and Delivery/Site addresses.
  7. **Related Documents Tab (`BP-09`):** Customer POs, synced/uploaded Outbound Sales Invoices, Signed Proof-of-Delivery (`POD`) bundles, Credit Notes, and Customer Remittance Advices.

---

### 3.3 CUS-03 — Customer Creation (`/t/:tenantSlug/customers/new`)

- **Objective:** Register a customer (`Party` + `customer` role) cleanly while preventing duplicate `Party` creation.
- **Form Flow (`T-Form`):**
  1. **Existing Party Check (Dual-Role Reuse):** As the user enters Display Name or Tax ID (`BP-06`), if a `Party` already exists in the tenant *only as a Supplier*, the UI prompts:
     - *"Sharma & Sons Pvt. Ltd. already exists in this organization as a Supplier. [Attach Customer Role to Existing Party] or [Create Separate Customer]?"*
     - Attaching the `customer` role reuses contacts, addresses, and tax IDs without duplicating canonical identity (`entity-relationship-model.md` §1).
  2. **Fields:** Display Name *(required)*, Legal Name, Internal Code, Initial Aliases (including expected bank narration strings), Tax Identifiers (optional; format-checked + exact-duplicate blocked), Primary Contact, Billing/Delivery Addresses, and Credit/Payment Terms.
  3. **Actions:** `[Create customer]` (idempotent), `[Cancel]`.
- **Guardrail:** Does not create partial records on failure; never claims Tax ID checksum check equals government registration verification.

---

### 3.4 CUS-04 — Customer Editing (`/t/:tenantSlug/customers/:customerId/edit`)

- **Objective:** Edit customer identity, aliases, contacts, addresses, tax identifiers, and receivable terms safely with `If-Match` optimistic concurrency (`PATCH /organizations/{organizationId}/customers/{customerId}`).
- **Behavior:**
  - Mirrors `SUP-04` concurrency conflict recovery (`412` side-by-side comparison).
  - If the `Party` is shared with a `Supplier` role, clearly indicates which fields are **Party-wide** (Legal Name, Tax ID, Addresses, Contacts) vs. **Customer-role-specific** (Credit Terms, Customer Code, Remittance Aliases), preventing unintended surprise edits to AP records.
  - Logs `before → after` diffs in `AuditEvent`.

---

### 3.5 CUS-05 — Customer Receivables History (`/t/:tenantSlug/customers/:customerId?tab=receivables`)

- **Objective:** Give AR Managers (`PER-09`), Bookkeepers, and Owners complete visibility into every outbound invoice, POD status, credit note, incoming bank credit, lump-sum allocation, and short-pay discrepancy for the customer.
- **Access:** Requires `customer.read` + `financial.read`.
- **Layout & Sub-Views (`BP-08` + `BP-10`):**
  1. **Aging & Exposure Breakdown Strip:** `Current (Not Due)` | `1–30 Days Overdue` | `31–60 Days` | `60+ Days` | `Unapplied Customer Credits` (exact decimals, single currency per summary).
  2. **Receivables Transaction Table (`BP-10`):**
     - **Ref / Invoice #:** Outbound Invoice # (`SAL-2026-041`), Customer PO Ref, or Credit Note #.
     - **Dates:** Issue Date, Due Date, Days Overdue (text label).
     - **POD / Delivery Evidence:** Linked POD indicator (`POD Attached` / `No POD Linked`) with 1-click `[Download Invoice + POD Bundle]` for collection follow-ups (`PER-09` Scenario 2).
     - **Amounts:** Gross Billed, Credit Notes / Early-Pay Discount / TDS Withheld, Collected Amount, **Remaining Receivable Due**.
     - **Distinct Status Axes:**
       - *Evidence / Delivery:* `POD Linked` / `Missing POD`
       - *Cash Match:* `Unmatched`, `Partially Allocated`, `Matched`
       - *Settlement:* `Unpaid`, `Partially Collected`, `Payment Evidence Recorded`, `Settled`
       - *Exception:* `Short-Pay Discrepancy` (e.g., customer underpaid beyond TDS/discount rule)
     - **Actions:** `[Open Record]` (retaining `?returnTo=customer/:id`), `[Allocate Unapplied Payment]` (launches `Financial Data Components` §5 Payment Allocation workspace), `[Investigate Short-Pay]`.
  3. **Incoming Payments & Unapplied Cash Sub-Tab:**
     - Lists incoming bank/gateway credits (`NEFT`, `UPI`, `ACH`, `Stripe/Razorpay settlement`), showing which invoices a lump-sum payment was split across (`1 Payment → N Invoices`, `FR-FIN-07`) and any remaining `Unapplied Cash`.
- **Filters:** Status, Overdue Only, Missing POD, Has Short-Pay Discrepancy, Date Range.

---

### 3.6 CUS-06 — Customer Merge Review (`/t/:tenantSlug/customers/merge`)

- **Objective:** Merge duplicate customer records cleanly without losing outbound invoices, PODs, incoming payment allocations, or unapplied cash balances.
- **Workflow (`BP-07`):**
  - Side-by-side comparison of Candidate A vs. Candidate B (`Name`, `Tax IDs`, `Aliases`, `Contacts`, `Addresses`).
  - **AR Impact Summary:** *"Merging [Source] into [Target] will reassign: X Outbound Invoices, Y Incoming Payments, ₹Z Unapplied Cash, W POD Documents, and N Open Short-Pay Discrepancies."*
  - **Dual-Role Check:** Warns clearly if either `Party` also holds a `supplier` role so AP links are handled explicitly or blocked if conflicting roles need separate review.
  - Enforces `If-Match` version lock, mandatory reason text, and append-only `AuditEvent`.

---

## 4. Acceptance Criteria Verification (Customer Management)

1. **V1 Safety:** Customer routes, nav items, and onboarding import controls remain **completely hidden and disabled in V1** until V1.5 AR/O2C approval gates pass.
2. **V1.5 Completeness:** Covers Customer List, Profile, Creation (including dual-role `Party` reuse), Editing (`If-Match`), Receivables History (invoices, PODs, 1:N incoming cash allocations, unapplied credits, TDS/discount adjustments, aging), Document History, Duplicate Warnings, and Merge Review.
3. **Organizational Context Preservation:** Breadcrumbs, tenant/branch indicators, dual-role cross-links, and `returnTo` navigation ensure users inspect customer relationships, receivables, and supporting documents without losing organizational or partner context.

# InvoiceTruth Business Partner Components

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-023 - Supplier & Customer Management Interface  
**Status:** Proposed component specification; product/API contracts remain authoritative  
**Date:** 2026-12-01  

---

## 1. Purpose and Domain Alignment

This specification defines the shared UI components used across **Supplier Management** (V1 active) and **Customer Management** (V1.5 AR/O2C release-gated). Consistent with the [Entity Relationship Model](../architecture/entity-relationship-model.md) and [Financial Data Model](../architecture/financial-data-model.md):

- **Canonical `Party` + Typed `BusinessPartnerRole`:** A single `Party` within an `Organization` may hold a `supplier` role, a `customer` role (V1.5+), or both. Shared components operate on canonical `Party` identity data (`Contact`, `BusinessAddress`, `TaxIdentifier`, aliases) while visibly scoping financial summaries, documents, and actions to the active `BusinessPartnerRole` (`supplier` vs. `customer`) and `BusinessEntity` (branch) context.
- **Organizational Context Preservation:** Every partner header, modal, drawer, and sub-tab preserves the active `Organization` (`tenantSlug`) and optional `BusinessEntity` filter in the persistent workspace shell and breadcrumbs so users never lose organizational or branch context while drilling into linked POs, invoices, payments, or documents.
- **Server-Side Authorization & Field Masking:** Components never reveal masked fields (`TaxIdentifier`, bank/payment identifiers, invoice totals, or outstanding balances) when the server DTO omits them for restricted roles (e.g., `Receiver`, `Procurement` without `financial.read`, or unauthorized `Org Admin`). See [Authorization Matrix](../architecture/authorization-matrix.md) and [Screen Role Matrix](./screen-role-matrix.md).

---

## 2. Component Inventory

| Component ID | Component Name | Primary Use | Release Scope |
|---|---|---|---|
| **BP-01** | `PartnerContextHeader` | Persistent breadcrumb, org/entity context, canonical identity, role badge(s), and status | V1 (Supplier) / V1.5 (Customer) |
| **BP-02** | `PartnerIdentifierBlock` | Legal vs. display name, internal code, business identifiers, and alias chips | V1 / V1.5 |
| **BP-03** | `TaxIdentifierList` | Country-aware tax IDs (`GSTIN`, `VAT`, `EIN`, `PAN`) with masking and format-check badge | V1 / V1.5 |
| **BP-04** | `ContactListPanel` | Primary & secondary contacts (`Contact` entity) with role/address link and actions | V1 / V1.5 |
| **BP-05** | `AddressListPanel` | Country-aware `BusinessAddress` records (billing, dispatch, registered) | V1 / V1.5 |
| **BP-06** | `DuplicatePartnerBanner` | Non-blocking warning banner surfacing potential duplicate partners with evidence clues | V1 / V1.5 |
| **BP-07** | `PartnerMergeReviewWorkspace` | Side-by-side merge/resolution workflow with field survivorship, impact preview, and audit confirmation | V1 / V1.5 |
| **BP-08** | `PartnerBalanceSummaryBar` | Scoped KPI strip (Total Billed/Receivable, Paid/Collected, Credits, Outstanding, As-Of) | V1 (AP) / V1.5 (AR) |
| **BP-09** | `PartnerDocumentHistoryPanel` | Immutable source documents (`Document` / `DocumentVersion`) linked to partner | V1 / V1.5 |
| **BP-10** | `PartnerTransactionHistoryTable` | Tabbed/filterable financial record tables (POs, Invoices, Payments, Allocations, Receivables) | V1 / V1.5 |
| **BP-11** | `DualRoleCrossLinkChip` | Safe cross-navigation badge when a `Party` holds both `supplier` and `customer` roles | V1.5+ (hidden in V1) |

---

## 3. Detailed Component Specifications

### BP-01 — `PartnerContextHeader`
- **Purpose:** Anchor the user inside the active `Organization`, `BusinessEntity` (if scoped), and specific partner role (`Supplier` vs. `Customer`) across all sub-views and tabs.
- **Props:** `organizationName`, `tenantSlug`, `businessEntityScope?`, `partyId`, `roleKind` (`supplier` | `customer`), `displayName`, `legalName?`, `partnerCode?`, `status` (`active` | `inactive` | `archived` | `merged`), `dualRoleAvailable` (`boolean`), `canEdit`, `canMerge`, `onEdit`, `onOpenMerge`.
- **Layout:**
  - Row 1: Semantic breadcrumb (`[Organization] > Purchasing > Suppliers > [Display Name]` or `[Organization] > Receivables > Customers > [Display Name]`), plus `BusinessEntity` scope pill if branch-restricted.
  - Row 2: `<h1>` Display Name, subtle legal name if different, partner code, non-color-only `Status` badge (`Active`, `Inactive`, `Archived`, or `Merged into <Target>`), and primary actions (`Edit` / `Add Document` / `Resolve Duplicate` — strictly capability-gated).
- **States:** Loading skeleton; Ready; Merged (read-only redirect banner to surviving canonical partner); Permission-restricted (actions omitted, not disabled with cryptic tooltips).
- **Accessibility:** Breadcrumb `<nav aria-label="Breadcrumb">`; single `<h1>`; status text exposed in DOM rather than icon/color alone.

---

### BP-02 — `PartnerIdentifierBlock`
- **Purpose:** Clearly separate authoritative source identifiers from learned entity-resolution aliases without merging or conflating them.
- **Props:** `legalName`, `displayName`, `internalPartnerCode`, `registrationIdentifiers[]` (e.g., CIN/DUNS/Company No.), `aliases[]` (`{ id, aliasText, source: 'manual' | 'ocr_confirmed' | 'bank_narration', confidence? }`), `bankHintsMasked[]`, `editable`, `onAddAlias`, `onRemoveAlias`.
- **Rules:**
  - Bank account / IFSC / IBAN hints are omitted from the DTO unless the actor holds `financial.read` / `partner.sensitive.read`.
  - Removing an alias requires confirmation if existing open documents/bank narrations matched via that alias; historical matched links retain provenance.
- **Responsive:** 2-column key-value grid on desktop (`≥ 768px`), single-column stacked pairs on mobile (`≤ 480px`).

---

### BP-03 — `TaxIdentifierList`
- **Purpose:** Display and validate tax identifiers (`GSTIN`, `VAT`, `EIN`, `PAN`, `TIN`) per jurisdiction while enforcing masking and honest verification wording.
- **Props:** `identifiers[]` (`{ id, jurisdiction, type, valueMasked, valueFull?, formatStatus: 'valid_format' | 'invalid_format' | 'unverified', isPrimary }`), `canRevealUnmasked`, `onAdd`, `onEdit`, `onRequestReveal`.
- **Validation & Copy Guardrail:**
  - Format/checksum validation displays **"Format valid"** (neutral/info badge) — **never** *"Government verified"* or *"Active GSTIN"* unless an explicit live tax-registry lookup is implemented and recorded with timestamp.
  - Masked display (e.g., `27AAA•••••1Z5`) by default for sensitive tax IDs where policy requires; explicit audited reveal action only if `canRevealUnmasked` is true.
  - Never include raw sensitive tax identifiers in browser `<title>` or toast notifications.

---

### BP-04 — `ContactListPanel`
- **Purpose:** Manage `Contact` records associated with the `Party`, keeping contact details cleanly separated from legal/tax identifiers.
- **Props:** `contacts[]` (`{ id, fullName, roleTitle, email, phone, isPrimary, linkedAddressId?, preferredChannel? }`), `canManage`, `onAddContact`, `onEditContact`, `onSetPrimary`, `onRemoveContact`.
- **Rules:**
  - Supports multiple contacts (e.g., *Billing Desk*, *Dispatch Coordinator*, *Account Manager*) with at most one marked `Primary`.
  - Email and phone links use semantic `mailto:` / `tel:` only in read mode; copy-to-clipboard buttons provide explicit accessible names (`"Copy email for Priya Sharma"`).
  - Removal is soft-deactivation if the contact is referenced in prior discrepancy/dispute correspondence logs.

---

### BP-05 — `AddressListPanel`
- **Purpose:** Display and edit country-aware `BusinessAddress` entries (`Registered`, `Billing`, `Warehouse / Dispatch`, `Delivery Site`).
- **Props:** `addresses[]` (`{ id, addressKind, line1, line2, city, stateRegion, postalCode, countryCode, isPrimary }`), `canManage`, `onAddAddress`, `onEditAddress`, `onRemoveAddress`.
- **Rules:**
  - Country selector adapts postal-code and state/province labels dynamically.
  - Never claim external postal verification unless actually verified.
  - At narrow viewports (`≤ 480px`), render each address as a structured card with type badge and edit trigger (`≥ 44px` hit target).

---

### BP-06 — `DuplicatePartnerBanner`
- **Purpose:** Alert authorized users when a newly typed partner (during creation/editing) or an existing partner record matches another `Party` in the same tenant.
- **Props:** `candidates[]` (`{ partyId, displayName, roleKind, matchReasons: ('exact_tax_id' | 'normalized_name' | 'shared_email_domain' | 'shared_bank_hint' | 'address_overlap')[], matchScore? }`), `context` (`create_form` | `profile_banner`), `canResolveMerge`, `onInspectCandidate`, `onStartMerge`, `onDismissAsDistinct`.
- **Rules & States:**
  - **Exact Tax ID match:** Blocking/high-priority warning (`exact_tax_id`) — prevents creating a duplicate `Party` with the same normalized `(jurisdiction, type, tax_id)` within the tenant; offers *"Open existing record"* or *"Add as alias / role"*.
  - **Fuzzy Name / Domain / Bank Hint match:** Non-blocking warning (`Warning/Review` tone from [Status Colour Map](./status-colour-map.md)) — clearly lists *why* it was flagged (`"Normalized name matches 'Sharma & Sons Pvt Ltd'"`). **Never auto-merges.**
  - Dismissing a candidate as `"Not the same business"` logs a persisted `distinct_party_pair` record so the same warning does not nag endlessly unless new conflicting tax/bank evidence appears.

---

### BP-07 — `PartnerMergeReviewWorkspace`
- **Purpose:** Dedicated, high-trust workflow (route or large 800px+ modal/full workspace on narrow screens) to merge duplicate supplier/customer records safely with full audit provenance.
- **Props:** `sourceParty` (to be merged/archived), `targetParty` (surviving canonical record), `roleKind`, `fieldConflicts[]`, `impactSummary` (`{ purchaseOrdersCount, invoicesCount, paymentsCount, documentsCount, openDiscrepanciesCount }`), `canExecuteMerge`, `onSelectSurvivorship`, `onConfirmMerge`, `onCancel`.
- **Required Flow (4 Explicit Steps):**
  1. **Select Surviving Target:** Side-by-side comparison of Record A vs. Record B (`Legal Name`, `Display Name`, `Tax IDs`, `Contacts`, `Addresses`, `Aliases`). User picks which record survives as Canonical Target.
  2. **Field-by-Field Conflict Resolution:** Whenever both records have non-empty differing fields (e.g., Payment Terms `Net 30` vs. `Net 45`), user explicitly chooses Target value or Source value. All non-surviving names become **Aliases** on the surviving `Party` automatically.
  3. **Financial & Evidence Impact Preview:** Shows exact count of POs, Invoices, Deliveries, Payments, Statements, and Open Discrepancies that will re-point to the surviving `BusinessPartnerRole` (`If-Match` version tokens displayed/checked).
  4. **Reason & Explicit Confirmation:** Requires a mandatory merge reason (`"Duplicate vendor created during CSV import"`) and explicit checkbox/action (`"Merge into [Surviving Name]"`).
- **Failure & Recovery:**
  - **Stale Version (`412 Precondition Failed` / `If-Match` mismatch):** If either record or a linked transaction was modified concurrently, abort merge, reload authoritative state, and inform user.
  - **Cross-Currency / Incompatible Policy Conflict:** Warn and block if merging records with conflicting statutory tax IDs unless explicitly permitted by policy (`Admin/Owner` override).
  - **Post-Merge State:** Source `Party` transitions to `status = merged`, stores `merged_into_party_id`, remains searchable by old ID/alias with a 301/link banner to the surviving record, and writes an immutable `AuditEvent`.

---

### BP-08 — `PartnerBalanceSummaryBar`
- **Purpose:** Present scoped financial exposure and activity metrics on Supplier and Customer profiles using [Financial Data Components](./financial-data-components.md) rules.
- **Props:** `roleKind` (`supplier` | `customer`), `currencyCode`, `asOfTimestamp`, `freshnessState` (`authoritative` | `stale` | `unavailable`), `metrics[]` (`totalInvoiced`, `totalAdjustments`, `totalPaidOrCollected`, `unappliedCredits`, `netOutstanding`, `openDiscrepancyCount`, `overdueAmount`), `authorizedFinancialRead`.
- **Guardrails:**
  - If `authorizedFinancialRead === false` (e.g., `Receiver` or unauthorized `Org Admin`), omit/suppress this component entirely before serialization — **never** render `₹0.00` as a fallback for hidden data.
  - Distinctly separates **Matched**, **Approved**, **Payment Evidence Recorded**, and **Settled** (`Settled` only when authoritative settlement evidence exists).
  - Never sums mixed currencies; if future multi-currency records exist, render per-currency summary cards or explicit `"Mixed currency — select currency filter"`.
  - Uses tabular numerals (`font-variant-numeric: tabular-nums`), explicit currency code (`INR` / `₹`, `USD` / `$`), and `asOf` timestamp.

---

### BP-09 — `PartnerDocumentHistoryPanel`
- **Purpose:** Unified inspector for all immutable source documents (`Document` / `DocumentVersion`) associated with the partner.
- **Props:** `partnerId`, `roleKind`, `documents[]` (`{ documentId, docType, fileName, uploadedAt, uploadedBy, channel, sha256Short, latestVersion, extractionStatus, linkedRecordRef? }`), `filters`, `onPreviewDocument`, `onUploadForPartner`.
- **Rules:**
  - Preserves original file immutability; previews open via short-lived signed URL in the [Document Viewer](./component-specifications/data-and-evidence.md#4-document-viewers).
  - For roles without `financial.read` (e.g., `Procurement` viewing delivery challans or `Receiver` if ever scoped), financial totals in document metadata columns are masked/omitted server-side.
  - Supports filtering by `Document Type` (`Invoice`, `PO`, `Delivery Note/Challan`, `Credit Note`, `Debit Note`, `Statement`, `Payment Receipt`, `POD`), `Date Range`, and `Extraction State`.

---

### BP-10 — `PartnerTransactionHistoryTable`
- **Purpose:** Reusable, server-paginated data table for partner financial history tabs (`Purchase Orders`, `Invoices`, `Payments`, `Statements`, and V1.5 `Receivables`), preserving organization and partner context when opening any row.
- **Props:** `partnerId`, `roleKind`, `tabKind` (`purchase_orders` | `invoices` | `payments` | `statements` | `receivables`), `rows[]`, `columns`, `pagination`, `sort`, `filters`, `onRowOpen` (passes `returnTo` query/breadcrumb context).
- **Contextual Navigation Rule (Acceptance Criteria):**
  - Clicking an invoice (`INV-301`), PO (`PO-445`), or payment (`PAY-209`) opens the canonical detail route (`/t/:tenantSlug/invoices/:invoiceId`) with a contextual back-link / breadcrumb trail (`Suppliers > Sharma & Sons > Invoices > INV-301`) or an optional non-cramped summary drawer, ensuring the user never loses track of which organization and partner they came from.

---

### BP-11 — `DualRoleCrossLinkChip` *(V1.5+ Only)*
- **Purpose:** When Customer Management (V1.5 AR/O2C) is enabled and a single `Party` acts as **both** a Supplier and a Customer, show a clear, permission-gated cross-link (`"Also active as Customer — View AR Profile →"`) without conflating AP payables and AR receivables.
- **V1 Behavior:** Hidden and unrendered in V1 (only `supplier` role exists in V1 UI).

---

## 4. Shared Accessibility, Layout & Error Standards

- **Layout & Density:** Uses [Layout System](./layout-system.md) `Comfortable` default (`48px` table rows, `16px` card padding, `24px` section gaps). Tables use tabular numerals (`tabular-nums`) and right-aligned amounts; mobile (`≤ 480px`) converts tables into labeled key-value cards preserving Partner Name, Identifier, Amount + Currency, Status text, and Primary Action.
- **Forms & Concurrency:** Persistent visible labels above inputs (never placeholder-only), inline validation with accessible error summaries, optimistic locking (`If-Match` / ETag) on edits and merges with side-by-side stale-conflict recovery, and idempotent submit locking to prevent duplicate partner creation.
- **Color & Status Integrity:** Always pair semantic status badges (`Active`, `Duplicate Candidate`, `Pending Review`, `Matched`, `Verified`, `Settled`, `Disputed`, `Merged`) with explicit text labels per [Status Colour Map](./status-colour-map.md).

---

## 5. Related Documents

- [Supplier Management Screens](./supplier-management.md)
- [Customer Management Screens](./customer-management.md)
- [Screen Specifications](./screen-specifications.md)
- [Financial Data Components](./financial-data-components.md)
- [Status Colour Map](./status-colour-map.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)

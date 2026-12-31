# Wireframes 03 - Suppliers, Procurement, Delivery and Payments

Authenticated workspace shell applies except where noted. Customer management is V1.5 and should not be active in V1 navigation.

## 10. Supplier list

Route: `/t/:tenantSlug/suppliers`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Purchasing / Suppliers              [Add supplier]  |
|                       | [Search name, tax ID, alias...] [Status v]             |
|                       | Supplier | Tax ID* | Aliases | Open items | [Open]      |
|                       | ...      | ...     | ...     | ...        | ...         |
|                       | [Page controls]                                         |
+-----------------------+--------------------------------------------------------+
```

- **Header/sidebar:** Shared shell; breadcrumb Purchasing > Suppliers.
- **Content hierarchy:** Title/create action, search/filter, canonical supplier list.
- **Main information area:** Supplier identity and safe account status; restrict bank/tax fields by permission.
- **Actions:** Open detail, create supplier, resolve suggestion if authorized.
- **Data table/form:** Searchable, sortable list; no full edit form inline.
- **Modal:** Add supplier may use short form dialog; ambiguity requires a dedicated resolution view.
- **States:** Loading skeleton; empty authorized create action; duplicate candidate warning; errors preserve search; success links to canonical record.
- **Responsive:** Supplier cards with name/reference/status and one primary action.

## 11. Supplier detail

Route: `/t/:tenantSlug/suppliers/:supplierId`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Suppliers / [Supplier name]           [Edit*]          |
|                       | Identity / verified identifiers / aliases             |
|                       +--------------------------------------------------------+
|                       | Tabs: Summary | Purchase orders | Invoices | History  |
|                       | Linked PO/invoice/document rows                        |
|                       | Possible identity conflict (if any) [Review]           |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Canonical identity, aliases/verification, linked purchasing evidence, history.
- **Actions:** Edit permitted fields, resolve alias candidate, open linked records.
- **Data table/form:** Related PO/invoice table; edit form only with capability.
- **Modal:** Confirm identity merge/resolution only with explicit evidence and authorization; no name-only auto-merge.
- **States:** Loading; empty related records; error for stale version; success confirms version and audit event.
- **Responsive:** Summary card and stacked related-record list.

## 12. Customer list — V1.5 only

Future route: `/t/:tenantSlug/customers`; not present in V1.

```text
+--------------------------------------------------------------------------------+
| APP HEADER (only after AR feature gate)                                         |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Customers (V1.5)                    [Add customer]    |
|                       | [Search customer / tax ID] [Status v]                 |
|                       | Customer | Outstanding* | Last activity | [Open]       |
+-----------------------+--------------------------------------------------------+
```

- **Header/sidebar:** Future receivables navigation only after product approval.
- **Content hierarchy:** List/search and customer detail entry.
- **Actions:** Search/open/create customer only when AR scope is enabled.
- **Data table/form:** Customer list with field authorization; no data if capability disabled.
- **Modal:** Create form or duplicate resolution only after V1.5 enablement.
- **States:** Feature-disabled route explains unavailable in current release; enabled states follow T-List; errors do not create partial customer records.
- **Responsive:** Labeled cards; AR summary omitted for roles without permission.

## 13. Purchase order list

Route: `/t/:tenantSlug/purchase-orders`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Purchasing / Purchase orders       [Import / Create]  |
|                       | [Search PO/supplier] [Status v] [Date v]              |
|                       | PO ref | Supplier | Date | Fulfillment | State | Open  |
|                       | ...    | ...      | ...  | ...         | ...   | ...   |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Title/action, filters, PO list/status.
- **Actions:** Import PDF/CSV; create only if approved; open PO.
- **Data table/form:** PO, supplier, revision/status, evidence status; exact quantities/UOM; pricing columns capability-gated.
- **Modal:** Import preview/duplicate confirmation may be staged; do not make complex mapping a modal.
- **States:** Loading; empty import action; malformed rows actionable; successful import shows accepted/rejected counts and linked batch.
- **Responsive:** Key-value cards; import preview becomes row cards.

## 14. Purchase order detail

Route: `/t/:tenantSlug/purchase-orders/:purchaseOrderId`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Purchasing / PO-...                  [Actions v]      |
|                       | Supplier | Revision | Status | Ordered/received*     |
|                       +--------------------------------------------------------+
|                       | Lines: Item | Ordered Qty | UOM | Price* | Evidence   |
|                       | ------------------------------------------------------ |
|                       | Evidence chain: PO -> delivery/receipt -> invoice      |
|                       | Revisions / audit history                              |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** PO identity/status, line items, evidence chain, revisions/history.
- **Actions:** Submit/review, create delivery/receipt link, open invoice/reconciliation; edit only permitted version.
- **Data table/form:** Line table with quantities/UOM; prices hidden if role policy requires.
- **Modal:** Versioned amendment confirmation and conflict resolution.
- **States:** Empty lines handled as invalid/incomplete, not zero totals; stale revision asks compare/reload; success shows new version.
- **Responsive:** Line cards retain quantity+UOM and permission-safe pricing; evidence chain collapses by step.

## 15. Delivery records

Route: `/t/:tenantSlug/deliveries`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                         [Capture evidence]*         |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Deliveries                                             |
|                       | [Assigned] [Needs review] [All allowed]                |
|                       | Ref | PO | Date | Evidence state | Receipt state | Open|
|                       | ...                                                     |
|                       | Assigned task panel / safe empty state                  |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Assigned capture, delivery evidence queue, distinct receipt state.
- **Actions:** Capture/upload, open detail, record authorized receipt, request evidence.
- **Data table/form:** Safe delivery list; no unit price/invoice total/bank balance for Receiver.
- **Modal:** Camera permission/retake and receipt confirmation; notes use focused drawer if brief.
- **States:** Loading assigned queue; no assignment offers safe contact/help; upload failure retains safe draft; success says evidence received, not goods verified.
- **Responsive:** Mobile-first camera flow and assigned list; large controls and accessible file picker.

## 16. Payment records

Routes: `/t/:tenantSlug/bank-imports` and `/t/:tenantSlug/bank-transactions/:transactionId`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                             [Import CSV/OFX]        |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Payments / Bank imports                                |
|                       | Imports: Date | Source | Status | Rows | [Open]       |
|                       +--------------------------------------------------------+
|                       | Unmatched evidence: Date | Debit/Credit | Ref | State  |
|                       | Transaction detail: source row, normalized payment,    |
|                       | candidate invoice link, audit history                  |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Import history, unmatched rows, selected transaction detail.
- **Actions:** Import CSV/OFX; map columns; inspect transaction; confirm evidence link if authorized.
- **Data table/form:** Import list and transaction rows; explicit debit/credit direction and currency; sensitive fields gated.
- **Modal:** Import uses dedicated mapper; confirmation dialog for consequential link only.
- **States:** Parse/queue, partial accepted/rejected rows, balance continuity warnings, duplicate handling, failure/retry-safe status. Import or match does not mean cash settled.
- **Responsive:** Transaction list becomes labeled cards; import mapping is step-based; do not truncate sign/currency/reference.


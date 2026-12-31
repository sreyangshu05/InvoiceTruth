# PurchaseVerify Database Schema

## Migration: 0019_purchaseverify

This migration creates 20+ procurement tables for the PurchaseVerify module. All tables are tenant-scoped via `organization_id` foreign key to `organizations.id` with Row-Level Security (RLS) policies.

---

## Table Definitions

### 1. purchase_requisitions
```sql
CREATE TABLE purchase_requisitions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_number VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','submitted','approved','rejected','converted','cancelled')),
    requested_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    converted_to_po_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    requested_delivery_date DATE,
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    total_estimated_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_pr_org_doc UNIQUE (organization_id, document_number)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_pr_org_status` ON (organization_id, status)
- `ix_pr_requested_by` ON (requested_by_user_id)
- `ix_pr_converted_po` ON (converted_to_po_id)

### 2. purchase_requisition_items
```sql
CREATE TABLE purchase_requisition_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requisition_id UUID NOT NULL REFERENCES purchase_requisitions(id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL,
    description VARCHAR(512) NOT NULL,
    quantity NUMERIC(18,6) NOT NULL,
    unit_of_measure VARCHAR(32),
    unit_price_estimate NUMERIC(19,4),
    product_code VARCHAR(64),
    product_category VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_pri_req_line UNIQUE (requisition_id, line_number)
);
```
**Indexes:**
- `ix_pri_requisition_id` ON (requisition_id)

### 3. purchase_orders
```sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_number VARCHAR(64) NOT NULL,
    revision_number INTEGER NOT NULL DEFAULT 1,
    supplier_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE RESTRICT,
    bill_to_entity_id UUID REFERENCES entities(id) ON DELETE SET NULL,
    ship_to_entity_id UUID REFERENCES entities(id) ON DELETE SET NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','pending_approval','approved','sent','acknowledged',
                        'partially_received','received','invoiced','closed','cancelled')),
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    subtotal NUMERIC(19,4) NOT NULL DEFAULT '0',
    discount_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    tax_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    total_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    payment_terms VARCHAR(128),
    delivery_terms VARCHAR(128),
    requested_delivery_date DATE,
    promised_delivery_date DATE,
    notes TEXT,
    supplier_notes TEXT,
    created_by_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    approved_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    acknowledged_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_po_org_num_rev UNIQUE (organization_id, document_number, revision_number)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_po_org_status` ON (organization_id, status)
- `ix_po_supplier` ON (supplier_entity_id)
- `ix_po_created_by` ON (created_by_user_id)
- `ix_po_approved_by` ON (approved_by_user_id)

### 4. purchase_order_items
```sql
CREATE TABLE purchase_order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL,
    description VARCHAR(512) NOT NULL,
    quantity NUMERIC(18,6) NOT NULL,
    unit_of_measure VARCHAR(32),
    unit_price NUMERIC(19,4) NOT NULL,
    discount_percent NUMERIC(5,2) NOT NULL DEFAULT '0',
    discount_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    tax_rate NUMERIC(5,4),
    tax_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    line_total NUMERIC(19,4) NOT NULL DEFAULT '0',
    product_code VARCHAR(64),
    product_category VARCHAR(64),
    quantity_received NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_invoiced NUMERIC(18,6) NOT NULL DEFAULT '0',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_poi_po_line UNIQUE (purchase_order_id, line_number),
    CONSTRAINT ck_poi_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_poi_line_total_nonneg CHECK (line_total >= 0)
);
```
**Indexes:**
- `ix_poi_po_id` ON (purchase_order_id)
- `ix_poi_product_code` ON (product_code)

### 5. purchase_order_revisions
```sql
CREATE TABLE purchase_order_revisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    revision_number INTEGER NOT NULL,
    revision_type VARCHAR(32) NOT NULL
        CHECK (revision_type IN ('amendment','cancellation','reinstatement','modification')),
    changed_fields JSONB,
    previous_values JSONB,
    new_values JSONB,
    reason TEXT,
    requested_by_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    approved_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    effective_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_por_po_rev UNIQUE (purchase_order_id, revision_number)
);
```
**Indexes:**
- `ix_por_po_id` ON (purchase_order_id)

### 6. supplier_quotations
```sql
CREATE TABLE supplier_quotations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_number VARCHAR(64) NOT NULL,
    supplier_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE RESTRICT,
    requested_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','submitted','accepted','rejected','expired','withdrawn')),
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    subtotal NUMERIC(19,4) NOT NULL DEFAULT '0',
    discount_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    tax_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    total_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    valid_until TIMESTAMPTZ,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_sq_org_num UNIQUE (organization_id, document_number)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_sq_org_status` ON (organization_id, status)
- `ix_sq_supplier` ON (supplier_entity_id)
- `ix_sq_valid_until` ON (valid_until)

### 7. supplier_quotation_items
```sql
CREATE TABLE supplier_quotation_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    quotation_id UUID NOT NULL REFERENCES supplier_quotations(id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL,
    description VARCHAR(512) NOT NULL,
    quantity NUMERIC(18,6) NOT NULL,
    unit_of_measure VARCHAR(32),
    unit_price NUMERIC(19,4) NOT NULL,
    discount_percent NUMERIC(5,2) NOT NULL DEFAULT '0',
    discount_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    tax_rate NUMERIC(5,4),
    tax_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    line_total NUMERIC(19,4) NOT NULL DEFAULT '0',
    product_code VARCHAR(64),
    product_category VARCHAR(64),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_sqi_quotation_line UNIQUE (quotation_id, line_number),
    CONSTRAINT ck_sqi_quantity_positive CHECK (quantity > 0)
);
```
**Indexes:**
- `ix_sqi_quotation_id` ON (quotation_id)

### 8. purchase_invoices
```sql
CREATE TABLE purchase_invoices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_id UUID REFERENCES documents(id) ON DELETE SET NULL,
    supplier_entity_id UUID REFERENCES entities(id) ON DELETE SET NULL,
    supplier_alias_id UUID REFERENCES entity_aliases(id) ON DELETE SET NULL,
    invoice_number VARCHAR(128) NOT NULL,
    invoice_number_normalized VARCHAR(128) NOT NULL,
    invoice_date DATE NOT NULL,
    due_date DATE,
    po_reference VARCHAR(64),
    po_reference_normalized VARCHAR(64),
    extraction_method VARCHAR(32)
        CHECK (extraction_method IN ('rule_based','tesseract','pdf_text','hybrid')),
    extraction_confidence NUMERIC(3,2),
    extraction_revision INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(32) NOT NULL DEFAULT 'pending_extraction'
        CHECK (status IN ('pending_extraction','extracted','matched','matched_with_discrepancies',
                        'verified','disputed','cancelled')),
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    subtotal NUMERIC(19,4) NOT NULL DEFAULT '0',
    discount_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    tax_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    total_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    matched_po_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    match_status VARCHAR(32) NOT NULL DEFAULT 'no_match'
        CHECK (match_status IN ('no_match','matched','partial_match','multiple_matches')),
    match_confidence NUMERIC(3,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_pi_org_sup_num UNIQUE (organization_id, supplier_entity_id, invoice_number_normalized)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_pi_org_status` ON (organization_id, status)
- `ix_pi_supplier` ON (supplier_entity_id)
- `ix_pi_invoice_date` ON (invoice_date)
- `ix_pi_po_ref` ON (po_reference_normalized)
- `ix_pi_matched_po` ON (matched_po_id)
- `ix_pi_document_id` ON (document_id)

### 9. purchase_invoice_items
```sql
CREATE TABLE purchase_invoice_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id UUID NOT NULL REFERENCES purchase_invoices(id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL,
    description VARCHAR(512) NOT NULL,
    quantity NUMERIC(18,6) NOT NULL,
    unit_of_measure VARCHAR(32),
    unit_price NUMERIC(19,4),
    discount_percent NUMERIC(5,2) NOT NULL DEFAULT '0',
    discount_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    tax_rate NUMERIC(5,4),
    tax_amount NUMERIC(19,4) NOT NULL DEFAULT '0',
    line_total NUMERIC(19,4) NOT NULL DEFAULT '0',
    product_code VARCHAR(64),
    product_category VARCHAR(64),
    po_line_reference VARCHAR(64),
    quantity_received NUMERIC(18,6),
    quantity_accepted NUMERIC(18,6),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_pii_invoice_line UNIQUE (invoice_id, line_number),
    CONSTRAINT ck_pii_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_pii_line_total_nonneg CHECK (line_total >= 0)
);
```
**Indexes:**
- `ix_pii_invoice_id` ON (invoice_id)
- `ix_pii_po_line_ref` ON (po_line_reference)

### 10. invoice_po_matches
```sql
CREATE TABLE invoice_po_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id UUID NOT NULL REFERENCES purchase_invoices(id) ON DELETE CASCADE,
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    match_type VARCHAR(32) NOT NULL
        CHECK (match_type IN ('exact','fuzzy','manual','system_suggested')),
    match_confidence NUMERIC(3,2) NOT NULL,
    matched_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    matched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status VARCHAR(32) NOT NULL DEFAULT 'proposed'
        CHECK (status IN ('proposed','confirmed','rejected')),
    CONSTRAINT uq_ipm_invoice_po UNIQUE (invoice_id, purchase_order_id)
);
```
**Indexes:**
- `ix_ipm_invoice_id` ON (invoice_id)
- `ix_ipm_po_id` ON (purchase_order_id)

### 11. po_invoice_matches
```sql
CREATE TABLE po_invoice_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    purchase_invoice_id UUID NOT NULL REFERENCES purchase_invoices(id) ON DELETE CASCADE,
    overall_status VARCHAR(32) NOT NULL
        CHECK (overall_status IN ('perfect_match','quantity_mismatch','price_mismatch',
                                'tax_mismatch','quantity_and_price_mismatch','missing_lines',
                                'extra_lines','not_matched')),
    overall_confidence NUMERIC(3,2) NOT NULL,
    match_method VARCHAR(32) NOT NULL
        CHECK (match_method IN ('automatic','semi_automatic','manual')),
    matched_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    matched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    notes TEXT,
    CONSTRAINT uq_pim_po_invoice UNIQUE (purchase_order_id, purchase_invoice_id)
);
```
**Indexes:**
- `ix_pim_po_id` ON (purchase_order_id)
- `ix_pim_invoice_id` ON (purchase_invoice_id)

### 12. goods_receipts
```sql
CREATE TABLE goods_receipts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    document_number VARCHAR(64) NOT NULL,
    received_date DATE NOT NULL,
    received_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    carrier VARCHAR(128),
    tracking_number VARCHAR(128),
    delivery_note_number VARCHAR(128),
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','posted','inspected','accepted','rejected','partially_accepted')),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_gr_org_doc UNIQUE (organization_id, document_number)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_gr_org_status` ON (organization_id, status)
- `ix_gr_po_id` ON (purchase_order_id)
- `ix_gr_received_date` ON (received_date)

### 13. goods_receipt_items
```sql
CREATE TABLE goods_receipt_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    goods_receipt_id UUID NOT NULL REFERENCES goods_receipts(id) ON DELETE CASCADE,
    purchase_order_item_id UUID NOT NULL REFERENCES purchase_order_items(id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL,
    quantity_received NUMERIC(18,6) NOT NULL,
    quantity_accepted NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_rejected NUMERIC(18,6) NOT NULL DEFAULT '0',
    rejection_reason VARCHAR(255),
    batch_number VARCHAR(64),
    serial_numbers JSONB,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_gri_gr_po_item UNIQUE (goods_receipt_id, purchase_order_item_id),
    CONSTRAINT ck_gri_qty_accepted_lte_received CHECK (quantity_accepted <= quantity_received),
    CONSTRAINT ck_gri_qty_rejected_lte_received CHECK (quantity_rejected <= quantity_received)
);
```
**Indexes:**
- `ix_gri_gr_id` ON (goods_receipt_id)
- `ix_gri_po_item_id` ON (purchase_order_item_id)

### 14. three_way_matches
```sql
CREATE TABLE three_way_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    purchase_invoice_id UUID NOT NULL REFERENCES purchase_invoices(id) ON DELETE CASCADE,
    goods_receipt_id UUID NOT NULL REFERENCES goods_receipts(id) ON DELETE CASCADE,
    overall_status VARCHAR(32) NOT NULL
        CHECK (overall_status IN ('verified','partial_match','discrepancy_found','failed')),
    quantity_match BOOLEAN NOT NULL,
    price_match BOOLEAN NOT NULL,
    tax_match BOOLEAN NOT NULL,
    total_match BOOLEAN NOT NULL,
    matched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    matched_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    notes TEXT,
    CONSTRAINT uq_twm_po_inv_gr UNIQUE (purchase_order_id, purchase_invoice_id, goods_receipt_id)
);
```
**Indexes:**
- `ix_twm_po_id` ON (purchase_order_id)
- `ix_twm_invoice_id` ON (purchase_invoice_id)
- `ix_twm_gr_id` ON (goods_receipt_id)

### 15. verification_findings
```sql
CREATE TABLE verification_findings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    po_invoice_match_id UUID REFERENCES po_invoice_matches(id) ON DELETE SET NULL,
    three_way_match_id UUID REFERENCES three_way_matches(id) ON DELETE SET NULL,
    finding_type VARCHAR(64) NOT NULL,
    severity VARCHAR(16) NOT NULL DEFAULT 'warning'
        CHECK (severity IN ('info','warning','error','critical')),
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    expected_value TEXT,
    actual_value TEXT,
    field_references JSONB,
    rule_code VARCHAR(64),
    rule_metadata JSONB,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,
    resolved_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    resolution_note TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'open'
        CHECK (status IN ('open','acknowledged','resolved','waived','escalated')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_vf_org_status` ON (organization_id, status)
- `ix_vf_pim_id` ON (po_invoice_match_id)
- `ix_vf_twm_id` ON (three_way_match_id)
- `ix_vf_severity` ON (severity)
- `ix_vf_finding_type` ON (finding_type)

### 16. verification_decisions
```sql
CREATE TABLE verification_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    verification_finding_id UUID NOT NULL REFERENCES verification_findings(id) ON DELETE CASCADE,
    decision VARCHAR(32) NOT NULL
        CHECK (decision IN ('accepted','corrected','waived','escalated','deferred')),
    corrected_value TEXT,
    reviewer_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    review_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_vd_finding_id` ON (verification_finding_id)
- `ix_vd_reviewer` ON (reviewer_user_id)

### 17. discrepancies
```sql
CREATE TABLE discrepancies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    discrepancy_code VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    category VARCHAR(32) NOT NULL
        CHECK (category IN ('quantity','price','tax','currency','documentation','delivery','other')),
    severity VARCHAR(16) NOT NULL DEFAULT 'warning'
        CHECK (severity IN ('info','warning','error','critical')),
    default_resolution VARCHAR(32) NOT NULL
        CHECK (default_resolution IN ('accept','reject','negotiate','escalate')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_disc_org_code UNIQUE (organization_id, discrepancy_code)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_disc_org_active` ON (organization_id, is_active)
- `ix_disc_category` ON (category)

### 18. discrepancy_resolutions
```sql
CREATE TABLE discrepancy_resolutions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    discrepancy_id UUID NOT NULL REFERENCES discrepancies(id) ON DELETE CASCADE,
    verification_finding_id UUID REFERENCES verification_findings(id) ON DELETE SET NULL,
    resolution_type VARCHAR(32) NOT NULL
        CHECK (resolution_type IN ('accepted','corrected','supplier_credit','supplier_debit',
                                'price_adjustment','quantity_adjustment','waived','escalated','write_off')),
    resolution_amount NUMERIC(19,4),
    resolution_currency VARCHAR(3),
    supplier_entity_id UUID REFERENCES entities(id) ON DELETE SET NULL,
    resolved_by_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    approved_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    resolution_note TEXT,
    supplier_response TEXT,
    resolved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_dr_discrepancy_id` ON (discrepancy_id)
- `ix_dr_finding_id` ON (verification_finding_id)
- `ix_dr_supplier` ON (supplier_entity_id)

### 19. procurement_audit_events
```sql
CREATE TABLE procurement_audit_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type VARCHAR(64) NOT NULL,
    actor_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    entity_type VARCHAR(64) NOT NULL,
    entity_id UUID NOT NULL,
    correlation_id VARCHAR(64) NOT NULL,
    reason_code VARCHAR(64),
    previous_values JSONB,
    new_values JSONB,
    outcome VARCHAR(16) NOT NULL
        CHECK (outcome IN ('success','denied','failure')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_pae_org_time` ON (organization_id, occurred_at)
- `ix_pae_entity_time` ON (entity_type, entity_id, occurred_at)
- `ix_pae_correlation` ON (correlation_id)

---

## Row-Level Security (RLS)

All procurement tables have RLS policies keyed on `organization_id`:

```sql
-- Example RLS policy (applied to all procurement tables)
ALTER TABLE purchase_orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON purchase_orders
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

The `app.tenant_id` session variable is set by the application middleware for each request.

---

## Foreign Key Relationships

```
organizations (1) ──────< (Many) purchase_requisitions
organizations (1) ──────< (Many) purchase_orders
organizations (1) ──────< (Many) supplier_quotations
organizations (1) ──────< (Many) purchase_invoices
organizations (1) ──────< (Many) goods_receipts
organizations (1) ──────< (Many) verification_findings
organizations (1) ──────< (Many) verification_decisions
organizations (1) ──────< (Many) discrepancies
organizations (1) ──────< (Many) discrepancy_resolutions
organizations (1) ──────< (Many) procurement_audit_events

users (1) ──────< (Many) purchase_requisitions (requested_by_user_id)
users (1) ──────< (Many) purchase_requisitions (approved_by_user_id)
users (1) ──────< (Many) purchase_orders (created_by_user_id)
users (1) ──────< (Many) purchase_orders (approved_by_user_id)
users (1) ──────< (Many) purchase_order_revisions (requested_by_user_id)
users (1) ──────< (Many) purchase_order_revisions (approved_by_user_id)
users (1) ──────< (Many) supplier_quotations (requested_by_user_id)
users (1) ──────< (Many) invoice_po_matches (matched_by_user_id)
users (1) ──────< (Many) po_invoice_matches (matched_by_user_id)
users (1) ──────< (Many) goods_receipts (received_by_user_id)
users (1) ──────< (Many) three_way_matches (matched_by_user_id)
users (1) ──────< (Many) verification_findings (resolved_by_user_id)
users (1) ──────< (Many) verification_decisions (reviewer_user_id)
users (1) ──────< (Many) discrepancy_resolutions (resolved_by_user_id)
users (1) ──────< (Many) discrepancy_resolutions (approved_by_user_id)
users (1) ──────< (Many) procurement_audit_events (actor_user_id)

entities (1) ──────< (Many) purchase_orders (supplier_entity_id)
entities (1) ──────< (Many) purchase_orders (bill_to_entity_id)
entities (1) ──────< (Many) purchase_orders (ship_to_entity_id)
entities (1) ──────< (Many) supplier_quotations (supplier_entity_id)
entities (1) ──────< (Many) purchase_invoices (supplier_entity_id)
entities (1) ──────< (Many) purchase_invoices (supplier_alias_id → entity_aliases)
entities (1) ──────< (Many) discrepancy_resolutions (supplier_entity_id)

documents (1) ──────< (Many) purchase_invoices (document_id)

purchase_requisitions (1) ──────< (Many) purchase_requisition_items
purchase_requisitions (0..1) ──────< (Many) purchase_orders (converted_to_po_id)

purchase_orders (1) ──────< (Many) purchase_order_items
purchase_orders (1) ──────< (Many) purchase_order_revisions
purchase_orders (1) ──────< (Many) goods_receipts
purchase_orders (1) ──────< (Many) invoice_po_matches
purchase_orders (1) ──────< (Many) po_invoice_matches
purchase_orders (1) ──────< (Many) three_way_matches

purchase_invoices (1) ──────< (Many) purchase_invoice_items
purchase_invoices (1) ──────< (Many) invoice_po_matches
purchase_invoices (1) ──────< (Many) po_invoice_matches
purchase_invoices (1) ──────< (Many) three_way_matches

goods_receipts (1) ──────< (Many) goods_receipt_items
goods_receipts (1) ──────< (Many) three_way_matches

purchase_order_items (1) ──────< (Many) goods_receipt_items

po_invoice_matches (1) ──────< (Many) verification_findings
three_way_matches (1) ──────< (Many) verification_findings

verification_findings (1) ──────< (0..1) verification_decisions
verification_findings (0..1) ──────< (Many) discrepancy_resolutions

discrepancies (1) ──────< (Many) discrepancy_resolutions
```

---

## Performance Considerations

### Recommended Additional Indexes (Post-Migration)

```sql
-- For matching engine queries
CREATE INDEX idx_pi_matching ON purchase_invoices (organization_id, supplier_entity_id, invoice_date, total_amount)
    WHERE is_deleted = FALSE;

-- For PO lookup by supplier
CREATE INDEX idx_po_supplier_status ON purchase_orders (supplier_entity_id, status)
    WHERE is_deleted = FALSE;

-- For three-way match queries
CREATE INDEX idx_twm_status ON three_way_matches (overall_status, matched_at);

-- For discrepancy dashboard
CREATE INDEX idx_vf_dashboard ON verification_findings (organization_id, status, severity, detected_at)
    WHERE status IN ('open', 'acknowledged');
```

### Partitioning Strategy (Future)

For high-volume tenants, consider partitioning by `organization_id` or date ranges:
- `purchase_invoices` by `invoice_date` (monthly partitions)
- `procurement_audit_events` by `occurred_at` (monthly partitions)

---

## Migration Commands

```bash
# Apply migration
alembic upgrade 0019_purchaseverify

# Rollback
alembic downgrade 0018_entitylink

# View migration SQL
alembic upgrade 0019_purchaseverify --sql
```

---

## Version History

| Version | Date | Description |
|---------|------|-------------|
| 1.0 | 2026-12-08 | Initial migration 0019_purchaseverify |
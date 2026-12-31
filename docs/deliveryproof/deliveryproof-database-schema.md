# DeliveryProof Database Schema

## Migration: 0020_deliveryproof

This migration creates 30+ delivery verification tables for the DeliveryProof module. All tables are tenant-scoped via `organization_id` foreign key to `organizations.id` with Row-Level Security (RLS) policies.

---

## Table Definitions

### 1. shipments
```sql
CREATE TABLE shipments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE RESTRICT,
    supplier_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE RESTRICT,
    carrier_entity_id UUID REFERENCES entities(id) ON DELETE SET NULL,
    shipment_number VARCHAR(64) NOT NULL,
    shipment_number_normalized VARCHAR(64) NOT NULL,
    dispatch_date TIMESTAMPTZ NOT NULL,
    expected_delivery_date TIMESTAMPTZ,
    origin_address_id UUID REFERENCES entity_addresses(id) ON DELETE SET NULL,
    destination_address_id UUID REFERENCES entity_addresses(id) ON DELETE SET NULL,
    tracking_number VARCHAR(128),
    tracking_url VARCHAR(512),
    shipment_method VARCHAR(64),
    incoterms VARCHAR(32),
    status VARCHAR(32) NOT NULL DEFAULT 'planned'
        CHECK (status IN ('planned','dispatched','in_transit','delivery_attempted','delivered_carrier','exception','cancelled')),
    total_shipped_quantity NUMERIC(18,6) NOT NULL DEFAULT '0',
    notes TEXT,
    supplier_notes TEXT,
    created_by_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_ship_org_num UNIQUE (organization_id, shipment_number_normalized)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_ship_org` ON (organization_id)
- `ix_ship_po` ON (purchase_order_id)
- `ix_ship_sup` ON (supplier_entity_id)
- `ix_ship_car` ON (carrier_entity_id)
- `ix_ship_status` ON (status)
- `ix_ship_disp_dt` ON (dispatch_date)
- `ix_ship_trk` ON (tracking_number)

### 2. shipment_items
```sql
CREATE TABLE shipment_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id UUID NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    po_item_id UUID NOT NULL REFERENCES purchase_order_items(id) ON DELETE RESTRICT,
    line_number INTEGER NOT NULL,
    product_code VARCHAR(64),
    product_description VARCHAR(512) NOT NULL,
    quantity_shipped NUMERIC(18,6) NOT NULL,
    unit_of_measure VARCHAR(32),
    batch_number VARCHAR(64),
    serial_numbers JSONB,
    packaging_type VARCHAR(64),
    packages_count INTEGER,
    weight_kg NUMERIC(12,3),
    dimensions_cm JSONB,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_shpit_shp_line UNIQUE (shipment_id, line_number),
    CONSTRAINT ck_shpit_qty_pos CHECK (quantity_shipped > 0)
);
```
**Indexes:**
- `ix_shpit_shp` ON (shipment_id)
- `ix_shpit_poit` ON (po_item_id)
- `ix_shpit_batch` ON (batch_number)

### 3. shipment_events
```sql
CREATE TABLE shipment_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id UUID NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    event_type VARCHAR(64) NOT NULL
        CHECK (event_type IN ('picked_up','departed_facility','arrived_facility','out_for_delivery','delivery_attempted','delivered','exception','returned','delayed')),
    event_timestamp TIMESTAMPTZ NOT NULL,
    event_timestamp_timezone VARCHAR(64),
    location VARCHAR(255),
    location_address TEXT,
    description TEXT,
    source_system VARCHAR(64) NOT NULL,
    source_reference VARCHAR(128),
    raw_payload JSONB,
    confidence VARCHAR(16) NOT NULL DEFAULT 'high'
        CHECK (confidence IN ('high','medium','low')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_shpevt_shp` ON (shipment_id)
- `ix_shpevt_ts` ON (event_timestamp)
- `ix_shpevt_type` ON (event_type)

### 4. delivery_events
```sql
CREATE TABLE delivery_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    shipment_id UUID REFERENCES shipments(id) ON DELETE SET NULL,
    purchase_order_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    event_type VARCHAR(64) NOT NULL
        CHECK (event_type IN ('delivered','delivery_attempted','refused','returned','partial_delivery','exception')),
    reported_delivery_timestamp TIMESTAMPTZ NOT NULL,
    reported_delivery_timezone VARCHAR(64),
    delivery_location VARCHAR(255),
    delivery_address TEXT,
    recipient_name VARCHAR(255),
    recipient_role VARCHAR(64),
    signature_present BOOLEAN NOT NULL DEFAULT FALSE,
    signature_image_reference VARCHAR(512),
    electronic_acknowledgment VARCHAR(128),
    photo_evidence_references JSONB,
    gps_coordinates JSONB,
    carrier_notes TEXT,
    source_system VARCHAR(64) NOT NULL,
    source_reference VARCHAR(128) NOT NULL,
    raw_payload JSONB,
    confidence VARCHAR(16) NOT NULL DEFAULT 'high'
        CHECK (confidence IN ('high','medium','low')),
    matched_goods_receipt_id UUID REFERENCES goods_receipts(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_devt_org` ON (organization_id)
- `ix_devt_ship` ON (shipment_id)
- `ix_devt_po` ON (purchase_order_id)
- `ix_devt_rep_ts` ON (reported_delivery_timestamp)
- `ix_devt_type` ON (event_type)
- `ix_devt_grn` ON (matched_goods_receipt_id)

### 5. delivery_event_sources
```sql
CREATE TABLE delivery_event_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    delivery_event_id UUID NOT NULL REFERENCES delivery_events(id) ON DELETE CASCADE,
    document_id UUID REFERENCES documents(id) ON DELETE SET NULL,
    ocr_job_id UUID REFERENCES ocr_jobs(id) ON DELETE SET NULL,
    extraction_confidence NUMERIC(3,2),
    extraction_method VARCHAR(32),
    extracted_fields JSONB,
    reviewer_confirmed BOOLEAN,
    reviewer_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_deevt_src_evt` ON (delivery_event_id)
- `ix_deevt_src_doc` ON (document_id)

### 6. inspection_records
```sql
CREATE TABLE inspection_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    goods_receipt_id UUID NOT NULL REFERENCES goods_receipts(id) ON DELETE CASCADE,
    goods_receipt_item_id UUID NOT NULL REFERENCES goods_receipt_items(id) ON DELETE CASCADE,
    inspection_number VARCHAR(64) NOT NULL,
    inspection_type VARCHAR(32) NOT NULL DEFAULT 'standard'
        CHECK (inspection_type IN ('standard','incoming_quality','first_article','regulatory','custom')),
    inspection_status VARCHAR(32) NOT NULL DEFAULT 'pending'
        CHECK (inspection_status IN ('pending','in_progress','completed','skipped')),
    inspector_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    inspection_date TIMESTAMPTZ,
    inspection_location VARCHAR(255),
    overall_condition VARCHAR(32)
        CHECK (overall_condition IN ('acceptable','minor_defects','major_defects','damaged','destroyed')),
    quantity_inspected NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_accepted NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_rejected NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_quarantined NUMERIC(18,6) NOT NULL DEFAULT '0',
    defect_descriptions JSONB,
    acceptance_criteria_ref VARCHAR(128),
    passed_acceptance_criteria BOOLEAN,
    inspection_photos JSONB,
    inspection_documents JSONB,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_insp_qty_nonneg CHECK (quantity_inspected >= 0 AND quantity_accepted >= 0 AND quantity_rejected >= 0 AND quantity_quarantined >= 0),
    CONSTRAINT ck_insp_qty_sum CHECK (quantity_accepted + quantity_rejected + quantity_quarantined <= quantity_inspected)
);
```
**Indexes:**
- `ix_insp_org` ON (organization_id)
- `ix_insp_grn` ON (goods_receipt_id)
- `ix_insp_grnit` ON (goods_receipt_item_id)
- `ix_insp_insp` ON (inspector_user_id)
- `ix_insp_dt` ON (inspection_date)
- `ix_insp_status` ON (inspection_status)

### 7. acceptance_records
```sql
CREATE TABLE acceptance_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    goods_receipt_id UUID NOT NULL REFERENCES goods_receipts(id) ON DELETE CASCADE,
    goods_receipt_item_id UUID REFERENCES goods_receipt_items(id) ON DELETE CASCADE,
    acceptance_type VARCHAR(32) NOT NULL
        CHECK (acceptance_type IN ('full_acceptance','partial_acceptance','conditional_acceptance','rejection','return_to_supplier')),
    decision VARCHAR(32) NOT NULL
        CHECK (decision IN ('accepted','rejected','conditional','on_hold')),
    quantity_accepted NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_rejected NUMERIC(18,6) NOT NULL DEFAULT '0',
    reviewer_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    review_notes TEXT,
    conditions JSONB,
    based_on_inspection_ids JSONB,
    requires_return_authorization BOOLEAN NOT NULL DEFAULT FALSE,
    return_authorization_number VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_acpt_qty_nonneg CHECK (quantity_accepted >= 0 AND quantity_rejected >= 0)
);
```
**Indexes:**
- `ix_acpt_org` ON (organization_id)
- `ix_acpt_grn` ON (goods_receipt_id)
- `ix_acpt_grnit` ON (goods_receipt_item_id)
- `ix_acpt_rev` ON (reviewer_user_id)
- `ix_acpt_dec` ON (decision)

### 8. service_agreements
```sql
CREATE TABLE service_agreements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    purchase_order_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    supplier_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE RESTRICT,
    agreement_number VARCHAR(64) NOT NULL,
    agreement_number_normalized VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    service_category VARCHAR(64)
        CHECK (service_category IN ('maintenance','consulting','software','cleaning','inspection','installation','other')),
    service_location_id UUID REFERENCES entity_addresses(id) ON DELETE SET NULL,
    start_date TIMESTAMPTZ NOT NULL,
    end_date TIMESTAMPTZ,
    is_recurring BOOLEAN NOT NULL DEFAULT FALSE,
    recurrence_pattern VARCHAR(64)
        CHECK (recurrence_pattern IN ('daily','weekly','monthly','quarterly','annually','custom')),
    recurrence_config JSONB,
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    total_contract_value NUMERIC(19,4),
    billing_frequency VARCHAR(32)
        CHECK (billing_frequency IN ('per_milestone','monthly','quarterly','upon_completion')),
    requires_formal_acceptance BOOLEAN NOT NULL DEFAULT TRUE,
    acceptance_criteria TEXT,
    auto_accept_after_days INTEGER,
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','active','suspended','completed','terminated','expired')),
    created_by_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_svcagr_org_num UNIQUE (organization_id, agreement_number_normalized)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_svagr_org` ON (organization_id)
- `ix_svagr_po` ON (purchase_order_id)
- `ix_svagr_sup` ON (supplier_entity_id)
- `ix_svagr_status` ON (status)

### 9. service_milestones
```sql
CREATE TABLE service_milestones (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    service_agreement_id UUID NOT NULL REFERENCES service_agreements(id) ON DELETE CASCADE,
    milestone_number VARCHAR(32) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    expected_deliverables JSONB,
    completion_criteria TEXT,
    planned_start_date TIMESTAMPTZ,
    planned_end_date TIMESTAMPTZ,
    actual_start_date TIMESTAMPTZ,
    actual_end_date TIMESTAMPTZ,
    period_start TIMESTAMPTZ,
    period_end TIMESTAMPTZ,
    period_sequence INTEGER,
    status VARCHAR(32) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','in_progress','submitted','under_review','accepted','rejected','on_hold','cancelled')),
    requires_acceptance BOOLEAN NOT NULL DEFAULT TRUE,
    acceptance_criteria TEXT,
    auto_accept_after_days INTEGER,
    milestone_value NUMERIC(19,4),
    billing_trigger BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_svms_agr_num UNIQUE (service_agreement_id, milestone_number)
);
```
**Indexes:**
- `ix_svms_org` ON (organization_id)
- `ix_svms_agr` ON (service_agreement_id)
- `ix_svms_status` ON (status)
- `ix_svms_per` ON (period_start, period_end)
- `ix_svms_seq` ON (period_sequence)

### 10. service_work_records
```sql
CREATE TABLE service_work_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    service_milestone_id UUID NOT NULL REFERENCES service_milestones(id) ON DELETE CASCADE,
    service_provider_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE RESTRICT,
    work_reference VARCHAR(128) NOT NULL,
    work_reference_normalized VARCHAR(128) NOT NULL,
    work_start_timestamp TIMESTAMPTZ,
    work_end_timestamp TIMESTAMPTZ,
    personnel JSONB,
    total_hours NUMERIC(10,2),
    work_description TEXT NOT NULL,
    deliverables_produced JSONB,
    completion_statement TEXT,
    claimed_completion_pct NUMERIC(5,2)
        CHECK (claimed_completion_pct IS NULL OR (claimed_completion_pct >= 0 AND claimed_completion_pct <= 100)),
    supporting_documents JSONB,
    evidence_ocr_job_ids JSONB,
    status VARCHAR(32) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','submitted','under_review','additional_info_requested','accepted','rejected')),
    submitted_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    submitted_at TIMESTAMPTZ,
    reviewer_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_svcwork_org_ms_ref UNIQUE (organization_id, service_milestone_id, work_reference_normalized)
        DEFERRABLE INITIALLY DEFERRED
);
```
**Indexes:**
- `ix_svwk_org` ON (organization_id)
- `ix_svwk_ms` ON (service_milestone_id)
- `ix_svwk_prov` ON (service_provider_entity_id)
- `ix_svwk_status` ON (status)
- `ix_svwk_subdt` ON (submitted_at)

### 11. service_acceptances
```sql
CREATE TABLE service_acceptances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    service_work_record_id UUID NOT NULL REFERENCES service_work_records(id) ON DELETE CASCADE,
    service_milestone_id UUID NOT NULL REFERENCES service_milestones(id) ON DELETE CASCADE,
    acceptance_type VARCHAR(32) NOT NULL
        CHECK (acceptance_type IN ('full_acceptance','partial_acceptance','conditional_acceptance','rejection','revision_required')),
    decision VARCHAR(32) NOT NULL
        CHECK (decision IN ('accepted','rejected','conditional','revision_required')),
    accepted_completion_pct NUMERIC(5,2)
        CHECK (accepted_completion_pct IS NULL OR (accepted_completion_pct >= 0 AND accepted_completion_pct <= 100)),
    accepted_value NUMERIC(19,4),
    reviewer_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    review_notes TEXT,
    conditions JSONB,
    revision_requirements TEXT,
    based_on_evidence_ids JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_svacp_org` ON (organization_id)
- `ix_svacp_wk` ON (service_work_record_id)
- `ix_svacp_ms` ON (service_milestone_id)
- `ix_svacp_rev` ON (reviewer_user_id)
- `ix_svacp_dec` ON (decision)

### 12. delivery_evidence
```sql
CREATE TABLE delivery_evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE RESTRICT,
    ocr_job_id UUID REFERENCES ocr_jobs(id) ON DELETE SET NULL,
    evidence_type VARCHAR(64) NOT NULL
        CHECK (evidence_type IN ('delivery_challan','goods_receipt_note','proof_of_delivery','carrier_confirmation','dispatch_record','packing_list','inspection_report','signed_acknowledgment','service_completion_certificate','work_report','timesheet','acceptance_certificate','other')),
    evidence_type_confidence NUMERIC(3,2) NOT NULL DEFAULT '0'
        CHECK (evidence_type_confidence >= 0 AND evidence_type_confidence <= 1),
    supplier_name VARCHAR(255),
    supplier_tax_id VARCHAR(64),
    buyer_name VARCHAR(255),
    shipment_reference VARCHAR(128),
    shipment_reference_normalized VARCHAR(128),
    purchase_order_reference VARCHAR(128),
    purchase_order_reference_normalized VARCHAR(128),
    delivery_reference VARCHAR(128),
    delivery_date TIMESTAMPTZ,
    delivery_location VARCHAR(255),
    recipient_name VARCHAR(255),
    recipient_role VARCHAR(64),
    signature_detected BOOLEAN NOT NULL DEFAULT FALSE,
    signature_confidence NUMERIC(3,2),
    extracted_items JSONB,
    status VARCHAR(32) NOT NULL DEFAULT 'extracted'
        CHECK (status IN ('extracted','classified','mapped','verified','disputed','rejected')),
    extraction_method VARCHAR(32)
        CHECK (extraction_method IN ('rule_based','tesseract','pdf_text','hybrid')),
    extraction_confidence NUMERIC(3,2),
    extraction_revision INTEGER NOT NULL DEFAULT 1,
    checksum_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_devid_org` ON (organization_id)
- `ix_devid_doc` ON (document_id)
- `ix_devid_ocr` ON (ocr_job_id)
- `ix_devid_type` ON (evidence_type)
- `ix_devid_shipref` ON (shipment_reference_normalized)
- `ix_devid_poref` ON (purchase_order_reference_normalized)
- `ix_devid_deldt` ON (delivery_date)
- `ix_devid_status` ON (status)

### 13. evidence_mappings
```sql
CREATE TABLE evidence_mappings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    delivery_evidence_id UUID NOT NULL REFERENCES delivery_evidence(id) ON DELETE CASCADE,
    target_entity_type VARCHAR(64) NOT NULL
        CHECK (target_entity_type IN ('shipment','shipment_item','goods_receipt','goods_receipt_item','inspection_record','acceptance_record','service_agreement','service_milestone','service_work_record','service_acceptance','delivery_event')),
    target_entity_id UUID NOT NULL,
    mapped_fields JSONB,
    mapping_method VARCHAR(32) NOT NULL DEFAULT 'automatic'
        CHECK (mapping_method IN ('automatic','manual','confirmed')),
    confidence NUMERIC(3,2) NOT NULL DEFAULT '0'
        CHECK (confidence >= 0 AND confidence <= 1),
    reviewer_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    reviewer_confirmed BOOLEAN,
    reviewer_notes TEXT,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_evmap_org` ON (organization_id)
- `ix_evmap_evid` ON (delivery_evidence_id)
- `ix_evmap_tgt` ON (target_entity_type, target_entity_id)
- `ix_evmap_meth` ON (mapping_method)

### 14. evidence_provenance
```sql
CREATE TABLE evidence_provenance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    delivery_evidence_id UUID NOT NULL REFERENCES delivery_evidence(id) ON DELETE CASCADE UNIQUE,
    original_document_id UUID NOT NULL REFERENCES documents(id) ON DELETE RESTRICT,
    document_version INTEGER NOT NULL DEFAULT 1,
    document_checksum_sha256 VARCHAR(64) NOT NULL,
    document_uploaded_by_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    document_uploaded_at TIMESTAMPTZ NOT NULL,
    ocr_job_id UUID REFERENCES ocr_jobs(id) ON DELETE SET NULL,
    ocr_attempt_id UUID REFERENCES ocr_attempts(id) ON DELETE SET NULL,
    ocr_provider VARCHAR(64),
    ocr_provider_version VARCHAR(64),
    extraction_timestamp TIMESTAMPTZ NOT NULL,
    extraction_schema_version VARCHAR(16) NOT NULL,
    evidence_checksum_sha256 VARCHAR(64) NOT NULL,
    evidence_modified BOOLEAN NOT NULL DEFAULT FALSE,
    last_integrity_check_at TIMESTAMPTZ,
    integrity_check_result VARCHAR(32)
        CHECK (integrity_check_result IN ('verified','modified','corrupted','unavailable')),
    authenticity_indicators JSONB,
    authenticity_score NUMERIC(3,2)
        CHECK (authenticity_score IS NULL OR (authenticity_score >= 0 AND authenticity_score <= 1)),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 15. delivery_timeline_events
```sql
CREATE TABLE delivery_timeline_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    purchase_order_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    shipment_id UUID REFERENCES shipments(id) ON DELETE SET NULL,
    event_category VARCHAR(64) NOT NULL
        CHECK (event_category IN ('dispatch','transit','carrier_delivery','receipt','inspection','acceptance','service_start','service_milestone','service_acceptance')),
    event_type VARCHAR(64) NOT NULL,
    event_timestamp TIMESTAMPTZ NOT NULL,
    event_timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
    source_type VARCHAR(64) NOT NULL
        CHECK (source_type IN ('shipment_event','delivery_event','goods_receipt','inspection_record','acceptance_record','service_work_record','service_acceptance','manual_entry')),
    source_entity_id UUID NOT NULL,
    source_reliability VARCHAR(16) NOT NULL DEFAULT 'medium'
        CHECK (source_reliability IN ('high','medium','low')),
    description TEXT NOT NULL,
    location VARCHAR(255),
    actor VARCHAR(255),
    actor_role VARCHAR(64),
    confidence NUMERIC(3,2) NOT NULL DEFAULT '0.5'
        CHECK (confidence >= 0 AND confidence <= 1),
    event_metadata JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_deltl_org` ON (organization_id)
- `ix_deltl_po` ON (purchase_order_id)
- `ix_deltl_ship` ON (shipment_id)
- `ix_deltl_ts` ON (event_timestamp)
- `ix_deltl_cat` ON (event_category)
- `ix_deltl_src` ON (source_type, source_entity_id)

### 16. event_source_reliability
```sql
CREATE TABLE event_source_reliability (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    source_type VARCHAR(64) NOT NULL,
    source_system VARCHAR(64),
    default_reliability VARCHAR(16) NOT NULL DEFAULT 'medium'
        CHECK (default_reliability IN ('high','medium','low')),
    reliability_factors JSONB,
    last_assessed_at TIMESTAMPTZ,
    assessed_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_evtsrc_org_type_sys UNIQUE (organization_id, source_type, source_system)
);
```
**Indexes:**
- `ix_esr_org` ON (organization_id)

### 17. delivery_verification_jobs
```sql
CREATE TABLE delivery_verification_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    purchase_order_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    verification_type VARCHAR(32) NOT NULL
        CHECK (verification_type IN ('goods_receipt','service_completion','full_delivery','scheduled_batch')),
    status VARCHAR(32) NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','running','completed','failed','partial')),
    initiated_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    config_snapshot JSONB,
    total_entities_checked INTEGER NOT NULL DEFAULT 0,
    matches_found INTEGER NOT NULL DEFAULT 0,
    discrepancies_found INTEGER NOT NULL DEFAULT 0,
    critical_discrepancies INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_dvjob_org` ON (organization_id)
- `ix_dvjob_po` ON (purchase_order_id)
- `ix_dvjob_status` ON (status)
- `ix_dvjob_created` ON (created_at)

### 18. delivery_match_results
```sql
CREATE TABLE delivery_match_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    verification_job_id UUID NOT NULL REFERENCES delivery_verification_jobs(id) ON DELETE CASCADE,
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    matched_entity_type VARCHAR(64) NOT NULL
        CHECK (matched_entity_type IN ('goods_receipt','service_acceptance','shipment')),
    matched_entity_id UUID NOT NULL,
    match_type VARCHAR(32) NOT NULL
        CHECK (match_type IN ('exact','fuzzy','manual','system_suggested')),
    match_confidence NUMERIC(3,2) NOT NULL
        CHECK (match_confidence >= 0 AND match_confidence <= 1),
    match_criteria JSONB,
    status VARCHAR(32) NOT NULL DEFAULT 'proposed'
        CHECK (status IN ('proposed','confirmed','rejected','superseded')),
    confirmed_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_dmatch_org` ON (organization_id)
- `ix_dmatch_job` ON (verification_job_id)
- `ix_dmatch_po` ON (purchase_order_id)
- `ix_dmatch_ent` ON (matched_entity_type, matched_entity_id)

### 19. fulfilment_reconciliation
```sql
CREATE TABLE fulfilment_reconciliation (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    purchase_order_id UUID NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    po_item_id UUID NOT NULL REFERENCES purchase_order_items(id) ON DELETE CASCADE,
    quantity_ordered NUMERIC(18,6) NOT NULL,
    quantity_shipped NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_received NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_inspected NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_accepted NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_rejected NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_outstanding NUMERIC(18,6) NOT NULL DEFAULT '0',
    quantity_excess NUMERIC(18,6) NOT NULL DEFAULT '0',
    shipped_pct NUMERIC(5,2) NOT NULL DEFAULT '0',
    received_pct NUMERIC(5,2) NOT NULL DEFAULT '0',
    accepted_pct NUMERIC(5,2) NOT NULL DEFAULT '0',
    fulfilment_status VARCHAR(32) NOT NULL DEFAULT 'pending'
        CHECK (fulfilment_status IN ('pending','partially_shipped','shipped','partially_received','received','partially_accepted','fully_accepted','over_delivered','disputed')),
    last_calculated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    calculation_version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_fulfil_po_item UNIQUE (purchase_order_id, po_item_id),
    CONSTRAINT ck_fulfil_qty_nonneg CHECK (quantity_ordered >= 0 AND quantity_shipped >= 0 AND quantity_received >= 0 AND quantity_inspected >= 0 AND quantity_accepted >= 0 AND quantity_rejected >= 0)
);
```
**Indexes:**
- `ix_fulfil_org` ON (organization_id)
- `ix_fulfil_po` ON (purchase_order_id)
- `ix_fulfil_status` ON (fulfilment_status)

### 20. delivery_discrepancies
```sql
CREATE TABLE delivery_discrepancies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    verification_job_id UUID REFERENCES delivery_verification_jobs(id) ON DELETE SET NULL,
    discrepancy_code VARCHAR(64) NOT NULL,
    discrepancy_category VARCHAR(32) NOT NULL
        CHECK (discrepancy_category IN ('shipment','receipt','inspection','acceptance','service','evidence','timeline')),
    severity VARCHAR(16) NOT NULL DEFAULT 'warning'
        CHECK (severity IN ('info','warning','error','critical')),
    purchase_order_id UUID REFERENCES purchase_orders(id) ON DELETE SET NULL,
    affected_entity_type VARCHAR(64),
    affected_entity_id UUID,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    source_records JSONB,
    conflicting_values JSONB,
    quantity_impact NUMERIC(18,6),
    financial_impact NUMERIC(19,4),
    financial_impact_currency VARCHAR(3),
    triggered_rule_code VARCHAR(64),
    triggered_rule_metadata JSONB,
    status VARCHAR(32) NOT NULL DEFAULT 'open'
        CHECK (status IN ('open','acknowledged','investigating','resolved','waived','escalated','false_positive')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_ddisc_org` ON (organization_id)
- `ix_ddisc_job` ON (verification_job_id)
- `ix_ddisc_po` ON (purchase_order_id)
- `ix_ddisc_cat` ON (discrepancy_category)
- `ix_ddisc_sev` ON (severity)
- `ix_ddisc_status` ON (status)
- `ix_ddisc_code` ON (discrepancy_code)

### 21. delivery_verification_decisions
```sql
CREATE TABLE delivery_verification_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    discrepancy_id UUID NOT NULL REFERENCES delivery_discrepancies(id) ON DELETE CASCADE,
    decision VARCHAR(32) NOT NULL
        CHECK (decision IN ('accepted','corrected','waived','escalated','deferred','false_positive','requires_additional_evidence')),
    corrected_values JSONB,
    reviewer_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    review_notes TEXT,
    requires_follow_up BOOLEAN NOT NULL DEFAULT FALSE,
    follow_up_due_date TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_dvdec_org` ON (organization_id)
- `ix_dvdec_disc` ON (discrepancy_id)
- `ix_dvdec_rev` ON (reviewer_user_id)

### 22. delivery_audit_events
```sql
CREATE TABLE delivery_audit_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type VARCHAR(64) NOT NULL,
    actor_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    entity_type VARCHAR(64) NOT NULL,
    entity_id UUID NOT NULL,
    correlation_id VARCHAR(64),
    reason_code VARCHAR(64),
    previous_values JSONB,
    new_values JSONB,
    outcome VARCHAR(16) NOT NULL
        CHECK (outcome IN ('success','denied','failure')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
**Indexes:**
- `ix_daud_org_tm` ON (organization_id, occurred_at)
- `ix_daud_ent_tm` ON (entity_type, entity_id, occurred_at)
- `ix_daud_corr` ON (correlation_id)
- `ix_daud_type` ON (event_type)

### 23. delivery_status_history
```sql
CREATE TABLE delivery_status_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    entity_type VARCHAR(64) NOT NULL,
    entity_id UUID NOT NULL,
    from_status VARCHAR(32),
    to_status VARCHAR(32) NOT NULL,
    transition_reason VARCHAR(128),
    transitioned_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    transitioned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    transition_metadata JSONB
);
```
**Indexes:**
- `ix_dst_org` ON (organization_id)
- `ix_dst_ent` ON (entity_type, entity_id)
- `ix_dst_time` ON (transitioned_at)

---

## Row-Level Security (RLS)

All delivery tables have RLS policies keyed on `organization_id`:

```sql
-- Example RLS policy (applied to all delivery tables)
ALTER TABLE shipments ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON shipments
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

The `app.tenant_id` session variable is set by the application middleware for each request.

---

## Foreign Key Relationships

```
organizations (1) ──────< (Many) shipments
organizations (1) ──────< (Many) delivery_events
organizations (1) ──────< (Many) inspection_records
organizations (1) ──────< (Many) acceptance_records
organizations (1) ──────< (Many) service_agreements
organizations (1) ──────< (Many) service_milestones
organizations (1) ──────< (Many) service_work_records
organizations (1) ──────< (Many) service_acceptances
organizations (1) ──────< (Many) delivery_evidence
organizations (1) ──────< (Many) evidence_mappings
organizations (1) ──────< (Many) evidence_provenance
organizations (1) ──────< (Many) delivery_timeline_events
organizations (1) ──────< (Many) event_source_reliability
organizations (1) ──────< (Many) delivery_verification_jobs
organizations (1) ──────< (Many) delivery_match_results
organizations (1) ──────< (Many) fulfilment_reconciliation
organizations (1) ──────< (Many) delivery_discrepancies
organizations (1) ──────< (Many) delivery_verification_decisions
organizations (1) ──────< (Many) delivery_audit_events
organizations (1) ──────< (Many) delivery_status_history

users (1) ──────< (Many) shipments (created_by_user_id)
users (1) ──────< (Many) inspection_records (inspector_user_id)
users (1) ──────< (Many) acceptance_records (reviewer_user_id)
users (1) ──────< (Many) service_agreements (created_by_user_id)
users (1) ──────< (Many) service_work_records (submitted_by_user_id)
users (1) ──────< (Many) service_acceptances (reviewer_user_id)
users (1) ──────< (Many) evidence_mappings (reviewer_user_id)
users (1) ──────< (Many) event_source_reliability (assessed_by_user_id)
users (1) ──────< (Many) delivery_verification_jobs (initiated_by_user_id)
users (1) ──────< (Many) delivery_match_results (confirmed_by_user_id)
users (1) ──────< (Many) delivery_verification_decisions (reviewer_user_id)
users (1) ──────< (Many) delivery_audit_events (actor_user_id)
users (1) ──────< (Many) delivery_status_history (transitioned_by_user_id)

entities (1) ──────< (Many) shipments (supplier_entity_id)
entities (1) ──────< (Many) shipments (carrier_entity_id)
entities (1) ──────< (Many) service_agreements (supplier_entity_id)
entities (1) ──────< (Many) service_work_records (service_provider_entity_id)

entity_addresses (1) ──────< (Many) shipments (origin_address_id)
entity_addresses (1) ──────< (Many) shipments (destination_address_id)
entity_addresses (1) ──────< (Many) service_agreements (service_location_id)

documents (1) ──────< (Many) delivery_evidence (document_id)
documents (1) ──────< (Many) delivery_event_sources (document_id)

ocr_jobs (1) ──────< (Many) delivery_evidence (ocr_job_id)
ocr_jobs (1) ──────< (Many) delivery_event_sources (ocr_job_id)
ocr_jobs (1) ──────< (Many) service_work_records (evidence_ocr_job_ids)
ocr_attempts (1) ──────< (Many) evidence_provenance (ocr_attempt_id)

purchase_orders (1) ──────< (Many) shipments
purchase_orders (1) ──────< (Many) delivery_events
purchase_orders (1) ──────< (Many) fulfilment_reconciliation
purchase_orders (1) ──────< (Many) delivery_discrepancies
purchase_orders (1) ──────< (Many) delivery_verification_jobs
purchase_orders (1) ──────< (Many) delivery_match_results
purchase_orders (1) ──────< (Many) delivery_timeline_events

purchase_order_items (1) ──────< (Many) shipment_items
purchase_order_items (1) ──────< (Many) fulfilment_reconciliation

goods_receipts (1) ──────< (Many) inspection_records
goods_receipts (1) ──────< (Many) acceptance_records
goods_receipts (1) ──────< (Many) delivery_events (matched_goods_receipt_id)

goods_receipt_items (1) ──────< (Many) inspection_records
goods_receipt_items (1) ──────< (Many) acceptance_records

service_agreements (1) ──────< (Many) service_milestones
service_milestones (1) ──────< (Many) service_work_records
service_milestones (1) ──────< (Many) service_acceptances
service_work_records (1) ──────< (Many) service_acceptances

delivery_evidence (1) ──────< (Many) evidence_mappings
delivery_evidence (1) ──────< (One) evidence_provenance

delivery_verification_jobs (1) ──────< (Many) delivery_match_results
delivery_verification_jobs (1) ──────< (Many) delivery_discrepancies
delivery_discrepancies (1) ──────< (Many) delivery_verification_decisions
```

---

## Performance Considerations

### Recommended Additional Indexes (Post-Migration)

```sql
-- For matching engine queries
CREATE INDEX idx_shipment_matching ON shipments (organization_id, supplier_entity_id, dispatch_date, total_shipped_quantity)
    WHERE is_deleted = FALSE;

-- For PO lookup by supplier
CREATE INDEX idx_delivery_event_matching ON delivery_events (organization_id, purchase_order_id, reported_delivery_timestamp);

-- For timeline queries
CREATE INDEX idx_timeline_po_category ON delivery_timeline_events (purchase_order_id, event_category, event_timestamp);

-- For discrepancy dashboard
CREATE INDEX idx_discrepancy_dashboard ON delivery_discrepancies (organization_id, status, severity, created_at)
    WHERE status IN ('open', 'acknowledged', 'investigating');

-- For service work lookups
CREATE INDEX idx_service_work_milestone ON service_work_records (service_milestone_id, status);
```

### Partitioning Strategy (Future)

For high-volume tenants, consider partitioning by `organization_id` or date ranges:
- `delivery_audit_events` by `occurred_at` (monthly partitions)
- `delivery_timeline_events` by `event_timestamp` (monthly partitions)
- `shipment_events` by `event_timestamp` (monthly partitions)

---

## Migration Commands

```bash
# Apply migration
alembic upgrade 0020_deliveryproof

# Rollback
alembic downgrade 0019_purchaseverify

# View migration SQL
alembic upgrade 0020_deliveryproof --sql
```

---

## Version History

| Version | Date | Description |
|---------|------|-------------|
| 1.0 | 2026-12-09 | Initial migration 0020_deliveryproof |
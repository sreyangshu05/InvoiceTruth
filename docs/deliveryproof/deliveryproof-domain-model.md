# DeliveryProof Domain Model

## Overview

This document describes the core domain model for the DeliveryProof module (Phase 10) of InvoiceTruth. The domain model implements a complete delivery evidence verification system with separate workflows for goods delivery/receipt and service completion/acceptance, integrating with DocumentHub, TruthOCR, EntityLink, and PurchaseVerify.

---

## Core Principles

1. **Carrier delivery claims ≠ buyer receipt ≠ buyer acceptance**
2. **Submitted service work ≠ verified completion ≠ accepted completion**
3. **Evidence provenance preserved**: DocumentHub → TruthOCR → Evidence → Verification
4. **All quantity calculations use deterministic Decimal arithmetic**
5. **All tables tenant-scoped via `organization_id` with RLS**
6. **Soft-delete pattern on all mutable tables**

---

## Domain Boundaries

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DELIVERYPROOF DOMAIN                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  GOODS FLOW:                                                                │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐    │
│  │  Purchase   │   │  Shipment   │   │  Carrier    │   │  Delivery   │    │
│  │   Order     │──►│  (Dispatch) │──►│  In Transit │──►│  Attempted  │    │
│  └─────────────┘   └─────────────┘   └─────────────┘   └──────┬──────┘    │
│                                                                │           │
│                                                                ▼           │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐    │
│  │  Goods      │   │  Inspection │   │  Acceptance │   │  Verified   │    │
│  │  Receipt    │◄──│  (Internal) │──►│  Decision   │──►│  Fulfilment │    │
│  └─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘    │
│                                                                             │
│  SERVICE FLOW:                                                              │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐    │
│  │  Service    │   │  Milestone  │   │  Work       │   │  Completion │    │
│  │  Agreement  │──►│  Schedule   │──►│  Performed  │──►│  Claimed    │    │
│  └─────────────┘   └─────────────┘   └─────────────┘   └──────┬──────┘    │
│                                                                │           │
│                                                                ▼           │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐    │
│  │  Evidence   │   │  Review &   │   │  Acceptance │   │  Verified   │    │
│  │  Submitted  │◄──│  Validation │──►│  Decision   │──►│  Completion │    │
│  └─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘    │
│                                                                             │
│  EVIDENCE LAYER (cuts across both):                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ DocumentHub (storage) → TruthOCR (extraction) → Evidence Mapping    │   │
│  │ → Provenance Tracking → Timeline Reconstruction → Verification      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Entity Definitions

### Shipment & Dispatch Management

#### Shipment
Represents a supplier's dispatch of goods against a purchase order. One PO can have multiple shipments.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `purchase_order_id` | UUID | Reference PO (FK → purchase_orders) |
| `supplier_entity_id` | UUID | Supplier (FK → entities) |
| `carrier_entity_id` | UUID | Carrier if known (FK → entities) |
| `shipment_number` | String(64) | Supplier's dispatch reference |
| `shipment_number_normalized` | String(64) | Normalized for matching |
| `dispatch_date` | DateTime | When goods were dispatched |
| `expected_delivery_date` | DateTime | Expected delivery per carrier |
| `origin_address_id` | UUID | Dispatch origin (FK → entity_addresses) |
| `destination_address_id` | UUID | Delivery destination (FK → entity_addresses) |
| `tracking_number` | String(128) | Carrier tracking number |
| `tracking_url` | String(512) | Carrier tracking URL |
| `shipment_method` | String(64) | air \| ground \| sea \| courier |
| `incoterms` | String(32) | FOB \| CIF \| DAP \| DDP |
| `status` | String(32) | planned \| dispatched \| in_transit \| delivery_attempted \| delivered_carrier \| exception \| cancelled |
| `total_shipped_quantity` | Numeric(18,6) | Sum of line quantities |
| `notes` | Text | Internal notes |
| `supplier_notes` | Text | Supplier notes |
| `created_by_user_id` | UUID | Creator (FK → users) |
| `created_at` / `updated_at` | DateTime | Timestamps |
| `is_deleted` / `deleted_at` | Boolean / DateTime | Soft delete |

#### ShipmentItem
Line items within a shipment.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `shipment_id` | UUID | Parent shipment (FK → shipments) |
| `po_item_id` | UUID | Reference PO item (FK → purchase_order_items) |
| `line_number` | Integer | Line number in shipment |
| `product_code` | String(64) | Product/SKU |
| `product_description` | String(512) | Description |
| `quantity_shipped` | Numeric(18,6) | Shipped quantity |
| `unit_of_measure` | String(32) | UOM |
| `batch_number` | String(64) | Batch/lot |
| `serial_numbers` | JSONB | Array of serial numbers |
| `packaging_type` | String(64) | pallet \| carton \| drum |
| `packages_count` | Integer | Number of packages |
| `weight_kg` | Numeric(12,3) | Weight |
| `dimensions_cm` | JSONB | {length, width, height} |

#### ShipmentEvent
Carrier tracking events for a shipment.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `shipment_id` | UUID | Parent shipment (FK → shipments) |
| `event_type` | String(64) | picked_up \| departed_facility \| arrived_facility \| out_for_delivery \| delivery_attempted \| delivered \| exception \| returned \| delayed |
| `event_timestamp` | DateTime | When event occurred (carrier time) |
| `event_timestamp_timezone` | String(64) | IANA timezone |
| `location` | String(255) | Facility name |
| `location_address` | Text | Full address |
| `description` | Text | Carrier description |
| `source_system` | String(64) | carrier_api \| manual_entry \| edi \| email_parse |
| `source_reference` | String(128) | Carrier's external ID |
| `raw_payload` | JSONB | Original carrier payload |
| `confidence` | String(16) | high \| medium \| low |

---

### Delivery Events (Carrier-Reported)

#### DeliveryEvent
Carrier's claim of delivery — NOT the buyer's receipt. Critical distinction.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `shipment_id` | UUID | Link to shipment if known |
| `purchase_order_id` | UUID | Link to PO if shipment unknown |
| `event_type` | String(64) | delivered \| delivery_attempted \| refused \| returned \| partial_delivery \| exception |
| `reported_delivery_timestamp` | DateTime | Carrier-reported delivery time |
| `reported_delivery_timezone` | String(64) | IANA timezone |
| `delivery_location` | String(255) | Location per carrier |
| `delivery_address` | Text | Full address |
| `recipient_name` | String(255) | Person who received per carrier |
| `recipient_role` | String(64) | employee \| security \| reception \| unknown |
| `signature_present` | Boolean | Carrier reports signature |
| `signature_image_reference` | String(512) | Signature image ref |
| `electronic_acknowledgment` | String(128) | E-acknowledgment ID |
| `photo_evidence_references` | JSONB | Delivery photo refs |
| `gps_coordinates` | JSONB | {lat, lon, accuracy_m} |
| `carrier_notes` | Text | Carrier notes |
| `source_system` | String(64) | carrier_api \| carrier_portal \| edi \| email_parse \| manual_entry |
| `source_reference` | String(128) | External ID in carrier system |
| `raw_payload` | JSONB | Original payload |
| `confidence` | String(16) | high \| medium \| low |
| `matched_goods_receipt_id` | UUID | Link to internal GRN if matched |

#### DeliveryEventSource
Evidence source linking delivery events to documents/OCR.

| Field | Type | Description |
|-------|------|-------------|
| `delivery_event_id` | UUID | FK → delivery_events |
| `document_id` | UUID | Source document (FK → documents) |
| `ocr_job_id` | UUID | TruthOCR job (FK → ocr_jobs) |
| `extraction_confidence` | Numeric(3,2) | Extraction confidence |
| `extraction_method` | String(32) | rule_based \| tesseract \| pdf_text \| hybrid |
| `extracted_fields` | JSONB | Extracted supporting fields |
| `reviewer_confirmed` | Boolean | Human confirmed this evidence |
| `reviewer_user_id` | UUID | Reviewer (FK → users) |

---

### Goods Receipt & Inspection (Enhanced from PurchaseVerify)

#### InspectionRecord
Quality inspection record — separate from receipt. Receipt records quantities; inspection records condition and acceptance.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `goods_receipt_id` | UUID | Parent GRN (FK → goods_receipts) |
| `goods_receipt_item_id` | UUID | GRN line (FK → goods_receipt_items) |
| `inspection_number` | String(64) | Internal inspection reference |
| `inspection_type` | String(32) | standard \| incoming_quality \| first_article \| regulatory \| custom |
| `inspection_status` | String(32) | pending \| in_progress \| completed \| skipped |
| `inspector_user_id` | UUID | Inspector (FK → users) |
| `inspection_date` | DateTime | When inspected |
| `inspection_location` | String(255) | Where inspected |
| `overall_condition` | String(32) | acceptable \| minor_defects \| major_defects \| damaged \| destroyed |
| `quantity_inspected` | Numeric(18,6) | Inspected quantity |
| `quantity_accepted` | Numeric(18,6) | Accepted after inspection |
| `quantity_rejected` | Numeric(18,6) | Rejected |
| `quantity_quarantined` | Numeric(18,6) | Quarantined |
| `defect_descriptions` | JSONB | Array of defects with code, description, severity, quantity |
| `acceptance_criteria_ref` | String(128) | Quality standard reference |
| `passed_acceptance_criteria` | Boolean | Pass/fail |
| `inspection_photos` | JSONB | Photo references |
| `inspection_documents` | JSONB | Certificate/report references |

#### AcceptanceRecord
Formal acceptance/rejection decision — separate from inspection. Authorization by authorized reviewer.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `goods_receipt_id` | UUID | Parent GRN (FK → goods_receipts) |
| `goods_receipt_item_id` | UUID | NULL = entire GRN decision |
| `acceptance_type` | String(32) | full_acceptance \| partial_acceptance \| conditional_acceptance \| rejection \| return_to_supplier |
| `decision` | String(32) | accepted \| rejected \| conditional \| on_hold |
| `quantity_accepted` | Numeric(18,6) | Accepted quantity |
| `quantity_rejected` | Numeric(18,6) | Rejected quantity |
| `reviewer_user_id` | UUID | Authorized reviewer (FK → users) |
| `reviewed_at` | DateTime | Decision timestamp |
| `review_notes` | Text | Reviewer notes |
| `conditions` | JSONB | Conditions for conditional acceptance |
| `based_on_inspection_ids` | JSONB | Inspection records this decision is based on |
| `requires_return_authorization` | Boolean | RMA required |
| `return_authorization_number` | String(64) | RMA number |

---

### Service Completion Verification

#### ServiceAgreement
Service contract for delivery verification — linked to PO but with service-specific terms.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | Associated PO (FK → purchase_orders) |
| `supplier_entity_id` | UUID | Service provider (FK → entities) |
| `agreement_number` | String(64) | Contract number |
| `agreement_number_normalized` | String(64) | Normalized for matching |
| `title` | String(255) | Agreement title |
| `description` | Text | Description |
| `service_category` | String(64) | maintenance \| consulting \| software \| cleaning \| inspection \| installation \| other |
| `service_location_id` | UUID | Service location (FK → entity_addresses) |
| `start_date` / `end_date` | DateTime | Contract period |
| `is_recurring` | Boolean | Recurring service flag |
| `recurrence_pattern` | String(64) | daily \| weekly \| monthly \| quarterly \| annually \| custom |
| `recurrence_config` | JSONB | Custom recurrence config |
| `currency` | String(3) | ISO 4217 |
| `total_contract_value` | Numeric(19,4) | Contract value |
| `billing_frequency` | String(32) | per_milestone \| monthly \| quarterly \| upon_completion |
| `requires_formal_acceptance` | Boolean | Formal acceptance required |
| `acceptance_criteria` | Text | General acceptance criteria |
| `auto_accept_after_days` | Integer | Auto-accept if no review |
| `status` | String(32) | draft \| active \| suspended \| completed \| terminated \| expired |

#### ServiceMilestone
Contractual milestone within a service agreement.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `service_agreement_id` | UUID | Parent agreement (FK → service_agreements) |
| `milestone_number` | String(32) | Sequential identifier |
| `name` | String(255) | Milestone name |
| `description` | Text | Description |
| `expected_deliverables` | JSONB | Array of {name, type, description, acceptance_criteria} |
| `completion_criteria` | Text | Completion definition |
| `planned_start_date` / `planned_end_date` | DateTime | Schedule |
| `actual_start_date` / `actual_end_date` | DateTime | Actual dates |
| `period_start` / `period_end` | DateTime | Service period (recurring) |
| `period_sequence` | Integer | Recurrence sequence (1, 2, 3...) |
| `status` | String(32) | pending \| in_progress \| submitted \| under_review \| accepted \| rejected \| on_hold \| cancelled |
| `requires_acceptance` | Boolean | Acceptance required |
| `acceptance_criteria` | Text | Milestone-specific criteria |
| `auto_accept_after_days` | Integer | Auto-accept timeout |
| `milestone_value` | Numeric(19,4) | Milestone value |
| `billing_trigger` | Boolean | Triggers billing |

#### ServiceWorkRecord
Provider's submitted work record — their CLAIM of work performed, NOT verified completion.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `service_milestone_id` | UUID | Parent milestone (FK → service_milestones) |
| `service_provider_entity_id` | UUID | Provider entity (FK → entities) |
| `work_reference` | String(128) | Provider's work order/ticket number |
| `work_reference_normalized` | String(128) | Normalized for matching |
| `work_start_timestamp` / `work_end_timestamp` | DateTime | Work period |
| `personnel` | JSONB | Array of {name, role, hours, employee_id} |
| `total_hours` | Numeric(10,2) | Total hours |
| `work_description` | Text | Work performed description |
| `deliverables_produced` | JSONB | Array of {name, type, reference, location} |
| `completion_statement` | Text | Provider's completion statement |
| `claimed_completion_pct` | Numeric(5,2) | Claimed completion 0-100% |
| `supporting_documents` | JSONB | DocumentHub references |
| `evidence_ocr_job_ids` | JSONB | TruthOCR job IDs |
| `status` | String(32) | draft \| submitted \| under_review \| additional_info_requested \| accepted \| rejected |
| `submitted_by_user_id` | UUID | Submitter (FK → users) |
| `submitted_at` | DateTime | Submission timestamp |
| `reviewer_notes` | Text | Reviewer notes |

#### ServiceAcceptance
Independent acceptance/rejection decision — separate from provider's claim.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `service_work_record_id` | UUID | Work record (FK → service_work_records) |
| `service_milestone_id` | UUID | Milestone (FK → service_milestones) |
| `acceptance_type` | String(32) | full_acceptance \| partial_acceptance \| conditional_acceptance \| rejection \| revision_required |
| `decision` | String(32) | accepted \| rejected \| conditional \| revision_required |
| `accepted_completion_pct` | Numeric(5,2) | Accepted completion % |
| `accepted_value` | Numeric(19,4) | Accepted billing value |
| `reviewer_user_id` | UUID | Authorized reviewer (FK → users) |
| `reviewed_at` | DateTime | Review timestamp |
| `review_notes` | Text | Reviewer notes |
| `conditions` | JSONB | Conditions for conditional acceptance |
| `revision_requirements` | Text | Required revisions |
| `based_on_evidence_ids` | JSONB | Evidence/inspection IDs this decision is based on |

---

### Delivery Evidence Ingestion & Provenance

#### DeliveryEvidence
Evidence extracted from delivery-related documents via TruthOCR.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `document_id` | UUID | Source document (FK → documents) |
| `ocr_job_id` | UUID | TruthOCR job (FK → ocr_jobs) |
| `evidence_type` | String(64) | delivery_challan \| goods_receipt_note \| proof_of_delivery \| carrier_confirmation \| dispatch_record \| packing_list \| inspection_report \| signed_acknowledgment \| service_completion_certificate \| work_report \| timesheet \| acceptance_certificate \| other |
| `evidence_type_confidence` | Numeric(3,2) | Classification confidence |
| `supplier_name` | String(255) | Extracted supplier name |
| `supplier_tax_id` | String(64) | Extracted tax ID |
| `buyer_name` | String(255) | Extracted buyer name |
| `shipment_reference` | String(128) | Shipment reference |
| `shipment_reference_normalized` | String(128) | Normalized shipment ref |
| `purchase_order_reference` | String(128) | PO reference |
| `purchase_order_reference_normalized` | String(128) | Normalized PO ref |
| `delivery_reference` | String(128) | Delivery reference |
| `delivery_date` | DateTime | Delivery date |
| `delivery_location` | String(255) | Delivery location |
| `recipient_name` | String(255) | Recipient name |
| `recipient_role` | String(64) | Recipient role |
| `signature_detected` | Boolean | Signature detected |
| `signature_confidence` | Numeric(3,2) | Signature detection confidence |
| `extracted_items` | JSONB | Extracted line items |
| `status` | String(32) | extracted \| classified \| mapped \| verified \| disputed \| rejected |
| `extraction_method` | String(32) | rule_based \| tesseract \| pdf_text \| hybrid |
| `extraction_confidence` | Numeric(3,2) | Overall extraction confidence |
| `extraction_revision` | Integer | Extraction revision |
| `checksum_sha256` | String(64) | Document SHA-256 |

#### EvidenceMapping
Links extracted evidence to delivery records.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `delivery_evidence_id` | UUID | Source evidence (FK → delivery_evidence) |
| `target_entity_type` | String(64) | shipment \| shipment_item \| goods_receipt \| goods_receipt_item \| inspection_record \| acceptance_record \| service_agreement \| service_milestone \| service_work_record \| service_acceptance \| delivery_event |
| `target_entity_id` | UUID | Target record ID |
| `mapped_fields` | JSONB | Field mappings |
| `mapping_method` | String(32) | automatic \| manual \| confirmed |
| `confidence` | Numeric(3,2) | Mapping confidence |
| `reviewer_user_id` | UUID | Reviewer (FK → users) |
| `reviewer_confirmed` | Boolean | Human confirmed mapping |
| `reviewer_notes` | Text | Reviewer notes |

#### EvidenceProvenance
Provenance and authenticity metadata for evidence.

| Field | Type | Description |
|-------|------|-------------|
| `delivery_evidence_id` | UUID | FK → delivery_evidence (unique) |
| `original_document_id` | UUID | FK → documents |
| `document_version` | Integer | Document version |
| `document_checksum_sha256` | String(64) | Document SHA-256 |
| `document_uploaded_by_user_id` | UUID | Uploader (FK → users) |
| `document_uploaded_at` | DateTime | Upload timestamp |
| `ocr_job_id` | UUID | TruthOCR job (FK → ocr_jobs) |
| `ocr_attempt_id` | UUID | OCR attempt (FK → ocr_attempts) |
| `ocr_provider` | String(64) | OCR provider |
| `ocr_provider_version` | String(64) | Provider version |
| `extraction_timestamp` | DateTime | When extracted |
| `extraction_schema_version` | String(16) | Schema version |
| `evidence_checksum_sha256` | String(64) | Evidence JSON checksum |
| `evidence_modified` | Boolean | Modified after extraction |
| `last_integrity_check_at` | DateTime | Last integrity check |
| `integrity_check_result` | String(32) | verified \| modified \| corrupted \| unavailable |
| `authenticity_indicators` | JSONB | Indicators object |
| `authenticity_score` | Numeric(3,2) | 0.0-1.0 indicator score (NOT truth verification) |

---

### Timeline & Event Reconstruction

#### DeliveryTimelineEvent
Reconstructed timeline from multiple sources.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `shipment_id` | UUID | Shipment (FK → shipments) |
| `event_category` | String(64) | dispatch \| transit \| carrier_delivery \| receipt \| inspection \| acceptance \| service_start \| service_milestone \| service_acceptance |
| `event_type` | String(64) | Specific type within category |
| `event_timestamp` | DateTime | When occurred |
| `event_timezone` | String(64) | IANA timezone |
| `source_type` | String(64) | shipment_event \| delivery_event \| goods_receipt \| inspection_record \| acceptance_record \| service_work_record \| service_acceptance \| manual_entry |
| `source_entity_id` | UUID | Source record ID |
| `source_reliability` | String(16) | high \| medium \| low |
| `description` | Text | Event description |
| `location` | String(255) | Location |
| `actor` | String(255) | Who performed/reported |
| `actor_role` | String(64) | Actor role |
| `confidence` | Numeric(3,2) | 0.0-1.0 accuracy confidence |
| `event_metadata` | JSONB | Additional metadata |

#### EventSourceReliability
Reliability assessment for event sources.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `source_type` | String(64) | carrier_api \| edi \| email_parse \| manual_entry \| internal_grn \| inspection \| acceptance |
| `source_system` | String(64) | fedex \| ups \| dhl \| supplier_portal |
| `default_reliability` | String(16) | high \| medium \| low |
| `reliability_factors` | JSONB | {digital_signature: true, gps_verified: false, known_template: true, historical_accuracy: 0.95} |
| `last_assessed_at` | DateTime | Last assessment |
| `assessed_by_user_id` | UUID | Assessor (FK → users) |

---

### Verification Engine

#### DeliveryVerificationJob
Orchestration job for delivery verification.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | Specific PO (NULL for batch) |
| `verification_type` | String(32) | goods_receipt \| service_completion \| full_delivery \| scheduled_batch |
| `status` | String(32) | queued \| running \| completed \| failed \| partial |
| `initiated_by_user_id` | UUID | Initiator (FK → users) |
| `config_snapshot` | JSONB | Config used for run |
| `total_entities_checked` | Integer | Count |
| `matches_found` | Integer | Count |
| `discrepancies_found` | Integer | Count |
| `critical_discrepancies` | Integer | Count |
| `error_message` | Text | Error if failed |

#### DeliveryMatchResult
PO-to-receipt/service match result.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `verification_job_id` | UUID | Job (FK → delivery_verification_jobs) |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `matched_entity_type` | String(64) | goods_receipt \| service_acceptance \| shipment |
| `matched_entity_id` | UUID | Matched entity ID |
| `match_type` | String(32) | exact \| fuzzy \| manual \| system_suggested |
| `match_confidence` | Numeric(3,2) | 0.0-1.0 |
| `match_criteria` | JSONB | Match criteria |
| `status` | String(32) | proposed \| confirmed \| rejected \| superseded |
| `confirmed_by_user_id` | UUID | Confirmer (FK → users) |

#### FulfilmentReconciliation
Cumulative quantity reconciliation per PO line item — deterministic calculations.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `po_item_id` | UUID | PO line (FK → purchase_order_items) |
| `quantity_ordered` | Numeric(18,6) | Ordered quantity |
| `quantity_shipped` | Numeric(18,6) | Sum across shipments |
| `quantity_received` | Numeric(18,6) | Sum across GRNs |
| `quantity_inspected` | Numeric(18,6) | Inspected |
| `quantity_accepted` | Numeric(18,6) | Accepted |
| `quantity_rejected` | Numeric(18,6) | Rejected |
| `quantity_outstanding` | Numeric(18,6) | Ordered - accepted |
| `quantity_excess` | Numeric(18,6) | Received - ordered |
| `shipped_pct` | Numeric(5,2) | Shipped % |
| `received_pct` | Numeric(5,2) | Received % |
| `accepted_pct` | Numeric(5,2) | Accepted % |
| `fulfilment_status` | String(32) | pending \| partially_shipped \| shipped \| partially_received \| received \| partially_accepted \| fully_accepted \| over_delivered \| disputed |

#### DeliveryDiscrepancy
Discrepancy detected by verification engine.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `verification_job_id` | UUID | Job (FK → delivery_verification_jobs) |
| `discrepancy_code` | String(64) | SHIP-001, RECV-001, INSP-001, ACCEPT-001, SRVC-001, EVID-001, TIME-001 |
| `discrepancy_category` | String(32) | shipment \| receipt \| inspection \| acceptance \| service \| evidence \| timeline |
| `severity` | String(16) | info \| warning \| error \| critical |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `affected_entity_type` | String(64) | Affected entity type |
| `affected_entity_id` | UUID | Affected entity ID |
| `title` | String(255) | Brief title |
| `description` | Text | Detailed description |
| `source_records` | JSONB | Source records |
| `conflicting_values` | JSONB | {field: {source_a: val, source_b: val}} |
| `quantity_impact` | Numeric(18,6) | Quantity impact |
| `financial_impact` | Numeric(19,4) | Financial impact |
| `financial_impact_currency` | String(3) | Currency |
| `triggered_rule_code` | String(64) | Rule that triggered |
| `triggered_rule_metadata` | JSONB | Rule metadata |
| `status` | String(32) | open \| acknowledged \| investigating \| resolved \| waived \| escalated \| false_positive |

#### DeliveryVerificationDecision
Human review decision on a discrepancy.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `discrepancy_id` | UUID | Discrepancy (FK → delivery_discrepancies) |
| `decision` | String(32) | accepted \| corrected \| waived \| escalated \| deferred \| false_positive \| requires_additional_evidence |
| `corrected_values` | JSONB | Corrected values if 'corrected' |
| `reviewer_user_id` | UUID | Reviewer (FK → users) |
| `reviewed_at` | DateTime | Review timestamp |
| `review_notes` | Text | Reviewer notes |
| `requires_follow_up` | Boolean | Follow-up required |
| `follow_up_due_date` | DateTime | Follow-up due |

---

### Audit & Lifecycle

#### DeliveryAuditEvent
Immutable audit trail for all delivery operations.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `event_type` | String(64) | shipment_created \| shipment_dispatched \| carrier_event_recorded \| delivery_event_recorded \| grn_created \| receipt_recorded \| inspection_performed \| acceptance_decided \| service_work_submitted \| service_accepted \| evidence_ingested \| evidence_mapped \| verification_run \| discrepancy_created \| decision_made \| timeline_reconstructed |
| `actor_user_id` | UUID | Actor (FK → users) |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `entity_type` | String(64) | Entity type |
| `entity_id` | UUID | Entity ID |
| `correlation_id` | String(64) | Correlation ID |
| `reason_code` | String(64) | Reason code |
| `previous_values` | JSONB | Before state |
| `new_values` | JSONB | After state |
| `outcome` | String(16) | success \| denied \| failure |
| `occurred_at` | DateTime | Event timestamp |

#### DeliveryStatusHistory
State transition history for delivery entities.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `entity_type` | String(64) | Entity type |
| `entity_id` | UUID | Entity ID |
| `from_status` | String(32) | Previous status |
| `to_status` | String(32) | New status |
| `transition_reason` | String(128) | Transition reason |
| `transitioned_by_user_id` | UUID | Actor (FK → users) |
| `transitioned_at` | DateTime | Transition timestamp |
| `transition_metadata` | JSONB | Additional metadata |

---

## Key Relationships

```
Organization (1) ──────< (Many) Shipment
Organization (1) ──────< (Many) DeliveryEvent
Organization (1) ──────< (Many) InspectionRecord
Organization (1) ──────< (Many) AcceptanceRecord
Organization (1) ──────< (Many) ServiceAgreement
Organization (1) ──────< (Many) ServiceMilestone
Organization (1) ──────< (Many) ServiceWorkRecord
Organization (1) ──────< (Many) ServiceAcceptance
Organization (1) ──────< (Many) DeliveryEvidence
Organization (1) ──────< (Many) EvidenceMapping
Organization (1) ──────< (Many) EvidenceProvenance
Organization (1) ──────< (Many) DeliveryTimelineEvent
Organization (1) ──────< (Many) EventSourceReliability
Organization (1) ──────< (Many) DeliveryVerificationJob
Organization (1) ──────< (Many) DeliveryMatchResult
Organization (1) ──────< (Many) FulfilmentReconciliation
Organization (1) ──────< (Many) DeliveryDiscrepancy
Organization (1) ──────< (Many) DeliveryVerificationDecision
Organization (1) ──────< (Many) DeliveryAuditEvent
Organization (1) ──────< (Many) DeliveryStatusHistory

PurchaseOrder (1) ──────< (Many) Shipment
PurchaseOrder (1) ──────< (Many) DeliveryEvent
PurchaseOrder (1) ──────< (Many) FulfilmentReconciliation
PurchaseOrder (1) ──────< (Many) DeliveryDiscrepancy
PurchaseOrder (1) ──────< (Many) DeliveryVerificationJob
PurchaseOrder (1) ──────< (Many) DeliveryMatchResult
PurchaseOrder (1) ──────< (Many) DeliveryTimelineEvent

Shipment (1) ──────< (Many) ShipmentItem
Shipment (1) ──────< (Many) ShipmentEvent
Shipment (1) ──────< (Many) DeliveryEvent

GoodsReceipt (1) ──────< (Many) InspectionRecord
GoodsReceipt (1) ──────< (Many) AcceptanceRecord
GoodsReceiptItem (1) ──────< (Many) InspectionRecord
GoodsReceiptItem (1) ──────< (Many) AcceptanceRecord

ServiceAgreement (1) ──────< (Many) ServiceMilestone
ServiceMilestone (1) ──────< (Many) ServiceWorkRecord
ServiceMilestone (1) ──────< (Many) ServiceAcceptance
ServiceWorkRecord (1) ──────< (Many) ServiceAcceptance

DeliveryEvidence (1) ──────< (Many) EvidenceMapping
DeliveryEvidence (1) ──────< (One) EvidenceProvenance

DeliveryVerificationJob (1) ──────< (Many) DeliveryMatchResult
DeliveryVerificationJob (1) ──────< (Many) DeliveryDiscrepancy
DeliveryDiscrepancy (1) ──────< (Many) DeliveryVerificationDecision
```

---

## State Machines

### Shipment Status Flow
```
planned → dispatched → in_transit → delivery_attempted → delivered_carrier
                              → exception
                              → returned
                              → cancelled (from any state)
```

### DeliveryEvent Status Flow
```
delivered | delivery_attempted | refused | returned | partial_delivery | exception
```
(These are carrier-reported events, not state machine transitions)

### Inspection Status Flow
```
pending → in_progress → completed
           → skipped
```

### Acceptance Decision Flow
```
accepted | rejected | conditional | on_hold
```
(Final decisions, not transitions)

### ServiceWorkRecord Status Flow
```
draft → submitted → under_review → accepted
                    → additional_info_requested → under_review
                    → rejected
```

### ServiceAcceptance Decision Flow
```
accepted | rejected | conditional | revision_required
```
(Final decisions)

### DeliveryVerificationJob Status Flow
```
queued → running → completed
              → failed
              → partial
```

### DeliveryDiscrepancy Status Flow
```
open → acknowledged → investigating → resolved
         → waived
         → escalated
         → false_positive
```

---

## Implementation Notes

1. **Tenant Isolation**: All tables include `organization_id` with RLS policies
2. **Soft Delete**: All mutable tables use `is_deleted` + `deleted_at` pattern
3. **Audit Trail**: `delivery_audit_events` captures all state changes
4. **Decimal Precision**: Quantities use `Numeric(18,6)`, financials use `Numeric(19,4)`
5. **EntityLink Integration**: Supplier/carrier references use `entity_id` FK to EntityLink's `entities` table
6. **DocumentHub Integration**: Evidence `document_id` links to DocumentHub's `documents` table
7. **TruthOCR Integration**: Evidence `ocr_job_id` links to TruthOCR's `ocr_jobs` table
8. **PurchaseVerify Integration**: Reuses `GoodsReceipt`, `GoodsReceiptItem`, `ThreeWayMatch` from PurchaseVerify
9. **Normalized References**: All reference fields have `_normalized` variants for matching
10. **JSONB for Flexibility**: Defect descriptions, deliverables, personnel, conditions, etc.
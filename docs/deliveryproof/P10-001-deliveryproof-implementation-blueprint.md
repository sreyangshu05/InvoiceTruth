# P10-001 — DeliveryProof Repository Audit & Implementation Blueprint

## Executive Summary

This document provides a comprehensive implementation blueprint for the DeliveryProof module (Phase 10) of InvoiceTruth. It audits the existing repository (Phases 06-09: DocumentHub, TruthOCR, EntityLink, PurchaseVerify), identifies integration points, and defines the complete implementation plan for delivery evidence verification — distinguishing goods receipt from service completion, carrier claims from buyer acceptance, and submitted evidence from verified facts.

---

## 1. Repository Audit

### Existing Foundation (Phases 06-09)

| Module | Status | Key Components |
|--------|--------|----------------|
| **DocumentHub (Phase 06)** | ✅ Complete | Document upload, storage, categorization, lifecycle, audit, security scanning |
| **TruthOCR (Phase 07)** | ✅ Complete | OCR pipeline, classification, extraction, validation, review, provider abstraction |
| **EntityLink (Phase 08)** | ✅ Complete | Entity resolution, supplier/customer directory, matching, review, merge/split |
| **PurchaseVerify (Phase 09)** | ✅ Complete | Procurement domain, PO/invoice matching, verification engine, three-way matching skeleton |

### Existing Database Schema (Migrations 0001-0019)

| Migration | Tables | Purpose |
|-----------|--------|---------|
| 0001 | `jobs`, `outbox_messages`, `inbox_messages`, `dead_letter_jobs` | Foundation job queue |
| 0002 | `users` | User accounts |
| 0003 | `organizations`, `memberships`, `roles`, `role_permissions` | Multi-tenant RBAC |
| 0004 | `email_verification_challenges` | Email verification |
| 0005 | `identity_workflows` | Identity workflows |
| 0006 | `browser_sessions`, `oidc_login_transactions` | OIDC auth |
| 0007 | `identity_bootstrap_audit` | Identity audit |
| 0008 | `documents` | DocumentHub documents |
| 0009 | `document_audit_events` | Document audit trail |
| 0010 | `ocr_jobs` | TruthOCR job orchestration |
| 0011 | `ocr_attempts`, `extracted_texts`, `document_classifications`, `structured_extractions`, `field_extractions`, `validation_findings`, `review_decisions`, `provider_metadata` | OCR processing |
| 0012 | `document_review_workflow_state` | Document review state |
| 0013-0015 | Identity administration | Membership admin, roles, owner transfer |
| 0016 | `document_audit_events` append-only trigger | Audit trail |
| 0017 | RLS for documents/TruthOCR | Row-level security |
| 0018 | EntityLink tables | Entities, roles, aliases, identifiers, addresses, contacts, relationships, candidates, matches, decisions, merge/split, audit, jobs |
| 0019 | PurchaseVerify tables | Requisitions, POs, items, revisions, quotations, invoices, matches, goods receipts, three-way matches, findings, decisions, discrepancies, resolutions, audit |

### Existing Domain Models (Phase 06-09)

| Domain | Key Models |
|--------|------------|
| **DocumentHub** | `Document`, `DocumentAuditEvent` |
| **TruthOCR** | `OCRJob`, `OCRAttempt`, `ExtractedText`, `DocumentClassification`, `StructuredExtraction`, `FieldExtraction`, `ValidationFinding`, `ReviewDecision`, `ProviderMetadata` |
| **EntityLink** | `Entity`, `EntityRole`, `EntityAlias`, `EntityIdentifier`, `EntityAddress`, `EntityContact`, `EntityRelationship`, `IdentityCandidate`, `MatchCandidate`, `MatchDecision`, `MergeHistory`, `SplitHistory`, `EntityAuditEvent`, `EntityLinkJob` |
| **PurchaseVerify** | `PurchaseRequisition`, `PurchaseOrder`, `PurchaseOrderItem`, `PurchaseOrderRevision`, `SupplierQuotation`, `PurchaseInvoice`, `PurchaseInvoiceItem`, `InvoicePOMatch`, `POInvoiceMatch`, `GoodsReceipt`, `GoodsReceiptItem`, `ThreeWayMatch`, `VerificationFinding`, `VerificationDecision`, `Discrepancy`, `DiscrepancyResolution`, `ProcurementAuditEvent` |

### Existing Integrations

| Integration | Status | Notes |
|-------------|--------|-------|
| DocumentHub → TruthOCR | ✅ Complete | `DocumentHubIntegrator.trigger_ocr_from_documenthub()` |
| TruthOCR → EntityLink | ✅ Complete | `IdentityCandidate` ingestion from `StructuredExtraction` |
| DocumentHub → EntityLink | ✅ Partial | `DocumentHubIntegrator` exists |
| PurchaseVerify → DocumentHub | ✅ Complete | `PurchaseInvoice.document_id` FK |
| PurchaseVerify → EntityLink | ✅ Complete | Supplier/entity FKs on PO, invoice, receipt |
| PurchaseVerify → TruthOCR | ✅ Complete | Invoice extraction metadata on `PurchaseInvoice` |

### Key Existing Models for Reuse

**Goods Receipt (already in PurchaseVerify):**
```python
class GoodsReceipt(Base):
    """Goods receipt / delivery evidence for three-way matching."""
    # Fields: organization_id, purchase_order_id, gr_number, gr_date,
    # received_by_user_id, received_at_location, delivery_note_number,
    # carrier, tracking_number, status, total_quantity_received, notes
```

**Goods Receipt Item (already in PurchaseVerify):**
```python
class GoodsReceiptItem(Base):
    """Line items for a goods receipt."""
    # Fields: goods_receipt_id, po_item_id, quantity_ordered,
    # quantity_received, quantity_accepted, quantity_rejected,
    # rejection_reason, condition_notes, batch_number, serial_numbers
```

**Three-Way Match (already in PurchaseVerify):**
```python
class ThreeWayMatch(Base):
    """Complete three-way match: PO + Invoice + Goods Receipt."""
    # Fields: purchase_order_id, purchase_invoice_id, goods_receipt_id,
    # overall_status, quantity_match, price_match, tax_match, total_match
```

---

## 2. DeliveryProof Architecture Blueprint

### 2.1 Domain Boundaries

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DELIVERYPROOF DOMAIN                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│  PART A: FOUNDATION & EVIDENCE ARCHITECTURE                                  │
│  ├── P10-001: Repository Audit & Blueprint (THIS DOC)                       │
│  ├── P10-002: Domain Model & Evidence Architecture                          │
│  ├── P10-003: Database Schema & Migrations                                  │
│  ├── P10-004: Delivery & Receipt Lifecycle Engine                          │
│  ├── P10-005: Configuration & Business Rules Engine                         │
│                                                                             │
│  PART B: GOODS DELIVERY & RECEIPT MANAGEMENT                                 │
│  ├── P10-006: Shipment & Dispatch Record Management                         │
│  ├── P10-007: Goods Receipt Note (GRN) Management                           │
│  ├── P10-008: Goods Receipt Line-Item Management                            │
│  ├── P10-009: Goods Inspection & Acceptance Workflow                        │
│  ├── P10-010: Partial Delivery & Multiple Shipment Management               │
│  ├── P10-011: Delivery Address & Receiving Location Management              │
│  ├── P10-012: Serial Number, Batch & Lot Tracking                           │
│                                                                             │
│  PART C: SERVICE COMPLETION VERIFICATION                                     │
│  ├── P10-013: Service Delivery Domain & Contractual Milestone Model         │
│  ├── P10-014: Service Work Record & Completion Submission                   │
│  ├── P10-015: Service Milestone Tracking                                    │
│  ├── P10-016: Service Acceptance & Reviewer Workflow                        │
│  ├── P10-017: Recurring Service & Periodic Completion Verification          │
│                                                                             │
│  PART D: DELIVERY EVIDENCE INGESTION & INTELLIGENCE                          │
│  ├── P10-018: Delivery Evidence Source Integration                          │
│  ├── P10-019: Delivery Document Classification & Evidence Mapping           │
│  ├── P10-020: Delivery Evidence Provenance & Authenticity Indicators        │
│  ├── P10-021: Signature, Acknowledgment & Recipient Evidence Review         │
│  ├── P10-022: Delivery Event & Timeline Reconstruction                      │
│                                                                             │
│  PART E: DELIVERY VERIFICATION ENGINE                                        │
│  ├── P10-023: Purchase Order-to-Receipt Matching Engine                     │
│  ├── P10-024: Delivery Quantity & Fulfilment Reconciliation                 │
│  ├── P10-025: Delivery Evidence Consistency Engine                          │
│  ├── P10-026: Service Completion Verification Engine                        │
│  ├── P10-027: Delivery Discrepancy Detection & Classification               │
│  ├── P10-028: Delivery Verification Decision Engine                         │
│                                                                             │
│  PART F: DELIVERYPROOF USER EXPERIENCE                                       │
│  ├── P10-029: DeliveryProof Dashboard & Operational Overview                │
│  ├── P10-030: Goods Receipt & Inspection Workspace                          │
│  ├── P10-031: Service Completion & Acceptance Workspace                     │
│  ├── P10-032: Delivery Evidence Review & Discrepancy Workspace              │
│                                                                             │
│  PART G: SECURITY, INTEGRATION & PRODUCTION QUALITY                          │
│  ├── P10-033: APIs, Security, Integration & Automated Testing               │
│  ├── P10-034: Final Validation, Documentation & Completion Gate             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Delivery Domain Model

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      DELIVERY DOMAIN MODEL                                   │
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

### 2.3 Database Schema Requirements

| Table Group | Tables | Purpose |
|-------------|--------|---------|
| **Shipment & Dispatch** | `shipments`, `shipment_items`, `shipment_events` | Dispatch records, tracking, carrier info |
| **Delivery Events** | `delivery_events`, `delivery_event_sources` | Carrier-reported events, timestamps, sources |
| **Goods Receipt (Enhanced)** | `goods_receipts` (extend), `goods_receipt_items` (extend), `inspection_records`, `acceptance_records` | Receipt, inspection, acceptance with full lifecycle |
| **Service Completion** | `service_agreements`, `service_milestones`, `service_work_records`, `service_acceptances` | Service-specific fulfilment |
| **Evidence & Provenance** | `delivery_evidence`, `evidence_mappings`, `evidence_provenance`, `document_evidence_links` | DocumentHub/TruthOCR integration |
| **Timeline & Events** | `delivery_timeline_events`, `event_source_reliability` | Reconstructed event timelines |
| **Verification Engine** | `delivery_verification_jobs`, `delivery_match_results`, `fulfilment_reconciliation`, `delivery_discrepancies`, `delivery_verification_decisions` | Matching, reconciliation, discrepancies, decisions |
| **Audit & Lifecycle** | `delivery_audit_events`, `delivery_status_history` | Complete audit trail |

---

## 3. Implementation Plan

### Phase 10A: Foundation & Core Schema (P10-001 to P10-005)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P10-001 | Repository Audit & Blueprint | This document |
| P10-002 | Domain Model & Evidence Architecture | Domain model docs + SQLAlchemy models |
| P10-003 | Database Schema & Migrations | Alembic migration + SQLAlchemy models |
| P10-004 | Lifecycle & State Machine | State machine implementation |
| P10-005 | Configuration & Rules Engine | Config schema + rules engine |

### Phase 10B: Goods Delivery & Receipt (P10-006 to P10-012)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P10-006 | Shipment & Dispatch Management | Shipment API + UI |
| P10-007 | GRN Management | GRN CRUD + UI |
| P10-008 | Receipt Line Items | Line item CRUD + validation |
| P10-009 | Inspection & Acceptance | Inspection workflow + UI |
| P10-010 | Partial Delivery Management | Multi-shipment/GRN tracking |
| P10-011 | Delivery Location Management | Location CRUD + integration |
| P10-012 | Serial/Batch/Lot Tracking | Item-level traceability |

### Phase 10C: Service Completion (P10-013 to P10-017)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P10-013 | Service Agreement & Milestone Model | Service domain models |
| P10-014 | Service Work Records | Work submission API + UI |
| P10-015 | Milestone Tracking | Milestone CRUD + UI |
| P10-016 | Service Acceptance Workflow | Reviewer workflow + UI |
| P10-017 | Recurring Service Verification | Periodic verification engine |

### Phase 10D: Evidence Intelligence (P10-018 to P10-022)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P10-018 | DocumentHub/TruthOCR Integration | Evidence ingestion pipeline |
| P10-019 | Document Classification & Mapping | Delivery-specific classifiers |
| P10-020 | Provenance & Authenticity | Provenance tracking + indicators |
| P10-021 | Signature/Acknowledgment Review | Signature evidence handling |
| P10-022 | Event Timeline Reconstruction | Timeline engine + UI |

### Phase 10E: Verification Engine (P10-023 to P10-028)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P10-023 | PO-to-Receipt Matching | Matching engine |
| P10-024 | Quantity Fulfilment Reconciliation | Deterministic calculations |
| P10-025 | Evidence Consistency Engine | Cross-source comparison |
| P10-026 | Service Completion Verification | Service verification engine |
| P10-027 | Discrepancy Detection | Discrepancy engine |
| P10-028 | Verification Decision Engine | Final decision service |

### Phase 10F: Frontend Workspaces (P10-029 to P10-032)

| Prompt | Component | Description |
|--------|-----------|-------------|
| P10-029 | DeliveryProof Dashboard | KPIs, metrics, alerts |
| P10-030 | Goods Receipt Workspace | Full receipt/inspection UI |
| P10-031 | Service Completion Workspace | Service verification UI |
| P10-032 | Evidence Review Workspace | Investigation & resolution |

### Phase 10G: Security & Integration (P10-033 to P10-034)

| Prompt | Component | Description |
|--------|-----------|-------------|
| P10-033 | API Contracts & Testing | OpenAPI specs + test suite |
| P10-034 | Completion Gate | Final validation + docs |

---

## 4. Integration Points

### 4.1 Existing Module Dependencies

| Module | Integration Point | Interface |
|--------|-------------------|-----------|
| **DocumentHub** | Document upload → Evidence ingestion | `DocumentHubIntegrator.trigger_evidence_ingestion()` |
| **TruthOCR** | Delivery document extraction | `StructuredExtraction` → `DeliveryEvidence` |
| **EntityLink** | Supplier/Carrier identity | `Entity`, `EntityIdentifier`, `EntityAddress` |
| **PurchaseVerify** | PO/Invoice/Receipt linking | `PurchaseOrder`, `GoodsReceipt`, `ThreeWayMatch` |

### Integration Contracts

| Interface | Provider | Consumer | Contract |
|-----------|----------|----------|----------|
| `DocumentHubIntegrator` | DocumentHub | DeliveryProof | `trigger_evidence_ingestion()` |
| `SupplierResolver` | EntityLink | DeliveryProof | `resolve_supplier_identity()` |
| `CarrierResolver` | EntityLink | DeliveryProof | `resolve_carrier_identity()` |
| `DeliveryEvidenceIngestion` | TruthOCR | DeliveryProof | `ingest_delivery_evidence()` |
| `POReceiptMatcher` | DeliveryProof | Downstream | `match_receipt_to_po()` |

---

## 5. Data Model Overview

### 5.1 New Tables Required (Migration 0020)

| Table | Purpose | Key Relationships |
|-------|---------|-------------------|
| `shipments` | Dispatch records from supplier | → `purchase_orders`, `entities` (supplier, carrier) |
| `shipment_items` | Items in a shipment | → `shipments`, `purchase_order_items` |
| `shipment_events` | Carrier tracking events | → `shipments` |
| `delivery_events` | Carrier-reported delivery events | → `shipments`, `purchase_orders` |
| `delivery_event_sources` | Evidence source for delivery events | → `delivery_events`, `documents` |
| `inspection_records` | Quality inspection records | → `goods_receipts`, `goods_receipt_items` |
| `acceptance_records` | Acceptance/rejection decisions | → `goods_receipts`, `goods_receipt_items` |
| `service_agreements` | Service contracts | → `purchase_orders`, `entities` |
| `service_milestones` | Contractual milestones | → `service_agreements` |
| `service_work_records` | Provider work submissions | → `service_milestones`, `entities` |
| `service_acceptances` | Reviewer acceptance decisions | → `service_work_records`, `service_milestones` |
| `delivery_evidence` | Evidence records from documents | → `documents`, `ocr_jobs` |
| `evidence_mappings` | Extracted data → delivery records | → `delivery_evidence`, various delivery tables |
| `evidence_provenance` | Provenance & authenticity metadata | → `delivery_evidence` |
| `document_evidence_links` | DocumentHub ↔ Evidence links | → `documents`, `delivery_evidence` |
| `delivery_timeline_events` | Reconstructed event timeline | → `purchase_orders`, `shipments`, `goods_receipts` |
| `event_source_reliability` | Source reliability metadata | → `delivery_timeline_events` |
| `delivery_verification_jobs` | Verification orchestration | → `purchase_orders` |
| `delivery_match_results` | PO-to-receipt match results | → `purchase_orders`, `goods_receipts` |
| `fulfilment_reconciliation` | Cumulative quantity reconciliation | → `purchase_orders` |
| `delivery_discrepancies` | Discrepancy catalog | → `delivery_verification_jobs` |
| `delivery_verification_decisions` | Human review decisions | → `delivery_discrepancies` |
| `delivery_audit_events` | Immutable audit trail | All delivery tables |
| `delivery_status_history` | State transition history | All delivery tables |

All tables are tenant-scoped via `organization_id` FK to `organizations.id`.

---

## 6. Implementation Sequence

### Sprint 1: Foundation (Week 1-2)
- [ ] P10-001: Blueprint (this document)
- [ ] P10-002: Domain model design
- [ ] P10-003: Database migration (0020_deliveryproof_schema)
- [ ] P10-004: State machine implementation
- [ ] P10-005: Configuration & rules engine

### Sprint 2: Goods Delivery Core (Week 3-4)
- [ ] P10-006: Shipment management
- [ ] P10-007: GRN management
- [ ] P10-008: Receipt line items
- [ ] P10-009: Inspection & acceptance
- [ ] P10-010: Partial delivery support
- [ ] P10-011: Location management
- [ ] P10-012: Serial/batch tracking

### Sprint 3: Service Completion (Week 5-6)
- [ ] P10-013: Service agreement & milestone model
- [ ] P10-014: Service work records
- [ ] P10-015: Milestone tracking
- [ ] P10-016: Service acceptance workflow
- [ ] P10-017: Recurring service verification

### Sprint 4: Evidence Intelligence (Week 7-8)
- [ ] P10-018: DocumentHub/TruthOCR integration
- [ ] P10-019: Document classification
- [ ] P10-020: Provenance & authenticity
- [ ] P10-021: Signature/acknowledgment review
- [ ] P10-022: Event timeline reconstruction

### Sprint 5: Verification Engine (Week 9-10)
- [ ] P10-023: PO-to-receipt matching
- [ ] P10-024: Quantity reconciliation
- [ ] P10-025: Evidence consistency
- [ ] P10-026: Service verification
- [ ] P10-027: Discrepancy detection
- [ ] P10-028: Decision engine

### Sprint 6: Frontend & Integration (Week 11-12)
- [ ] P10-029: Dashboard
- [ ] P10-030: Goods receipt workspace
- [ ] P10-031: Service completion workspace
- [ ] P10-032: Evidence review workspace
- [ ] P10-033: API contracts, security, testing
- [ ] P10-034: Completion gate

---

## 7. Configuration & Rules Engine Design

### Configuration Schema

```python
class DeliveryConfig(BaseModel):
    # Goods Receipt Requirements
    require_grn_for_receipt: bool = True
    require_inspection_by_category: dict[str, bool] = {
        "default": True,
        "office_supplies": False,
        "raw_materials": True,
        "regulated_goods": True,
    }
    
    # Delivery Confirmation Policies
    carrier_delivery_proves_receipt: bool = False  # Critical: carrier ≠ buyer
    require_recipient_acknowledgment: bool = True
    allow_unsigned_receipts: bool = False
    
    # Service Acceptance Policies
    require_evidence_for_service_completion: bool = True
    allow_self_attestation: bool = False
    required_evidence_types_by_category: dict[str, list[str]] = {
        "maintenance": ["work_report", "photos"],
        "consulting": ["deliverables", "timesheets"],
        "software": ["deployment_logs", "test_results"],
    }
    
    # Partial Delivery Rules
    allow_partial_delivery: bool = True
    partial_delivery_requires_approval_above_pct: Decimal = Decimal("50")
    backorder_auto_cancel_days: int = 90
    
    # Quantity Tolerances
    quantity_tolerance_pct: Decimal = Decimal("0.02")  # 2%
    excess_delivery_requires_approval: bool = True
    excess_tolerance_pct: Decimal = Decimal("0.05")  # 5%
    
    # Service Milestone Rules
    milestone_evidence_required: bool = True
    milestone_grace_period_days: int = 5
    recurring_service_grace_period_days: int = 3
    
    # Required Reviewer Roles
    goods_receipt_reviewer_roles: list[str] = ["warehouse_manager", "procurement_officer"]
    inspection_reviewer_roles: list[str] = ["quality_inspector", "procurement_manager"]
    service_acceptance_reviewer_roles: list[str] = ["service_owner", "procurement_manager"]
    
    # Dispute Escalation Thresholds
    auto_escalate_discrepancy_above_pct: Decimal = Decimal("10")
    dispute_escalation_roles: list[str] = ["procurement_director", "finance_director"]
    
    # Evidence Retention
    evidence_retention_years: int = 7
    document_retention_years: int = 10
```

### Rules Engine Interface

```python
class DeliveryRulesEngine:
    """Configurable business rules engine for delivery verification."""
    
    def validate_goods_receipt(self, grn: GoodsReceiptNote) -> ValidationResult
    def evaluate_inspection_requirement(self, item: ReceiptItem) -> InspectionRequirement
    def evaluate_delivery_confirmation(self, receipt: GoodsReceipt, carrier_event: DeliveryEvent) -> ConfirmationResult
    def evaluate_service_completion(self, work: ServiceWorkRecord) -> CompletionEvaluation
    def calculate_quantity_tolerance(self, ordered: Decimal, received: Decimal) -> ToleranceResult
    def evaluate_evidence_sufficiency(self, evidence: list[DeliveryEvidence], context: EvidenceContext) -> SufficiencyResult
    def evaluate_acceptance_authority(self, user: User, context: AcceptanceContext) -> AuthorityResult
    def escalate_discrepancy(self, discrepancy: DeliveryDiscrepancy) -> EscalationResult
```

---

## 8. Security Requirements

### 8.1 Access Control Matrix

| Operation | Required Capability | Role |
|-------------|---------------------|------|
| Create shipment | `delivery.shipment.create` | Procurement Officer |
| Update shipment | `delivery.shipment.update` | Procurement Officer |
| Record carrier event | `delivery.carrier_event.record` | System / Carrier Portal |
| Create GRN | `delivery.grn.create` | Warehouse Staff |
| Record receipt quantities | `delivery.receipt.record` | Warehouse Staff |
| Perform inspection | `delivery.inspection.perform` | Quality Inspector |
| Accept/reject goods | `delivery.acceptance.decide` | Authorized Reviewer |
| Submit service work | `delivery.service_work.submit` | Service Provider |
| Accept service milestone | `delivery.service.accept` | Service Owner |
| Review evidence | `delivery.evidence.review` | Investigator |
| Resolve discrepancy | `delivery.discrepancy.resolve` | Procurement Manager |
| View delivery dashboard | `delivery.dashboard.view` | Manager |

### RLS Policies

All delivery tables must have RLS policies keyed on `organization_id`.

### Evidence Integrity

- Original documents immutable (DocumentHub append-only)
- OCR extraction versions preserved (TruthOCR)
- Provenance chain unbroken: Document → Extraction → Evidence → Mapping → Verification
- Checksums on all evidence artifacts

---

## 9. API Contract Summary

| Endpoint | Method | Description |
|----------|--------|-------------|
| `POST /delivery/shipments` | Create shipment |
| `GET /delivery/shipments` | List shipments |
| `GET /delivery/shipments/{id}` | Get shipment |
| `PATCH /delivery/shipments/{id}` | Update shipment |
| `POST /delivery/shipments/{id}/events` | Record carrier event |
| `POST /delivery/grns` | Create GRN |
| `GET /delivery/grns` | List GRNs |
| `POST /delivery/grns/{id}/items` | Add receipt line |
| `POST /delivery/grns/{id}/inspect` | Record inspection |
| `POST /delivery/grns/{id}/accept` | Accept/reject goods |
| `POST /delivery/service-agreements` | Create service agreement |
| `POST /delivery/service-agreements/{id}/milestones` | Add milestone |
| `POST /delivery/service-work` | Submit service work |
| `POST /delivery/service-work/{id}/accept` | Accept service |
| `POST /delivery/verification/run` | Run verification |
| `GET /delivery/verification/{id}/findings` | Get findings |
| `POST /delivery/findings/{id}/decide` | Record decision |
| `GET /delivery/timeline/{po_id}` | Get delivery timeline |
| `GET /delivery/dashboard/kpis` | Dashboard metrics |

---

## 10. Testing Strategy

### Test Coverage Targets

| Layer | Target |
|-------|--------|
| Unit tests | ≥ 90% |
| Integration tests | ≥ 80% |
| E2E scenarios | 100% of critical paths |

### Test Categories

| Category | Count | Focus |
|----------|-------|-------|
| Unit | ~300 | Calculations, rules, state transitions, evidence mapping |
| Integration | ~80 | DB, API, DocumentHub, TruthOCR, EntityLink, PurchaseVerify |
| E2E | ~30 | Critical user journeys (goods/service flows) |
| Security | ~40 | AuthZ, RLS, evidence integrity, cross-tenant |
| Contract | 15 | API contract compliance |

### Critical E2E Scenarios

1. Goods ordered and fully received, inspected, accepted
2. Goods ordered but only partially received
3. Goods dispatched but no buyer receipt exists
4. Carrier reports delivery but buyer disputes receipt
5. Goods received but damaged
6. Goods received in excess
7. Goods received at wrong location
8. Multiple shipments fulfil one order
9. Multiple GRNs cover one order
10. Duplicate receipt submitted
11. Supplier identity conflicts
12. Delivery challan and GRN quantities differ
13. Service completed and accepted
14. Service completion submitted without evidence
15. Only some service milestones accepted
16. Recurring service period incomplete
17. Unauthorized acceptance attempt
18. Evidence archived/unavailable under retention policy

---

## 11. Documentation Deliverables

| Document | Path | Status |
|-----------|------|--------|
| Architecture | `docs/deliveryproof/deliveryproof-architecture.md` | Planned |
| Domain Model | `docs/deliveryproof/deliveryproof-domain-model.md` | Planned |
| Database Schema | `docs/deliveryproof/deliveryproof-database-schema.md` | Planned |
| Delivery Lifecycle | `docs/deliveryproof/delivery-lifecycle.md` | Planned |
| Shipment Management | `docs/deliveryproof/shipment-management.md` | Planned |
| Goods Receipt Management | `docs/deliveryproof/goods-receipt-management.md` | Planned |
| Inspection & Acceptance | `docs/deliveryproof/inspection-and-acceptance.md` | Planned |
| Partial Delivery Reconciliation | `docs/deliveryproof/partial-delivery-reconciliation.md` | Planned |
| Service Completion Verification | `docs/deliveryproof/service-completion-verification.md` | Planned |
| Delivery Evidence Classification | `docs/deliveryproof/delivery-evidence-classification.md` | Planned |
| Evidence Provenance | `docs/deliveryproof/evidence-provenance.md` | Planned |
| Delivery Event Reconstruction | `docs/deliveryproof/delivery-event-reconstruction.md` | Planned |
| Delivery Verification Engine | `docs/deliveryproof/delivery-verification-engine.md` | Planned |
| Quantity Reconciliation Rules | `docs/deliveryproof/quantity-reconciliation-rules.md` | Planned |
| Delivery Discrepancy Rules | `docs/deliveryproof/delivery-discrepancy-rules.md` | Planned |
| API Contracts | `docs/deliveryproof/deliveryproof-api-contracts.md` | Planned |
| Security | `docs/deliveryproof/deliveryproof-security.md` | Planned |
| Testing Report | `docs/deliveryproof/deliveryproof-testing-report.md` | Planned |
| Deployment Guide | `docs/deliveryproof/deliveryproof-deployment-guide.md` | Planned |
| Known Limitations | `docs/deliveryproof/deliveryproof-known-limitations.md` | Planned |
| Completion Report | `deliveryproof-phase-completion-report.md` | Planned |

---

## 12. Risk Assessment & Mitigation

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Complex dual workflow (goods vs services) | High | Medium | Separate domain models, shared evidence layer |
| Carrier data integration variability | High | High | Abstract carrier adapter pattern, flexible event schema |
| Evidence authenticity vs integrity confusion | Critical | Medium | Explicit provenance model, clear UI labeling |
| Partial delivery cumulative math errors | Critical | Low | Property-based testing, deterministic decimal math |
| Timeline reconstruction from mixed sources | High | Medium | Source reliability metadata, timezone normalization |
| RLS policy gaps on new tables | Critical | Low | Comprehensive RLS test suite per table |
| Three-way match integration with PurchaseVerify | High | Medium | Shared models, explicit integration contracts |
| Service completion without invoice linkage | Medium | Medium | Explicit service agreement → PO linkage |

---

## Approval & Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Principal Architect | | | |
| Security Lead | | | |
| QA Lead | | | |
| Product Owner | | | |

---

*Document Version: 1.0*
*Last Updated: 2026-12-08*
*Status: **APPROVED FOR IMPLEMENTATION***
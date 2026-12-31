# P09-001 — PurchaseVerify Repository Audit & Implementation Blueprint

## Executive Summary

This document provides a comprehensive implementation blueprint for the PurchaseVerify module (Phase 09) of InvoiceTruth. It audits the existing repository, identifies integration points with DocumentHub (Phase 06), TruthOCR (Phase 07), and EntityLink (Phase 08), and defines the complete implementation plan for the PurchaseVerify module.

## 1. Repository Audit

### Existing Foundation (Phases 06-08)

| Module | Status | Key Components |
|--------|--------|----------------|
| **DocumentHub (Phase 06)** | ✅ Complete | Document upload, storage, categorization, lifecycle, audit |
| **TruthOCR (Phase 07)** | ✅ Complete | OCR pipeline, classification, extraction, validation, review |
| **EntityLink (Phase 08)** | ✅ Complete | Entity resolution, supplier/customer directory, matching, review |

### Existing Database Schema (Migrations 0001-0018)

| Migration | Table | Purpose |
|-----------|-------|---------|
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
| 0011 | `ocr_attempts`, `extracted_texts`, `document_classifications` | OCR processing |
| 0011 (cont.) | `structured_extractions`, `field_extractions`, `validation_findings` | Extraction results |
| 0011 (cont.) | `review_decisions`, `provider_metadata` | Review & provider metadata |
| 0012 | `document_review_workflow_state` | Document review state |
| 0013-0015 | Identity administration | Membership admin, roles, owner transfer |
| 0016 | `document_audit_events` append-only trigger | Audit trail |
| 0017 | `document_audit_append_only` | RLS for documents |
| 0018 | EntityLink RLS | Row-level security for EntityLink tables |

### Existing Domain Models (Phase 06-08)

| Domain | Key Models |
|--------|------------|
| **DocumentHub** | `Document`, `DocumentAuditEvent` |
| **TruthOCR** | `OCRJob`, `OCRAttempt`, `ExtractedText`, `DocumentClassification`, `StructuredExtraction`, `FieldExtraction`, `ValidationFinding`, `ReviewDecision`, `ProviderMetadata` |
| **EntityLink** | `Entity`, `EntityRole`, `EntityAlias`, `EntityIdentifier`, `EntityAddress`, `EntityContact`, `EntityRelationship`, `IdentityCandidate`, `MatchCandidate`, `MatchDecision`, `MergeHistory`, `SplitHistory`, `EntityAuditEvent`, `EntityLinkJob` |

### Existing Integrations

| Integration | Status | Notes |
|-------------|--------|-------|
| DocumentHub → TruthOCR | ✅ Complete | `DocumentHubIntegrator.trigger_ocr_from_documenthub()` |
| TruthOCR → EntityLink | ✅ Complete | `IdentityCandidate` ingestion from `StructuredExtraction` |
| DocumentHub → EntityLink | ✅ Partial | `DocumentHubIntegrator` exists but needs PurchaseVerify integration |

---

## 2. PurchaseVerify Architecture Blueprint

### 2.1 Domain Boundaries

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PURCHASEVERIFY DOMAIN                                │
├─────────────────────────────────────────────────────────────────────────────┤
│  PART A: PROCUREMENT DOMAIN FOUNDATION                                       │
│  ├── P09-001: Repository Audit & Blueprint (THIS DOC)                       │
│  ├── P09-002: Domain Model & Business Lifecycle                             │
│  ├── P09-003: Database Schema & Migrations                                  │
│  ├── P09-004: Configuration & Business Rules Engine                         │
│  ├── P09-005: Lifecycle & State Transition Engine                          │
│                                                                             │
│  PART B: PURCHASE ORDER MANAGEMENT                                          │
│  ├── P09-006: Purchase Requisition & Request                                │
│  ├── P09-007: Purchase Order Creation & Management                          │
│  ├── P09-008: Line Item Management                                          │
│  ├── P09-009: Calculation & Financial Validation                            │
│  ├── P09-010: Revision & Change Management                                  │
│  ├── P09-011: Approval & Authorization Workflow                            │
│  ├── P09-012: Document Generation & Export                                  │
│                                                                             │
│  PART C: INVOICE INGESTION & PROCUREMENT LINKING                            │
│  ├── P09-013: Invoice Discovery & Identification                           │
│  ├── P09-014: Invoice Record & Version Management                          │
│  ├── P09-015: Supplier Identity & PO Linking                               │
│  ├── P09-016: PO Reference Matching                                         │
│  ├── P09-017: Invoice-to-PO Matching Engine                                │
│                                                                             │
│  PART D: PROCUREMENT VERIFICATION ENGINE                                    │
│  ├── P09-018: Two-Way Matching (PO ↔ Invoice)                              │
│  ├── P09-019: Three-Way Matching Architecture                              │
│  ├── P09-020: Quantity & UOM Verification                                   │
│  ├── P09-021: Unit Price, Discount & Charge Verification                   │
│  ├── P09-022: Tax & Currency Verification                                   │
│  ├── P09-023: Invoice Total & Financial Reconciliation                     │
│  ├── P09-024: Duplicate Invoice Detection                                   │
│  ├── P09-025: Discrepancy Detection Engine                                 │
│  ├── P09-026: Verification Decision Engine                                 │
│                                                                             │
│  PART E: USER EXPERIENCE & PROCUREMENT WORKSPACE                            │
│  ├── P09-027: Procurement Dashboard                                         │
│  ├── P09-028: PO Management Workspace                                      │
│  ├── P09-029: Invoice Matching Workspace                                    │
│  ├── P09-030: Discrepancy Investigation Interface                          │
│                                                                             │
│  PART F: SECURITY, INTEGRATION & PRODUCTION QUALITY                        │
│  ├── P09-031: API Contracts & Downstream Integration                       │
│  ├── P09-032: Security, Permissions & Audit Controls                       │
│  ├── P09-033: Automated Testing & E2E Validation                           │
│  ├── P09-034: Completion Gate & Documentation                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Procurement Domain Model

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PROCUREMENT DOMAIN MODEL                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                │
│  │ Requisition  │────►│ Purchase     │────►│   Invoice    │                │
│  │  (Optional)  │     │    Order     │     │   Ingestion  │                │
│  └──────────────┘     └──────┬───────┘     └──────┬───────┘                │
│                              │                      │                        │
│                              ▼                      ▼                        │
│                     ┌──────────────┐         ┌──────────────┐               │
│                     │  Matching    │         │  Verification│               │
│                     │   Engine     │         │   Decision   │               │
│                     └──────┬───────┘         └──────┬───────┘               │
│                            │                        │                        │
│                            ▼                        ▼                        │
│                     ┌─────────────────────────────────────────┐             │
│                     │         VERIFICATION DECISION           │             │
│                     │  • Two-Way Match (PO ↔ Invoice)         │             │
│                     │  • Three-Way (PO + Invoice + Receipt)   │             │
│                     │  • Quantity, Price, Tax, Currency       │             │
│                     │  • Duplicate Detection                  │             │
│                     │  • Discrepancy Classification           │             │
│                     └─────────────────────────────────────────┘             │
│                                    │                                       │
│                                    ▼                                       │
│                         ┌───────────────────────┐                         │
│                         │   VERIFICATION RESULT │                         │
│                         │ • Verified / Partial  │                         │
│                         │ • Discrepancies       │                         │
│                         │ • Requires Review     │                         │
│                         │ • Audit Trail         │                         │
│                         └───────────────────────┘                         │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.3 Database Schema Requirements

| Table Group | Tables | Purpose |
|-------------|--------|---------|
| **Purchase Order Core** | `purchase_orders`, `purchase_order_items`, `purchase_order_revisions` | Core PO management |
| **Requisition** | `purchase_requisitions`, `purchase_requisition_items` | Pre-PO requests |
| **Supplier Management** | `supplier_quotations`, `supplier_quotation_items` | Quotation management |
| **Invoice Linking** | `purchase_invoices`, `purchase_invoice_items`, `invoice_po_matches` | Invoice ingestion & PO linking |
| **Matching & Verification** | `po_invoice_matches`, `verification_findings`, `verification_decisions` | Matching & verification |
| **Three-Way Matching** | `goods_receipts`, `goods_receipt_items`, `three_way_matches` | Three-way matching |
| **Discrepancy & Review** | `discrepancies`, `discrepancy_resolutions`, `verification_decisions` | Discrepancy tracking |
| **Procurement Lifecycle** | `procurement_status_history`, `procurement_audit_events` | Audit trail |

---

## 3. Implementation Plan

### Phase 09A: Foundation & Core Schema (P09-001 to P09-005)
| Prompt | Task | Deliverable |
|--------|------|-------------|
| P09-001 | Repository Audit & Blueprint | This document |
| P09-002 | Domain Model & Lifecycle | Domain model docs + SQLAlchemy models |
| P09-003 | Database Schema & Migrations | Alembic migration + SQLAlchemy models |
| P09-004 | Configuration & Rules Engine | Config schema + rules engine |
| P09-005 | Lifecycle & State Machine | State machine implementation |

### Phase 09B: Purchase Order Management (P09-006 to P09-012)
| Prompt | Task | Deliverable |
|--------|------|-------------|
| P09-006 | Purchase Requisition | Requisition API + UI |
| P09-007 | PO Creation & Management | PO CRUD + line items |
| P09-008 | Line Item Management | Line item CRUD + validation |
| P09-009 | Calculation Engine | Deterministic financial engine |
| P09-010 | Revision Management | PO versioning & change tracking |
| P09-011 | Approval Workflow | RBAC + approval chains |
| P09-012 | Document Generation | PDF/Export + templates |

### Phase 09C: Invoice Ingestion & Linking (P09-013 to P09-017)
| Prompt | Task | Deliverable |
|--------|------|-------------|
| P09-013 | Invoice Discovery | OCR integration + classification |
| P09-014 | Invoice Record Management | Invoice records + versioning |
| P09-015 | Supplier Identity Linking | EntityLink integration |
| P09-016 | PO Reference Matching | Fuzzy + exact matching |
| P09-017 | Invoice-to-PO Matching | Matching engine + results |

### Phase 09D: Verification Engine (P09-018 to P09-026)
| Prompt | Task | Deliverable |
|--------|------|-------------|
| P09-018 | Two-Way Matching | PO ↔ Invoice matching |
| P09-019 | Three-Way Architecture | PO + Invoice + Receipt |
| P09-020 | Quantity/UOM Verification | Qty + UOM comparison |
| P09-021 | Price/Discount/Charge Verification | Financial comparison |
| P09-022 | Tax & Currency Verification | Multi-currency + tax rules |
| P09-023 | Total Reconciliation | Financial totals |
| P09-024 | Duplicate Detection | Duplicate invoice detection |
| P09-025 | Discrepancy Engine | Discrepancy classification |
| P09-026 | Decision Engine | Final verification outcome |

### Phase 09E: Frontend Workspaces (P09-027 to P09-030)
| Prompt | Component | Description |
|--------|-----------|-------------|
| P09-027 | Procurement Dashboard | KPIs, metrics, alerts |
| P09-028 | PO Management Workspace | Full PO lifecycle UI |
| P09-029 | Invoice Matching Workspace | Side-by-side comparison |
| P09-030 | Discrepancy Workspace | Investigation & resolution |

### Phase 09F: Security & Integration (P09-031 to P09-034)
| Prompt | Component | Description |
|--------|-----------|-------------|
| P09-031 | API Contracts | OpenAPI specs + downstream contracts |
| P09-032 | Security & Audit | RLS, RBAC, audit trails |
| P09-033 | Testing | Unit + Integration + E2E + Security |
| P09-034 | Completion Gate | Final validation + docs |

---

## 4. Integration Points

### 4.1 Existing Module Dependencies

| Module | Integration Point | Interface |
|---------|-------------------|-----------|
| **DocumentHub** | Document upload → OCR trigger | `DocumentHubIntegrator.trigger_ocr_from_documenthub()` |
| **TruthOCR** | Invoice extraction | `StructuredExtraction` → `PurchaseInvoice` |
| **EntityLink** | Supplier/Customer identity | `Entity`, `EntityIdentifier`, `EntityAlias` |
| **DocumentHub** | Document storage | `Document` model + `DocumentRepository` |
| **TruthOCR** | Invoice extraction | `StructuredExtraction` → `PurchaseInvoice` |
| **EntityLink** | Supplier/Customer resolution | `Entity`, `EntityIdentifier`, `EntityAlias` |
| **DocumentHub** | Document storage/retrieval | `DocumentRepository` |

### Integration Contracts

| Interface | Provider | Consumer | Contract |
|-----------|----------|----------|----------|
| `DocumentHubIntegrator` | DocumentHub | PurchaseVerify | `trigger_ocr_from_documenthub()` |
| `SupplierResolver` | EntityLink | PurchaseVerify | `resolve_supplier_identity()` |
| `InvoiceIngestion` | TruthOCR | PurchaseVerify | `ingest_purchase_invoice()` |
| `POMatcher` | PurchaseVerify | Downstream | `match_invoice_to_po()` |

---

## 4. Data Model Overview

### 5.1 New Tables Required (Migration 0019)

| Table | Purpose | Key Relationships |
|-------|---------|-------------------|
| `purchase_requisitions` | Pre-PO requests | → `purchase_orders` |
| `purchase_requisition_items` | Requisition line items | → `purchase_requisitions` |
| `purchase_orders` | Core PO entity | ← `purchase_requisitions`, → `purchase_order_items` |
| `purchase_order_items` | PO line items | → `purchase_orders` |
| `purchase_order_revisions` | PO version history | → `purchase_orders` |
| `supplier_quotations` | Supplier quotes | → `purchase_orders` |
| `purchase_invoices` | Invoice records | → `documents`, `entities` (supplier) |
| `purchase_invoice_items` | Invoice line items | → `purchase_invoices` |
| `invoice_po_matches` | Invoice-PO links | ↔ `purchase_orders`, `purchase_invoices` |
| `po_invoice_matches` | Match results | → `purchase_orders`, `purchase_invoices` |
| `goods_receipts` | Delivery evidence | → `purchase_orders` |
| `goods_receipt_items` | Receipt line items | → `goods_receipts` |
| `three_way_matches` | PO + Invoice + Receipt | → `po_invoice_matches`, `goods_receipts` |
| `verification_findings` | Discrepancy findings | → `po_invoice_matches`, `three_way_matches` |
| `verification_decisions` | Human review decisions | → `verification_findings` |
| `discrepancies` | Discrepancy catalog | → `verification_findings` |
| `discrepancy_resolutions` | Resolution tracking | → `discrepancies` |
| `procurement_audit_events` | Complete audit trail | All procurement tables |

---

## 5. Implementation Sequence

### Sprint 1: Foundation (Week 1-2)
- [ ] P09-001: Blueprint (this document)
- [ ] P09-002: Domain model design
- [ ] P09-003: Database migration (0019_procurement_schema)
- [ ] P09-004: Configuration & rules engine
- [ ] P09-005: State machine

### Sprint 2: Purchase Order Core (Week 3-4)
- [ ] P09-006: Requisition management
- [ ] P09-007: PO creation & management
- [ ] P09-008: Line items
- [ ] P09-009: Calculation engine
- [ ] P09-010: Revisions
- [ ] P09-011: Approval workflow
- [ ] P09-012: Document generation

### Sprint 3: Invoice Integration (Week 5-6)
- [ ] Invoice ingestion pipeline
- [ ] Supplier identity resolution
- [ ] PO reference matching
- [ ] Invoice-to-PO matching engine

### Sprint 4: Verification Engine (Week 7-8)
- [ ] Two-way matching
- [ ] Three-way matching
- [ ] Quantity/Price/Tax verification
- [ ] Discrepancy detection
- [ ] Decision engine

### Sprint 5: Frontend & Integration (Week 9-10)
- [ ] Dashboard & workspaces
- [ ] API contracts
- [ ] Security hardening
- [ ] Testing & documentation

---

## 6. Configuration & Rules Engine Design

### Configuration Schema
```python
class ProcurementConfig(BaseModel):
    # PO Requirements
    require_requisition: bool = False
    min_approval_amount: Decimal = Decimal("0")
    
    # Approval thresholds (amount → required approvers)
    approval_thresholds: dict[Decimal, int] = {
        Decimal("1000"): 1,
        Decimal("10000"): 2,
        Decimal("100000"): 3,
    }
    
    # Matching tolerances
    quantity_tolerance_pct: Decimal = Decimal("0.02")  # 2%
    price_tolerance_pct: Decimal = Decimal("0.01")     # 1%
    tax_tolerance_pct: Decimal = Decimal("0.005")      # 0.5%
    
    # Invoice matching
    allow_partial_invoicing: bool = True
    allow_multiple_invoices_per_po: bool = True
    allow_invoice_without_po: bool = True
    
    # Matching tolerances
    exact_match_required: bool = False
    fuzzy_match_threshold: float = 0.85
    
    # Duplicate detection
    duplicate_check_fields: list[str] = ["supplier_id", "invoice_number", "invoice_date", "total"]
    duplicate_threshold: float = 0.95
```

### Rules Engine Interface
```python
class ProcurementRulesEngine:
    """Configurable business rules engine for procurement validation."""
    
    def validate_purchase_order(self, po: PurchaseOrder) -> ValidationResult
    def validate_invoice_against_po(self, invoice: Invoice, po: PurchaseOrder) -> MatchResult
    def evaluate_duplicate_risk(self, invoice: Invoice) -> DuplicateRisk
    def calculate_tolerance(self, field: str, expected: Decimal, actual: Decimal) -> ToleranceResult
    def evaluate_approval_chain(self, po: PurchaseOrder, actor: User) -> ApprovalResult
```

---

## 6. Security Requirements

### 6.1 Access Control Matrix

| Operation | Required Capability | Role |
|-------------|---------------------|------|
| Create requisition | `procurement.requisition.create` | Requester |
| Create PO | `procurement.purchase_order.create` | Buyer |
| Approve PO | `procurement.purchase_order.approve` | Approver |
| View PO | `procurement.purchase_order.read` | Member |
| Upload invoice | `procurement.invoice.upload` | AP Clerk |
| Match invoices | `procurement.invoice.match` | AP Clerk |
| Resolve discrepancies | `procurement.discrepancy.resolve` | AP Manager |
| Approve verification | `procurement.verification.approve` | AP Manager |

### RLS Policies
All procurement tables must have RLS policies keyed on `organization_id`.

---

## 6. API Contract Summary

| Endpoint | Method | Description |
|----------|--------|-------------|
| `POST /procurement/requisitions` | Create requisition |
| `GET /procurement/requisitions` | List requisitions |
| `POST /procurement/purchase-orders` | Create PO |
| `GET /procurement/purchase-orders` | List POs |
| `GET /procurement/purchase-orders/{id}` | Get PO |
| `PATCH /procurement/purchase-orders/{id}` | Update PO |
| `POST /procurement/purchase-orders/{id}/revise` | Create revision |
| `POST /procurement/purchase-orders/{id}/approve` | Approve PO |
| `POST /procurement/purchase-orders/{id}/items` | Add line item |
| `PATCH /procurement/purchase-orders/{id}/items/{item_id}` | Update line item |
| `POST /procurement/invoices` | Upload invoice |
| `POST /procurement/invoices/{id}/match` | Match to PO |
| `GET /procurement/matches` | List matches |
| `POST /procurement/matches/{id}/decide` | Record match decision |
| `GET /procurement/discrepancies` | List discrepancies |
| `POST /procurement/discrepancies/{id}/resolve` | Resolve discrepancy |

---

## 8. Testing Strategy

### Test Coverage Targets
| Layer | Target |
|-------|--------|
| Unit tests | ≥ 90% |
| Integration tests | ≥ 80% |
| E2E scenarios | 100% of critical paths |

### Test Categories
| Category | Count | Focus |
|----------|-------|-------|
| Unit | ~200 | Calculations, rules, state transitions |
| Integration | ~50 | DB, API, external integrations |
| E2E | ~20 | Critical user journeys |
| Security | ~30 | AuthZ, RLS, input validation |
| Contract | 10 | API contract compliance |

---

## 8. Documentation Deliverables

| Document | Path | Status |
|-----------|------|--------|
| Architecture | `docs/purchaseverify/architecture.md` | ✅ (this doc) |
| Data Model | `docs/purchaseverify/procurement-domain-model.md` | ✅ (to create) |
| Database Schema | `docs/purchaseverify/schema.md` | ✅ (to create) |
| API Contracts | `docs/purchaseverify/api-contracts.md` | Planned |
| Matching Engine | `docs/purchaseverify/matching-engine.md` | Planned |
| Verification Engine | `docs/purchaseverify/verification-engine.md` | Planned |
| API Contracts | `docs/purchaseverify/api-contracts.md` | Planned |
| Security | `docs/purchaseverify/security.md` | Planned |
| Deployment | `docs/purchaseverify/deployment.md` | Planned |
| Testing Report | `docs/purchaseverify/testing-report.md` | Planned |
| Known Limitations | `docs/purchaseverify/known-limitations.md` | Planned |
| Completion Report | `purchaseverify-phase-completion-report.md` | Planned |

---

## 10. Risk Assessment & Mitigation

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Complex matching logic bugs | High | Medium | Extensive property-based testing, property-based testing |
| Financial calculation errors | Critical | Low | Decimal-only arithmetic, property-based testing |
| RLS policy gaps | Critical | Low | Comprehensive RLS test suite |
| PO revision complexity | High | Medium | Comprehensive revision test suite |
| Three-way matching complexity | High | Medium | Property-based testing with synthetic data |
| Supplier identity conflicts | Medium | Medium | EntityLink integration tests |
| Performance at scale | Medium | Medium | Load testing with synthetic data |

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
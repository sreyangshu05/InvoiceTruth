# P11-001 — PayMatch Repository Audit & Implementation Blueprint

## Executive Summary

This document provides a comprehensive implementation blueprint for the PayMatch module (Phase 11) of InvoiceTruth. It audits the existing repository (Phases 06-10: DocumentHub, TruthOCR, EntityLink, PurchaseVerify, DeliveryProof), identifies integration points, and defines the complete implementation plan for payment processing, bank statement ingestion, and financial reconciliation.

---

## 1. Repository Audit

### Existing Foundation (Phases 06-10)

| Module | Status | Key Components |
|--------|--------|----------------|
| **DocumentHub (Phase 06)** | ✅ Complete | Document upload, storage, categorization, lifecycle, audit, security scanning |
| **TruthOCR (Phase 07)** | ✅ Complete | OCR pipeline, classification, extraction, validation, review, provider abstraction |
| **EntityLink (Phase 08)** | ✅ Complete | Entity resolution, supplier/customer directory, matching, review, merge/split |
| **PurchaseVerify (Phase 09)** | ✅ Complete | Procurement domain, PO/invoice matching, verification engine, three-way matching |
| **DeliveryProof (Phase 10)** | ✅ Complete | Shipment/GRN management, inspection/acceptance, service completion, evidence, verification |

### Existing Database Schema (Migrations 0001-0020)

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
| 0020 | DeliveryProof tables | Shipments, delivery events, GRN inspection/acceptance, service agreements, milestones, work records, evidence, timeline, verification, audit |

### Existing Domain Models (Phase 06-10)

| Domain | Key Models |
|--------|------------|
| **DocumentHub** | `Document`, `DocumentAuditEvent` |
| **TruthOCR** | `OCRJob`, `OCRAttempt`, `ExtractedText`, `DocumentClassification`, `StructuredExtraction`, `FieldExtraction`, `ValidationFinding`, `ReviewDecision`, `ProviderMetadata` |
| **EntityLink** | `Entity`, `EntityRole`, `EntityAlias`, `EntityIdentifier`, `EntityAddress`, `EntityContact`, `EntityRelationship`, `IdentityCandidate`, `MatchCandidate`, `MatchDecision`, `MergeHistory`, `SplitHistory`, `EntityAuditEvent`, `EntityLinkJob` |
| **PurchaseVerify** | `PurchaseRequisition`, `PurchaseOrder`, `PurchaseOrderItem`, `PurchaseOrderRevision`, `SupplierQuotation`, `PurchaseInvoice`, `PurchaseInvoiceItem`, `InvoicePOMatch`, `POInvoiceMatch`, `GoodsReceipt`, `GoodsReceiptItem`, `ThreeWayMatch`, `VerificationFinding`, `VerificationDecision`, `Discrepancy`, `DiscrepancyResolution`, `ProcurementAuditEvent` |
| **DeliveryProof** | `Shipment`, `ShipmentItem`, `ShipmentEvent`, `DeliveryEvent`, `DeliveryEventSource`, `InspectionRecord`, `AcceptanceRecord`, `ServiceAgreement`, `ServiceMilestone`, `ServiceWorkRecord`, `ServiceAcceptance`, `DeliveryEvidence`, `EvidenceMapping`, `EvidenceProvenance`, `DeliveryTimelineEvent`, `EventSourceReliability`, `DeliveryVerificationJob`, `DeliveryMatchResult`, `FulfilmentReconciliation`, `DeliveryDiscrepancy`, `DeliveryVerificationDecision`, `DeliveryAuditEvent`, `DeliveryStatusHistory` |

### Existing Integrations

| Integration | Status | Notes |
|-------------|--------|-------|
| DocumentHub → TruthOCR | ✅ Complete | `DocumentHubIntegrator.trigger_ocr_from_documenthub()` |
| TruthOCR → EntityLink | ✅ Complete | `IdentityCandidate` ingestion from `StructuredExtraction` |
| DocumentHub → EntityLink | ✅ Partial | `DocumentHubIntegrator` exists |
| PurchaseVerify → DocumentHub | ✅ Complete | `PurchaseInvoice.document_id` FK |
| PurchaseVerify → EntityLink | ✅ Complete | Supplier/entity FKs on PO, invoice, receipt |
| PurchaseVerify → TruthOCR | ✅ Complete | Invoice extraction metadata on `PurchaseInvoice` |
| DeliveryProof → DocumentHub | ✅ Complete | Evidence documents via `Document` |
| DeliveryProof → TruthOCR | ✅ Complete | Evidence extraction via `OCRJob` |
| DeliveryProof → EntityLink | ✅ Complete | Supplier/carrier FKs |
| DeliveryProof → PurchaseVerify | ✅ Complete | `PurchaseOrder`, `GoodsReceipt` FKs |

---

## 2. PayMatch Architecture Blueprint

### 2.1 Domain Boundaries

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PAYMATCH DOMAIN                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│  SECTION A: MODULE DISCOVERY & DOMAIN FOUNDATION                            │
│  ├── P11-001: Repository Audit & Blueprint (THIS DOC)                      │
│  ├── P11-002: Payment Domain Model & Financial Lifecycle                   │
│  ├── P11-003: Payment Database Schema & Migration                          │
│  ├── P11-004: Financial Account & Payment Configuration                    │
│  ├── P11-005: Payment Lifecycle & State Transition Engine                  │
│                                                                             │
│  SECTION B: PAYMENT RECORD MANAGEMENT                                       │
│  ├── P11-006: Payment Obligation & Outstanding Liability                   │
│  ├── P11-007: Payment Record Creation & Management                         │
│  ├── P11-008: Payment Approval & Authorization Integration                 │
│  ├── P11-009: Payment Method & Payment Channel Management                  │
│  ├── P11-010: Payment Scheduling & Due-Date Monitoring                     │
│  ├── P11-011: Partial Payments, Multiple Payments & Allocation             │
│  ├── P11-012: Payment Reference & Remittance Information                   │
│                                                                             │
│  SECTION C: BANK STATEMENT & TRANSACTION INGESTION                          │
│  ├── P11-013: Bank Statement Domain Model & Import Architecture            │
│  ├── P11-014: Secure Bank Statement Upload & Validation                    │
│  ├── P11-015: Bank Statement Parsing & Normalization Engine                │
│  ├── P11-016: Bank Transaction Record Management                           │
│  ├── P11-017: Statement Integrity & Import Reconciliation Validation       │
│  ├── P11-018: Bank Transaction Categorization & Classification             │
│                                                                             │
│  SECTION D: PAYMENT EVIDENCE & MATCHING ENGINE                              │
│  ├── P11-019: Payment Evidence Architecture & Provenance                   │
│  ├── P11-020: Payment-to-Invoice Candidate Generation                      │
│  ├── P11-021: Exact Payment Reference Matching                             │
│  ├── P11-022: Payment Amount & Currency Matching                           │
│  ├── P11-023: Payment Date & Value Date Matching                           │
│  ├── P11-024: Supplier/Customer/Counterparty Matching (EntityLink)         │
│  ├── P11-025: Multi-Payment & Multi-Invoice Reconciliation                 │
│  ├── P11-026: Payment Confidence & Match Explanation                       │
│  ├── P11-027: Payment Reconciliation Decision Engine                       │
│                                                                             │
│  SECTION E: SETTLEMENT, REFUNDS & EXCEPTIONS                                │
│  ├── P11-028: Settlement Verification & Payment Completion                 │
│  ├── P11-029: Refund, Reversal & Chargeback Management                     │
│  ├── P11-030: Bank Charges, Fees & Net Settlement Reconciliation           │
│  ├── P11-031: Unidentified & Unallocated Transaction Investigation         │
│                                                                             │
│  SECTION F: PAYMATCH USER EXPERIENCE                                        │
│  ├── P11-032: PayMatch Dashboard & Financial Overview                      │
│  ├── P11-033: Payment Management Workspace                                 │
│  ├── P11-034: Bank Statement & Reconciliation Workspace                    │
│  ├── P11-035: Unified Payment Matching & Investigation Interface           │
│                                                                             │
│  SECTION G: INTEGRATION, SECURITY & QUALITY                                 │
│  ├── P11-036: APIs, Integration Contracts & Module Interoperability        │
│  ├── P11-037: Security, Privacy & Financial Data Protection                │
│  ├── P11-038: Financial Integrity & Concurrency Testing                    │
│  ├── P11-039: Automated Testing & End-to-End Validation                    │
│  ├── P11-040: Performance, Reliability & Operational Observability         │
│  ├── P11-041: Documentation, User Guidance & Technical Handoff             │
│  ├── P11-042: Final Validation, Completion Gate & Phase Handoff            │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Payment Domain Model

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PAYMENT DOMAIN MODEL                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │  Payment        │    │  Payment        │    │  Bank           │         │
│  │  Obligation     │───►│  Record         │───►│  Transaction    │         │
│  │  (Liability)    │    │  (Instruction)  │    │  (Evidence)     │         │
│  └─────────────────┘    └────────┬────────┘    └────────┬────────┘         │
│                                 │                       │                  │
│                                 ▼                       ▼                  │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    MATCHING & RECONCILIATION ENGINE                  │   │
│  │  • Candidate Generation (Amount, Ref, Date, Counterparty)          │   │
│  │  • Exact Reference Matching (UTR, Gateway ID, Cheque #)            │   │
│  │  • Amount/Currency Matching (Exact, Partial, FX, Fees)             │   │
│  │  • Date/Value Date Matching (Configurable Windows)                 │   │
│  │  • Counterparty Matching (EntityLink Integration)                  │   │
│  │  • Multi-Payment/Multi-Invoice Allocation                          │   │
│  │  • Confidence Scoring & Explainable Rationale                      │   │
│  │  • Decision Engine (Matched, Partial, Unmatched, Disputed)         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                       │
│                                    ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    SETTLEMENT & EXCEPTION HANDLING                   │   │
│  │  • Settlement Verification (Initiated → Authorized → Settled)      │   │
│  │  • Refund/Reversal/Chargeback Management                           │   │
│  │  • Bank Charges, Fees & Net Settlement Reconciliation              │   │
│  │  • Unidentified/Unallocated Transaction Investigation              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.3 Database Schema Requirements

| Table Group | Tables | Purpose |
|-------------|--------|---------|
| **Financial Accounts** | `financial_accounts`, `financial_account_balances` | Bank accounts, payment gateway accounts, cash accounts |
| **Payment Obligations** | `payment_obligations`, `payment_obligation_adjustments` | Liabilities from invoices, expenses, commitments |
| **Payment Records** | `payment_records`, `payment_record_evidence` | Payment instructions, authorizations, evidence |
| **Payment Allocations** | `payment_allocations`, `payment_allocation_history` | Many-to-many payment ↔ obligation mapping |
| **Bank Statements** | `bank_statements`, `bank_statement_imports` | Statement metadata, import tracking |
| **Bank Transactions** | `bank_transactions`, `bank_transaction_categorization` | Individual transactions from statements |
| **Transaction Categorization** | `transaction_categories`, `categorization_rules` | Rule-based classification engine |
| **Payment Evidence** | `payment_evidence`, `evidence_provenance` | Evidence from statements, receipts, confirmations |
| **Matching & Reconciliation** | `reconciliation_sessions`, `reconciliation_matches`, `reconciliation_exceptions` | Matching engine orchestration |
| **Settlement & Exceptions** | `settlement_records`, `refund_records`, `reversal_records`, `chargeback_records` | Settlement verification, exceptions |
| **Audit & Lifecycle** | `payment_audit_events`, `payment_status_history` | Complete audit trail |

---

## 3. Implementation Plan

### Phase 11A: Foundation & Core Schema (P11-001 to P11-005)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P11-001 | Repository Audit & Blueprint | This document |
| P11-002 | Payment Domain Model & Lifecycle | Domain model docs + SQLAlchemy models |
| P11-003 | Payment Database Schema & Migration | Alembic migration + SQLAlchemy models |
| P11-004 | Financial Account & Configuration | Config schema + account management |
| P11-005 | Lifecycle & State Machine | State machine implementation |

### Phase 11B: Payment Record Management (P11-006 to P11-012)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P11-006 | Payment Obligation Management | Obligation engine + API |
| P11-007 | Payment Record Creation | Payment CRUD + evidence |
| P11-008 | Payment Approval Integration | WorkflowFlow integration |
| P11-009 | Payment Method Management | Method classification + channels |
| P11-010 | Payment Scheduling | Due-date monitoring + calendar |
| P11-011 | Payment Allocation Engine | Partial/multi-payment allocation |
| P11-012 | Payment Reference Management | Remittance info + normalization |

### Phase 11C: Bank Statement & Transaction Ingestion (P11-013 to P11-018)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P11-013 | Bank Statement Domain Model | Statement/import models |
| P11-014 | Secure Upload & Validation | Secure upload pipeline |
| P11-015 | Parsing & Normalization Engine | Multi-format parser |
| P11-016 | Bank Transaction Records | Transaction CRUD + evidence |
| P11-017 | Statement Integrity Validation | Balance/duplicate checks |
| P11-018 | Transaction Categorization | Rule-based classification |

### Phase 11D: Payment Evidence & Matching Engine (P11-019 to P11-027)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P11-019 | Evidence Architecture | Evidence models + provenance |
| P11-020 | Candidate Generation | Matching candidate engine |
| P11-021 | Exact Reference Matching | UTR/gateway/cheque matching |
| P11-022 | Amount/Currency Matching | Amount/FX/fee matching |
| P11-023 | Date/Value Date Matching | Date window matching |
| P11-024 | Counterparty Matching | EntityLink integration |
| P11-025 | Multi-Payment/Invoice Reconciliation | Complex allocation engine |
| P11-026 | Confidence & Explanation | Explainable matching |
| P11-027 | Decision Engine | Authoritative reconciliation |

### Phase 11E: Settlement, Refunds & Exceptions (P11-028 to P11-031)

| Prompt | Task | Deliverable |
|--------|------|-------------|
| P11-028 | Settlement Verification | Settlement state engine |
| P11-029 | Refund/Reversal/Chargeback | Exception management |
| P11-030 | Fees & Net Settlement | Fee reconciliation |
| P11-031 | Unidentified Transaction Investigation | Investigation workspace |

### Phase 11F: Frontend Workspaces (P11-032 to P11-035)

| Prompt | Component | Description |
|--------|-----------|-------------|
| P11-032 | PayMatch Dashboard | KPIs, metrics, alerts |
| P11-033 | Payment Management Workspace | Full payment lifecycle UI |
| P11-034 | Bank Statement Workspace | Upload, import, categorization |
| P11-035 | Matching & Investigation Interface | Side-by-side comparison |

### Phase 11G: Security & Integration (P11-036 to P11-042)

| Prompt | Component | Description |
|--------|-----------|-------------|
| P11-036 | API Contracts & Integration | OpenAPI specs + downstream contracts |
| P11-037 | Security & Privacy | RLS, RBAC, audit, secrets |
| P11-038 | Financial Integrity Testing | Decimal, concurrency, idempotency |
| P11-039 | Automated Testing | Unit + Integration + E2E + Security |
| P11-040 | Performance & Observability | Metrics, alerts, batch processing |
| P11-041 | Documentation & Handoff | Architecture, API, ops guides |
| P11-042 | Completion Gate | Final validation + report |

---

## 4. Integration Points

### 4.1 Existing Module Dependencies

| Module | Integration Point | Interface |
|--------|-------------------|-----------|
| **DocumentHub** | Document upload → Evidence ingestion | `DocumentHubIntegrator.trigger_evidence_ingestion()` |
| **TruthOCR** | Bank statement PDF extraction | `StructuredExtraction` → `PaymentEvidence` |
| **EntityLink** | Supplier/Customer/Counterparty identity | `Entity`, `EntityIdentifier`, `EntityAlias` |
| **PurchaseVerify** | Invoice/Payment Obligation linking | `PurchaseInvoice`, `PaymentObligation` |
| **DeliveryProof** | GRN/Payment linkage | `GoodsReceipt`, `AcceptanceRecord` |

### Integration Contracts

| Interface | Provider | Consumer | Contract |
|-----------|----------|----------|----------|
| `DocumentHubIntegrator` | DocumentHub | PayMatch | `trigger_evidence_ingestion()` |
| `SupplierResolver` | EntityLink | PayMatch | `resolve_supplier_identity()` |
| `CustomerResolver` | EntityLink | PayMatch | `resolve_customer_identity()` |
| `CounterpartyResolver` | EntityLink | PayMatch | `resolve_counterparty_identity()` |
| `InvoiceObligationProvider` | PurchaseVerify | PayMatch | `get_outstanding_obligations()` |
| `DeliveryProofProvider` | DeliveryProof | PayMatch | `get_accepted_receipts()` |
| `PaymentMatcher` | PayMatch | Downstream | `match_payment_to_obligation()` |
| `SettlementProvider` | PayMatch | Downstream | `verify_settlement()` |

---

## 5. Configuration & Rules Engine Design

### Configuration Schema

```python
class PayMatchConfig(BaseModel):
    # Payment Obligation Rules
    auto_create_obligation_from_verified_invoice: bool = True
    require_approval_above_amount: Decimal = Decimal("10000")
    
    # Approval thresholds (amount → required approvers)
    approval_thresholds: dict[Decimal, int] = {
        Decimal("10000"): 1,
        Decimal("50000"): 2,
        Decimal("100000"): 3,
    }
    
    # Payment Matching Tolerances
    exact_amount_tolerance: Decimal = Decimal("0.01")  # 1 cent
    partial_payment_tolerance_pct: Decimal = Decimal("0.02")  # 2%
    fx_tolerance_pct: Decimal = Decimal("0.015")  # 1.5%
    fee_tolerance_pct: Decimal = Decimal("0.05")  # 5%
    
    # Date Matching Windows
    payment_date_window_days: int = 7
    value_date_window_days: int = 3
    
    # Payment Matching
    allow_partial_payment: bool = True
    allow_multiple_payments_per_invoice: bool = True
    allow_one_payment_multiple_invoices: bool = True
    require_reference_match: bool = False
    fuzzy_reference_threshold: float = 0.85
    
    # Matching Weights
    amount_weight: float = 0.4
    reference_weight: float = 0.3
    counterparty_weight: float = 0.2
    date_weight: float = 0.1
    
    # Thresholds
    auto_match_threshold: float = 0.95
    suggest_match_threshold: float = 0.85
    manual_review_threshold: float = 0.70
    
    # Settlement
    require_settlement_evidence: bool = True
    settlement_grace_days: int = 3
    
    # Fees
    default_fee_handling: str = "separate_line_item"  # separate_line_item | reduce_principal
    max_fee_pct: Decimal = Decimal("0.05")
    
    # Refunds/Reversals
    refund_approval_required_above: Decimal = Decimal("5000")
    chargeback_notification_days: int = 30
    
    # Unidentified Transactions
    auto_categorize_unknown: bool = True
    unidentified_retention_days: int = 90
    
    # Currencies
    base_currency: str = "USD"
    supported_currencies: list[str] = ["USD", "EUR", "GBP", "INR"]
    fx_rate_source: str = "ecb"  # ecb | fixer | manual
```

### Rules Engine Interface

```python
class PayMatchRulesEngine:
    """Configurable business rules engine for payment reconciliation."""
    
    def validate_payment_obligation(self, obligation: PaymentObligation) -> ValidationResult
    def evaluate_payment_against_obligation(self, payment: PaymentRecord, obligation: PaymentObligation) -> MatchResult
    def evaluate_duplicate_risk(self, payment: PaymentRecord) -> DuplicateRisk
    def calculate_allocation(self, payment: PaymentRecord, obligations: list[PaymentObligation]) -> AllocationPlan
    def evaluate_settlement_evidence(self, payment: PaymentRecord, bank_txn: BankTransaction) -> SettlementResult
    def evaluate_refund_eligibility(self, payment: PaymentRecord) -> RefundEligibility
    def categorize_transaction(self, txn: BankTransaction) -> CategoryResult
```

---

## 6. Security Requirements

### 6.1 Access Control Matrix

| Operation | Required Capability | Role |
|-------------|---------------------|------|
| Create payment obligation | `payments.obligation.create` | Finance User |
| View payment obligations | `payments.obligation.read` | Finance Viewer |
| Create payment record | `payments.record.create` | Finance User |
| Approve payment | `payments.record.approve` | Finance Manager |
| Execute payment | `payments.record.execute` | Treasurer |
| Upload bank statement | `payments.bank.upload` | Finance User |
| Categorize transactions | `payments.bank.categorize` | Finance User |
| Run reconciliation | `payments.reconcile.run` | Reconciliation Specialist |
| Confirm matches | `payments.reconcile.confirm` | Reconciliation Specialist |
| Resolve exceptions | `payments.exception.resolve` | Finance Manager |
| Process refund | `payments.refund.process` | Finance Manager |
| Process reversal | `payments.reversal.process` | Finance Manager |
| View dashboard | `payments.dashboard.view` | Manager |
| View audit trail | `payments.audit.view` | Auditor |

### RLS Policies

All PayMatch tables must have RLS policies keyed on `organization_id`.

```sql
-- Example RLS policy (applied to all PayMatch tables)
ALTER TABLE payment_records ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON payment_records
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

### Evidence Integrity

- Original bank statements immutable (DocumentHub append-only)
- OCR extraction versions preserved (TruthOCR)
- Provenance chain unbroken: Statement → Extraction → Evidence → Mapping → Reconciliation
- Checksums on all evidence artifacts

---

## 7. API Contract Summary

| Endpoint | Method | Description |
|----------|--------|-------------|
| `POST /payments/obligations` | Create payment obligation |
| `GET /payments/obligations` | List obligations |
| `GET /payments/obligations/{id}` | Get obligation |
| `PATCH /payments/obligations/{id}` | Update obligation |
| `POST /payments/records` | Create payment record |
| `GET /payments/records` | List payment records |
| `GET /payments/records/{id}` | Get payment record |
| `PATCH /payments/records/{id}` | Update payment record |
| `POST /payments/records/{id}/approve` | Approve payment |
| `POST /payments/records/{id}/execute` | Execute payment |
| `POST /payments/records/{id}/allocate` | Allocate payment |
| `POST /payments/bank-statements` | Upload bank statement |
| `GET /payments/bank-statements` | List statements |
| `POST /payments/bank-statements/{id}/import` | Import statement |
| `GET /payments/bank-statements/{id}/transactions` | List transactions |
| `POST /payments/reconciliation/run` | Run reconciliation |
| `GET /payments/reconciliation/{id}/matches` | Get match candidates |
| `POST /payments/matches/{id}/confirm` | Confirm match |
| `POST /payments/matches/{id}/reject` | Reject match |
| `POST /payments/reconciliation/{id}/decide` | Record decision |
| `POST /payments/settlement/verify` | Verify settlement |
| `POST /payments/refunds` | Process refund |
| `POST /payments/reversals` | Process reversal |
| `GET /payments/dashboard/kpis` | Dashboard metrics |
| `GET /payments/audit` | Audit trail |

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
| Unit | ~400 | Calculations, rules, state transitions, allocations |
| Integration | ~100 | DB, API, DocumentHub, TruthOCR, EntityLink, PurchaseVerify, DeliveryProof |
| E2E | ~40 | Critical user journeys |
| Security | ~50 | AuthZ, RLS, evidence integrity, injection |
| Contract | 20 | API contract compliance |
| Financial Integrity | ~100 | Decimal precision, concurrency, idempotency |

---

## 9. Documentation Deliverables

| Document | Path | Status |
|-----------|------|--------|
| Architecture | `docs/paymatch/architecture.md` | Planned |
| Domain Model | `docs/paymatch/payment-domain-model.md` | Planned |
| Database Schema | `docs/paymatch/database-schema.md` | Planned |
| API Contracts | `docs/paymatch/api-contracts.md` | Planned |
| Matching Engine | `docs/paymatch/matching-engine.md` | Planned |
| Verification Engine | `docs/paymatch/verification-engine.md` | Planned |
| Reconciliation Engine | `docs/paymatch/reconciliation-engine.md` | Planned |
| Security | `docs/paymatch/security.md` | Planned |
| Deployment | `docs/paymatch/deployment.md` | Planned |
| Testing Report | `docs/paymatch/testing-report.md` | Planned |
| Known Limitations | `docs/paymatch/known-limitations.md` | Planned |
| Completion Report | `paymatch-phase-completion-report.md` | Planned |

---

## 10. Risk Assessment & Mitigation

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Decimal precision errors in financial calculations | Critical | Low | Decimal-only arithmetic, property-based testing |
| Concurrent allocation double-spending | Critical | Medium | Database transactions, row-level locking, idempotency keys |
| RLS policy gaps | Critical | Low | Comprehensive RLS test suite per table |
| Bank statement format variability | High | High | Provider-independent parser, extensive test fixtures |
| FX rate handling in historical reconciliation | High | Medium | Explicit rate source/date, configurable tolerances |
| Duplicate bank statement imports | High | Medium | Idempotency keys, duplicate detection |
| Refund/reversal audit trail gaps | High | Low | Immutable audit events, immutable original records |
| EntityLink counterparty resolution ambiguity | Medium | Medium | Explicit confidence scoring, human review queue |
| Settlement evidence insufficiency | High | Medium | Configurable evidence requirements, escalation |
| Large statement import performance | Medium | Medium | Streaming parse, batch processing, async jobs |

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
*Last Updated: 2026-12-09*
*Status: **APPROVED FOR IMPLEMENTATION***
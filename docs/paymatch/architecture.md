# PayMatch Architecture

## P11-036 through P11-042 — Architecture Documentation

---

## 1. System Overview

PayMatch is the Payment Processing and Financial Reconciliation module of InvoiceTruth (Phase 11). It provides a complete, auditable, and explainable payment processing system integrated with DocumentHub, TruthOCR, EntityLink, PurchaseVerify, and DeliveryProof.

### Core Principles

1. **Payment Initiation ≠ Authorization ≠ Settlement** - Three distinct phases with independent evidence
2. **Payer Debit ≠ Supplier Receipt** - Require independent settlement evidence
3. **Decimal Precision** - All monetary values use `Decimal` with explicit precision (Numeric(19,4) for amounts)
4. **Tenant Isolation** - All tables scoped via `organization_id` with Row Level Security (RLS)
5. **Full Provenance Chain** - Document → Extraction → Evidence → Mapping → Reconciliation

---

## 2. Module Architecture

### 2.1 Package Structure

```
invoicetruth/paymatch/
├── __init__.py              # Public API exports
├── config.py                # Configuration schema & business rules
├── schemas.py               # Pydantic API schemas (60+ models)
├── domain/
│   ├── __init__.py          # Domain model exports
│   └── models.py            # SQLAlchemy 2.0 models (26 tables)
├── repository.py            # Data access layer (10 repositories)
├── service.py               # Business logic (9 services)
├── parsers.py               # Bank statement parsers (CSV, OFX, QIF, CAMT, JSON)
├── matching.py              # Matching engine (5 algorithms + decision engine)
└── api/
    └── routes/
        └── payments.py      # 50+ REST endpoints
```

### 2.2 Database Schema (26 Tables)

| Table Group | Tables | Purpose |
|-------------|--------|---------|
| **Financial Accounts** | `financial_accounts`, `financial_account_balance_history` | Bank accounts, payment gateways, cash accounts |
| **Payment Obligations** | `payment_obligations`, `payment_obligation_adjustments` | Liabilities from invoices, expenses |
| **Payment Records** | `payment_records`, `payment_record_evidence` | Payment instructions, authorizations |
| **Payment Allocations** | `payment_allocations`, `payment_allocation_history` | Many-to-many payment ↔ obligation mapping |
| **Bank Statements** | `bank_statements`, `bank_statement_imports` | Statement metadata, import tracking |
| **Bank Transactions** | `bank_transactions` | Individual transactions from statements |
| **Transaction Categorization** | `transaction_categories`, `categorization_rules` | Rule-based classification engine |
| **Payment Evidence** | `payment_evidence`, `evidence_mappings`, `evidence_provenance` | Evidence from statements, receipts, confirmations |
| **Matching & Reconciliation** | `reconciliation_sessions`, `reconciliation_matches`, `reconciliation_exceptions`, `reconciliation_decisions` | Matching engine orchestration |
| **Settlement & Exceptions** | `settlement_records`, `refund_records`, `reversal_records`, `chargeback_records` | Settlement verification, exceptions |
| **Audit & Lifecycle** | `payment_audit_events`, `payment_status_history` | Complete audit trail |

---

## 3. Data Flow Architecture

### 3.1 Payment Lifecycle

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Payment        │     │  Payment        │     │  Bank           │
│  Obligation     │────►│  Record         │────►│  Transaction    │
│  (Liability)    │     │  (Instruction)  │     │  (Evidence)     │
└─────────────────┘     └────────┬────────┘     └────────┬────────┘
                                 │                       │
                                 ▼                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    MATCHING & RECONCILIATION ENGINE                  │
│  • Candidate Generation (Amount, Ref, Date, Counterparty)          │
│  • Exact Reference Matching (UTR, Gateway ID, Cheque #)            │
│  • Amount/Currency Matching (Exact, Partial, FX, Fees)             │
│  • Date/Value Date Matching (Configurable Windows)                 │
│  • Counterparty Matching (EntityLink Integration)                  │
│  • Multi-Payment/Multi-Invoice Allocation                          │
│  • Confidence Scoring & Explainable Rationale                      │
│  • Decision Engine (Matched, Partial, Unmatched, Disputed)         │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    SETTLEMENT & EXCEPTION HANDLING                   │
│  • Settlement Verification (Initiated → Authorized → Settled)      │
│  • Refund/Reversal/Chargeback Management                           │
│  • Bank Charges, Fees & Net Settlement Reconciliation              │
│  • Unidentified/Unallocated Transaction Investigation              │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 Bank Statement Ingestion Flow

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   Upload     │───►│   Parse      │───►│  Categorize  │───►│  Reconcile   │
│   (CSV/OFX/  │    │  (Multi-fmt) │    │  (Rules)     │    │  (Engine)    │
│   QIF/CAMT)  │    │              │    │              │    │              │
└──────────────┘    └──────────────┘    └──────────────┘    └──────────────┘
       │                  │                  │                  │
       ▼                  ▼                  ▼                  ▼
  Validation          Normalization      Auto-categorize    Matching
  (format, sig)       (dates, amounts)   (keywords, regex)  (algorithms)
```

---

## 4. Integration Points

### 4.1 Upstream Dependencies

| Module | Integration Point | Interface |
|--------|-------------------|-----------|
| **DocumentHub** | Document upload → Evidence ingestion | `trigger_evidence_ingestion()` |
| **TruthOCR** | Bank statement PDF extraction | `StructuredExtraction` → `PaymentEvidence` |
| **EntityLink** | Supplier/Customer identity | `resolve_counterparty_identity()` |
| **PurchaseVerify** | Invoice/Payment Obligation linking | `PaymentObligation` from `PurchaseInvoice` |
| **DeliveryProof** | GRN/Payment linkage | `GoodsReceipt` → `PaymentObligation` |

### 4.2 Downstream Consumers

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

## 5. Configuration & Rules Engine

### 5.1 PayMatchConfig

All business rules externalized in `PayMatchConfig`:

```python
class PayMatchConfig(BaseModel):
    # Payment Obligation Rules
    auto_create_obligation_from_verified_invoice: bool = True
    require_approval_above_amount: Decimal = Decimal("10000")
    approval_thresholds: dict[Decimal, int] = {
        Decimal("10000"): 1,
        Decimal("50000"): 2,
        Decimal("100000"): 3,
    }
    
    # Payment Matching Tolerances
    exact_amount_tolerance: Decimal = Decimal("0.01")
    partial_payment_tolerance_pct: Decimal = Decimal("0.02")
    fx_tolerance_pct: Decimal = Decimal("0.015")
    fee_tolerance_pct: Decimal = Decimal("0.05")
    
    # Matching Weights (sum to 1.0)
    amount_weight: float = 0.4
    reference_weight: float = 0.3
    counterparty_weight: float = 0.2
    date_weight: float = 0.1
    
    # Confidence Thresholds
    auto_match_threshold: float = 0.95
    suggest_match_threshold: float = 0.85
    manual_review_threshold: float = 0.70
    
    # ... (50+ configurable parameters)
```

### 5.2 Rules Engine Interface

```python
class PayMatchRulesEngine:
    def validate_payment_obligation(self, obligation) -> ValidationResult
    def evaluate_payment_against_obligation(self, payment, obligation) -> MatchResult
    def evaluate_duplicate_risk(self, payment) -> DuplicateRisk
    def calculate_allocation(self, payment, obligations) -> AllocationPlan
    def evaluate_settlement_evidence(self, payment, bank_txn) -> SettlementResult
    def evaluate_refund_eligibility(self, payment) -> RefundEligibility
    def categorize_transaction(self, txn) -> CategoryResult
```

---

## 6. Security Architecture

### 6.1 Access Control Matrix

| Operation | Required Capability | Role |
|-----------|---------------------|------|
| Create payment obligation | `payments.obligation.create` | Finance User |
| View payment obligations | `payments.obligation.read` | Finance Viewer |
| Create payment record | `payments.record.create` | Finance User |
| Approve payment | `payments.record.approve` | Finance Manager |
| Execute payment | `payments.record.execute` | Treasurer |
| Upload bank statement | `payments.bank.upload` | Finance User |
| Categorize transactions | `payments.bank.categorize` | Finance User |
| Run reconciliation | `reconciliation.run` | Reconciliation Specialist |
| Confirm matches | `reconciliation.decide` | Reconciliation Specialist |
| Resolve exceptions | `payments.exception.resolve` | Finance Manager |
| Process refund | `payments.refund.process` | Finance Manager |
| View dashboard | `payments.dashboard.view` | Manager |
| View audit trail | `audit.read` | Auditor |

### 6.2 Row Level Security

All PayMatch tables have RLS policies keyed on `organization_id`:

```sql
ALTER TABLE payment_records ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON payment_records
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

Tables without direct `organization_id` use JOIN-based policies:
- `financial_account_balance_history` → JOIN `financial_accounts`
- `payment_record_evidence` → JOIN `payment_records`
- `evidence_provenance` → JOIN `payment_evidence`
- `bank_statement_imports` → JOIN `bank_statements`

### 6.3 Evidence Integrity

- Original bank statements immutable (DocumentHub append-only)
- OCR extraction versions preserved (TruthOCR)
- Provenance chain unbroken: Statement → Extraction → Evidence → Mapping → Reconciliation
- SHA-256 checksums on all evidence artifacts

---

## 6. API Contract Summary

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/payments/accounts` | POST/GET/PATCH/DELETE | Financial account CRUD |
| `/payments/obligations` | POST/GET/PATCH/DELETE | Payment obligation CRUD |
| `/payments/obligations/{id}/adjustments` | POST | Add obligation adjustment |
| `/payments/records` | POST/GET/PATCH/DELETE | Payment record CRUD |
| `/payments/records/{id}/approve` | POST | Approve payment |
| `/payments/records/{id}/execute` | POST | Execute payment |
| `/payments/records/{id}/allocate` | POST | Allocate payment |
| `/payments/bank-statements` | POST/GET | Bank statement CRUD |
| `/payments/bank-statements/{id}/import` | POST | Import statement |
| `/payments/bank-statements/{id}/transactions` | POST/GET | Transaction CRUD |
| `/payments/categories` | POST/GET/PATCH/DELETE | Category CRUD |
| `/payments/categories/rules` | POST/GET/PATCH/DELETE | Rule CRUD |
| `/payments/reconciliation/sessions` | POST/GET | Reconciliation sessions |
| `/payments/reconciliation/sessions/{id}/run` | POST | Run reconciliation |
| `/payments/reconciliation/matches/{id}/confirm` | POST | Confirm match |
| `/payments/reconciliation/matches/{id}/reject` | POST | Reject match |
| `/payments/settlement/verify` | POST | Verify settlement |
| `/payments/refunds` | POST | Process refund |
| `/payments/reversals` | POST | Process reversal |
| `/payments/chargebacks` | POST | Process chargeback |
| `/payments/fees/detect` | POST | Detect fees |
| `/payments/fees/net-settlement` | GET | Calculate net settlement |
| `/payments/investigation/*` | GET/POST | Investigation workspace |
| `/payments/dashboard` | GET | Dashboard KPIs |
| `/payments/audit` | GET | Audit trail |
| `/payments/config` | GET | Configuration |

---

## 7. Technology Stack

| Layer | Technology |
|-------|------------|
| **Language** | Python 3.14 |
| **Framework** | FastAPI |
| **ORM** | SQLAlchemy 2.0 (async) |
| **Database** | PostgreSQL 16+ |
| **Migrations** | Alembic |
| **Validation** | Pydantic v2 |
| **Parsing** | lxml (XML), csv, custom parsers |
| **Testing** | pytest, hypothesis |
| **Frontend** | React 18 + TypeScript + Vite |

---

## 8. Deployment Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      Load Balancer (nginx)                       │
└──────────────────────────┬──────────────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          ▼                ▼                ▼
    ┌──────────┐      ┌──────────┐      ┌──────────┐
    │ API Pod 1│      │ API Pod 2│      │ API Pod N│
    │ (FastAPI)│      │ (FastAPI)│      │ (FastAPI)│
    └────┬─────┘      └────┬─────┘      └────┬─────┘
         │                 │                 │
         └─────────────────┼─────────────────┘
                           ▼
                    ┌──────────────┐
                    │ PostgreSQL 16│
                    │  (Primary)   │
                    └──────┬───────┘
                           │
                    ┌──────┴───────┐
                    │ Read Replica │
                    └──────────────┘
```

### 8.1 Database Connection Pooling
- Pool size: 5-50 connections
- Pool timeout: 30 seconds
- Statement timeout: 30 seconds

### 8.2 Caching Strategy
- Configuration: In-memory (refreshed on change)
- Exchange rates: Redis (TTL 1 hour)
- Categorization rules: In-memory (refreshed on change)

---

## 9. Monitoring & Observability

### 9.1 Key Metrics
- Payment processing latency (p50, p95, p99)
- Reconciliation match rates (auto/suggested/manual)
- Exception rates by type
- Settlement verification time
- Fee detection accuracy

### 9.2 Distributed Tracing
- OpenTelemetry integration
- Correlation IDs propagated across services
- Span attributes: tenant_id, payment_id, correlation_id

### 9.3 Alerting Rules
- Reconciliation exception rate > 5%
- Settlement pending > 24 hours
- Unidentified transactions > 100
- Fee detection rate anomaly

---

## 10. Disaster Recovery

### 9.1 Backup Strategy
- Point-in-time recovery (PITR) enabled
- Daily logical backups (pg_dump)
- Cross-region replication (RPO < 5 min, RTO < 30 min)

### 9.2 Data Retention
- Bank statements: 7 years (regulatory)
- Payment records: 10 years (audit)
- Audit events: Permanent
- Reconciliation sessions: 3 years

---

*Document Version: 1.0*
*Last Updated: 2024-12-10*
*Status: **ARCHITECTURE FINAL***
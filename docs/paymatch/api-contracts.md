# PayMatch API Contracts

## P11-036 — APIs, Integration Contracts & Module Interoperability

This document defines the complete API contracts for PayMatch module interoperability with DocumentHub, TruthOCR, EntityLink, PurchaseVerify, and DeliveryProof.

---

## 1. OpenAPI Specification Summary

### Base URL
```
/api/v1/payments
```

### Authentication
- Session-based authentication via `invoicetruth_session` cookie
- CSRF protection required for all mutating endpoints
- Tenant context derived from authenticated session

### Common Headers
| Header | Required | Description |
|--------|----------|-------------|
| `Idempotency-Key` | Yes (mutating) | Client-generated key for retry safety |
| `X-CSRF-Token` | Yes (mutating) | CSRF token from session |
| `Content-Type` | Yes | `application/json` or `multipart/form-data` |

---

## 2. Financial Accounts API

### Create Financial Account
```
POST /api/v1/payments/accounts
```

**Request:**
```json
{
  "name": "Operating Account",
  "account_type": "bank",
  "currency": "USD",
  "institution_name": "Chase Bank",
  "account_number_masked": "1234",
  "account_owner_name": "Acme Corp",
  "account_owner_type": "organization",
  "status": "active",
  "purpose": "operating",
  "is_default_for_currency": true,
  "auto_reconcile_enabled": true,
  "opening_balance": "10000.00",
  "opening_balance_date": "2024-01-01T00:00:00Z",
  "notes": "Primary operating account"
}
```

**Response (201):**
```json
{
  "id": "uuid",
  "organization_id": "uuid",
  "name": "Operating Account",
  "account_type": "bank",
  "currency": "USD",
  "institution_name": "Chase Bank",
  "account_number_masked": "1234",
  "account_owner_name": "Acme Corp",
  "account_owner_type": "organization",
  "status": "active",
  "purpose": "operating",
  "is_default_for_currency": true,
  "auto_reconcile_enabled": true,
  "current_balance": "10000.00",
  "available_balance": "10000.00",
  "opening_balance": "10000.00",
  "opening_balance_date": "2024-01-01T00:00:00Z",
  "notes": "Primary operating account",
  "created_by_user_id": "uuid",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z",
  "is_deleted": false,
  "deleted_at": null
}
```

### List Financial Accounts
```
GET /api/v1/payments/accounts?account_type=bank&currency=USD&status=active&page=1&page_size=50
```

**Response (200):**
```json
{
  "accounts": [...],
  "total": 5,
  "page": 1,
  "page_size": 50
}
```

### Get Financial Account
```
GET /api/v1/payments/accounts/{account_id}
```

### Update Financial Account
```
PATCH /api/v1/payments/accounts/{account_id}
```

### Delete Financial Account
```
DELETE /api/v1/payments/accounts/{account_id}
```

### Get Balance History
```
GET /api/v1/payments/accounts/{account_id}/balance-history?start_date=2024-01-01&end_date=2024-12-31
```

---

## 3. Payment Obligations API

### Create Payment Obligation
```
POST /api/v1/payments/obligations
```

**Request:**
```json
{
  "source_type": "purchase_invoice",
  "source_entity_id": "uuid",
  "source_entity_type": "purchase_invoice",
  "obligation_number": "INV-2024-001",
  "counterparty_entity_id": "uuid",
  "counterparty_name": "Acme Supplies",
  "currency": "USD",
  "original_amount": "5000.00",
  "obligation_date": "2024-01-15T00:00:00Z",
  "due_date": "2024-02-14T00:00:00Z",
  "payment_terms": "Net 30",
  "payment_terms_days": 30,
  "description": "Office supplies invoice",
  "notes": "Approved by procurement"
}
```

### List Payment Obligations
```
GET /api/v1/payments/obligations?status=open&overdue_only=true&page=1&page_size=50
```

### Get Outstanding Obligations
```
GET /api/v1/payments/obligations/outstanding?counterparty_entity_id=uuid&currency=USD
```

### Add Obligation Adjustment
```
POST /api/v1/payments/obligations/{obligation_id}/adjustments
```

**Request:**
```json
{
  "adjustment_type": "credit",
  "amount": "100.00",
  "currency": "USD",
  "reason": "Early payment discount",
  "reference_document_id": "uuid",
  "reference_number": "CN-001",
  "effective_date": "2024-01-20T00:00:00Z"
}
```

---

## 4. Payment Records API

### Create Payment Record
```
POST /api/v1/payments/records
```

**Request:**
```json
{
  "payment_number": "PAY-2024-001",
  "external_reference": "UTR123456",
  "payer_entity_id": "uuid",
  "payee_entity_id": "uuid",
  "currency": "USD",
  "amount": "5000.00",
  "payment_method": "bank_transfer",
  "payment_channel": "Chase Wire",
  "financial_account_id": "uuid",
  "primary_obligation_id": "uuid",
  "payment_date": "2024-01-20T00:00:00Z",
  "value_date": "2024-01-20T00:00:00Z",
  "requires_approval": true,
  "description": "Invoice payment",
  "remittance_information": "INV-2024-001",
  "notes": "Approved by finance manager"
}
```

### Approve Payment
```
POST /api/v1/payments/records/{payment_id}/approve
```

**Request:**
```json
{
  "approved_amount": "5000.00"
}
```

### Execute Payment
```
POST /api/v1/payments/records/{payment_id}/execute
```

### Allocate Payment
```
POST /api/v1/payments/records/{payment_id}/allocate
```

**Request:**
```json
{
  "obligation_id": "uuid",
  "amount": "5000.00",
  "allocation_date": "2024-01-20T00:00:00Z",
  "notes": "Full payment for INV-2024-001"
}
```

---

## 5. Bank Statements API

### Create Bank Statement
```
POST /api/v1/payments/bank-statements
```

**Request:**
```json
{
  "financial_account_id": "uuid",
  "statement_number": "STMT-2024-01",
  "statement_period_start": "2024-01-01T00:00:00Z",
  "statement_period_end": "2024-01-31T23:59:59Z",
  "opening_balance": "10000.00",
  "closing_balance": "15000.00",
  "currency": "USD",
  "import_source": "csv",
  "source_file_id": "uuid",
  "source_file_checksum": "sha256..."
}
```

### Import Bank Statement
```
POST /api/v1/payments/bank-statements/{statement_id}/import
```

**Request:**
```json
{
  "bank_statement_id": "uuid",
  "import_source": "csv",
  "source_file_id": "uuid",
  "source_file_checksum": "sha256..."
}
```

### Add Bank Transactions
```
POST /api/v1/payments/bank-statements/{statement_id}/transactions
```

**Request:**
```json
[
  {
    "bank_statement_id": "uuid",
    "transaction_date": "2024-01-15T10:30:00Z",
    "value_date": "2024-01-15T10:30:00Z",
    "description": "Wire transfer from Acme Corp",
    "reference": "UTR123456",
    "counterparty_name": "Acme Corp",
    "counterparty_account": "US123456789",
    "direction": "credit",
    "amount": "5000.00",
    "currency": "USD",
    "running_balance": "15000.00"
  }
]
```

---

## 6. Transaction Categorization API

### Create Transaction Category
```
POST /api/v1/payments/categories
```

**Request:**
```json
{
  "name": "Bank Fees",
  "description": "Monthly service charges and transaction fees",
  "category_type": "fee",
  "default_direction": "debit",
  "keywords": ["fee", "charge", "service charge"],
  "counterparty_patterns": ["bank", "financial"],
  "amount_range_min": "0.01",
  "amount_range_max": "100.00",
  "priority": 10
}
```

### Create Categorization Rule
```
POST /api/v1/payments/categories/rules
```

**Request:**
```json
{
  "category_id": "uuid",
  "rule_name": "Monthly Service Fee",
  "description_contains": "monthly service fee",
  "counterparty_name_contains": "bank",
  "amount_max": "50.00",
  "is_debit": true,
  "currency": "USD",
  "priority": 100,
  "is_active": true
}
```

---

## 7. Reconciliation API

### Create Reconciliation Session
```
POST /api/v1/payments/reconciliation/sessions
```

**Request:**
```json
{
  "financial_account_id": "uuid",
  "statement_period_start": "2024-01-01T00:00:00Z",
  "statement_period_end": "2024-01-31T23:59:59Z",
  "matching_config": {
    "auto_match_threshold": 0.95,
    "suggest_match_threshold": 0.85,
    "manual_review_threshold": 0.70
  }
}
```

### Run Reconciliation
```
POST /api/v1/payments/reconciliation/sessions/{session_id}/run
```

### List Matches
```
GET /api/v1/payments/reconciliation/sessions/{session_id}/matches?status=suggested&page=1&page_size=100
```

### Confirm Match
```
POST /api/v1/payments/reconciliation/matches/{match_id}/confirm
```

### Reject Match
```
POST /api/v1/payments/reconciliation/matches/{match_id}/reject
```

---

## 8. Settlement & Exceptions API

### Verify Settlement
```
POST /api/v1/payments/settlement/verify
```

**Request:**
```json
{
  "payment_record_id": "uuid",
  "bank_transaction_id": "uuid",
  "evidence_id": "uuid",
  "settled_amount": "5000.00",
  "settlement_date": "2024-01-20T10:30:00Z",
  "notes": "Verified against bank statement"
}
```

### Create Refund
```
POST /api/v1/payments/refunds
```

### Create Reversal
```
POST /api/v1/payments/reversals
```

### Create Chargeback
```
POST /api/v1/payments/chargebacks
```

---

## 9. Fee Reconciliation API

### Detect Fees
```
POST /api/v1/payments/fees/detect?bank_statement_id=uuid&fee_category_name=Bank%20Fees
```

### Calculate Net Settlement
```
GET /api/v1/payments/fees/net-settlement?payment_id=uuid&bank_transaction_id=uuid
```

**Response:**
```json
{
  "gross_amount": "5000.00",
  "total_fees": "25.00",
  "net_amount": "4975.00",
  "fee_transactions": [...],
  "payment_amount": "5000.00",
  "payment_currency": "USD",
  "settlement_currency": "USD",
  "difference": "-25.00",
  "within_tolerance": true
}
```

### Allocate Fees
```
POST /api/v1/payments/fees/allocate
```

### Fee Report
```
GET /api/v1/payments/fees/report?start_date=2024-01-01&end_date=2024-01-31
```

---

## 10. Transaction Investigation API

### Get Unidentified Transactions
```
GET /api/v1/payments/investigation/unidentified?is_reconciled=false&page=1&page_size=50
```

### Search Transactions
```
GET /api/v1/payments/investigation/search?query=Acme&is_reconciled=false
```

### Get Investigation Summary
```
GET /api/v1/payments/investigation/summary?days=30
```

### Get Match Suggestions
```
GET /api/v1/payments/investigation/suggest/{transaction_id}
```

### Manual Match Transaction
```
POST /api/v1/payments/investigation/match
```

**Request:**
```json
{
  "transaction_id": "uuid",
  "target_type": "payment_record",
  "target_id": "uuid",
  "notes": "Manual match confirmed"
}
```

### Bulk Categorize
```
POST /api/v1/payments/investigation/bulk-categorize
```

---

## 11. Settlement Verification API

### Verify Settlement with Evidence
```
POST /api/v1/payments/settlement/verify-with-evidence
```

### Get Settlement Status
```
GET /api/v1/payments/settlement/status/{payment_id}
```

### Dispute Settlement
```
POST /api/v1/payments/settlement/dispute/{settlement_id}?reason=Disputed by vendor
```

---

## 12. Audit & Dashboard API

### List Audit Events
```
GET /api/v1/payments/audit?entity_type=payment_record&entity_id=uuid&page=1&page_size=100
```

### Get Status History
```
GET /api/v1/payments/status-history/payment_record/{payment_id}
```

### Get Dashboard
```
GET /api/v1/payments/dashboard
```

**Response:**
```json
{
  "kpis": {
    "total_obligations": 150,
    "open_obligations": 45,
    "overdue_obligations": 3,
    "total_outstanding_amount": "125000.00",
    "total_payments_this_month": 25,
    "total_payment_amount_this_month": "75000.00",
    "pending_reconciliation_count": 12,
    "unidentified_transactions_count": 5,
    "settlement_pending_count": 8,
    "exceptions_count": 2,
    "period_start": "2024-01-01T00:00:00Z",
    "period_end": "2024-01-31T23:59:59Z"
  },
  "recent_obligations": [...],
  "recent_payments": [...],
  "recent_bank_statements": [...],
  "upcoming_due_obligations": [...],
  "reconciliation_sessions": [...]
}
```

---

## 12. Configuration API

### Get Configuration
```
GET /api/v1/payments/config
```

**Response:**
```json
{
  "auto_create_obligation_from_verified_invoice": true,
  "require_approval_above_amount": "10000.00",
  "approval_thresholds": {
    "10000.00": 1,
    "50000.00": 2,
    "100000.00": 3
  },
  "exact_amount_tolerance": "0.01",
  "partial_payment_tolerance_pct": "0.02",
  "fx_tolerance_pct": "0.015",
  "fee_tolerance_pct": "0.05",
  "payment_date_window_days": 7,
  "value_date_window_days": 3,
  "auto_match_threshold": 0.95,
  "suggest_match_threshold": 0.85,
  "manual_review_threshold": 0.70,
  "amount_weight": 0.4,
  "reference_weight": 0.3,
  "counterparty_weight": 0.2,
  "date_weight": 0.1,
  "require_settlement_evidence": true,
  "settlement_grace_days": 3,
  "default_fee_handling": "separate_line_item",
  "max_fee_pct": "0.05",
  "refund_approval_required_above": "5000.00",
  "chargeback_notification_days": 30,
  "auto_categorize_unknown": true,
  "unidentified_retention_days": 90,
  "base_currency": "USD",
  "supported_currencies": ["USD", "EUR", "GBP", "INR"],
  "fx_rate_source": "ecb"
}
```

---

## 13. Error Responses

### Standard Error Format
```json
{
  "status": 400,
  "code": "error_code",
  "title": "Error Title",
  "detail": "Detailed error description"
}
```

### Common Error Codes
| Code | HTTP Status | Description |
|------|-------------|-------------|
| `permission_denied` | 403 | Insufficient capabilities |
| `not_found` | 404 | Resource not found |
| `conflict` | 409 | Duplicate resource |
| `validation_error` | 400 | Invalid request data |
| `payment_not_found` | 404 | Payment record not found |
| `obligation_not_found` | 404 | Obligation not found |
| `account_not_found` | 404 | Financial account not found |
| `statement_not_found` | 404 | Bank statement not found |
| `match_not_found` | 404 | Reconciliation match not found |

---

## 14. Integration Contracts

### DocumentHub → PayMatch
```python
# DocumentHub triggers evidence ingestion for bank statements
DocumentHubIntegrator.trigger_evidence_ingestion(
    document_id: UUID,
    evidence_type: "bank_statement",
    financial_account_id: UUID
)
```

### EntityLink → PayMatch
```python
# Supplier/Customer resolution
EntityLink.resolve_supplier_identity(raw_name: str, raw_tax_id: str) -> Entity
EntityLink.resolve_customer_identity(raw_name: str, raw_email: str) -> Entity
EntityLink.resolve_counterparty_identity(description: str) -> Entity
```

### PurchaseVerify → PayMatch
```python
# Get outstanding obligations from verified invoices
PurchaseVerify.get_outstanding_obligations(
    supplier_entity_id: UUID,
    currency: str
) -> List[PaymentObligation]
```

### DeliveryProof → PayMatch
```python
# Get accepted receipts for payment verification
DeliveryProof.get_accepted_receipts(
    purchase_order_id: UUID
) -> List[GoodsReceipt]
```

---

## 15. Rate Limits & Pagination

### Default Limits
- Page size: 50 (max 200 for lists, 500 for transactions)
- Request body: 1MB default, 10MB for file uploads
- Concurrent requests: Limited by session

### Pagination Headers
```
X-Total-Count: 150
X-Page: 1
X-Page-Size: 50
```

---

## 16. Versioning

- API version: `v1`
- Breaking changes require new version (`v2`)
- Deprecation notice: 6 months minimum
- Changelog maintained in `/docs/paymatch/changelog.md`

---

*Document Version: 1.0*
*Last Updated: 2024-12-10*
*Status: **CONTRACT FINAL***
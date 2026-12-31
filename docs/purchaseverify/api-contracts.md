# PurchaseVerify API Contracts

## Overview

RESTful API contracts for the PurchaseVerify module. All endpoints are tenant-scoped via the `app.tenant_id` session variable set by authentication middleware.

**Base Path:** `/api/v1/procurement`

**Authentication:** Bearer token (OIDC/JWT)
**Content-Type:** `application/json`
**Date Format:** ISO 8601 (`YYYY-MM-DDTHH:mm:ss.sssZ`)
**Decimal Format:** String to preserve precision (e.g., `"1234.56"`)

---

## Common Response Formats

### Success Response
```json
{
  "data": { ... },
  "meta": {
    "request_id": "uuid",
    "timestamp": "2026-12-08T12:00:00.000Z"
  }
}
```

### List Response (Paginated)
```json
{
  "data": [...],
  "meta": {
    "request_id": "uuid",
    "timestamp": "2026-12-08T12:00:00.000Z",
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 150,
      "total_pages": 8
    }
  }
}
```

### Error Response
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Descriptive error message",
    "details": [
      { "field": "amount", "message": "Must be positive" }
    ]
  },
  "meta": {
    "request_id": "uuid",
    "timestamp": "2026-12-08T12:00:00.000Z"
  }
}
```

---

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `VALIDATION_ERROR` | 400 | Request validation failed |
| `NOT_FOUND` | 404 | Resource not found |
| `CONFLICT` | 409 | Resource conflict (e.g., duplicate) |
| `FORBIDDEN` | 403 | Insufficient permissions |
| `UNAUTHORIZED` | 401 | Invalid/missing authentication |
| `STATE_TRANSITION_ERROR` | 409 | Invalid state transition |
| `MATCHING_ERROR` | 422 | Matching engine error |
| `INTERNAL_ERROR` | 500 | Server error |

---

## Purchase Requisitions

### Create Requisition
```http
POST /requisitions
```

**Request Body:**
```json
{
  "document_number": "REQ-2026-001",
  "title": "Office Supplies Q1",
  "description": "Quarterly office supplies order",
  "requested_delivery_date": "2026-02-15",
  "currency": "USD",
  "items": [
    {
      "line_number": 1,
      "description": "A4 Paper - 500 sheets",
      "quantity": "10",
      "unit_of_measure": "REAM",
      "unit_price_estimate": "8.50",
      "product_code": "PAPER-A4-500",
      "product_category": "OFFICE_SUPPLIES"
    }
  ]
}
```

**Response:** `201 Created`
```json
{
  "data": {
    "id": "uuid",
    "document_number": "REQ-2026-001",
    "title": "Office Supplies Q1",
    "description": "Quarterly office supplies order",
    "status": "draft",
    "requested_by_user_id": "uuid",
    "requested_delivery_date": "2026-02-15",
    "currency": "USD",
    "total_estimated_amount": "85.00",
    "items": [...],
    "created_at": "2026-12-08T12:00:00.000Z",
    "updated_at": "2026-12-08T12:00:00.000Z"
  }
}
```

### List Requisitions
```http
GET /requisitions?page=1&page_size=20&status=draft,submitted&search=office
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| `page` | integer | Page number (default: 1) |
| `page_size` | integer | Items per page (default: 20, max: 100) |
| `status` | string | Comma-separated statuses |
| `search` | string | Search in document_number, title, description |
| `requested_by` | uuid | Filter by requester |
| `date_from` | date | Filter by created_at >= |
| `date_to` | date | Filter by created_at <= |
| `sort` | string | Sort field: `created_at`, `document_number`, `status` |
| `order` | string | `asc` or `desc` (default: desc) |

### Get Requisition
```http
GET /requisitions/{id}
```

### Update Requisition
```http
PATCH /requisitions/{id}
```

**Request Body:** (partial update)
```json
{
  "title": "Updated Title",
  "description": "Updated description",
  "requested_delivery_date": "2026-03-01"
}
```

### Submit Requisition
```http
POST /requisitions/{id}/submit
```
Transitions: `draft` → `submitted`

### Approve Requisition
```http
POST /requisitions/{id}/approve
```
**Request Body:**
```json
{
  "note": "Approved for Q1 budget"
}
```
Transitions: `submitted` → `approved`

### Reject Requisition
```http
POST /requisitions/{id}/reject
```
**Request Body:**
```json
{
  "reason": "Over budget"
}
```
Transitions: `submitted` → `rejected`

### Convert to PO
```http
POST /requisitions/{id}/convert
```
**Request Body:**
```json
{
  "supplier_entity_id": "uuid",
  "payment_terms": "Net 30",
  "delivery_terms": "FOB Destination"
}
```
Transitions: `approved` → `converted`

### Delete Requisition
```http
DELETE /requisitions/{id}
```
Soft delete. Only allowed in `draft` or `rejected` status.

---

## Purchase Orders

### Create Purchase Order
```http
POST /purchase-orders
```

**Request Body:**
```json
{
  "document_number": "PO-2026-001",
  "supplier_entity_id": "uuid",
  "bill_to_entity_id": "uuid",
  "ship_to_entity_id": "uuid",
  "currency": "USD",
  "payment_terms": "Net 30",
  "delivery_terms": "FOB Destination",
  "requested_delivery_date": "2026-02-15",
  "notes": "Urgent order",
  "supplier_notes": "Please confirm receipt",
  "items": [
    {
      "line_number": 1,
      "description": "A4 Paper - 500 sheets",
      "quantity": "10",
      "unit_of_measure": "REAM",
      "unit_price": "8.00",
      "discount_percent": "0",
      "tax_rate": "0.085",
      "product_code": "PAPER-A4-500",
      "product_category": "OFFICE_SUPPLIES"
    }
  ]
}
```

**Response:** `201 Created` - Returns full PO with calculated totals.

### List Purchase Orders
```http
GET /purchase-orders?page=1&page_size=20&status=approved,sent&supplier_entity_id=uuid
```

**Query Parameters:** Same as requisitions plus:
| Parameter | Type | Description |
|-----------|------|-------------|
| `supplier_entity_id` | uuid | Filter by supplier |
| `amount_min` | decimal | Minimum total_amount |
| `amount_max` | decimal | Maximum total_amount |

### Get Purchase Order
```http
GET /purchase-orders/{id}
```

### Update Purchase Order
```http
PATCH /purchase-orders/{id}
```
Only allowed in `draft` or `pending_approval` status.

### Add Line Item
```http
POST /purchase-orders/{id}/items
```

**Request Body:**
```json
{
  "line_number": 2,
  "description": "Blue Pens - Box of 12",
  "quantity": "5",
  "unit_of_measure": "BOX",
  "unit_price": "12.00",
  "discount_percent": "5.00",
  "tax_rate": "0.085",
  "product_code": "PEN-BLUE-12",
  "product_category": "OFFICE_SUPPLIES"
}
```

### Update Line Item
```http
PATCH /purchase-orders/{id}/items/{item_id}
```

### Delete Line Item
```http
DELETE /purchase-orders/{id}/items/{item_id}
```

### Submit for Approval
```http
POST /purchase-orders/{id}/submit
```
Transitions: `draft` → `pending_approval`

### Approve Purchase Order
```http
POST /purchase-orders/{id}/approve
```
**Request Body:**
```json
{
  "note": "Approved per budget"
}
```
Transitions: `pending_approval` → `approved`

### Send to Supplier
```http
POST /purchase-orders/{id}/send
```
**Request Body:**
```json
{
  "method": "email",
  "recipient_email": "supplier@example.com"
}
```
Transitions: `approved` → `sent`

### Acknowledge Receipt
```http
POST /purchase-orders/{id}/acknowledge
```
Transitions: `sent` → `acknowledged`

### Create Revision
```http
POST /purchase-orders/{id}/revise
```
**Request Body:**
```json
{
  "revision_type": "amendment",
  "reason": "Quantity increase requested by department",
  "changed_fields": ["items[0].quantity"],
  "previous_values": {"items[0].quantity": "10"},
  "new_values": {"items[0].quantity": "15"},
  "effective_date": "2026-02-01"
}
```
Increments `revision_number`, creates `purchase_order_revisions` record.

### Cancel Purchase Order
```http
POST /purchase-orders/{id}/cancel
```
**Request Body:**
```json
{
  "reason": "Project cancelled"
}
```
Transitions: any → `cancelled`

### Close Purchase Order
```http
POST /purchase-orders/{id}/close
```
Transitions: `received` or `invoiced` → `closed`

### Generate PO Document
```http
GET /purchase-orders/{id}/document?format=pdf
```
**Response:** `application/pdf` or JSON with document URL.

---

## Supplier Quotations

### Create Quotation
```http
POST /quotations
```

### List Quotations
```http
GET /quotations?status=submitted,accepted
```

### Get Quotation
```http
GET /quotations/{id}
```

### Accept Quotation
```http
POST /quotations/{id}/accept
```

### Reject Quotation
```http
POST /quotations/{id}/reject
```

---

## Purchase Invoices

### Upload Invoice (from DocumentHub)
```http
POST /invoices
```

**Request Body:**
```json
{
  "document_id": "uuid",
  "supplier_entity_id": "uuid",
  "supplier_alias_id": "uuid"
}
```
Triggers TruthOCR extraction via DocumentHub integration.

### List Invoices
```http
GET /invoices?page=1&status=extracted,matched&supplier_entity_id=uuid&date_from=2026-01-01
```

### Get Invoice
```http
GET /invoices/{id}
```

### Get Invoice with Extraction Data
```http
GET /invoices/{id}?include=extraction
```

**Response includes:**
```json
{
  "data": {
    "id": "uuid",
    "invoice_number": "INV-12345",
    "extraction_method": "pdf_text",
    "extraction_confidence": "0.95",
    "extraction_revision": 1,
    "items": [...],
    "matched_po_id": "uuid",
    "match_status": "matched"
  }
}
```

### Re-extract Invoice
```http
POST /invoices/{id}/reextract
```
Triggers new TruthOCR extraction.

### Match Invoice to PO(s)
```http
POST /invoices/{id}/match
```
**Request Body:**
```json
{
  "po_ids": ["uuid1", "uuid2"],
  "match_method": "automatic"
}
```

### Get Invoice Matches
```http
GET /invoices/{id}/matches
```

---

## Invoice-PO Matching

### Get Match Results
```http
GET /matches?page=1&status=perfect_match,quantity_mismatch&po_id=uuid
```

### Get Match Detail
```http
GET /matches/{id}
```

### Confirm Match
```http
POST /matches/{id}/confirm
```

### Reject Match
```http
POST /matches/{id}/reject
```
**Request Body:**
```json
{
  "reason": "Wrong supplier"
}
```

---

## Verification Engine

### Run Verification
```http
POST /verification/run
```
**Request Body:**
```json
{
  "po_invoice_match_id": "uuid",
  "verification_types": ["quantity", "price", "tax", "total"]
}
```

### Run Three-Way Verification
```http
POST /verification/three-way
```
**Request Body:**
```json
{
  "purchase_order_id": "uuid",
  "purchase_invoice_id": "uuid",
  "goods_receipt_id": "uuid"
}
```

### Get Verification Findings
```http
GET /verification/findings?page=1&severity=error,critical&status=open
```

### Get Finding Detail
```http
GET /verification/findings/{id}
```

### Record Verification Decision
```http
POST /verification/findings/{id}/decide
```
**Request Body:**
```json
{
  "decision": "accepted",
  "corrected_value": "15",
  "review_note": "Qty confirmed with warehouse"
}
```

**Decision Types:**
| Decision | Description |
|----------|-------------|
| `accepted` | Finding is correct, no action needed |
| `corrected` | Value was wrong, provide `corrected_value` |
| `waived` | Accept discrepancy, no correction |
| `escalated` | Needs management review |
| `deferred` | Defer decision to later |

---

## Discrepancies

### List Discrepancies
```http
GET /discrepancies?page=1&category=quantity&is_active=true
```

### Get Discrepancy
```http
GET /discrepancies/{id}
```

### Create Discrepancy Resolution
```http
POST /discrepancies/{id}/resolve
```
**Request Body:**
```json
{
  "verification_finding_id": "uuid",
  "resolution_type": "supplier_credit",
  "resolution_amount": "50.00",
  "resolution_currency": "USD",
  "supplier_entity_id": "uuid",
  "resolution_note": "Supplier issued credit memo CM-001",
  "supplier_response": "Agreed to credit"
}
```

### Get Resolutions
```http
GET /discrepancies/{id}/resolutions
```

---

## Goods Receipts

### Create Goods Receipt
```http
POST /goods-receipts
```
**Request Body:**
```json
{
  "purchase_order_id": "uuid",
  "document_number": "GR-2026-001",
  "received_date": "2026-02-10",
  "received_by_user_id": "uuid",
  "carrier": "FedEx",
  "tracking_number": "1234567890",
  "delivery_note_number": "DN-001",
  "items": [
    {
      "purchase_order_item_id": "uuid",
      "line_number": 1,
      "quantity_received": "10",
      "quantity_accepted": "10",
      "batch_number": "BATCH-001"
    }
  ]
}
```

### List Goods Receipts
```http
GET /goods-receipts?po_id=uuid&status=posted
```

### Get Goods Receipt
```http
GET /goods-receipts/{id}
```

### Post Goods Receipt
```http
POST /goods-receipts/{id}/post
```
Transitions: `draft` → `posted`

---

## Three-Way Matching

### Run Three-Way Match
```http
POST /three-way-matches
```
**Request Body:**
```json
{
  "purchase_order_id": "uuid",
  "purchase_invoice_id": "uuid",
  "goods_receipt_id": "uuid"
}
```

### Get Three-Way Matches
```http
GET /three-way-matches?status=verified,discrepancy_found
```

### Get Three-Way Match Detail
```http
GET /three-way-matches/{id}
```

---

## Procurement Dashboard

### Get Dashboard KPIs
```http
GET /dashboard/kpis
```
**Response:**
```json
{
  "data": {
    "requisitions": {
      "draft": 5,
      "submitted": 3,
      "approved": 12,
      "total_amount": "45000.00"
    },
    "purchase_orders": {
      "draft": 2,
      "pending_approval": 4,
      "approved": 8,
      "sent": 15,
      "partially_received": 3,
      "received": 10,
      "invoiced": 7,
      "total_amount": "250000.00"
    },
    "invoices": {
      "pending_extraction": 2,
      "extracted": 5,
      "matched": 20,
      "matched_with_discrepancies": 3,
      "verified": 18,
      "disputed": 2,
      "total_amount": "240000.00"
    },
    "verification": {
      "open_findings": 8,
      "critical_findings": 2,
      "pending_review": 5
    },
    "discrepancies": {
      "open": 6,
      "resolved_this_month": 12,
      "total_financial_impact": "1500.00"
    }
  }
}
```

### Get Aging Reports
```http
GET /dashboard/aging?type=po|invoice|receipt
```

---

## Audit Trail

### Get Audit Events
```http
GET /audit?entity_type=purchase_order&entity_id=uuid&page=1
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| `entity_type` | string | Filter by entity type |
| `entity_id` | uuid | Filter by entity ID |
| `event_type` | string | Filter by event type |
| `actor_user_id` | uuid | Filter by actor |
| `date_from` | date | Filter by occurred_at >= |
| `date_to` | date | Filter by occurred_at <= |

---

## Permissions Matrix

| Endpoint | Required Capability |
|----------|---------------------|
| `POST /requisitions` | `procurement.requisition.create` |
| `PATCH /requisitions/{id}` | `procurement.requisition.update` |
| `POST /requisitions/{id}/submit` | `procurement.requisition.submit` |
| `POST /requisitions/{id}/approve` | `procurement.requisition.approve` |
| `POST /requisitions/{id}/convert` | `procurement.purchase_order.create` |
| `POST /purchase-orders` | `procurement.purchase_order.create` |
| `PATCH /purchase-orders/{id}` | `procurement.purchase_order.update` |
| `POST /purchase-orders/{id}/approve` | `procurement.purchase_order.approve` |
| `POST /purchase-orders/{id}/send` | `procurement.purchase_order.send` |
| `POST /purchase-orders/{id}/revise` | `procurement.purchase_order.revise` |
| `POST /invoices` | `procurement.invoice.upload` |
| `POST /invoices/{id}/match` | `procurement.invoice.match` |
| `POST /matches/{id}/confirm` | `procurement.verification.approve` |
| `POST /verification/findings/{id}/decide` | `procurement.verification.decide` |
| `POST /discrepancies/{id}/resolve` | `procurement.discrepancy.resolve` |
| `POST /goods-receipts` | `procurement.receipt.create` |
| `GET /dashboard/*` | `procurement.dashboard.view` |
| `GET /audit` | `procurement.audit.view` |

---

## Rate Limits

| Endpoint Group | Limit |
|----------------|-------|
| Read (GET) | 100 req/min |
| Write (POST/PATCH/DELETE) | 30 req/min |
| Verification Engine | 10 req/min |
| Document Generation | 5 req/min |

---

## Versioning

API version in URL path: `/api/v1/procurement/`

Breaking changes require new version (`/api/v2/`).

---

## Webhooks (Future)

Planned webhook events for downstream systems:
- `procurement.purchase_order.created`
- `procurement.purchase_order.approved`
- `procurement.invoice.matched`
- `procurement.invoice.verified`
- `procurement.discrepancy.created`
- `procurement.three_way_match.completed`

---

## OpenAPI Specification

Full OpenAPI 3.1 specification available at:
- `/api/v1/procurement/openapi.json`
- `/api/v1/procurement/docs` (Swagger UI)
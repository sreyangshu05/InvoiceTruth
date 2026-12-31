# DeliveryProof API Contracts

## Overview

RESTful API contracts for the DeliveryProof module. All endpoints are tenant-scoped via the `app.tenant_id` session variable set by authentication middleware.

**Base Path:** `/api/v1/delivery`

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
    "timestamp": "2026-12-09T12:00:00.000Z"
  }
}
```

### List Response (Paginated)
```json
{
  "data": [...],
  "meta": {
    "request_id": "uuid",
    "timestamp": "2026-12-09T12:00:00.000Z",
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
      { "field": "quantity", "message": "Must be positive" }
    ]
  },
  "meta": {
    "request_id": "uuid",
    "timestamp": "2026-12-09T12:00:00.000Z"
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

## Shipment Management

### Create Shipment
```http
POST /shipments
```

**Request Body:**
```json
{
  "purchase_order_id": "uuid",
  "supplier_entity_id": "uuid",
  "carrier_entity_id": "uuid",
  "shipment_number": "SHP-2026-001",
  "dispatch_date": "2026-01-15T10:00:00Z",
  "expected_delivery_date": "2026-01-18T17:00:00Z",
  "origin_address_id": "uuid",
  "destination_address_id": "uuid",
  "tracking_number": "1Z999AA10123456784",
  "tracking_url": "https://www.ups.com/track?loc=en_US&tracknum=1Z999AA10123456784",
  "shipment_method": "ground",
  "incoterms": "FOB",
  "notes": "Urgent delivery",
  "items": [
    {
      "po_item_id": "uuid",
      "line_number": 1,
      "product_code": "WIDGET-001",
      "product_description": "Widget Type A",
      "quantity_shipped": "50",
      "unit_of_measure": "EA",
      "batch_number": "BATCH-2026-001",
      "packaging_type": "carton",
      "packages_count": 5
    }
  ]
}
```

**Response:** `201 Created` - Returns full shipment with calculated totals.

### List Shipments
```http
GET /shipments?page=1&page_size=20&status=dispatched,in_transit&supplier_entity_id=uuid
```

### Get Shipment
```http
GET /shipments/{id}
```

### Update Shipment
```http
PATCH /shipments/{id}
```
Only allowed in `planned` or `dispatched` status.

### Record Carrier Event
```http
POST /shipments/{id}/events
```

**Request Body:**
```json
{
  "event_type": "delivered",
  "event_timestamp": "2026-01-18T14:30:00-05:00",
  "event_timestamp_timezone": "America/New_York",
  "location": "Buyer Warehouse",
  "location_address": "123 Industrial Blvd, City, State",
  "description": "Delivered to receiving dock",
  "source_system": "carrier_api",
  "source_reference": "EVT-123456789",
  "raw_payload": {"signed_by": "J. Smith", "gps": {"lat": 40.7128, "lon": -74.0060}},
  "confidence": "high"
}
```

### Cancel Shipment
```http
POST /shipments/{id}/cancel
```
**Request Body:**
```json
{
  "reason": "Supplier cancelled order"
}
```

---

## Delivery Events

### List Delivery Events
```http
GET /delivery-events?page=1&page_size=20&purchase_order_id=uuid&type=delivered
```

### Get Delivery Event
```http
GET /delivery-events/{id}
```

---

## Goods Receipt Notes (GRNs)

### Create GRN
```http
POST /grns
```

**Request Body:**
```json
{
  "purchase_order_id": "uuid",
  "shipment_id": "uuid",
  "delivery_event_id": "uuid",
  "gr_number": "GRN-2026-001",
  "gr_date": "2026-01-18T14:30:00Z",
  "received_by_user_id": "uuid",
  "received_at_location": "Main Warehouse - Dock 3",
  "destination_address_id": "uuid",
  "delivery_note_number": "DN-12345",
  "carrier": "UPS",
  "tracking_number": "1Z999AA10123456784",
  "receipt_method": "dock_receipt",
  "notes": "Received in good condition",
  "items": [
    {
      "po_item_id": "uuid",
      "quantity_received": "48",
      "quantity_accepted": "48",
      "batch_number": "BATCH-2026-001",
      "serial_numbers": ["SN001", "SN002"],
      "condition_notes": "Good condition, seals intact"
    }
  ]
}
```

### List GRNs
```http
GET /grns?page=1&page_size=20&status=partial,complete&purchase_order_id=uuid
```

### Get GRN
```http
GET /grns/{id}
```

### Update GRN Status
```http
PATCH /grns/{id}
```

**Request Body:**
```json
{
  "status": "complete",
  "notes": "All items received"
}
```

### Cancel GRN
```http
POST /grns/{id}/cancel
```

---

## Inspection & Acceptance

### Create Inspection
```http
POST /grns/{grn_id}/inspections
```

**Request Body:**
```json
{
  "goods_receipt_item_id": "uuid",
  "inspection_type": "standard",
  "inspector_user_id": "uuid",
  "inspection_date": "2026-01-19T10:00:00Z",
  "inspection_location": "Quality Lab",
  "overall_condition": "acceptable",
  "quantity_inspected": "50",
  "quantity_accepted": "50",
  "quantity_rejected": "0",
  "acceptance_criteria_ref": "ISO_9001",
  "passed_acceptance_criteria": true,
  "inspection_photos": ["doc-uuid-1", "doc-uuid-2"],
  "notes": "All units pass visual and dimensional check"
}
```

### Record Acceptance
```http
POST /grns/{grn_id}/accept
```

**Request Body:**
```json
{
  "goods_receipt_item_id": "uuid",
  "acceptance_type": "partial_acceptance",
  "decision": "accepted",
  "quantity_accepted": "48",
  "quantity_rejected": "2",
  "reviewer_user_id": "uuid",
  "review_notes": "2 units have minor cosmetic scratches, accepted with waiver",
  "based_on_inspection_ids": ["inspection-uuid"],
  "requires_return_authorization": true,
  "return_authorization_number": "RMA-2026-001"
}
```

---

## Service Completion

### Create Service Agreement
```http
POST /service-agreements
```

**Request Body:**
```json
{
  "purchase_order_id": "uuid",
  "supplier_entity_id": "uuid",
  "agreement_number": "SA-2026-001",
  "title": "Monthly HVAC Maintenance",
  "service_category": "maintenance",
  "service_location_id": "uuid",
  "start_date": "2026-01-01T00:00:00Z",
  "end_date": "2026-12-31T23:59:59Z",
  "is_recurring": true,
  "recurrence_pattern": "monthly",
  "requires_formal_acceptance": true,
  "acceptance_criteria": "All systems operational per maintenance checklist",
  "auto_accept_after_days": 5,
  "milestones": [
    {
      "milestone_number": "1",
      "name": "January Maintenance",
      "planned_start_date": "2026-01-01T00:00:00Z",
      "planned_end_date": "2026-01-31T23:59:59Z",
      "period_start": "2026-01-01T00:00:00Z",
      "period_end": "2026-01-31T23:59:59Z",
      "period_sequence": 1,
      "expected_deliverables": [
        {"name": "Maintenance Checklist", "type": "document", "acceptance_criteria": "All items checked"}
      ],
      "completion_criteria": "All HVAC units inspected and serviced",
      "milestone_value": "5000.00",
      "billing_trigger": true
    }
  ]
}
```

### Submit Service Work
```http
POST /service-work
```

**Request Body:**
```json
{
  "service_milestone_id": "uuid",
  "service_provider_entity_id": "uuid",
  "work_reference": "WO-2026-001",
  "work_start_timestamp": "2026-01-15T08:00:00Z",
  "work_end_timestamp": "2026-01-15T16:00:00Z",
  "personnel": [
    {"name": "John Smith", "role": "HVAC Technician", "hours": 8, "employee_id": "EMP-001"}
  ],
  "total_hours": "8.00",
  "work_description": "Performed monthly preventive maintenance on 5 HVAC units.",
  "deliverables_produced": [
    {"name": "Maintenance Checklist", "type": "document", "reference": "doc-uuid-1", "location": "DocumentHub"}
  ],
  "completion_statement": "All 5 units serviced per checklist. Unit 3 filter replaced.",
  "claimed_completion_pct": "100",
  "supporting_documents": ["doc-uuid-1", "doc-uuid-2"],
  "evidence_ocr_job_ids": ["ocr-job-uuid"]
}
```

### Accept Service
```http
POST /service-work/{id}/accept
```

**Request Body:**
```json
{
  "acceptance_type": "full_acceptance",
  "decision": "accepted",
  "accepted_completion_pct": "100",
  "accepted_value": "5000.00",
  "reviewer_user_id": "uuid",
  "review_notes": "All checklist items verified. Unit 3 filter replacement confirmed.",
  "based_on_evidence_ids": ["doc-uuid-1", "doc-uuid-2"]
}
```

---

## Evidence Management

### Get Evidence
```http
GET /evidence?page=1&page_size=20&type=proof_of_delivery&status=extracted
```

### Review Classification
```http
POST /evidence/{id}/classify
```

**Request Body:**
```json
{
  "evidence_type": "proof_of_delivery",
  "reviewer_notes": "Confirmed - signature and GPS present"
}
```

### Review Mapping
```http
POST /evidence/{id}/mappings/{mapping_id}/review
```

**Request Body:**
```json
{
  "reviewer_confirmed": true,
  "reviewer_notes": "Correctly matched to shipment SHP-2026-001"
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
  "purchase_order_id": "uuid",
  "verification_type": "goods_receipt",
  "config_overrides": {}
}
```

### Get Verification Results
```http
GET /verification/{job_id}/findings?page=1&severity=error,critical
```

---

## Fulfilment Reconciliation

### Get Fulfilment Reconciliation
```http
GET /fulfilment/{purchase_order_id}
```

### Recalculate Fulfilment
```http
POST /fulfilment/{purchase_order_id}/recalculate
```

---

## Discrepancies

### List Discrepancies
```http
GET /discrepancies?page=1&page_size=20&category=receipt&severity=error,critical&status=open
```

### Get Discrepancy
```http
GET /discrepancies/{id}
```

### Create Resolution
```http
POST /discrepancies/{id}/resolve
```

**Request Body:**
```json
{
  "resolution_type": "supplier_credit",
  "resolution_amount": "150.00",
  "resolution_currency": "USD",
  "supplier_entity_id": "uuid",
  "resolution_note": "Supplier agreed to credit for 5 short units",
  "supplier_response": "Agreed via email 2026-01-20"
}
```

### Update Discrepancy Status
```http
PATCH /discrepancies/{id}
```

**Request Body:**
```json
{
  "status": "investigating",
  "assigned_investigator_id": "uuid"
}
```

### Escalate Discrepancy
```http
POST /discrepancies/{id}/escalate
```

---

## Timeline

### Get Timeline
```http
GET /timeline/{purchase_order_id}?include_conflicts=true&include_gaps=true
```

### Get Shipment Timeline
```http
GET /timeline/shipment/{shipment_id}
```

### Get Service Timeline
```http
GET /timeline/service/{service_agreement_id}
```

---

## Dashboard

### Get Dashboard KPIs
```http
GET /dashboard/kpis
```

**Response:**
```json
{
  "data": {
    "shipments": {
      "planned": 5,
      "dispatched": 12,
      "in_transit": 8,
      "delivered": 45,
      "exception": 2
    },
    "grns": {
      "draft": 3,
      "partial": 8,
      "complete": 42,
      "disputed": 2
    },
    "inspections": {
      "pending": 5,
      "in_progress": 3,
      "completed": 38
    },
    "acceptances": {
      "pending": 10,
      "accepted": 35,
      "rejected": 2,
      "conditional": 3
    },
    "service": {
      "pending_milestones": 8,
      "submitted_work": 5,
      "pending_acceptance": 3,
      "completed": 22
    },
    "verification": {
      "open_findings": 12,
      "critical_findings": 3,
      "pending_review": 8
    },
    "discrepancies": {
      "open": 15,
      "resolved_this_month": 28,
      "total_financial_impact": "12500.00"
    }
  }
}
```

---

## Audit

### Get Audit Events
```http
GET /audit?entity_type=goods_receipt&entity_id=uuid&page=1
```

---

## Permissions Matrix

| Endpoint | Required Capability |
|----------|---------------------|
| `POST /shipments` | `delivery.shipment.create` |
| `PATCH /shipments/{id}` | `delivery.shipment.update` |
| `POST /shipments/{id}/events` | `delivery.carrier_event.record` |
| `POST /shipments/{id}/cancel` | `delivery.shipment.cancel` |
| `POST /grns` | `delivery.grn.create` |
| `PATCH /grns/{id}` | `delivery.grn.update` |
| `POST /grns/{id}/accept` | `delivery.acceptance.decide` |
| `POST /grns/{id}/inspections` | `delivery.inspection.perform` |
| `POST /service-agreements` | `delivery.service_agreement.create` |
| `POST /service-work` | `delivery.service_work.submit` |
| `POST /service-work/{id}/accept` | `delivery.service.accept` |
| `POST /verification/run` | `delivery.verification.run` |
| `POST /discrepancies/{id}/resolve` | `delivery.discrepancy.resolve` |
| `POST /discrepancies/{id}/escalate` | `delivery.discrepancy.escalate` |
| `GET /dashboard/*` | `delivery.dashboard.view` |
| `GET /audit` | `delivery.audit.view` |

---

## Rate Limits

| Endpoint Group | Limit |
|----------------|-------|
| Read (GET) | 100 req/min |
| Write (POST/PATCH/DELETE) | 30 req/min |
| Verification Engine | 10 req/min |
| Evidence Classification | 20 req/min |

---

## Versioning

API version in URL path: `/api/v1/delivery/`

Breaking changes require new version (`/api/v2/`).

---

## OpenAPI Specification

Full OpenAPI 3.1 specification available at:
- `/api/v1/delivery/openapi.json`
- `/api/v1/delivery/docs` (Swagger UI)
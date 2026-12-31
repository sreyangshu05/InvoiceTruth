# Delivery Evidence Classification

## Overview

Delivery evidence classification uses TruthOCR to identify, extract, and categorize delivery-related documents. The classification pipeline distinguishes between goods delivery evidence and service completion evidence.

**Key Principle**: Classification confidence is tracked but never treated as definitive proof. All classifications are subject to human review.

---

## Evidence Types

### Goods Delivery Evidence

| Type | Code | Description | Typical Fields |
|------|------|-------------|----------------|
| Delivery Challan | `delivery_challan` | Supplier's dispatch document | Supplier, buyer, items, quantities, dispatch date, vehicle |
| Goods Receipt Note | `goods_receipt_note` | Buyer's receipt document | Buyer, supplier, items, quantities, receipt date, receiver |
| Proof of Delivery | `proof_of_delivery` | Carrier's delivery confirmation | Carrier, recipient, signature, date/time, GPS, photos |
| Carrier Confirmation | `carrier_confirmation` | Carrier's delivery status update | Carrier, tracking, status, timestamp, location |
| Dispatch Record | `dispatch_record` | Internal dispatch log | Supplier, destination, items, dispatch date, driver |
| Packing List | `packing_list` | Package contents list | Items, quantities, packaging, weights, dimensions |
| Inspection Report | `inspection_report` | Quality inspection results | Inspector, items, results, defects, pass/fail |
| Signed Acknowledgment | `signed_acknowledgment` | Recipient signature document | Recipient name, role, signature, date |

### Service Completion Evidence

| Type | Code | Description | Typical Fields |
|------|------|-------------|----------------|
| Service Completion Certificate | `service_completion_certificate` | Provider's completion claim | Provider, service, period, deliverables, completion statement |
| Work Report | `work_report` | Detailed work performed | Provider, personnel, hours, tasks, deliverables, issues |
| Timesheet | `timesheet` | Hours worked record | Personnel, dates, hours, tasks, project codes |
| Acceptance Certificate | `acceptance_certificate` | Buyer's acceptance document | Acceptor, service, period, conditions, signature |

### Other

| Type | Code | Description |
|------|------|-------------|
| Other | `other` | Unclassified delivery-related document |

---

## Classification Pipeline

### Stage 1: Document Ingestion

```python
def ingest_delivery_document(document_id: UUID) -> DeliveryEvidence:
    # 1. Get document from DocumentHub
    document = document_repository.get(document_id)
    
    # 2. Check if already processed
    existing = get_delivery_evidence_by_document(document_id)
    if existing:
        return existing
    
    # 3. Trigger TruthOCR extraction
    ocr_job = truthocr_integration.trigger_extraction(document_id)
    
    # 4. Wait for completion (or async callback)
    extraction = wait_for_extraction(ocr_job.id)
    
    # 5. Classify evidence type
    evidence = classify_and_create_evidence(document, extraction)
    
    return evidence
```

### Stage 2: Classification

```python
def classify_evidence(extraction: StructuredExtraction) -> ClassificationResult:
    # Rule-based classification using extracted fields
    scores = {}
    
    # Check for delivery challan indicators
    if has_fields(extraction, ['dispatch_date', 'vehicle_number', 'driver_name']):
        scores['delivery_challan'] = 0.9
    
    # Check for GRN indicators
    if has_fields(extraction, ['receipt_date', 'receiver_name', 'received_items']):
        scores['goods_receipt_note'] = 0.95
    
    # Check for POD indicators
    if has_fields(extraction, ['signature', 'recipient_name', 'gps_coordinates', 'delivery_timestamp']):
        scores['proof_of_delivery'] = 0.9
    
    # Check for carrier confirmation
    if has_fields(extraction, ['tracking_number', 'carrier_status', 'delivery_timestamp']):
        scores['carrier_confirmation'] = 0.85
    
    # Check for service completion
    if has_fields(extraction, ['service_period', 'completion_statement', 'deliverables']):
        scores['service_completion_certificate'] = 0.9
    
    # Check for work report
    if has_fields(extraction, ['personnel', 'hours_worked', 'tasks_performed']):
        scores['work_report'] = 0.85
    
    # Return highest scoring type
    if scores:
        best_type = max(scores, key=scores.get)
        confidence = scores[best_type]
        return ClassificationResult(best_type, confidence)
    
    return ClassificationResult('other', 0.1)
```

### Stage 3: Field Extraction

```python
def extract_delivery_fields(extraction: StructuredExtraction, evidence_type: str) -> dict:
    fields = {}
    
    # Common fields
    fields['supplier_name'] = extract_field(extraction, ['supplier', 'vendor', 'shipper'])
    fields['supplier_tax_id'] = extract_field(extraction, ['tax_id', 'vat_number', 'gstin'])
    fields['buyer_name'] = extract_field(extraction, ['buyer', 'consignee', 'customer'])
    fields['shipment_reference'] = extract_field(extraction, ['shipment_ref', 'dispatch_ref', 'tracking_number'])
    fields['purchase_order_reference'] = extract_field(extraction, ['po_number', 'purchase_order', 'order_number'])
    fields['delivery_reference'] = extract_field(extraction, ['delivery_note', 'grn_number', 'receipt_number'])
    fields['delivery_date'] = extract_date(extraction, ['date', 'dispatch_date', 'receipt_date', 'delivery_date'])
    fields['delivery_location'] = extract_field(extraction, ['location', 'address', 'delivery_address'])
    fields['recipient_name'] = extract_field(extraction, ['receiver', 'recipient', 'received_by'])
    fields['recipient_role'] = extract_field(extraction, ['role', 'designation', 'department'])
    
    # Type-specific fields
    if evidence_type == 'proof_of_delivery':
        fields['signature_detected'] = detect_signature(extraction)
        fields['signature_confidence'] = get_signature_confidence(extraction)
        fields['gps_coordinates'] = extract_gps(extraction)
        fields['photo_references'] = extract_photos(extraction)
    
    if evidence_type in ['delivery_challan', 'goods_receipt_note', 'packing_list']:
        fields['extracted_items'] = extract_line_items(extraction)
    
    return fields
```

---

## Evidence Types & Extracted Fields

### Delivery Challan

| Field | Extraction Source | Confidence |
|-------|-------------------|------------|
| `supplier_name` | Supplier header | High |
| `supplier_tax_id` | GST/VAT number | High |
| `buyer_name` | Consignee header | High |
| `shipment_reference` | Challan number | High |
| `dispatch_date` | Date field | High |
| `vehicle_number` | Vehicle/transport | Medium |
| `driver_name` | Driver details | Medium |
| `extracted_items` | Line item table | High |

### Goods Receipt Note

| Field | Extraction Source | Confidence |
|-------|-------------------|------------|
| `buyer_name` | Receiver header | High |
| `supplier_name` | Supplier reference | High |
| `delivery_reference` | GRN number | High |
| `purchase_order_reference` | PO reference | High |
| `delivery_date` | Receipt date | High |
| `recipient_name` | Received by | High |
| `recipient_role` | Designation | Medium |
| `extracted_items` | Received items table | High |

### Proof of Delivery

| Field | Extraction Source | Confidence |
|-------|-------------------|------------|
| `carrier` | Carrier logo/name | High |
| `tracking_number` | Tracking field | High |
| `delivery_date` | Delivered timestamp | High |
| `delivery_location` | Address/GPS | High |
| `recipient_name` | Signature name | High |
| `recipient_role` | Role field | Medium |
| `signature_detected` | Signature detection | Medium |
| `gps_coordinates` | GPS data | Medium |
| `photo_references` | Photo attachments | High |

### Service Completion Certificate

| Field | Extraction Source | Confidence |
|-------|-------------------|------------|
| `supplier_name` | Provider header | High |
| `service_period` | Period dates | High |
| `completion_statement` | Completion text | High |
| `claimed_completion_pct` | Percentage field | Medium |
| `deliverables` | Deliverables list | High |

### Work Report

| Field | Extraction Source | Confidence |
|-------|-------------------|------------|
| `service_provider_entity_id` | Provider header | High |
| `work_start_timestamp` | Start date/time | High |
| `work_end_timestamp` | End date/time | High |
| `personnel` | Personnel table | High |
| `total_hours` | Total hours field | High |
| `work_description` | Description text | High |
| `deliverables_produced` | Deliverables list | High |

---

## Classification Confidence

### Confidence Levels

| Level | Range | Action |
|-------|-------|--------|
| High | ≥ 0.90 | Auto-classify, low review priority |
| Medium | 0.70 - 0.89 | Auto-classify, flag for review |
| Low | 0.50 - 0.69 | Require human classification |
| Very Low | < 0.50 | Reject classification, manual only |

### Confidence Factors

```python
def calculate_classification_confidence(base_score: float, factors: dict) -> float:
    score = base_score
    
    # Boost for multiple matching fields
    if factors.get('field_count', 0) > 5:
        score += 0.05
    if factors.get('field_count', 0) > 10:
        score += 0.05
    
    # Boost for high-confidence key fields
    if factors.get('has_key_fields'):
        score += 0.03
    
    # Penalty for conflicting indicators
    if factors.get('conflicting_types'):
        score -= 0.15
    
    # Penalty for low extraction quality
    if factors.get('extraction_confidence', 1.0) < 0.7:
        score -= 0.1
    
    return max(0.0, min(1.0, score))
```

---

## Evidence Mapping

### Mapping Types

| Mapping Method | Description | Confidence |
|----------------|-------------|------------|
| `automatic` | System-matched by references | 0.7-0.9 |
| `manual` | User-created mapping | 1.0 |
| `confirmed` | Reviewer confirmed auto-mapping | 0.95 |

### Mapping Process

```python
def map_evidence_to_records(evidence: DeliveryEvidence) -> List[EvidenceMapping]:
    mappings = []
    
    # Try to find matching shipment
    if evidence.shipment_reference_normalized:
        shipment = find_shipment_by_reference(evidence.shipment_reference_normalized, evidence.organization_id)
        if shipment:
            mappings.append(EvidenceMapping(
                delivery_evidence_id=evidence.id,
                target_entity_type='shipment',
                target_entity_id=shipment.id,
                mapped_fields=['shipment_reference'],
                mapping_method='automatic',
                confidence=0.85
            ))
    
    # Try to find matching PO
    if evidence.purchase_order_reference_normalized:
        po = find_po_by_reference(evidence.purchase_order_reference_normalized, evidence.organization_id)
        if po:
            mappings.append(EvidenceMapping(
                delivery_evidence_id=evidence.id,
                target_entity_type='purchase_order',
                target_entity_id=po.id,
                mapped_fields=['purchase_order_reference'],
                mapping_method='automatic',
                confidence=0.8
            ))
    
    # Try to find matching GRN
    if evidence.delivery_reference:
        grn = find_grn_by_reference(evidence.delivery_reference, evidence.organization_id)
        if grn:
            mappings.append(EvidenceMapping(
                delivery_evidence_id=evidence.id,
                target_entity_type='goods_receipt',
                target_entity_id=grn.id,
                mapped_fields=['delivery_reference'],
                mapping_method='automatic',
                confidence=0.9
            ))
    
    # Try to find matching delivery event
    if evidence.evidence_type == 'proof_of_delivery' and evidence.delivery_date:
        events = find_delivery_events_by_date(evidence.delivery_date, evidence.organization_id)
        for event in events:
            mappings.append(EvidenceMapping(
                delivery_evidence_id=evidence.id,
                target_entity_type='delivery_event',
                target_entity_id=event.id,
                mapped_fields=['delivery_date', 'recipient_name'],
                mapping_method='automatic',
                confidence=0.75
            ))
    
    # Try to find matching service records
    if evidence.evidence_type in ['service_completion_certificate', 'work_report', 'timesheet']:
        if evidence.supplier_tax_id:
            agreements = find_service_agreements_by_supplier(evidence.supplier_tax_id, evidence.organization_id)
            for agreement in agreements:
                mappings.append(EvidenceMapping(
                    delivery_evidence_id=evidence.id,
                    target_entity_type='service_agreement',
                    target_entity_id=agreement.id,
                    mapped_fields=['supplier_tax_id'],
                    mapping_method='automatic',
                    confidence=0.8
                ))
    
    return mappings
```

---

## EntityLink Integration

### Supplier Resolution

```python
def resolve_supplier_from_evidence(evidence: DeliveryEvidence) -> Optional[Entity]:
    # Try tax ID first (exact match)
    if evidence.supplier_tax_id:
        entity = entity_link.resolve_by_tax_id(evidence.supplier_tax_id, evidence.organization_id)
        if entity:
            return entity
    
    # Try name + address fuzzy match
    if evidence.supplier_name and evidence.delivery_location:
        candidates = entity_link.find_by_name_address(
            evidence.supplier_name,
            evidence.delivery_location,
            evidence.organization_id
        )
        if candidates:
            return candidates[0]  # Highest scoring candidate
    
    return None
```

### Carrier Resolution

```python
def resolve_carrier_from_evidence(evidence: DeliveryEvidence) -> Optional[Entity]:
    if evidence.evidence_type in ['proof_of_delivery', 'carrier_confirmation']:
        # Extract carrier name from document
        carrier_name = extract_carrier_name(evidence)
        if carrier_name:
            return entity_link.resolve_carrier(carrier_name, evidence.organization_id)
    return None
```

---

## Review Workflow

### Classification Review

When confidence < 0.7 or conflicting types detected:

```python
class ClassificationReviewTask:
    evidence_id: UUID
    suggested_type: str
    suggested_confidence: float
    alternative_types: List[Tuple[str, float]]
    extracted_fields: dict
    reviewer_assigned: UUID
    status: str  # pending | in_review | resolved
    reviewer_decision: str  # confirm | reclassify | reject
    final_type: str
    reviewer_notes: str
```

### Mapping Review

When automatic mapping confidence < 0.8:

```python
class MappingReviewTask:
    mapping_id: UUID
    suggested_target: Tuple[str, UUID]  # (entity_type, entity_id)
    suggested_confidence: float
    alternative_targets: List[Tuple[str, UUID, float]]
    reviewer_assigned: UUID
    status: str
    reviewer_decision: str  # confirm | remap | reject
    final_target: Tuple[str, UUID]
    reviewer_notes: str
```

---

## API Contracts

### Get Evidence Classifications

```http
GET /api/v1/delivery/evidence?type=proof_of_delivery&status=extracted&page=1
```

### Review Classification

```http
POST /api/v1/delivery/evidence/{id}/classify
Content-Type: application/json

{
  "evidence_type": "proof_of_delivery",
  "reviewer_notes": "Confirmed - signature and GPS present"
}
```

### Review Mapping

```http
POST /api/v1/delivery/evidence/{id}/mappings/{mapping_id}/review
Content-Type: application/json

{
  "reviewer_confirmed": true,
  "reviewer_notes": "Correctly matched to shipment SHP-2026-001"
}
```

---

## UI: Evidence Classification Workspace

### Evidence Queue
- Filter by type, confidence, status
- Columns: Document, Type, Confidence, Supplier, PO Ref, Shipment Ref, Status
- Actions: View, Classify, Map, Reject

### Evidence Detail
- Original document preview
- Extracted text/fields
- Classification with confidence
- Field extraction results
- Automatic mappings with confidence
- Review actions

### Batch Classification
- Select multiple documents
- Apply classification rules
- Bulk review/approve

---

## Testing Scenarios

1. **High-confidence delivery challan**: All key fields present → 0.95
2. **Partial GRN**: Missing receiver name → 0.75, flag for review
3. **POD with signature**: Signature detected → 0.90
4. **POD without signature**: No signature → 0.60, flag
5. **Service completion**: All fields present → 0.95
6. **Work report**: Personnel table extracted → 0.85
7. **Conflicting indicators**: Both challan and GRN fields → flag conflict
8. **Low extraction quality**: OCR confidence < 0.7 → reduce classification confidence
9. **Unknown document type**: No matching fields → type 'other', confidence 0.1
10. **Mapping review**: Auto-map confidence 0.75 → reviewer confirms
# Delivery Discrepancy Rules

## Overview

This document defines the standardized discrepancy codes, detection rules, and classification for the DeliveryProof verification engine.

**Key Principle**: Every discrepancy is evidence-backed, explainable, and independently reviewable. Never automatically classify as fraud.

---

## Discrepancy Code Structure

### Code Format

```
{CATEGORY}-{SEQUENCE}
```

Where CATEGORY is one of:
- `SHIP` — Shipment/Dispatch
- `RECV` — Receipt/GRN
- `INSP` — Inspection
- `ACPT` — Acceptance
- `SRVC` — Service Completion
- `EVID` — Evidence
- `TIME` — Timeline/Gaps
- `IDNT` — Identity

### Severity Levels

| Level | Code | Description | Escalation |
|-------|------|-------------|------------|
| Info | `info` | Informational, no action needed | None |
| Warning | `warning` | Potential issue, review recommended | Team lead |
| Error | `error` | Definite issue, action required | Manager |
| Critical | `critical` | Severe issue, immediate action | Director |

---

## Standard Discrepancy Catalog

### Shipment Discrepancies (SHIP)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `SHIP-001` | Shipment Exceeds PO Quantity | Shipped quantity exceeds PO quantity beyond tolerance | `shipped > ordered * (1 + tolerance)` | warning |
| `SHIP-002` | Shipment Missing Items | PO line items not covered by any shipment | PO lines not in any shipment | warning |
| `SHIP-003` | Shipment Supplier Mismatch | Shipment supplier ≠ PO supplier | `shipment.supplier != po.supplier` | critical |
| `SHIP-004` | Shipment Cancelled After Dispatch | Shipment cancelled after status = dispatched | `status=cancelled AND previous_status=dispatched` | warning |
| `SHIP-005` | Duplicate Shipment | Same PO line in multiple shipments with same quantities | Duplicate `(shipment_id, po_item_id)` | error |
| `SHIP-006` | Shipment Without Carrier | Dispatched shipment without carrier assigned | `status=dispatched AND carrier_entity_id IS NULL` | warning |
| `SHIP-007` | Shipment Past Expected Date | Dispatch date > expected delivery date | `dispatch_date > expected_delivery_date` | warning |
| `SHIP-008` | Incoterms Mismatch | Shipment incoterms ≠ PO incoterms | `shipment.incoterms != po.incoterms` | warning |
| `SHIP-009` | Shipment Address Mismatch | Shipment destination ≠ PO ship-to address | Address normalization mismatch | warning |
| `SHIP-010` | Shipment Without Tracking | Dispatched shipment without tracking number | `status IN (dispatched,in_transit) AND tracking_number IS NULL` | info |

### Receipt Discrepancies (RECV)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `RECV-001` | Short Receipt | Received quantity < ordered quantity beyond tolerance | `received < ordered * (1 - tolerance)` | warning |
| `RECV-002` | Excess Receipt | Received quantity > ordered quantity beyond excess tolerance | `received > ordered * (1 + excess_tolerance)` | warning |
| `RECV-003` | Unauthorized Excess | Received > ordered, excess not approved | `received > ordered AND NOT excess_approved` | error |
| `RECV-004` | Duplicate Receipt | Same items received in multiple GRNs | Duplicate `(grn_id, po_item_id)` with same items | error |
| `RECV-005` | Receipt Without PO | GRN references non-existent PO | `grn.purchase_order_id` not found | critical |
| `RECV-006` | Receipt Supplier Mismatch | GRN supplier ≠ PO supplier | `grn.supplier != po.supplier` | critical |
| `RECV-007` | Receipt Before Dispatch | GRN date < shipment dispatch date | `grn.gr_date < shipment.dispatch_date` | error |
| `RECV-008` | Receipt After Expiry | GRN date > PO expiry + grace | `grn.gr_date > po.expiry_date + grace_days` | warning |
| `RECV-009` | Missing Receipt | Expected receipt not recorded | `shipped > 0 AND received = 0` beyond grace | warning |
| `RECV-010` | GRN Cancelled After Completion | GRN cancelled after status = complete | `status=cancelled AND previous_status=complete` | warning |

### Inspection Discrepancies (INSP)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `INSP-001` | Inspection Required But Not Performed | Category requires inspection but none recorded | `category_requires_inspection AND NO inspection` | warning |
| `INSP-002` | Inspection Quantities Mismatch | Inspected qty ≠ received qty | `inspected != received` | warning |
| `INSP-003` | Inspection Quantities Sum Error | `accepted + rejected + quarantined != inspected` | Sum mismatch | error |
| `INSP-004` | Inspection Without GRN | Inspection references non-existent GRN | `inspection.goods_receipt_id` not found | critical |
| `INSP-005` | Inspection Accepted Exceeds Inspected | `accepted > inspected` | `accepted > inspected` | error |
| `INSP-006` | Inspection Rejected Exceeds Inspected | `rejected > inspected` | `rejected > inspected` | error |
| `INSP-007` | Inspection Quarantined Exceeds Inspected | `quarantined > inspected` | `quarantined > inspected` | error |
| `INSP-008` | Inspection Delayed | Inspection not started within max_delay of receipt | `inspection_date > receipt_date + max_delay` | warning |
| `INSP-009` | Inspection Criteria Not Met | `passed_acceptance_criteria = false` | `passed_acceptance_criteria = false` | warning |
| `INSP-010` | Inspector Unauthorized | Inspector lacks `delivery.inspection.perform` capability | Capability check | error |

### Acceptance Discrepancies (ACPT)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `ACPT-001` | Acceptance Quantities Exceed Received | `accepted + rejected > received` | Sum mismatch | error |
| `ACPT-002` | Acceptance Without Inspection | Acceptance decided but no inspection (if required) | `requires_inspection AND NO inspection` | warning |
| `ACPT-003` | Acceptance By Unauthorized User | Reviewer lacks `delivery.acceptance.decide` capability | Capability check | error |
| `ACPT-004` | Acceptance Without GRN | Acceptance references non-existent GRN | `acceptance.goods_receipt_id` not found | critical |
| `ACPT-004` | Acceptance Quantities Mismatch | `accepted + rejected != received` (if all items decided) | Sum mismatch | error |
| `ACPT-005` | Rejection Without RMA | `decision=return_to_supplier` but no RMA number | `requires_return_authorization AND rma IS NULL` | error |
| `ACPT-005` | Conditional Acceptance Expired | `decision=conditional` and conditions not met by due date | `conditions.due_date < now()` | warning |
| `ACPT-006` | Acceptance By GRN Creator | Reviewer = GRN `received_by_user_id` | `reviewer_user_id = grn.received_by_user_id` | error |
| `ACPT-006` | Missing Acceptance | Items received but no acceptance decision | `received > 0 AND NO acceptance` beyond grace | warning |
| `ACPT-007` | Partial Acceptance Without Reason | `acceptance_type=partial` but no `review_notes` | `acceptance_type=partial AND review_notes IS NULL` | info |

### Service Completion Discrepancies (SRVC)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `SRVC-001` | Service Work Claimed But Not Submitted | Milestone in progress but no work record | `status=in_progress AND NO work_record` | warning |
| `SRVC-002` | Service Work Submitted Without Evidence | `requires_formal_acceptance=true` but no evidence | `requires_formal_acceptance AND evidence IS NULL` | warning |
| `SRVC-003` | Service Work Deliverables Mismatch | Submitted deliverables don't match expected | `deliverables != expected_deliverables` | warning |
| `SRVC-004` | Service Work Outside Period | Work dates outside milestone period | `work_date NOT IN [period_start, period_end]` | warning |
| `SRVC-005` | Service Provider Mismatch | Work provider ≠ agreement provider | `work.provider != agreement.provider` | critical |
| `SRVC-006` | Service Work Location Mismatch | Work location ≠ agreement location | Address mismatch | warning |
| `SRVC-007` | Service Completion Claimed But Not Accepted | `claimed_completion_pct=100` but no acceptance | `claimed=100 AND NO acceptance` | warning |
| `SRVC-008` | Service Acceptance By Unauthorized User | Reviewer lacks `delivery.service.accept` capability | Capability check | error |
| `SRVC-009` | Service Acceptance Without Work Record | Acceptance decided but no work record | `acceptance WITHOUT work_record` | error |
| `SRVC-010` | Service Acceptance Exceeds Claimed | `accepted_completion_pct > claimed_completion_pct` | `accepted_pct > claimed_pct` | error |
| `SRVC-011` | Service Personnel Unauthorized | Personnel not in agreement authorized list | Personnel check | warning |
| `SRVC-012` | Service Milestone Overdue | Milestone past planned_end_date, not accepted | `planned_end_date < now() AND status != accepted` | warning |
| `SRVC-013` | Recurring Service Period Missed | Period elapsed, no work submitted | `period_end < now() AND NO work_record` | warning |
| `SRVC-014` | Duplicate Service Claim | Same period, same milestone, duplicate work_reference | Duplicate detection | error |

### Evidence Discrepancies (EVID)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `EVID-001` | Missing Delivery Evidence | No evidence for delivery claim | `delivery_event WITHOUT evidence` | warning |
| `EVID-002` | Evidence Classification Low Confidence | `classification_confidence < 0.7` | Low confidence classification | info |
| `EVID-003` | Evidence Mapping Unconfirmed | `mapping_method=automatic, confidence < 0.8` | Low confidence auto-mapping | info |
| `EVID-004` | Evidence Integrity Check Failed | `integrity_check_result != verified` | Integrity check failed | error |
| `EVID-005` | Evidence Modified After Extraction | `evidence_modified = true` | Evidence modified | warning |
| `EVID-006` | Evidence Classification Conflict | Multiple types with similar confidence | `max_confidence - second_max < 0.1` | info |
| `EVID-007` | Evidence Mapping Conflict | Same evidence mapped to multiple entities | Multiple mappings for same evidence | warning |
| `EVID-008` | Missing Inspection Evidence | Inspection required but no evidence docs | `inspection AND evidence IS NULL` | warning |
| `EVID-009` | Missing Service Evidence | Service requires evidence but none provided | `requires_evidence AND evidence IS NULL` | warning |
| `EVID-010` | Signature Not Detected on POD | POD requires signature but none detected | `evidence_type=proof_of_delivery AND signature_detected=false` | warning |

### Timeline Discrepancies (TIME)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `TIME-001` | Carrier Delivery No Receipt | Carrier reports delivery, no GRN within 48h | `delivery_event.delivered AND NO grn WITHIN 48h` | warning |
| `TIME-002` | Transit Stall | No tracking update > 48h | `last_tracking_event > 48h ago` | warning |
| `TIME-003` | Inspection Delayed | No inspection started within 24h of receipt | `NO inspection_started WITHIN 24h of grn_date` | warning |
| `TIME-004` | Acceptance Delayed | No acceptance decision within 48h of inspection | `NO acceptance WITHIN 48h of inspection_completed` | warning |
| `TIME-005` | Service Acceptance Overdue | No acceptance decision within auto_accept_days | `auto_accept_after_days EXCEEDED` | warning |
| `TIME-006` | Dispatch Overdue | Shipment not dispatched by expected date | `planned_dispatch_date < now() AND status != dispatched` | warning |
| `TIME-007` | Receipt After Expected Date | GRN date > expected_delivery_date + grace | `grn_date > expected_delivery_date + grace_days` | warning |
| `TIME-008` | Inspection After Acceptance | Inspection recorded after acceptance decision | `inspection_date > acceptance_date` | error |
| `TIME-009` | Acceptance Before Inspection | Acceptance decided before inspection completed | `acceptance_date < inspection_completed_date` | error |
| `TIME-010` | Service Work Before Period | Work submitted before period_start | `work_start < period_start` | warning |

### Identity Discrepancies (IDNT)

| Code | Title | Description | Detection | Severity |
|------|-------|-------------|-----------|----------|
| `IDNT-001` | Supplier Mismatch | GRN/Shipment supplier ≠ PO supplier | Entity resolution mismatch | critical |
| `IDNT-002` | Carrier Identity Unverified | Carrier not resolved in EntityLink | `carrier_entity_id IS NULL` for carrier event | warning |
| `IDNT-003` | Service Provider Mismatch | Work provider ≠ agreement provider | Entity resolution mismatch | critical |
| `IDNT-004` | Recipient Identity Unverified | Recipient not in organization directory | `recipient_name NOT IN org_users` | warning |
| `IDNT-005` | Duplicate Entity Resolution | Same supplier resolved to multiple entities | Multiple entities for same tax_id | error |
| `IDNT-006` | Entity Resolution Low Confidence | EntityLink match confidence < 0.8 | Low confidence resolution | info |

---

## Discrepancy Detection Engine

### Detection Process

```python
class DiscrepancyDetector:
    def detect_all(self, context: VerificationContext) -> List[Discrepancy]:
        discrepancies = []
        
        # Run all applicable rules
        for rule in self.get_applicable_rules(context.verification_type):
            if rule.condition(context):
                discrepancy = self.create_discrepancy(rule, context)
                discrepancies.append(discrepancy)
        
        return discrepancies
    
    def create_discrepancy(self, rule: VerificationRule, context: VerificationContext) -> Discrepancy:
        return Discrepancy(
            discrepancy_code=rule.code,
            discrepancy_category=rule.category,
            severity=rule.severity,
            title=rule.name,
            description=rule.message_template.format(
                expected=context.expected_value,
                actual=context.actual_value,
                tolerance=context.tolerance,
            ),
            source_records=context.source_records,
            conflicting_values=context.conflicting_values,
            quantity_impact=context.quantity_impact,
            financial_impact=context.financial_impact,
            triggered_rule_code=rule.code,
            triggered_rule_metadata=context.rule_metadata,
            status="open",
        )
```

### Rule Evaluation Context

```python
@dataclass
class VerificationContext:
    verification_type: str  # goods_receipt, shipment, carrier_delivery, service
    purchase_order: PurchaseOrder
    related_entities: Dict[str, Any]  # grn, shipment, inspection, acceptance, work, etc.
    config: VerificationTolerances
    
    # Computed
    expected_value: Any
    actual_value: Any
    tolerance: Decimal
    source_records: List[Dict]
    conflicting_values: Dict
    quantity_impact: Decimal
    financial_impact: Decimal
    rule_metadata: Dict
```

---

## Discrepancy Status Flow

```
open → acknowledged → investigating → resolved
         → waived
         → escalated
         → false_positive
```

### Status Transitions

| From | To | Required Action | Required Role |
|------|----|-----------------|---------------|
| open | acknowledged | Acknowledge receipt | Any team member |
| open | investigating | Assign investigator | Team lead |
| open | waived | Document waiver reason | Manager |
| open | escalated | Escalate to management | Team lead |
| open | false_positive | Document why not a real issue | Analyst |
| acknowledged | investigating | Start investigation | Investigator |
| investigating | resolved | Document resolution | Investigator |
| investigating | waived | Document waiver | Manager |
| investigating | escalated | Escalate | Manager |
| escalated | resolved | Management decision | Director |
| escalated | waived | Management waiver | Director |

---

## Discrepancy Resolution

### Resolution Types

| Type | Code | Description | Financial Impact |
|------|------|-------------|------------------|
| Accepted | `accepted` | Discrepancy valid, no correction | $0 |
| Corrected | `corrected` | Value was wrong, corrected | +/- amount |
| Supplier Credit | `supplier_credit` | Supplier issues credit memo | -amount |
| Supplier Debit | `supplier_debit` | Supplier issues debit memo | +amount |
| Price Adjustment | `price_adjustment` | Negotiated price change | +/- amount |
| Quantity Adjustment | `quantity_adjustment` | Verified quantity change | +/- amount |
| Waived | `waived` | Accept discrepancy, no correction | $0 |
| Escalated | `escalated` | Management decision | TBD |
| Write-off | `write_off` | Small amount write-off | -amount |

### Resolution Record

```python
@dataclass
class DiscrepancyResolution:
    discrepancy_id: UUID
    verification_finding_id: UUID
    resolution_type: str
    resolution_amount: Decimal
    resolution_currency: str
    supplier_entity_id: UUID
    resolved_by_user_id: UUID
    approved_by_user_id: UUID
    approved_at: DateTime
    resolution_note: str
    supplier_response: str
    resolved_at: DateTime
```

---

## Auto-Resolution Rules

```python
AUTO_RESOLUTION_CONFIG = {
    # Auto-waive info findings
    "info": "waive",
    
    # Auto-waive quantity warnings within 2x tolerance
    "RECV-001": lambda d: d.quantity_impact_pct < 2 * config.quantity_tolerance_pct,
    "RECV-002": lambda d: d.quantity_impact_pct < 2 * config.excess_tolerance_pct,
    
    # Auto-waive date warnings within grace period
    "TIME-007": lambda d: d.days_late <= config.date_tolerance_days,
    
    # Auto-waive location warnings if address normalizes
    "RECV-009": lambda d: normalize_address(d.actual_location) == normalize_address(d.expected_location),
    
    # Never auto-resolve critical
    "critical": "escalate",
    
    # Never auto-resolve errors
    "error": "manual",
    
    # Never auto-resolve: identity, evidence integrity, duplicate, supplier mismatch
    "IDNT-001": "manual",
    "IDNT-003": "manual",
    "EVID-004": "manual",
    "RECV-004": "manual",
    "RECV-006": "manual",
}
```

---

## Escalation Thresholds

```python
ESCALATION_RULES = {
    # Auto-escalate critical discrepancies
    "critical": True,
    
    # Auto-escalate if financial impact > threshold
    "financial_impact_gt": Decimal("10000"),
    
    # Auto-escalate if quantity impact > 10% of order
    "quantity_impact_pct_gt": Decimal("0.10"),
    
    # Auto-escalate if supplier has > 3 critical in 30 days
    "supplier_critical_count_gt": 3,
    
    # Auto-escalate if unresolved > 14 days
    "unresolved_days_gt": 14,
}
```

---

## API Contracts

### List Discrepancies

```http
GET /api/v1/delivery/discrepancies?category=receipt&severity=error,critical&status=open&page=1
```

### Get Discrepancy

```http
GET /api/v1/delivery/discrepancies/{id}
```

### Create Resolution

```http
POST /api/v1/delivery/discrepancies/{id}/resolve
Content-Type: application/json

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
PATCH /api/v1/delivery/discrepancies/{id}
Content-Type: application/json

{
  "status": "investigating",
  "assigned_investigator_id": "uuid"
}
```

### Escalate Discrepancy

```http
POST /api/v1/delivery/discrepancies/{id}/escalate
Content-Type: application/json

{
  "escalation_reason": "Financial impact exceeds $10,000 threshold",
  "escalated_to_user_id": "uuid"
}
```

---

## UI: Discrepancy Workspace

### Discrepancy List
- Filter: category, severity, status, PO, supplier, date range
- Columns: Code, Title, Severity, Status, PO #, Supplier, Impact ($), Created, Assigned
- Bulk actions: Acknowledge, Assign, Escalate, Waive

### Discrepancy Detail
- Header: Code, Title, Severity, Status, PO Link
- Sections:
  - **Finding**: Description, expected vs actual, rule triggered
  - **Impact**: Quantity, financial, affected items
  - **Evidence**: Source records, conflicting values
  - **History**: Status transitions, comments, assignments
  - **Resolution**: Type, amount, notes, approvals

### Discrepancy Dashboard
- Open by severity
- Aging report
- Supplier trend
- Resolution rate
- Financial impact summary

---

## Reporting

### Discrepancy Summary Report

```sql
SELECT 
    d.discrepancy_code,
    d.discrepancy_category,
    d.severity,
    d.status,
    COUNT(*) as count,
    SUM(d.financial_impact) as total_financial_impact,
    AVG(d.quantity_impact) as avg_quantity_impact
FROM delivery_discrepancies d
WHERE d.organization_id = :org_id
  AND d.created_at >= :period_start
GROUP BY d.discrepancy_code, d.discrepancy_category, d.severity, d.status
ORDER BY total_financial_impact DESC;
```

### Supplier Discrepancy Profile

```sql
SELECT 
    s.name as supplier,
    COUNT(d.id) as total_discrepancies,
    SUM(CASE WHEN d.severity = 'critical' THEN 1 ELSE 0 END) as critical_count,
    SUM(d.financial_impact) as total_impact,
    AVG(EXTRACT(EPOCH FROM (d.resolved_at - d.created_at))/3600) as avg_resolution_hours
FROM delivery_discrepancies d
JOIN purchase_orders po ON d.purchase_order_id = po.id
JOIN entities s ON po.supplier_entity_id = s.id
WHERE d.organization_id = :org_id
  AND d.created_at >= :period_start
GROUP BY s.id, s.name
ORDER BY critical_count DESC, total_impact DESC;
```

---

## Testing Scenarios

1. **Short receipt**: Ordered 100, Received 95 (5% variance, 2% tolerance) → RECV-001
2. **Excess receipt**: Ordered 100, Received 110 (10% excess, 5% tolerance) → RECV-002
3. **Unauthorized excess**: Ordered 100, Received 110, no approval → RECV-003
4. **Duplicate GRN**: Two GRNs for same PO line → RECV-004
5. **Supplier mismatch**: GRN supplier ≠ PO supplier → RECV-006
6. **Receipt before dispatch**: GRN date < shipment dispatch → RECV-007
7. **Inspection required but missing**: Category requires inspection, none done → INSP-001
8. **Accepted > Received**: Acceptance decision accepts more than received → ACPT-001
9. **Unauthorized acceptance**: Reviewer lacks capability → ACPT-003
10. **Service work without evidence**: Formal acceptance required, no docs → SRVC-002
11. **Carrier delivery no receipt**: POD but no GRN in 48h → TIME-001
12. **Transit stall**: No tracking update 48h → TIME-002
13. **Supplier mismatch**: Shipment supplier ≠ PO supplier → SHIP-003
14. **Evidence integrity failed**: Checksum mismatch → EVID-004
15. **Critical discrepancy escalation**: Financial impact > $10k → auto-escalate
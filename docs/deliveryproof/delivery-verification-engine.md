# Delivery Verification Engine

## Overview

The Delivery Verification Engine performs deterministic comparison of matched documents (PO ↔ Shipment/Receipt, PO ↔ Service Acceptance) to identify discrepancies across quantities, dates, locations, identities, and evidence consistency.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    DELIVERY VERIFICATION ENGINE                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────┐  │
│  │  Document    │    │   Matching   │    │  Verification│    │ Finding  │  │
│  │  Pairing     │───►│   Engine     │───►│   Rules      │───►│ Generation│  │
│  └──────────────┘    └──────────────┘    └──────────────┘    └────┬─────┘  │
│                                                                    │       │
│                                                                    ▼       │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────┐  │
│  │  Decision    │    │  Resolution  │    │  Audit &     │    │  Recon-  │  │
│  │  Recording   │◄───│  Tracking    │◄───│  History     │◄───│  ciliation│  │
│  └──────────────┘    └──────────────┘    └──────────────┘    └──────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Verification Types

### 1. Goods Receipt Verification (PO ↔ GRN)

Compares purchase order against goods receipt notes and inspection/acceptance records.

| Check | Description | Tolerance Source |
|-------|-------------|------------------|
| **PO Existence** | PO exists and is active | Exact match required |
| **Supplier Match** | GRN supplier = PO supplier | EntityLink resolution |
| **Item Match** | GRN items match PO lines | Product code, description, UOM |
| **Quantity Received** | GRN qty vs PO qty | `config.quantity_tolerance_pct` |
| **Quantity Accepted** | Accepted qty vs Received qty | `config.quantity_tolerance_pct` |
| **Quantity Rejected** | Rejected qty ≤ Received qty | Hard constraint |
| **Batch/Serial Trace** | Batch/serial in GRN matches shipment | Exact match |
| **Location Match** | Receipt location = PO ship-to | Address normalization |
| **Date Validation** | Receipt date within expected window | `config.date_tolerance_days` |
| **Inspection Required** | Inspection performed if required | Category config |
| **Acceptance Complete** | All received items have acceptance | Status check |

### 2. Shipment Verification (PO ↔ Shipment)

Compares purchase order against supplier shipment records.

| Check | Description | Tolerance Source |
|-------|-------------|------------------|
| **Shipment Completeness** | All PO lines covered by shipments | Line-by-line |
| **Quantity Shipped** | Shipped qty vs PO qty | `config.quantity_tolerance_pct` |
| **Supplier Match** | Shipment supplier = PO supplier | EntityLink |
| **Carrier Assignment** | Carrier assigned if required | Config |
| **Tracking Provided** | Tracking number provided | Config |
| **Dispatch Date** | Within expected window | `config.date_tolerance_days` |
| **Incoterms Match** | Incoterms match PO | Exact match |

### 3. Carrier Delivery Verification (Carrier → Buyer)

Compares carrier-reported delivery events against buyer receipt.

| Check | Description | Tolerance Source |
|-------|-------------|------------------|
| **Delivery Event Exists** | Carrier reports delivery | Event existence |
| **Delivery Confirmed** | GRN exists for delivery | GRN linkage |
| **Quantity Match** | Carrier qty vs GRN qty | `config.quantity_tolerance_pct` |
| **Location Match** | Carrier location ≈ GRN location | Address normalization |
| **Recipient Match** | Carrier recipient ≈ GRN receiver | Name normalization |
| **Signature Evidence** | Signature present if required | Config |
| **Timestamp Consistency** | Carrier time ≈ GRN time | Timezone normalized |

### 4. Service Completion Verification (PO ↔ Service Acceptance)

Compares service agreement/milestones against provider claims and buyer acceptance.

| Check | Description | Tolerance Source |
|-------|-------------|------------------|
| **Milestone Existence** | Milestone defined in agreement | Agreement linkage |
| **Work Submitted** | Provider submitted work record | Work record exists |
| **Deliverables Match** | Submitted deliverables match expected | List comparison |
| **Completion Criteria** | Work meets completion criteria | Criteria evaluation |
| **Evidence Sufficiency** | Supporting documents provided | Config |
| **Timeline Compliance** | Work within planned dates | Date tolerance |
| **Personnel Authorized** | Personnel match agreement | EntityLink |
| **Location Correct** | Work at agreed location | Address match |
| **Acceptance Complete** | Milestone accepted by reviewer | Acceptance record |

---

## Rules Engine

### Rule Structure

```python
@dataclass
class VerificationRule:
    code: str                    # Unique identifier: "QTY-001"
    name: str                    # Human readable: "Quantity Mismatch"
    category: str                # "quantity" | "date" | "location" | "identity" | "evidence" | "timeline"
    severity: str                # "info" | "warning" | "error" | "critical"
    applies_to: List[str]        # ["goods_receipt", "shipment", "carrier_delivery", "service"]
    condition: Callable          # Function returning (bool, Dict[evidence])
    tolerance_config: str        # Config key for tolerance
    message_template: str        # "Expected {expected}, found {actual}"
    auto_resolution_hint: str    # "Contact supplier for credit memo"
```

### Built-in Rules

#### Quantity Rules

| Code | Name | Condition | Severity | Applies To |
|------|------|-----------|----------|------------|
| `QTY-001` | Received Quantity Mismatch | `\|received - ordered\| / ordered > tolerance` | warning | goods_receipt |
| `QTY-002` | Received Exceeds Ordered | `received > ordered * (1 + excess_tolerance)` | warning | goods_receipt |
| `QTY-003` | Received Short | `received < ordered * (1 - tolerance)` | warning | goods_receipt |
| `QTY-004` | Accepted Exceeds Received | `accepted > received` | error | goods_receipt |
| `QTY-005` | Rejected Exceeds Received | `rejected > received` | error | goods_receipt |
| `QTY-006` | Shipped Exceeds Ordered | `shipped > ordered * (1 + tolerance)` | warning | shipment |
| `QTY-007` | Carrier Qty vs GRN Mismatch | `\|carrier_qty - grn_qty\| / grn_qty > tolerance` | warning | carrier_delivery |
| `QTY-008` | Service Hours Mismatch | `\|claimed_hours - accepted_hours\| > tolerance` | warning | service |
| `QTY-009` | Duplicate Receipt | Same items received twice | error | goods_receipt |

#### Date Rules

| Code | Name | Condition | Severity | Applies To |
|------|------|-----------|----------|------------|
| `DATE-001` | Receipt After Expected | `receipt_date > expected_date + grace_days` | warning | goods_receipt |
| `DATE-002` | Receipt Before Dispatch | `receipt_date < dispatch_date` | error | goods_receipt |
| `DATE-003` | Carrier Delivery Before Dispatch | `delivery_date < dispatch_date` | error | carrier_delivery |
| `DATE-004` | Inspection Delayed | `inspection_date > receipt_date + max_delay` | warning | inspection |
| `DATE-005` | Acceptance Delayed | `acceptance_date > inspection_date + max_delay` | warning | acceptance |
| `DATE-006` | Service Work Outside Period | `work_date not in [period_start, period_end]` | warning | service |
| `DATE-007` | Service Acceptance Overdue | `acceptance_date > submission_date + auto_accept_days` | warning | service |

#### Location Rules

| Code | Name | Condition | Severity | Applies To |
|------|------|-----------|----------|------------|
| `LOC-001` | Wrong Delivery Location | `receipt_location != expected_location` | warning | goods_receipt |
| `LOC-002` | Carrier Location Mismatch | `carrier_location != grn_location` | warning | carrier_delivery |
| `LOC-003` | Wrong Service Location | `work_location != agreement_location` | warning | service |
| `LOC-004` | Shipment Destination Mismatch | `shipment_destination != po_ship_to` | warning | shipment |

#### Identity Rules

| Code | Name | Condition | Severity | Applies To |
|------|------|-----------|----------|------------|
| `ID-001` | Supplier Mismatch | `grn_supplier != po_supplier` | critical | goods_receipt |
| `ID-002` | Carrier Identity Unverified | `carrier not resolved by EntityLink` | warning | carrier_delivery |
| `ID-003` | Service Provider Mismatch | `work_provider != agreement_provider` | critical | service |
| `ID-004` | Recipient Identity Unverified | `recipient not in organization` | warning | goods_receipt |

#### Evidence Rules

| Code | Name | Condition | Severity | Applies To |
|------|------|-----------|----------|------------|
| `EVID-001` | Missing Delivery Evidence | No evidence for delivery claim | warning | all |
| `EVID-002` | Evidence Classification Low | `classification_confidence < 0.7` | info | all |
| `EVID-003` | Evidence Mapping Unconfirmed | `mapping_method == automatic, confidence < 0.8` | info | all |
| `EVID-003` | Evidence Integrity Failed | `integrity_check_result != verified` | error | all |
| `EVID-004` | Missing Inspection Evidence | Inspection required but no evidence | warning | inspection |
| `EVID-005` | Missing Service Evidence | `requires_formal_acceptance=true` but no evidence | warning | service |

#### Timeline Rules

| Code | Name | Condition | Severity | Applies To |
|------|------|-----------|----------|------------|
| `TIME-001` | Carrier Delivery No Receipt | Carrier delivered, no GRN within 48h | warning | carrier_delivery |
| `TIME-002` | Transit Stall | No tracking update > 48h | warning | shipment |
| `TIME-003` | Inspection Delayed | No inspection within 24h of receipt | warning | inspection |
| `TIME-004` | Acceptance Delayed | No acceptance within 48h of inspection | warning | acceptance |
| `TIME-005` | Service Acceptance Overdue | No acceptance within auto_accept_days | warning | service |
| `TIME-006` | Dispatch Overdue | Not dispatched by expected date | warning | shipment |

---

## Tolerance Configuration

```python
class VerificationTolerances(BaseModel):
    # Quantity tolerances
    quantity_tolerance_pct: Decimal = Decimal("0.02")      # 2%
    quantity_excess_tolerance_pct: Decimal = Decimal("0")  # 0% - no over-ship
    excess_tolerance_pct: Decimal = Decimal("0.05")        # 5% excess allowed
    
    # Date tolerances
    date_tolerance_days: int = 7
    inspection_max_delay_days: int = 1
    acceptance_max_delay_days: int = 2
    carrier_delivery_grace_hours: int = 48
    transit_stall_hours: int = 48
    
    # Behavioral
    allow_excess_delivery: bool = False
    require_inspection_by_category: dict[str, bool] = {
        "default": True,
        "office_supplies": False,
        "raw_materials": True,
        "regulated_goods": True,
    }
    require_signature_for_delivery: bool = True
    require_evidence_for_service: bool = True
```

---

## Verification Process

### Goods Receipt Verification Flow

```python
def verify_goods_receipt(grn: GoodsReceiptNote, po: PurchaseOrder, 
                         config: VerificationTolerances) -> VerificationResult:
    
    findings = []
    
    # 1. Header-level checks
    findings.extend(check_po_exists(po))
    findings.extend(check_supplier_match(grn, po))
    findings.extend(check_receipt_date(grn, config))
    findings.extend(check_duplicate_receipt(grn))
    
    # 2. Line-level checks
    for grn_item, po_item in match_grn_lines(grn, po):
        findings.extend(check_item_match(grn_item, po_item))
        findings.extend(check_quantity(grn_item, po_item, config))
        findings.extend(check_batch_serial(grn_item, po_item))
        
        # Inspection checks
        inspection = get_inspection(grn_item.id)
        if inspection:
            findings.extend(check_inspection_complete(inspection))
            findings.extend(check_inspection_quantities(inspection, grn_item))
        
        # Acceptance checks
        acceptance = get_acceptance(grn_item.id)
        if acceptance:
            findings.extend(check_acceptance_quantities(acceptance, grn_item))
            findings.extend(check_acceptance_decision(acceptance))
        else:
            findings.extend(check_missing_acceptance(grn_item, config))
    
    # 3. Aggregate findings
    result = VerificationResult(
        goods_receipt_id=grn.id,
        overall_status=determine_overall_status(findings),
        findings=findings,
        summary=generate_summary(findings)
    )
    
    return result
```

### Service Completion Verification Flow

```python
def verify_service_completion(work: ServiceWorkRecord, milestone: ServiceMilestone,
                              agreement: ServiceAgreement,
                              config: VerificationTolerances) -> VerificationResult:
    
    findings = []
    
    # 1. Milestone linkage
    findings.extend(check_milestone_exists(milestone, agreement))
    
    # 2. Work submission
    findings.extend(check_work_submitted(work))
    findings.extend(check_work_timeline(work, milestone, config))
    
    # 3. Deliverables
    findings.extend(check_deliverables_match(work, milestone))
    
    # 4. Completion criteria
    findings.extend(check_completion_criteria(work, milestone))
    
    # 4. Evidence
    findings.extend(check_evidence_sufficiency(work, milestone, config))
    
    # 5. Personnel
    findings.extend(check_personnel_authorized(work, agreement))
    
    # 5. Location
    findings.extend(check_location_match(work, milestone))
    
    # 6. Acceptance
    acceptance = get_service_acceptance(work.id)
    if acceptance:
        findings.extend(check_service_acceptance(acceptance, work))
    else:
        findings.extend(check_pending_acceptance(work, milestone, config))
    
    # 7. Aggregate
    return VerificationResult(...)
```

---

## Finding Generation

### Finding Structure

```python
@dataclass
class VerificationFinding:
    finding_type: str              # From rule.code
    severity: str                  # info | warning | error | critical
    title: str                     # Short title
    description: str               # Detailed description
    expected_value: str            # Expected (from PO/agreement)
    actual_value: str              # Actual (from receipt/work)
    field_references: List[str]    # ["items[0].quantity", "items[0].unit_price"]
    rule_code: str                 # e.g., "QTY-001"
    rule_metadata: Dict            # Tolerance used, calculation details
    detected_at: datetime
    source_records: List[Dict]     # Source records that triggered
```

### Example Finding

```json
{
  "finding_type": "quantity_mismatch",
  "severity": "warning",
  "title": "Line 1 Quantity Mismatch",
  "description": "GRN quantity (95) differs from PO quantity (100) by 5.0%, exceeding 2.0% tolerance",
  "expected_value": "100",
  "actual_value": "95",
  "field_references": ["items[0].quantity_received"],
  "rule_code": "QTY-001",
  "rule_metadata": {
    "po_quantity": "100",
    "grn_quantity": "95",
    "variance_pct": "0.05",
    "tolerance_pct": "0.02",
    "variance_amount": "5"
  }
}
```

---

## Overall Status Determination

```python
def determine_overall_status(findings: List[Finding]) -> str:
    if not findings:
        return "verified"
    
    has_critical = any(f.severity == "critical" for f in findings)
    has_error = any(f.severity == "error" for f in findings)
    has_warning = any(f.severity == "warning" for f in findings)
    
    if has_critical:
        return "failed"
    elif has_error:
        return "discrepancy_found"
    elif has_warning:
        return "verified_with_warnings"
    else:
        return "verified"  # info only
```

### Status Meanings

| Status | Meaning | Action Required |
|--------|---------|-----------------|
| `verified` | No findings or info only | Auto-approve |
| `verified_with_warnings` | Warnings present | Review recommended |
| `discrepancy_found` | Errors present | Review required |
| `failed` | Critical issues | Block, escalate |

---

## Auto-Resolution Engine

### Auto-Resolution Rules

```python
AUTO_RESOLUTION_CONFIG = {
    # Auto-waive info findings
    "info": "waive",
    
    # Auto-waive quantity warnings within 2x tolerance
    "QTY-001": lambda f: f.rule_metadata["variance_pct"] < 2 * config.quantity_tolerance_pct,
    "QTY-003": lambda f: f.rule_metadata["variance_pct"] < 2 * config.quantity_tolerance_pct,
    
    # Auto-waive date warnings within grace period
    "DATE-001": lambda f: f.rule_metadata["days_late"] <= config.date_tolerance_days,
    
    # Auto-waive location warnings if address normalizes
    "LOC-001": lambda f: normalize_address(f.actual_value) == normalize_address(f.expected_value),
    
    # Never auto-resolve critical
    "critical": "escalate",
    
    # Never auto-resolve errors
    "error": "manual",
    
    # Never auto-resolve: identity, evidence integrity, duplicate
    "ID-001": "manual",
    "ID-003": "manual",
    "EVID-003": "manual",
    "QTY-009": "manual",
}
```

---

## Verification Job Orchestration

### Job Types

| Type | Trigger | Scope |
|------|---------|-------|
| `goods_receipt` | GRN created/updated | Single GRN |
| `shipment` | Shipment status change | Single shipment |
| `carrier_delivery` | Delivery event received | Single delivery event |
| `service_completion` | Work submitted/accepted | Single milestone |
| `full_delivery` | Scheduled or manual | PO or batch |
| `scheduled_batch` | Cron (daily) | All open POs |

### Job Execution

```python
def run_verification_job(job: DeliveryVerificationJob) -> VerificationResult:
    job.status = "running"
    job.started_at = datetime.now(timezone.utc)
    
    try:
        if job.verification_type == "goods_receipt":
            result = verify_all_grns_for_po(job.purchase_order_id, job.config_snapshot)
        elif job.verification_type == "service_completion":
            result = verify_all_milestones_for_agreement(job.purchase_order_id, job.config_snapshot)
        elif job.verification_type == "full_delivery":
            result = verify_full_delivery_for_po(job.purchase_order_id, job.config_snapshot)
        elif job.verification_type == "scheduled_batch":
            result = verify_batch(job.config_snapshot)
        
        job.status = "completed"
        job.matches_found = result.matches_found
        job.discrepancies_found = result.discrepancies_found
        job.critical_discrepancies = result.critical_discrepancies
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
    
    job.completed_at = datetime.now(timezone.utc)
    return result
```

---

## Performance

### Optimization Strategies

1. **Incremental Verification**: Only re-verify changed entities
2. **Batch Processing**: Process multiple POs in single job
3. **Rule Compilation**: Pre-compile conditions to SQL where possible
4. **Caching**: Cache PO/GRN data during batch runs
5. **Parallel Execution**: Split by supplier or category

### Expected Performance

| Operation | Target |
|-----------|--------|
| Single GRN verification | < 100ms |
| Single service verification | < 200ms |
| Full PO verification | < 500ms |
| Batch (100 POs) | < 30s |

---

## Testing

### Rule Testing

```python
def test_qty_001_triggers_on_variance():
    po_item = create_po_item(quantity=100)
    grn_item = create_grn_item(quantity_received=95)  # 5% variance
    config = VerificationTolerances(quantity_tolerance_pct=Decimal("0.02"))
    
    findings = rule_engine.execute([QTY_001], po_item, grn_item, config)
    
    assert len(findings) == 1
    assert findings[0].rule_code == "QTY-001"
    assert findings[0].severity == "warning"

def test_qty_002_triggers_on_excess():
    po_item = create_po_item(quantity=100)
    grn_item = create_grn_item(quantity_received=110)  # 10% excess
    config = VerificationTolerances(excess_tolerance_pct=Decimal("0.05"))
    
    findings = rule_engine.execute([QTY_002], po_item, grn_item, config)
    
    assert len(findings) == 1
    assert findings[0].severity == "warning"

def test_no_finding_within_tolerance():
    po_item = create_po_item(quantity=100)
    grn_item = create_grn_item(quantity_received=99)  # 1% variance
    config = VerificationTolerances(quantity_tolerance_pct=Decimal("0.02"))
    
    findings = rule_engine.execute([QTY_001], po_item, grn_item, config)
    
    assert len(findings) == 0
```

### Property-Based Tests

```python
@given(
    ordered=positive_decimals(),
    received=positive_decimals(),
    tolerance=decimal_percentages()
)
def test_quantity_symmetry(ordered, received, tolerance):
    config = VerificationTolerances(quantity_tolerance_pct=tolerance)
    engine = VerificationEngine(config)
    
    po_item = create_po_item(quantity=ordered)
    grn_item = create_grn_item(quantity_received=received)
    
    findings = engine.verify_line(po_item, grn_item)
    
    variance = abs(received - ordered) / ordered
    if variance > tolerance:
        assert any(f.rule_code == "QTY-001" for f in findings)
    else:
        assert not any(f.rule_code == "QTY-001" for f in findings)
```

---

## Monitoring

### Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `verification.runs_total` | Counter | Total verification runs |
| `verification.findings_generated` | Counter | Findings by type/severity |
| `verification.auto_resolved` | Counter | Auto-resolved findings |
| `verification.manual_review_rate` | Gauge | % requiring review |
| `verification.duration_ms` | Histogram | Verification latency |
| `verification.discrepancy_financial_impact` | Histogram | $ impact of discrepancies |

### Alerts

- `verification.critical_findings > 0` → Page on-call
- `verification.manual_review_rate > 20%` → Investigate config
- `verification.duration_ms.p99 > 1000ms` → Performance alert

---

## Extensibility

### Custom Rules

```python
@verification_engine.register_rule
class CustomRule(VerificationRule):
    code = "CUST-001"
    name = "Custom Validation"
    category = "custom"
    severity = "warning"
    
    def condition(self, context: VerificationContext) -> Tuple[bool, Dict]:
        # Custom logic
        if context.grn_item.custom_field != context.po_item.custom_field:
            return True, {"expected": context.po_item.custom_field, "actual": context.grn_item.custom_field}
        return False, {}
```

### Rule Configuration via API

```http
POST /api/v1/delivery/config/verification-rules
{
  "code": "QTY-001",
  "enabled": true,
  "severity": "error",
  "tolerance_override_pct": "0.05"
}
```
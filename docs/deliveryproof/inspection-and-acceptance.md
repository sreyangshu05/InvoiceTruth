# Inspection & Acceptance Workflow

## Overview

Inspection and acceptance are separate, sequential workflows that transform a goods receipt into verified, accepted inventory.

**Key Principle**: Recording receipt ≠ Inspection ≠ Acceptance

Each step has distinct purpose, authorization, and audit trail.

---

## Inspection Workflow

### Purpose

Quality verification of received goods against standards, specifications, and purchase order requirements.

### Inspection Types

| Type | Code | Description | Typical Use |
|------|------|-------------|-------------|
| Standard | `standard` | Basic quantity/visual check | Most goods |
| Incoming Quality | `incoming_quality` | Detailed inspection per quality plan | Critical components, regulated goods |
| First Article | `first_article` | Complete inspection of first production run | New suppliers, new parts |
| Regulatory | `regulatory` | Compliance with regulations | Medical, aerospace, food |
| Custom | `custom` | Organization-specific | Special requirements |

### Inspection Status Flow

```
pending → in_progress → completed
           → skipped
```

### Inspection Record Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `goods_receipt_id` | UUID | Parent GRN (FK → goods_receipts) |
| `goods_receipt_item_id` | UUID | GRN line (FK → goods_receipt_items) |
| `inspection_number` | String(64) | Internal reference |
| `inspection_type` | String(32) | standard \| incoming_quality \| first_article \| regulatory \| custom |
| `inspection_status` | String(32) | pending \| in_progress \| completed \| skipped |
| `inspector_user_id` | UUID | Inspector (FK → users) |
| `inspection_date` | DateTime | When inspected |
| `inspection_location` | String(255) | Where inspected |
| `overall_condition` | String(32) | acceptable \| minor_defects \| major_defects \| damaged \| destroyed |
| `quantity_inspected` | Numeric(18,6) | Inspected quantity |
| `quantity_accepted` | Numeric(18,6) | Accepted after inspection |
| `quantity_rejected` | Numeric(18,6) | Rejected |
| `quantity_quarantined` | Numeric(18,6) | Quarantined for further review |
| `defect_descriptions` | JSONB | Array of defect records |
| `acceptance_criteria_ref` | String(128) | Quality standard reference |
| `passed_acceptance_criteria` | Boolean | Pass/fail |
| `inspection_photos` | JSONB | Photo references |
| `inspection_documents` | JSONB | Certificate/report references |

### Defect Record Structure

```json
[
  {
    "code": "DEF-001",
    "description": "Surface scratch on housing",
    "severity": "minor",
    "quantity": 5,
    "location": "front panel",
    "disposition": "accept_with_waiver"
  },
  {
    "code": "DEF-002",
    "description": "Thread damage on mounting hole",
    "severity": "major",
    "quantity": 2,
    "location": "base plate",
    "disposition": "reject"
  }
]
```

### Severity Levels

| Level | Code | Description | Typical Action |
|-------|------|-------------|----------------|
| Critical | `critical` | Safety/regulatory violation | Immediate reject, escalate |
| Major | `major` | Function/performance impact | Reject or rework |
| Minor | `minor` | Cosmetic, non-functional | Accept with waiver or reject |
| Cosmetic | `cosmetic` | Appearance only | Accept with waiver |

### Disposition Options

| Disposition | Description |
|-------------|-------------|
| `accept` | Accept as-is |
| `accept_with_waiver` | Accept with documented waiver |
| `rework` | Return for rework |
| `reject` | Reject and return |
| `quarantine` | Hold for further analysis |

---

## Acceptance Workflow

### Purpose

Formal authorization decision by an authorized reviewer — separate from inspection.

**Inspector inspects → Reviewer accepts/rejects**

### Acceptance Decisions

| Decision | Code | Description | Financial Impact |
|----------|------|-------------|------------------|
| Accepted | `accepted` | Full acceptance | Pay in full |
| Rejected | `rejected` | Full rejection | Return, no payment |
| Conditional | `conditional` | Accept with conditions | Partial payment, holdback |
| On Hold | `on_hold` | Deferred decision | Payment hold |

### Acceptance Types

| Type | Code | Description |
|------|------|-------------|
| Full Acceptance | `full_acceptance` | All items on GRN accepted |
| Partial Acceptance | `partial_acceptance` | Some items accepted, some rejected |
| Conditional Acceptance | `conditional_acceptance` | Accepted with conditions |
| Rejection | `rejection` | All items rejected |
| Return to Supplier | `return_to_supplier` | Rejected with RMA |

### Acceptance Record Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `goods_receipt_id` | UUID | Parent GRN (FK → goods_receipts) |
| `goods_receipt_item_id` | UUID | NULL = entire GRN decision |
| `acceptance_type` | String(32) | full_acceptance \| partial_acceptance \| conditional_acceptance \| rejection \| return_to_supplier |
| `decision` | String(32) | accepted \| rejected \| conditional \| on_hold |
| `quantity_accepted` | Numeric(18,6) | Accepted quantity |
| `quantity_rejected` | Numeric(18,6) | Rejected quantity |
| `reviewer_user_id` | UUID | Authorized reviewer (FK → users) |
| `reviewed_at` | DateTime | Decision timestamp |
| `review_notes` | Text | Reviewer justification |
| `conditions` | JSONB | Conditions for conditional acceptance |
| `based_on_inspection_ids` | JSONB | Inspection records this decision is based on |
| `requires_return_authorization` | Boolean | RMA required |
| `return_authorization_number` | String(64) | RMA number |

### Conditions Structure (for conditional acceptance)

```json
[
  {
    "condition": "Supplier provides Certificate of Conformance",
    "due_date": "2026-02-15",
    "verification_method": "document_review",
    "status": "pending"
  },
  {
    "condition": "Rework completed and re-inspected",
    "due_date": "2026-02-20",
    "verification_method": "reinspection",
    "status": "pending"
  }
]
```

---

## Authorization Matrix

### Inspection Authorization

| Capability | Role | Can Inspect |
|------------|------|-------------|
| `delivery.inspection.perform` | Quality Inspector | All inspection types |
| `delivery.inspection.perform` | Warehouse Manager | Standard, Incoming Quality |
| `delivery.inspection.perform` | Procurement Officer | Standard only |

### Acceptance Authorization

| Capability | Role | Can Decide |
|------------|------|------------|
| `delivery.acceptance.decide` | Procurement Manager | All acceptance types |
| `delivery.acceptance.decide` | Quality Manager | All acceptance types |
| `delivery.acceptance.decide` | Finance Director | Conditional, Rejection (financial impact) |

### Delegation Rules

- Inspector cannot accept their own inspection
- Creator of GRN cannot accept that GRN
- Minimum one level of separation required

---

## Inspection Configuration

### Per-Category Requirements

```python
INSPECTION_REQUIREMENTS = {
    "default": True,
    "office_supplies": False,
    "raw_materials": True,
    "regulated_goods": True,
    "critical_components": True,
    "consumables": False,
    "capital_equipment": True,
}

INSPECTION_TYPE_BY_CATEGORY = {
    "default": "standard",
    "raw_materials": "incoming_quality",
    "regulated_goods": "regulatory",
    "critical_components": "first_article",
    "capital_equipment": "incoming_quality",
}
```

### Acceptance Criteria References

```python
ACCEPTANCE_CRITERIA = {
    "ISO_9001": "ISO 9001:2015 Quality Management",
    "ISO_13485": "ISO 13485 Medical Devices",
    "AS9100": "AS9100 Aerospace",
    "IATF_16949": "IATF 16949 Automotive",
    "CUSTOM_QA_PLAN": "Organization QA Plan v3.2",
}
```

---

## Quantity Reconciliation

### Inspection Quantities

```python
# Must balance:
quantity_inspected = quantity_accepted + quantity_rejected + quantity_quarantined

# Per item, per inspection record
```

### Acceptance Quantities

```python
# Per item:
quantity_accepted + quantity_rejected <= quantity_received  # (from GRN)

# Across multiple acceptances:
SUM(acceptances.quantity_accepted) <= goods_receipt_item.quantity_received
SUM(acceptances.quantity_rejected) <= goods_receipt_item.quantity_received
```

---

## Workflow Scenarios

### Scenario 1: Standard Acceptance

```
1. GRN created (status: partial)
2. Inspection created (status: pending)
3. Inspector starts inspection (status: in_progress)
4. Inspector completes inspection:
   - overall_condition: "acceptable"
   - quantity_accepted = quantity_inspected
   - passed_acceptance_criteria: true
   (status: completed)
5. Reviewer accepts (decision: accepted, acceptance_type: full_acceptance)
6. GRN status updated to complete
```

### Scenario 2: Partial Rejection

```
1-4. Same as above
4. Inspector finds defects:
   - overall_condition: "minor_defects"
   - quantity_accepted: 95
   - quantity_rejected: 5
   - defect_descriptions: [...]
   (status: completed)
5. Reviewer partial accepts:
   - acceptance_type: partial_acceptance
   - quantity_accepted: 95
   - quantity_rejected: 5
   - requires_return_authorization: true
   - return_authorization_number: "RMA-2026-001"
```

### Scenario 3: Conditional Acceptance

```
1-4. Same as above
4. Inspector finds minor issues:
   - overall_condition: "minor_defects"
   - passed_acceptance_criteria: false
5. Reviewer conditional accepts:
   - acceptance_type: conditional_acceptance
   - decision: conditional
   - conditions: [
       {"condition": "Supplier provides CoC", "due_date": "2026-02-15", ...},
       {"condition": "Replace damaged units", "due_date": "2026-02-20", ...}
     ]
```

### Scenario 4: Rejection with RMA

```
1-4. Same
4. Inspector finds major defects:
   - overall_condition: "major_defects"
   - quantity_accepted: 0
   - quantity_rejected: 100
5. Reviewer rejects:
   - acceptance_type: return_to_supplier
   - decision: rejected
   - requires_return_authorization: true
   - return_authorization_number: "RMA-2026-001"
```

### Scenario 5: Inspection Skipped

```
1. GRN created
2. Inspection created (status: skipped)
3. Reason: "Category office_supplies - inspection not required"
4. Reviewer accepts directly (no inspection required)
```

---

## Evidence Integration

### Inspection Evidence

- `inspection_photos`: Photos of defects, overall condition
- `inspection_documents`: Certificates of conformance, test reports
- Linked via `EvidenceMapping` to `InspectionRecord`

### Acceptance Evidence

- `based_on_inspection_ids`: References to inspection records
- Reviewer notes as evidence of decision rationale
- Linked via `EvidenceMapping` to `AcceptanceRecord`

### DocumentHub Integration

- Inspection certificates stored as `Document`
- TruthOCR extracts data from certificates
- Mapped via `EvidenceMapping` to inspection/acceptance records

---

## API Contracts

### Create Inspection

```http
POST /api/v1/delivery/grns/{grn_id}/inspections
Content-Type: application/json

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
POST /api/v1/delivery/grns/{grn_id}/accept
Content-Type: application/json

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

### Get Inspection History

```http
GET /api/v1/delivery/grns/{grn_id}/inspections
```

### Get Acceptance History

```http
GET /api/v1/delivery/grns/{grn_id}/acceptances
```

---

## UI Workspace: Inspection & Acceptance

### Inspection Dashboard
- Pending inspections (filter by type, inspector, date)
- In-progress inspections
- Completed inspections requiring acceptance
- Defect trends (pareto by code, category)

### Inspection Detail
- Header: Inspection #, Type, Status, Inspector, Date, GRN Link
- Sections:
  - **Quantities**: Inspected, Accepted, Rejected, Quarantined
  - **Condition**: Overall, Pass/Fail criteria
  - **Defects**: Table with code, description, severity, quantity, disposition
  - **Evidence**: Photos, documents, criteria reference
  - **Acceptance**: Linked acceptance decision

### Acceptance Dashboard
- Pending acceptances (by reviewer, by GRN)
- Conditional acceptances with due dates
- RMA tracking
- Acceptance rate metrics

### Mobile Inspection App
- Offline-capable inspection entry
- Photo capture with annotation
- Voice notes
- Barcode/QR scanning for serial numbers
- Sync when online

---

## Reporting & Metrics

### Key Metrics

| Metric | Formula | Target |
|--------|---------|--------|
| First Pass Yield | accepted / inspected | > 95% |
| Rejection Rate | rejected / received | < 2% |
| Conditional Rate | conditional / total | < 5% |
| Inspection Cycle Time | acceptance_date - receipt_date | < 48 hrs |
| Defect Rate by Supplier | defects / receipts | Trend down |

### Reports

- **Inspection Summary**: By type, category, inspector, period
- **Defect Pareto**: Top defect codes by quantity/impact
- **Supplier Quality**: Rejection rates, defect trends per supplier
- **Acceptance Aging**: Pending acceptances by age
- **RMA Tracking**: Open/closed RMAs, cycle time

---

## Testing Scenarios

1. **Standard inspection → full acceptance**
2. **Inspection finds minor defects → partial acceptance**
3. **Inspection finds major defects → conditional acceptance**
4. **Inspection finds critical defects → rejection with RMA**
5. **Inspection skipped (category config) → direct acceptance**
6. **Multiple inspections per GRN item (re-inspection)**
7. **Conditional acceptance → condition fulfilled → final acceptance**
8. **Conditional acceptance → condition failed → rejection**
9. **Inspector cannot accept own inspection**
10. **Unauthorized user cannot record acceptance**
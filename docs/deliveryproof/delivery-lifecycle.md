# DeliveryProof Lifecycle Engine

## Overview

This document describes the lifecycle state machines for DeliveryProof entities. The engine enforces valid state transitions, separates external carrier claims from internal decisions, and maintains complete audit trails.

---

## Core Principle

**Carrier delivery claims ≠ Buyer receipt ≠ Buyer acceptance**

Every workflow distinguishes:
1. What the carrier reports (external)
2. What the buyer records as received (internal observation)
3. What the buyer inspects and accepts (internal decision)

---

## Shipment Lifecycle

### States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `planned` | Shipment record created, not yet dispatched | `dispatched`, `cancelled` |
| `dispatched` | Goods handed to carrier | `in_transit`, `cancelled` |
| `in_transit` | Carrier has possession, moving | `delivery_attempted`, `delivered_carrier`, `exception`, `returned` |
| `delivery_attempted` | Carrier attempted delivery | `in_transit`, `delivered_carrier`, `exception`, `returned` |
| `delivered_carrier` | Carrier reports delivery | `exception`, `cancelled` |
| `exception` | Delivery exception (damage, loss, delay) | `in_transit`, `delivered_carrier`, `cancelled` |
| `cancelled` | Shipment cancelled | (terminal) |

### Transitions

```python
SHIPMENT_TRANSITIONS = {
    "planned": ["dispatched", "cancelled"],
    "dispatched": ["in_transit", "cancelled"],
    "in_transit": ["delivery_attempted", "delivered_carrier", "exception", "returned", "cancelled"],
    "delivery_attempted": ["in_transit", "delivered_carrier", "exception", "returned", "cancelled"],
    "delivered_carrier": ["exception", "cancelled"],
    "exception": ["in_transit", "delivered_carrier", "cancelled"],
    "returned": ["cancelled"],
    "cancelled": [],  # Terminal
}
```

### Business Rules

1. **Dispatch requires PO reference**: Cannot dispatch without valid `purchase_order_id`
2. **Carrier assignment**: `carrier_entity_id` required for `dispatched` state
3. **Tracking**: `tracking_number` recommended for `dispatched`+
4. **Quantity consistency**: `total_shipped_quantity` must equal sum of `shipment_items.quantity_shipped`
5. **Cancellation**: Only allowed before `delivered_carrier`; requires `supplier_notes` explaining reason

---

## Carrier Delivery Event Lifecycle

### Event Types (Not States)

These are discrete events reported by carriers — NOT a state machine:

| Event Type | Description | Reliability |
|------------|-------------|-------------|
| `delivered` | Carrier reports successful delivery | high |
| `delivery_attempted` | Attempt made, no one available | high |
| `refused` | Recipient refused delivery | high |
| `returned` | Returned to sender | high |
| `partial_delivery` | Partial quantity delivered | medium |
| `exception` | Damage, loss, delay, customs hold | medium |

### Event Reliability

Each event source has a reliability assessment:

```python
EVENT_SOURCE_RELIABILITY = {
    "carrier_api": "high",       # Direct API integration (FedEx, UPS, DHL)
    "carrier_portal": "high",    # Manual entry from carrier portal
    "edi": "high",               # EDI 214/315 messages
    "email_parse": "medium",     # Parsed from carrier emails
    "manual_entry": "low",       # Human data entry
}
```

### Event Correlation

Events are correlated to shipments and POs:
- `shipment_id` if known
- `purchase_order_id` fallback
- `matched_goods_receipt_id` when buyer receipt recorded

---

## Goods Receipt Lifecycle (Enhanced)

### States (Extended from PurchaseVerify)

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `draft` | GRN created, not yet recorded | `partial`, `complete`, `cancelled` |
| `partial` | Some items received | `partial`, `complete`, `cancelled` |
| `complete` | All expected items received | `disputed`, `cancelled` |
| `disputed` | Discrepancy found | `partial`, `complete`, `cancelled` |
| `cancelled` | GRN cancelled | (terminal) |

### Transitions

```python
GRN_TRANSITIONS = {
    "draft": ["partial", "complete", "cancelled"],
    "partial": ["partial", "complete", "cancelled"],
    "complete": ["disputed", "cancelled"],
    "disputed": ["partial", "complete", "cancelled"],
    "cancelled": [],
}
```

### Business Rules

1. **Receipt ≠ Acceptance**: Recording receipt does not imply acceptance
2. **Partial receipts allowed**: Multiple GRNs per PO supported
3. **Quantity validation**: Received quantities cannot exceed shipped quantities (unless excess delivery documented)
4. **Inspection linkage**: Each GRN item can have 0..N inspection records
5. **Acceptance linkage**: Each GRN/item can have 0..1 acceptance records

---

## Inspection Lifecycle

### States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `pending` | Inspection scheduled, not started | `in_progress`, `skipped` |
| `in_progress` | Inspection underway | `completed`, `skipped` |
| `completed` | Inspection done, results recorded | (terminal) |
| `skipped` | Inspection waived | (terminal) |

### Transitions

```python
INSPECTION_TRANSITIONS = {
    "pending": ["in_progress", "skipped"],
    "in_progress": ["completed", "skipped"],
    "completed": [],
    "skipped": [],
}
```

### Business Rules

1. **Inspection optional by category**: Configured per `service_category` / product category
2. **Inspector authorization**: Only users with `delivery.inspection.perform` capability
3. **Quantity consistency**: `accepted + rejected + quarantined <= inspected`
4. **Photo/document evidence**: Optional but recommended for rejected/quarantined items
5. **Defect tracking**: Each defect has code, description, severity, affected quantity

---

## Acceptance Decision Lifecycle

### Decisions (Not States)

These are final decisions — not a state machine with transitions:

| Decision | Description | Requires |
|----------|-------------|----------|
| `accepted` | Full acceptance | Authorized reviewer |
| `rejected` | Full rejection | Authorized reviewer |
| `conditional` | Acceptance with conditions | Authorized reviewer |
| `on_hold` | Deferred decision | Authorized reviewer |

### Acceptance Types

| Type | Description |
|------|-------------|
| `full_acceptance` | All items accepted |
| `partial_acceptance` | Some items accepted, some rejected |
| `conditional_acceptance` | Accepted with conditions |
| `rejection` | All items rejected |
| `return_to_supplier` | Rejected with RMA |

### Business Rules

1. **Authorization required**: Only users with `delivery.acceptance.decide` capability
2. **Based on inspection**: Acceptance should reference `inspection_record_ids`
3. **Quantity consistency**: `accepted + rejected <= received` (per item)
4. **RMA for returns**: `return_to_supplier` requires `return_authorization_number`
5. **Irreversible**: Decisions are final — new decision creates new record

---

## Service Completion Lifecycle

### ServiceAgreement States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `draft` | Agreement drafted | `active`, `cancelled` |
| `active` | Agreement in effect | `suspended`, `completed`, `terminated`, `expired` |
| `suspended` | Temporarily paused | `active`, `terminated`, `expired` |
| `completed` | All milestones accepted | `terminated`, `expired` |
| `terminated` | Ended early | (terminal) |
| `expired` | End date passed | (terminal) |

### ServiceMilestone States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `pending` | Not yet started | `in_progress`, `cancelled` |
| `in_progress` | Work underway | `submitted`, `on_hold`, `cancelled` |
| `submitted` | Provider claims completion | `under_review`, `additional_info_requested`, `accepted`, `rejected` |
| `under_review` | Under reviewer evaluation | `accepted`, `rejected`, `revision_required` |
| `additional_info_requested` | More evidence needed | `submitted`, `rejected` |
| `accepted` | Milestone completed | (terminal for this milestone) |
| `rejected` | Not accepted | `in_progress`, `cancelled` |
| `on_hold` | Paused | `in_progress`, `cancelled` |
| `cancelled` | Cancelled | (terminal) |

### ServiceWorkRecord States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `draft` | Provider preparing submission | `submitted` |
| `submitted` | Provider submitted claim | `under_review`, `additional_info_requested`, `accepted`, `rejected` |
| `under_review` | Under reviewer evaluation | `accepted`, `rejected`, `additional_info_requested` |
| `additional_info_requested` | More info needed | `submitted`, `rejected` |
| `accepted` | Work accepted | (terminal) |
| `rejected` | Work rejected | `draft` (new submission) |

### ServiceAcceptance Decisions

| Decision | Description |
|----------|-------------|
| `accepted` | Full acceptance |
| `rejected` | Full rejection |
| `conditional` | Accepted with conditions |
| `revision_required` | Revisions needed before acceptance |

### Business Rules

1. **Provider claim ≠ Verification**: `ServiceWorkRecord` is a claim, not proof
2. **Independent acceptance**: `ServiceAcceptance` is separate record by authorized reviewer
3. **Milestone-level**: Each milestone independently accepted
4. **Recurring services**: Each period is a separate milestone with `period_sequence`
5. **Auto-accept timeout**: Configurable `auto_accept_after_days` per agreement/milestone

---

## Delivery Evidence Lifecycle

### States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `extracted` | OCR extraction complete | `classified`, `rejected` |
| `classified` | Evidence type identified | `mapped`, `disputed`, `rejected` |
| `mapped` | Linked to delivery records | `verified`, `disputed`, `rejected` |
| `verified` | Mapping confirmed | (terminal) |
| `disputed` | Mapping contested | `mapped`, `rejected` |
| `rejected` | Evidence invalid | (terminal) |

### Transitions

```python
EVIDENCE_TRANSITIONS = {
    "extracted": ["classified", "rejected"],
    "classified": ["mapped", "disputed", "rejected"],
    "mapped": ["verified", "disputed", "rejected"],
    "verified": [],
    "disputed": ["mapped", "rejected"],
    "rejected": [],
}
```

### Business Rules

1. **Provenance preserved**: Full chain DocumentHub → TruthOCR → Evidence → Mapping
2. **Checksums**: Document and evidence checksums stored
3. **Authenticity indicators**: Stored but clearly labeled as indicators, NOT proof
4. **Human review required**: For `disputed` and low-confidence mappings

---

## Timeline Event Reliability

### Source Reliability Assessment

| Source Type | Default Reliability | Factors |
|-------------|---------------------|---------|
| `internal_grn` | high | Internal recording, authorized user |
| `inspection` | high | Authorized inspector, documented |
| `acceptance` | high | Authorized reviewer, decision recorded |
| `service_acceptance` | high | Authorized reviewer |
| `shipment_event` | varies | Carrier API = high, email parse = medium, manual = low |
| `delivery_event` | varies | Carrier API = high, manual = low |
| `service_work_record` | low | Provider claim, unverified |
| `manual_entry` | low | Human entry, no system verification |

### Confidence Calculation

```python
def calculate_event_confidence(source_type: str, source_system: str, factors: dict) -> float:
    base = {"high": 0.9, "medium": 0.6, "low": 0.3}[get_default_reliability(source_type, source_system)]
    
    # Adjust based on factors
    if factors.get("digital_signature"):
        base += 0.05
    if factors.get("gps_verified"):
        base += 0.05
    if factors.get("known_template"):
        base += 0.03
    if factors.get("historical_accuracy"):
        base += factors["historical_accuracy"] * 0.1
    
    return min(1.0, max(0.0, base))
```

---

## Verification Job Lifecycle

### States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `queued` | Scheduled or triggered | `running`, `failed` |
| `running` | Verification in progress | `completed`, `failed`, `partial` |
| `completed` | All checks done | (terminal) |
| `failed` | Job failed | (terminal) |
| `partial` | Some checks failed | `completed`, `failed` |

### Transitions

```python
VERIFICATION_TRANSITIONS = {
    "queued": ["running", "failed"],
    "running": ["completed", "failed", "partial"],
    "partial": ["completed", "failed"],
    "completed": [],
    "failed": [],
}
```

---

## Discrepancy Lifecycle

### States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `open` | Newly detected | `acknowledged`, `investigating`, `waived`, `escalated`, `false_positive` |
| `acknowledged` | Acknowledged by team | `investigating`, `waived`, `escalated`, `false_positive` |
| `investigating` | Under investigation | `resolved`, `waived`, `escalated`, `false_positive` |
| `resolved` | Resolution implemented | (terminal) |
| `waived` | Accepted without correction | (terminal) |
| `escalated` | Escalated to management | `resolved`, `waived` |
| `false_positive` | Not a real discrepancy | (terminal) |

### Transitions

```python
DISCREPANCY_TRANSITIONS = {
    "open": ["acknowledged", "investigating", "waived", "escalated", "false_positive"],
    "acknowledged": ["investigating", "waived", "escalated", "false_positive"],
    "investigating": ["resolved", "waived", "escalated", "false_positive"],
    "resolved": [],
    "waived": [],
    "escalated": ["resolved", "waived"],
    "false_positive": [],
}
```

---

## Match Result Lifecycle

### States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `proposed` | System suggested match | `confirmed`, `rejected`, `superseded` |
| `confirmed` | Human confirmed | `superseded` |
| `rejected` | Human rejected | (terminal) |
| `superseded` | Replaced by better match | (terminal) |

---

## Fulfilment Status Derivation

The `fulfilment_status` in `fulfilment_reconciliation` is **derived**, not a state machine:

```python
def derive_fulfilment_status(row) -> str:
    ordered = row.quantity_ordered
    shipped = row.quantity_shipped
    received = row.quantity_received
    accepted = row.quantity_accepted
    
    if accepted >= ordered:
        return "fully_accepted"
    elif received >= ordered:
        return "received"
    elif received > 0:
        return "partially_received"
    elif shipped >= ordered:
        return "shipped"
    elif shipped > 0:
        return "partially_shipped"
    elif accepted > 0:
        return "partially_accepted"
    elif received > ordered:
        return "over_delivered"
    else:
        return "pending"
```

---

## Implementation: State Machine Engine

```python
class DeliveryStateMachine:
    """Validates and executes state transitions for delivery entities."""
    
    TRANSITIONS = {
        "shipment": SHIPMENT_TRANSITIONS,
        "grn": GRN_TRANSITIONS,
        "inspection": INSPECTION_TRANSITIONS,
        "service_agreement": SERVICE_AGREEMENT_TRANSITIONS,
        "service_milestone": SERVICE_MILESTONE_TRANSITIONS,
        "service_work": SERVICE_WORK_TRANSITIONS,
        "evidence": EVIDENCE_TRANSITIONS,
        "verification": VERIFICATION_TRANSITIONS,
        "discrepancy": DISCREPANCY_TRANSITIONS,
        "match": MATCH_TRANSITIONS,
    }
    
    @classmethod
    def can_transition(cls, entity_type: str, from_status: str, to_status: str) -> bool:
        """Check if transition is valid."""
        valid_next = cls.TRANSITIONS.get(entity_type, {}).get(from_status, [])
        return to_status in valid_next
    
    @classmethod
    def transition(cls, entity, to_status: str, user_id: uuid.UUID, reason: str = None) -> bool:
        """Execute transition with validation and audit."""
        from_status = entity.status
        entity_type = cls._get_entity_type(entity)
        
        if not cls.can_transition(entity_type, from_status, to_status):
            raise InvalidTransitionError(
                f"Cannot transition {entity_type} from {from_status} to {to_status}"
            )
        
        # Execute transition
        entity.status = to_status
        entity.updated_at = datetime.now(timezone.utc)
        
        # Record status history
        history = DeliveryStatusHistory(
            organization_id=entity.organization_id,
            entity_type=entity_type,
            entity_id=entity.id,
            from_status=from_status,
            to_status=to_status,
            transition_reason=reason,
            transitioned_by_user_id=user_id,
            transitioned_at=datetime.now(timezone.utc),
        )
        
        # Record audit event
        audit = DeliveryAuditEvent(
            event_type=f"{entity_type}_status_changed",
            actor_user_id=user_id,
            organization_id=entity.organization_id,
            entity_type=entity_type,
            entity_id=entity.id,
            previous_values={"status": from_status},
            new_values={"status": to_status, "reason": reason},
            outcome="success",
        )
        
        return True
    
    @classmethod
    def _get_entity_type(cls, entity) -> str:
        type_map = {
            Shipment: "shipment",
            GoodsReceipt: "grn",
            InspectionRecord: "inspection",
            ServiceAgreement: "service_agreement",
            ServiceMilestone: "service_milestone",
            ServiceWorkRecord: "service_work",
            DeliveryEvidence: "evidence",
            DeliveryVerificationJob: "verification",
            DeliveryDiscrepancy: "discrepancy",
            DeliveryMatchResult: "match",
        }
        return type_map.get(type(entity), "unknown")
```

---

## Validation Rules

### Shipment Validation
- `planned → dispatched`: Requires `carrier_entity_id`, `dispatch_date`
- `dispatched → in_transit`: Requires `tracking_number` or carrier API confirmation
- Any → `cancelled`: Requires `supplier_notes` explaining reason

### GRN Validation
- `draft → partial/complete`: Requires `received_by_user_id`, `gr_date`, at least one item
- `partial → complete`: All PO items must have receipt records (or cancelled)
- Any → `disputed`: Requires linked `DeliveryDiscrepancy`

### Inspection Validation
- `pending → in_progress`: Requires `inspector_user_id`, `inspection_date`
- `in_progress → completed`: Requires `overall_condition`, quantities sum correctly

### Acceptance Validation
- Any decision: Requires `reviewer_user_id` with `delivery.acceptance.decide` capability
- `rejection`: Requires `review_notes`
- `return_to_supplier`: Requires `return_authorization_number`

### Service Work Validation
- `draft → submitted`: Requires `work_description`, `service_provider_entity_id`
- `submitted → under_review`: Automatic on reviewer assignment
- `under_review → accepted`: Requires `reviewer_user_id` with `delivery.service.accept` capability

---

## Audit Requirements

Every state transition MUST create:
1. `DeliveryStatusHistory` record with from/to status, reason, actor, timestamp
2. `DeliveryAuditEvent` with event_type, actor, entity, previous/new values, outcome

No state change is valid without both records.
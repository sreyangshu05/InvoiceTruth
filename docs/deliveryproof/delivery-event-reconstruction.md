# Delivery Event & Timeline Reconstruction

## Overview

Delivery event reconstruction builds a unified timeline from multiple heterogeneous sources (carrier tracking, carrier delivery claims, internal receipt, inspection, acceptance, service work). Each event preserves its source, timestamp, timezone, and reliability metadata.

**Key Principle**: Timestamps from different systems are NOT directly comparable without timezone normalization. Source reliability must be explicitly tracked.

---

## Timeline Event Entity

### Core Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `shipment_id` | UUID | Shipment (FK → shipments) |
| `event_category` | String(64) | dispatch \| transit \| carrier_delivery \| receipt \| inspection \| acceptance \| service_start \| service_milestone \| service_acceptance |
| `event_type` | String(64) | Specific type within category |
| `event_timestamp` | DateTime | When occurred (normalized to UTC) |
| `event_timezone` | String(64) | IANA timezone of original timestamp |
| `source_type` | String(64) | shipment_event \| delivery_event \| goods_receipt \| inspection_record \| acceptance_record \| service_work_record \| service_acceptance \| manual_entry |
| `source_entity_id` | UUID | ID of source record |
| `source_reliability` | String(16) | high \| medium \| low |
| `description` | Text | Human-readable description |
| `location` | String(255) | Location name |
| `actor` | String(255) | Who performed/reported |
| `actor_role` | String(64) | Actor role |
| `confidence` | Numeric(3,2) | 0.0-1.0 accuracy confidence |
| `event_metadata` | JSONB | Additional metadata |

### Event Categories & Types

| Category | Types |
|----------|-------|
| `dispatch` | `planned`, `dispatched`, `cancelled` |
| `transit` | `picked_up`, `departed_facility`, `arrived_facility`, `out_for_delivery`, `delayed` |
| `carrier_delivery` | `delivered`, `delivery_attempted`, `refused`, `returned`, `partial_delivery`, `exception` |
| `receipt` | `partial_receipt`, `complete_receipt`, `grn_cancelled` |
| `inspection` | `inspection_started`, `inspection_completed`, `inspection_skipped` |
| `acceptance` | `accepted`, `rejected`, `conditional_acceptance`, `on_hold` |
| `service_start` | `work_started`, `work_paused`, `work_resumed` |
| `service_milestone` | `milestone_submitted`, `milestone_accepted`, `milestone_rejected`, `milestone_revision_required` |
| `service_acceptance` | `service_accepted`, `service_rejected`, `service_conditional`, `service_revision_required` |

---

## Source Reliability Model

### Reliability Assessment

| Source Type | Default Reliability | Factors |
|-------------|---------------------|---------|
| `internal_grn` | high | Authorized internal user, documented process |
| `inspection` | high | Authorized inspector, documented results |
| `acceptance` | high | Authorized reviewer, formal decision |
| `service_acceptance` | high | Authorized reviewer, formal decision |
| `shipment_event` | varies | carrier_api=high, edi=high, carrier_portal=high, email_parse=medium, manual_entry=low |
| `delivery_event` | varies | carrier_api=high, carrier_portal=high, edi=high, email_parse=medium, manual_entry=low |
| `service_work_record` | low | Provider claim, unverified |
| `manual_entry` | low | Human entry, no system verification |

### Reliability Factors

```python
RELIABILITY_FACTORS = {
    "digital_signature": {"boost": 0.1, "description": "Cryptographically verified"},
    "gps_verified": {"boost": 0.05, "description": "GPS coordinates verified"},
    "known_template": {"boost": 0.03, "description": "Known document template"},
    "historical_accuracy": {"boost": "variable", "description": "Source's historical accuracy 0.0-1.0"},
    "cross_referenced": {"boost": 0.05, "description": "Corroborated by another source"},
    "manual_override": {"boost": -0.2, "description": "Manually entered, no system verification"},
}
```

### Reliability Calculation

```python
def calculate_event_confidence(source_type: str, source_system: str, factors: dict, cross_refs: int) -> float:
    # Base reliability
    base = get_default_reliability(source_type, source_system)
    
    # Apply factors
    for factor, value in factors.items():
        if factor in RELIABILITY_FACTORS:
            boost = RELIABILITY_FACTORS[factor].get("boost", 0)
            if isinstance(boost, str) and boost == "variable":
                boost = value * 0.1  # historical_accuracy * 0.1
            base += boost
    
    # Cross-reference boost
    base += min(cross_refs * 0.05, 0.15)
    
    return max(0.0, min(1.0, base))
```

---

## Timeline Reconstruction Engine

### Reconstruction Process

```python
class TimelineReconstructor:
    def reconstruct_timeline(self, purchase_order_id: UUID, organization_id: UUID) -> List[DeliveryTimelineEvent]:
        events = []
        
        # 1. Collect events from all sources
        events.extend(self._collect_shipment_events(purchase_order_id, organization_id))
        events.extend(self._collect_delivery_events(purchase_order_id, organization_id))
        events.extend(self._collect_receipt_events(purchase_order_id, organization_id))
        events.extend(self._collect_inspection_events(purchase_order_id, organization_id))
        events.extend(self._collect_acceptance_events(purchase_order_id, organization_id))
        events.extend(self._collect_service_events(purchase_order_id, organization_id))
        
        # 2. Normalize timestamps to UTC
        for event in events:
            event.event_timestamp = self._normalize_to_utc(event.event_timestamp, event.event_timezone)
        
        # 3. Assess reliability
        for event in events:
            event.source_reliability = self._assess_reliability(event.source_type, event.source_system)
            event.confidence = calculate_event_confidence(
                event.source_type, event.source_system, 
                event.reliability_factors, event.cross_reference_count
            )
        
        # 4. Sort chronologically
        events.sort(key=lambda e: e.event_timestamp)
        
        # 5. Detect gaps and conflicts
        self._detect_gaps(events)
        self._detect_conflicts(events)
        
        # 6. Persist timeline events
        return self._persist_timeline(events, purchase_order_id, organization_id)
    
    def _collect_shipment_events(self, po_id: UUID, org_id: UUID) -> List[DeliveryTimelineEvent]:
        events = []
        shipments = get_shipments_by_po(po_id)
        for shipment in shipments:
            # Shipment status changes
            events.append(DeliveryTimelineEvent(
                purchase_order_id=po_id,
                shipment_id=shipment.id,
                event_category="dispatch",
                event_type=shipment.status,
                event_timestamp=shipment.dispatch_date if shipment.status == "dispatched" else shipment.updated_at,
                event_timezone="UTC",
                source_type="shipment_event",
                source_entity_id=shipment.id,
                description=f"Shipment {shipment.shipment_number} {shipment.status}",
                actor="System",
                actor_role="system",
            ))
            
            # Carrier tracking events
            for se in get_shipment_events(shipment.id):
                events.append(DeliveryTimelineEvent(
                    purchase_order_id=po_id,
                    shipment_id=shipment.id,
                    event_category="transit",
                    event_type=se.event_type,
                    event_timestamp=se.event_timestamp,
                    event_timezone=se.event_timestamp_timezone or "UTC",
                    source_type="shipment_event",
                    source_entity_id=se.id,
                    description=f"Carrier: {se.event_type} at {se.location}",
                    location=se.location,
                    actor=se.source_system,
                    actor_role="carrier",
                    source_reliability=se.confidence,
                ))
        return events
    
    def _collect_delivery_events(self, po_id: UUID, org_id: UUID) -> List[DeliveryTimelineEvent]:
        events = []
        for de in get_delivery_events_by_po(po_id):
            events.append(DeliveryTimelineEvent(
                purchase_order_id=po_id,
                shipment_id=de.shipment_id,
                event_category="carrier_delivery",
                event_type=de.event_type,
                event_timestamp=de.reported_delivery_timestamp,
                event_timezone=de.reported_delivery_timezone or "UTC",
                source_type="delivery_event",
                source_entity_id=de.id,
                description=f"Carrier reports: {de.event_type} at {de.delivery_location}",
                location=de.delivery_location,
                actor=de.recipient_name or "Unknown",
                actor_role=de.recipient_role or "unknown",
                source_reliability=de.confidence,
                event_metadata={
                    "signature_present": de.signature_present,
                    "gps_coordinates": de.gps_coordinates,
                    "source_system": de.source_system,
                },
            ))
        return events
    
    def _collect_receipt_events(self, po_id: UUID, org_id: UUID) -> List[DeliveryTimelineEvent]:
        events = []
        for grn in get_grns_by_po(po_id):
            events.append(DeliveryTimelineEvent(
                purchase_order_id=po_id,
                event_category="receipt",
                event_type="partial_receipt" if grn.status == "partial" else "complete_receipt",
                event_timestamp=grn.gr_date,
                event_timezone="UTC",
                source_type="goods_receipt",
                source_entity_id=grn.id,
                description=f"GRN {grn.gr_number}: {grn.total_quantity_received} units received",
                location=grn.received_at_location,
                actor=grn.received_by_user_id,
                actor_role="receiver",
            ))
        return events
    
    def _collect_inspection_events(self, po_id: UUID, org_id: UUID) -> List[DeliveryTimelineEvent]:
        events = []
        for inspection in get_inspections_by_po(po_id):
            events.append(DeliveryTimelineEvent(
                purchase_order_id=po_id,
                event_category="inspection",
                event_type=f"inspection_{inspection.inspection_status}",
                event_timestamp=inspection.inspection_date or inspection.updated_at,
                event_timezone="UTC",
                source_type="inspection_record",
                source_entity_id=inspection.id,
                description=f"Inspection {inspection.inspection_number}: {inspection.overall_condition}",
                location=inspection.inspection_location,
                actor=inspection.inspector_user_id,
                actor_role="inspector",
            ))
        return events
    
    def _collect_acceptance_events(self, po_id: UUID, org_id: UUID) -> List[DeliveryTimelineEvent]:
        events = []
        for acceptance in get_acceptances_by_po(po_id):
            events.append(DeliveryTimelineEvent(
                purchase_order_id=po_id,
                event_category="acceptance",
                event_type=f"acceptance_{acceptance.decision}",
                event_timestamp=acceptance.reviewed_at,
                event_timezone="UTC",
                source_type="acceptance_record",
                source_entity_id=acceptance.id,
                description=f"Acceptance: {acceptance.decision} ({acceptance.quantity_accepted} accepted, {acceptance.quantity_rejected} rejected)",
                actor=acceptance.reviewer_user_id,
                actor_role="reviewer",
            ))
        return events
    
    def _collect_service_events(self, po_id: UUID, org_id: UUID) -> List[DeliveryTimelineEvent]:
        events = []
        for work in get_service_work_by_po(po_id):
            if work.submitted_at:
                events.append(DeliveryTimelineEvent(
                    purchase_order_id=po_id,
                    event_category="service_milestone",
                    event_type="milestone_submitted",
                    event_timestamp=work.submitted_at,
                    event_timezone="UTC",
                    source_type="service_work_record",
                    source_entity_id=work.id,
                    description=f"Service work submitted: {work.work_reference} ({work.claimed_completion_pct}% complete)",
                    actor=work.submitted_by_user_id,
                    actor_role="provider",
                ))
        
        for acceptance in get_service_acceptances_by_po(po_id):
            events.append(DeliveryTimelineEvent(
                purchase_order_id=po_id,
                event_category="service_acceptance",
                event_type=f"service_{acceptance.decision}",
                event_timestamp=acceptance.reviewed_at,
                event_timezone="UTC",
                source_type="service_acceptance",
                source_entity_id=acceptance.id,
                description=f"Service acceptance: {acceptance.decision} ({acceptance.accepted_completion_pct}% accepted)",
                actor=acceptance.reviewer_user_id,
                actor_role="reviewer",
            ))
        return events
```

---

## Conflict Detection

### Conflict Types

| Conflict Type | Description | Detection |
|---------------|-------------|-----------|
| `timestamp_conflict` | Same logical event, different timestamps | Events within 1 hour, different sources |
| `quantity_conflict` | Same items, different quantities | Carrier vs GRN quantities |
| `location_conflict` | Same event, different locations | Carrier location vs GRN location |
| `status_conflict` | Carrier says delivered, no GRN | Delivery event without GRN within 48h |
| `identity_conflict` | Different supplier/carrier names | EntityLink resolution mismatch |

### Conflict Detection Algorithm

```python
def detect_conflicts(events: List[DeliveryTimelineEvent]) -> List[TimelineConflict]:
    conflicts = []
    events_by_time = sort_by_timestamp(events)
    
    for i, event in enumerate(events_by_time):
        # Check nearby events (within 2 hours)
        nearby = events_by_time[max(0, i-5):i] + events_by_time[i+1:i+6]
        
        for other in nearby:
            # Timestamp conflict
            if abs((event.event_timestamp - other.event_timestamp).total_seconds()) < 3600:
                if event.source_type != other.source_type:
                    if event.event_category == other.event_category:
                        conflicts.append(TimelineConflict(
                            type="timestamp_conflict",
                            event_a=event.id,
                            event_b=other.id,
                            description=f"Same {event.event_category} reported at {event.event_timestamp} and {other.event_timestamp} by different sources",
                            severity="medium",
                        ))
            
            # Carrier delivery without receipt
            if event.event_category == "carrier_delivery" and event.event_type == "delivered":
                has_receipt = any(
                    e.event_category == "receipt" and 
                    e.event_timestamp > event.event_timestamp and
                    (e.event_timestamp - event.event_timestamp).total_seconds() < 86400
                    for e in events_by_time
                )
                if not has_receipt:
                    conflicts.append(TimelineConflict(
                        type="status_conflict",
                        event_a=event.id,
                        event_b=None,
                        description=f"Carrier reports delivery at {event.event_timestamp} but no GRN within 24h",
                        severity="high",
                    ))
            
            # Quantity conflict (requires cross-referencing quantities)
            if event.event_metadata.get("quantity") and other.event_metadata.get("quantity"):
                if event.event_category in ["carrier_delivery", "receipt"] and other.event_category in ["carrier_delivery", "receipt"]:
                    qty_a = event.event_metadata["quantity"]
                    qty_b = other.event_metadata["quantity"]
                    if abs(qty_a - qty_b) / max(qty_a, qty_b) > 0.1:
                        conflicts.append(TimelineConflict(
                            type="quantity_conflict",
                            event_a=event.id,
                            event_b=other.id,
                            description=f"Quantity mismatch: {qty_a} vs {qty_b}",
                            severity="high",
                        ))
    
    return conflicts
```

---

## Gap Detection

### Gap Types

| Gap Type | Description | Threshold |
|----------|-------------|-----------|
| `dispatch_to_receipt` | Time from dispatch to first receipt | > expected_delivery_date + 7 days |
| `transit_stall` | No tracking updates | > 48 hours |
| `delivery_to_receipt` | Carrier delivery to GRN | > 48 hours |
| `receipt_to_inspection` | GRN to inspection start | > 24 hours |
| `inspection_to_acceptance` | Inspection complete to acceptance | > 48 hours |
| `service_submission_to_acceptance` | Work submitted to acceptance | > `auto_accept_after_days` |

### Gap Detection Algorithm

```python
def detect_gaps(events: List[DeliveryTimelineEvent]) -> List[TimelineGap]:
    gaps = []
    events_by_category = group_by_category(events)
    
    # Dispatch to receipt gap
    dispatches = [e for e in events if e.event_category == "dispatch" and e.event_type == "dispatched"]
    receipts = [e for e in events if e.event_category == "receipt"]
    
    for dispatch in dispatches:
        shipment = get_shipment(dispatch.shipment_id)
        if shipment and shipment.expected_delivery_date:
            first_receipt = min(
                (r for r in receipts if r.event_timestamp > dispatch.event_timestamp),
                key=lambda r: r.event_timestamp,
                default=None
            )
            if not first_receipt:
                gap_days = (datetime.now(timezone.utc) - dispatch.event_timestamp).days
                if gap_days > 7:
                    gaps.append(TimelineGap(
                        type="dispatch_to_receipt",
                        shipment_id=dispatch.shipment_id,
                        expected_date=shipment.expected_delivery_date,
                        actual_date=None,
                        gap_days=gap_days,
                        severity="high" if gap_days > 14 else "medium",
                    ))
            elif first_receipt and first_receipt.event_timestamp > shipment.expected_delivery_date:
                gap_days = (first_receipt.event_timestamp - shipment.expected_delivery_date).days
                if gap_days > 7:
                    gaps.append(TimelineGap(...))
    
    # Transit stall
    shipment_events = [e for e in events if e.source_type == "shipment_event"]
    for shipment_id, se_events in group_by_shipment(shipment_events).items():
        se_events.sort(key=lambda e: e.event_timestamp)
        for i in range(len(se_events) - 1):
            gap_hours = (se_events[i+1].event_timestamp - se_events[i].event_timestamp).total_seconds() / 3600
            if gap_hours > 48:
                gaps.append(TimelineGap(
                    type="transit_stall",
                    shipment_id=shipment_id,
                    gap_hours=gap_hours,
                    last_event=se_events[i].event_type,
                    next_event=se_events[i+1].event_type,
                    severity="medium",
                ))
    
    # Delivery to receipt
    deliveries = [e for e in events if e.event_category == "carrier_delivery" and e.event_type == "delivered"]
    for delivery in deliveries:
        first_receipt = min(
            (r for r in receipts if r.event_timestamp > delivery.event_timestamp),
            key=lambda r: r.event_timestamp,
            default=None
        )
        if first_receipt:
            gap_hours = (first_receipt.event_timestamp - delivery.event_timestamp).total_seconds() / 3600
            if gap_hours > 48:
                gaps.append(TimelineGap(
                    type="delivery_to_receipt",
                    gap_hours=gap_hours,
                    severity="high",
                ))
        else:
            # No receipt yet
            if (datetime.now(timezone.utc) - delivery.event_timestamp).total_seconds() / 3600 > 48:
                gaps.append(TimelineGap(
                    type="delivery_to_receipt",
                    gap_hours=(datetime.now(timezone.utc) - delivery.event_timestamp).total_seconds() / 3600,
                    severity="critical",
                ))
    
    return gaps
```

---

## Timeline Visualization

### Event Display

```json
{
  "timeline": [
    {
      "timestamp": "2026-01-15T10:00:00Z",
      "timezone": "UTC",
      "category": "dispatch",
      "type": "dispatched",
      "description": "Shipment SHP-2026-001 dispatched",
      "source": "internal_grn",
      "reliability": "high",
      "confidence": 0.95,
      "location": "Supplier Warehouse",
      "actor": "John Smith",
      "actor_role": "dispatcher",
      "conflicts": [],
      "gaps": []
    },
    {
      "timestamp": "2026-01-15T14:30:00Z",
      "timezone": "America/New_York",
      "category": "transit",
      "type": "picked_up",
      "description": "Carrier picked up from supplier",
      "source": "carrier_api",
      "reliability": "high",
      "confidence": 0.9,
      "location": "Supplier Warehouse",
      "actor": "FedEx",
      "actor_role": "carrier",
      "conflicts": [],
      "gaps": []
    },
    {
      "timestamp": "2026-01-18T14:30:00Z",
      "timezone": "America/New_York",
      "category": "carrier_delivery",
      "type": "delivered",
      "description": "Carrier reports delivery to receiving dock",
      "source": "carrier_api",
      "reliability": "high",
      "confidence": 0.9,
      "location": "Buyer Warehouse - Dock 3",
      "actor": "J. Smith",
      "actor_role": "receiver",
      "conflicts": [
        {
          "type": "status_conflict",
          "description": "Carrier reports delivery but no GRN within 24h",
          "severity": "high"
        }
      ],
      "gaps": [
        {
          "type": "delivery_to_receipt",
          "gap_hours": 48,
          "severity": "high"
        }
      ]
    }
  ]
}
```

---

## API Contracts

### Get Timeline

```http
GET /api/v1/delivery/timeline/{purchase_order_id}?include_conflicts=true&include_gaps=true
```

**Response:**
```json
{
  "data": {
    "purchase_order_id": "uuid",
    "timeline": [...],
    "conflicts": [...],
    "gaps": [...],
    "summary": {
      "total_events": 15,
      "by_category": {"dispatch": 1, "transit": 4, "carrier_delivery": 1, "receipt": 2, "inspection": 1, "acceptance": 1},
      "conflicts_count": 2,
      "gaps_count": 3,
      "critical_gaps": 1,
      "high_confidence_events": 12,
      "low_confidence_events": 3
    }
  }
}
```

### Get Timeline for Shipment

```http
GET /api/v1/delivery/timeline/shipment/{shipment_id}
```

### Get Timeline for Service Agreement

```http
GET /api/v1/delivery/timeline/service/{service_agreement_id}
```

---

## UI: Timeline Visualization

### Timeline View
- Horizontal chronological view
- Color-coded by category (dispatch=blue, transit=green, carrier=orange, receipt=purple, inspection=teal, acceptance=green)
- Reliability badges (● high, ● medium, ● low)
- Conflict markers (⚠️)
- Gap markers (⏱️)
- Click event → detail panel

### Event Detail Panel
- Full event metadata
- Source document links
- Reliability assessment
- Conflict/gap details
- Related entities (PO, shipment, GRN, etc.)

### Filter & Search
- Filter by category, reliability, date range
- Search by actor, location, description
- Show/hide conflicts and gaps

---

## Testing Scenarios

1. **Complete timeline**: Dispatch → Transit → Carrier Delivery → Receipt → Inspection → Acceptance
2. **Carrier delivery without receipt**: Detect gap + conflict
3. **Transit stall**: No tracking updates > 48h
4. **Quantity conflict**: Carrier says 100, GRN says 95
5. **Timestamp conflict**: Carrier 14:30, GRN 14:45 (different timezones)
6. **Late delivery**: Dispatch 7 days ago, no receipt, expected 3 days
7. **Service timeline**: Work submitted → Under review → Accepted
8. **Multiple shipments**: Timeline shows all shipments for one PO
9. **Conflicting carrier events**: Carrier says delivered, then exception
10. **Manual entry low reliability**: Manual event marked low confidence
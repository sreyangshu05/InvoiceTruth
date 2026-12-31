# PurchaseVerify Matching Engine

## Overview

The Matching Engine is the core of PurchaseVerify's invoice-to-PO matching capability. It implements deterministic, rule-based matching with configurable tolerances and confidence scoring.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      MATCHING ENGINE                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │  Invoice     │    │  Candidate   │    │   Scoring    │      │
│  │  Ingestion   │───►│  Generation  │───►│   & Ranking  │      │
│  └──────────────┘    └──────────────┘    └──────┬───────┘      │
│                                                  │              │
│                                                  ▼              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │  Verification│    │   Decision   │    │  Audit &     │      │
│  │  Engine      │◄───│  Recording   │◄───│  History     │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Matching Process

### Phase 1: Candidate Generation

For each incoming invoice, generate candidate POs using multiple signals:

#### Signal 1: Exact PO Reference Match
- Extract PO reference from invoice (OCR field: `po_number`)
- Normalize: remove spaces, dashes, leading zeros
- Query: `purchase_orders WHERE po_reference_normalized = invoice.po_reference_normalized`
- **Weight:** 1.0 (highest confidence)

#### Signal 2: Supplier Identity Match
- Resolve invoice supplier via EntityLink
- Match against POs for same supplier entity
- Use `entity_identifiers` (tax ID, registration) and `entity_aliases` (trading names)
- **Weight:** 0.8

#### Signal 3: Fuzzy Document Matching
- Compare invoice number, date, amounts
- Levenshtein distance on normalized strings
- Date proximity (±7 days)
- Amount proximity (±5%)
- **Weight:** 0.6

#### Signal 4: Line Item Matching
- Compare product codes, descriptions, quantities
- Use for validation when PO reference missing
- **Weight:** 0.4

### Phase 2: Scoring & Ranking

Each candidate PO receives a composite score:

```
composite_score = Σ(signal_weight × signal_score × signal_confidence)
```

| Signal | Weight | Score Range | Confidence Factors |
|--------|--------|-------------|-------------------|
| PO Reference | 1.0 | 0.0-1.0 | Exact=1.0, Fuzzy=0.7-0.9 |
| Supplier Identity | 0.8 | 0.0-1.0 | Tax ID=1.0, Name=0.7, Alias=0.5 |
| Document Fuzzy | 0.6 | 0.0-1.0 | Date+Amount+Number combined |
| Line Items | 0.4 | 0.0-1.0 | Product code match, qty/price proximity |

**Thresholds:**
- `≥ 0.95` → Auto-match (`match_type: exact`)
- `0.85-0.94` → System suggested (`match_type: system_suggested`)
- `0.70-0.84` → Fuzzy match (`match_type: fuzzy`)
- `< 0.70` → No match (`match_type: none`)

### Phase 3: Multi-PO Handling

If multiple POs match:
1. Rank by composite score
2. If top score ≥ 0.95 and next < 0.80 → Single match
3. If multiple ≥ 0.85 → `multiple_matches` status, requires manual review
4. Create `invoice_po_matches` records for all candidates ≥ 0.70

---

## Configuration

```python
class MatchingConfig(BaseModel):
    # Exact match
    exact_po_reference_required: bool = False
    normalize_po_reference: bool = True
    
    # Supplier matching
    supplier_exact_tax_id_weight: float = 1.0
    supplier_name_weight: float = 0.7
    supplier_alias_weight: float = 0.5
    
    # Fuzzy matching
    fuzzy_date_window_days: int = 7
    fuzzy_amount_tolerance_pct: float = 0.05
    fuzzy_string_threshold: float = 0.85
    levenshtein_max_distance: int = 3
    
    # Line item matching
    line_item_product_code_weight: float = 0.8
    line_item_description_weight: float = 0.4
    line_item_quantity_tolerance: float = 0.10
    line_item_price_tolerance: float = 0.05
    
    # Thresholds
    auto_match_threshold: float = 0.95
    suggest_match_threshold: float = 0.85
    fuzzy_match_threshold: float = 0.70
    min_candidate_score: float = 0.50
    
    # Behavior
    allow_multiple_matches: bool = True
    require_manual_review_above: float = 0.85
    create_matches_below_threshold: bool = False
```

---

## Data Flow

### Invoice Ingestion → Matching

```python
# 1. Invoice arrives from DocumentHub/TruthOCR
invoice = PurchaseInvoice(
    document_id=doc_id,
    supplier_entity_id=supplier_id,  # Resolved via EntityLink
    po_reference="PO-2026-001",
    po_reference_normalized="PO2026001",
    invoice_date=date(2026, 1, 15),
    total_amount=Decimal("1250.00"),
    currency="USD"
)

# 2. Matching engine finds candidates
candidates = matching_engine.find_candidates(invoice)
# Returns: List[POMatchCandidate]
```

### Candidate Structure

```python
@dataclass
class POMatchCandidate:
    purchase_order_id: UUID
    purchase_order_number: str
    supplier_entity_id: UUID
    signals: Dict[str, SignalResult]
    composite_score: float
    match_type: MatchType
    requires_review: bool

@dataclass
class SignalResult:
    signal_name: str
    score: float          # 0.0-1.0
    weight: float
    confidence: float     # 0.0-1.0
    evidence: Dict        # Debug info
    matched_fields: List[str]
```

### Example Candidate Output

```json
{
  "purchase_order_id": "uuid-po-1",
  "purchase_order_number": "PO-2026-001",
  "supplier_entity_id": "uuid-sup-1",
  "signals": {
    "po_reference": {
      "signal_name": "po_reference",
      "score": 1.0,
      "weight": 1.0,
      "confidence": 1.0,
      "evidence": {
        "invoice_po_ref": "PO2026001",
        "po_po_ref": "PO2026001",
        "match_type": "exact"
      },
      "matched_fields": ["po_reference_normalized"]
    },
    "supplier_identity": {
      "signal_name": "supplier_identity",
      "score": 1.0,
      "weight": 0.8,
      "confidence": 1.0,
      "evidence": {
        "invoice_supplier_tax_id": "12-3456789",
        "po_supplier_tax_id": "12-3456789",
        "match_type": "tax_id"
      },
      "matched_fields": ["supplier_tax_id"]
    },
    "fuzzy_document": {
      "signal_name": "fuzzy_document",
      "score": 0.92,
      "weight": 0.6,
      "confidence": 0.9,
      "evidence": {
        "invoice_date": "2026-01-15",
        "po_date": "2026-01-10",
        "date_diff_days": 5,
        "invoice_total": "1250.00",
        "po_total": "1250.00",
        "amount_diff_pct": 0.0
      },
      "matched_fields": ["invoice_date", "total_amount"]
    }
  },
  "composite_score": 0.986,
  "match_type": "exact",
  "requires_review": false
}
```

---

## Line-Level Matching

After PO header match, match invoice lines to PO lines:

### Algorithm

1. **Exact Product Code Match**: `invoice_line.product_code == po_line.product_code`
2. **Description Similarity**: Levenshtein on normalized descriptions
3. **Quantity Proximity**: `abs(inv_qty - po_qty) / po_qty ≤ tolerance`
4. **Price Proximity**: `abs(inv_price - po_price) / po_price ≤ tolerance`

### Line Match Result

```python
@dataclass
class LineMatchResult:
    invoice_line_id: UUID
    purchase_order_line_id: UUID
    match_type: LineMatchType
    confidence: float
    quantity_variance: Decimal
    price_variance: Decimal
    tax_variance: Decimal
```

### Line Match Types

| Type | Criteria |
|------|----------|
| `exact` | Product code match + qty/price within tolerance |
| `product_code` | Product code match, qty/price variance |
| `description` | Description similarity > 0.85 |
| `positional` | Same line number (fallback) |
| `unmatched` | No PO line found |

---

## Verification Engine Integration

Matching feeds into verification:

```python
# After matching, run verification
match_result = matching_engine.match(invoice)
if match_result.match_type != MatchType.NONE:
    verification_result = verification_engine.verify(
        po=match_result.purchase_order,
        invoice=invoice,
        match=match_result
    )
```

---

## Performance

### Indexing Strategy

```sql
-- For exact PO reference lookup
CREATE INDEX idx_pi_po_ref ON purchase_invoices (po_reference_normalized)
    WHERE is_deleted = FALSE;

-- For supplier-based lookup
CREATE INDEX idx_po_supplier ON purchase_orders (supplier_entity_id, status)
    WHERE is_deleted = FALSE;

-- For date/amount fuzzy search
CREATE INDEX idx_pi_date_amount ON purchase_invoices (invoice_date, total_amount, currency)
    WHERE is_deleted = FALSE;

-- For product code matching
CREATE INDEX idx_poi_product ON purchase_order_items (product_code)
    WHERE product_code IS NOT NULL;
```

### Query Optimization

- Use CTEs for multi-signal candidate generation
- Materialize normalized fields (`*_normalized`) at ingest
- Limit candidate set early (supplier + date window first)
- Cache supplier identity resolutions

### Expected Performance

| Operation | Target |
|-----------|--------|
| Single invoice match | < 100ms |
| Batch match (100 invoices) | < 10s |
| Candidate generation | < 50ms |
| Line-level matching | < 20ms per line |

---

## Testing

### Unit Tests

```python
def test_exact_po_reference_match():
    invoice = create_invoice(po_reference="PO-001")
    po = create_po(document_number="PO-001")
    candidates = engine.find_candidates(invoice)
    assert len(candidates) == 1
    assert candidates[0].match_type == MatchType.EXACT

def test_fuzzy_supplier_match():
    invoice = create_invoice(supplier_name="Acme Corp")
    po = create_po(supplier_alias="Acme Corporation")
    candidates = engine.find_candidates(invoice)
    assert candidates[0].signals["supplier_identity"].score > 0.7

def test_multi_po_handling():
    invoice = create_invoice()  # No PO reference
    po1 = create_po(supplier=shared_supplier, date=date(2026,1,15), total=1000)
    po2 = create_po(supplier=shared_supplier, date=date(2026,1,16), total=1000)
    candidates = engine.find_candidates(invoice)
    assert len(candidates) == 2
    assert candidates[0].match_type == MatchType.MULTIPLE
```

### Property-Based Tests

```python
@given(invoice_strategy(), po_strategy())
def test_match_symmetry(invoice, po):
    # If invoice matches PO, PO should match invoice
    result1 = engine.match(invoice, [po])
    result2 = engine.match_po(po, [invoice])
    assert result1.match_type == result2.match_type

@given(decimal_strategy(min_value=0, max_value=10000))
def test_amount_tolerance(amount):
    config = MatchingConfig(fuzzy_amount_tolerance_pct=0.05)
    engine = MatchingEngine(config)
    # Amount within 5% should score > 0.8
```

---

## Monitoring & Observability

### Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `matching.candidates.generated` | Counter | Candidates per invoice |
| `matching.auto_matched` | Counter | Auto-matched invoices |
| `matching.manual_review_required` | Counter | Invoices needing review |
| `matching.duration_ms` | Histogram | Match latency |
| `matching.score_distribution` | Histogram | Composite score distribution |

### Logging

```json
{
  "event": "matching.completed",
  "invoice_id": "uuid",
  "candidate_count": 3,
  "top_score": 0.98,
  "match_type": "exact",
  "duration_ms": 45
}
```

---

## Future Enhancements

1. **ML-based Matching**: Train classifier on historical match decisions
2. **Cross-tenant Matching**: For shared suppliers (with privacy controls)
3. **Real-time Matching**: Stream processing for high-volume ingest
4. **Matching Rules UI**: Business user configuration of weights/thresholds
5. **Match Explanations**: Natural language reasoning for audit
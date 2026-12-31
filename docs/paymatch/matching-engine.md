# PayMatch Matching Engine

## P11-019 through P11-027 — Matching Engine Documentation

---

## 1. Overview

The PayMatch Matching Engine is the core reconciliation component that automatically matches bank transactions to payment records and payment obligations. It implements a deterministic, configurable, and explainable matching process with five distinct algorithms.

---

## 2. Matching Algorithms

### 2.1 Algorithm Pipeline

The engine runs all algorithms in parallel and combines results:

```
┌─────────────────────────────────────────────────────────────────┐
│                    MATCHING ENGINE PIPELINE                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Bank Transaction                                                │
│       │                                                          │
│       ▼                                                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   Exact     │  │  Amount/    │  │   Date      │   (Parallel) │
│  │  Reference  │  │  Currency   │  │  Window     │              │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘              │
│         │                │                │                      │
│         └────────────────┼────────────────┘                      │
│                          ▼                                       │
│              ┌─────────────────────┐                             │
│              │   Counterparty      │   (EntityLink)             │
│              │   Matching          │                             │
│              └──────────┬──────────┘                             │
│                         │                                        │
│                         ▼                                        │
│              ┌─────────────────────┐                             │
│              │   Fuzzy Reference   │                             │
│              └──────────┬──────────┘                             │
│                         │                                        │
│                         ▼                                        │
│              ┌─────────────────────┐                             │
│              │   Combine & Score   │                             │
│              │   (Deduplicate,     │                             │
│              │    Weight, Rank)    │                             │
│              └──────────┬──────────┘                             │
│                         │                                        │
│                         ▼                                        │
│              ┌─────────────────────┐                             │
│              │   Status Decision   │                             │
│              │   (Auto/Suggest/    │                             │
│              │    Manual/Exception)│                             │
│              └─────────────────────┘                             │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Algorithm Details

#### 2.2.1 Exact Reference Matching
- **Confidence**: 95% (with amount match) / 70% (without)
- **Keys**: UTR, Gateway ID, Cheque Number, External Reference
- **Normalization**: Uppercase, remove spaces/special chars
- **Targets**: Payment records (`external_reference_normalized`), Obligations (`obligation_number_normalized`)

#### 2.2.2 Amount & Currency Matching
- **Confidence**: 85% (payment) / 80% (obligation)
- **Tolerance**: Configurable (default 2% partial, 1 cent exact)
- **Currency**: Must match exactly
- **FX Support**: Optional with separate tolerance (1.5% default)

#### 2.2.3 Date Window Matching
- **Confidence**: 60% (payment) / 55% (obligation) × date proximity
- **Windows**: Payment date (7 days default), Due date (7 days default), Value date (3 days default)
- **Scoring**: Linear decay within window

#### 2.2.4 Counterparty Matching (EntityLink Integration)
- **Confidence**: 75% (payment) / 70% (obligation) × similarity
- **Similarity**: Jaro-Winkler + substring + word overlap
- **Threshold**: 70% minimum
- **Sources**: Entity names, aliases, tax IDs, bank references

#### 2.2.5 Fuzzy Reference Matching
- **Confidence**: 70% (payment) / 65% (obligation) × similarity
- **Threshold**: 85% default (configurable)
- **Sources**: Reference in description, partial UTR, invoice numbers

### 2.3 Score Combination

```python
# Weights (must sum to 1.0)
weights = {
    'amount': 0.4,
    'reference': 0.3,
    'counterparty': 0.2,
    'date': 0.1
}

# Combined confidence = Σ(algorithm_confidence × weight)
# Exact reference gets reference_weight = 1.0
# Amount match gets amount_weight = 1.0 within tolerance
```

---

## 3. Match Statuses

| Status | Confidence Range | Action Required | Description |
|--------|------------------|-----------------|-------------|
| `auto_matched` | ≥ 0.95 | None | High confidence, auto-committed |
| `suggested` | 0.85 - 0.95 | Review | Strong match, one-click confirm |
| `manual_review` | 0.70 - 0.85 | Manual | Multiple candidates or medium confidence |
| `exception` | < 0.70 or conflicts | Investigate | No match, multiple strong matches, or anomaly |
| `confirmed` | User confirmed | - | Manually or auto-promoted |
| `rejected` | User rejected | - | Explicitly marked as non-match |
| `unmatched` | No candidates | Investigate | No matches above threshold |

---

## 4. Multi-Invoice Allocation

### 4.1 Problem Space

A single bank transaction may represent:
- One payment → Multiple invoices (partial payments)
- Multiple payments → One invoice (installments)
- One payment → One invoice (exact match)

### 4.2 Allocation Engine

```python
class MultiInvoiceMatcher:
    def find_allocation_plan(self, transaction, max_combinations=10):
        # 1. Single obligation exact match
        # 2. Dual obligation combinations (sum ≈ amount)
        # 3. Knapsack optimization for multiple obligations
        # 4. Return ranked plans with confidence
```

### 4.3 Allocation Strategies

| Strategy | Use Case | Confidence |
|----------|----------|------------|
| **Single** | One payment → One invoice | 90-95% |
| **Dual** | One payment → Two invoices | 75% |
| **Multi** | One payment → Multiple invoices | 65% |
| **Partial** | Payment covers part of invoice | 70% |

### 4.4 Allocation Constraints

- Cannot allocate more than payment amount
- Cannot allocate more than obligation outstanding
- Currency must match (or FX handled separately)
- Allocation history maintains full audit trail

---

## 5. Configuration

### 5.1 Matching Tolerances

```python
class PayMatchConfig:
    # Amount tolerances
    exact_amount_tolerance: Decimal = Decimal("0.01")      # 1 cent
    partial_payment_tolerance_pct: Decimal = Decimal("0.02")  # 2%
    fx_tolerance_pct: Decimal = Decimal("0.015")            # 1.5%
    fee_tolerance_pct: Decimal = Decimal("0.05")            # 5%
    
    # Date windows
    payment_date_window_days: int = 7
    value_date_window_days: int = 3
    
    # Matching options
    allow_partial_payment: bool = True
    allow_multiple_payments_per_invoice: bool = True
    allow_one_payment_multiple_invoices: bool = True
    require_reference_match: bool = False
    fuzzy_reference_threshold: float = 0.85
```

### 5.2 Confidence Thresholds

```python
    auto_match_threshold: float = 0.95      # Auto-commit
    suggest_match_threshold: float = 0.85   # Suggest to user
    manual_review_threshold: float = 0.70   # Queue for review
```

### 5.3 Matching Weights

```python
    amount_weight: float = 0.4
    reference_weight: float = 0.3
    counterparty_weight: float = 0.2
    date_weight: float = 0.1
    # Must sum to 1.0
```

---

## 6. Explainability

### 6.1 Match Explanation

Every match includes structured explanation:

```json
{
  "match_type": "exact_reference",
  "confidence": "0.95",
  "score_breakdown": {
    "reference": "1.0",
    "amount": "1.0",
    "counterparty": "0.8",
    "date": "0.9"
  },
  "explanation": [
    "Exact reference match: UTR123456",
    "Payment: PAY-001 (1000.00 USD)",
    "Amount match within 1 cent tolerance",
    "Counterparty similarity: 80%"
  ],
  "metadata": {
    "payment_number": "PAY-001",
    "amount_match": true
  }
}
```

### 6.2 Decision Rationale

Auto-match decisions include full rationale for audit:

```json
{
  "decision": "auto_matched",
  "rationale": "Exact reference match (UTR123456) with amount within tolerance. Single candidate above auto-match threshold (0.95). No competing matches.",
  "competing_candidates": 0,
  "threshold_used": 0.95
}
```

---

## 7. Performance

### 7.1 Complexity

| Algorithm | Complexity | Typical Time |
|-----------|------------|--------------|
| Exact Reference | O(1) hash lookup | < 1ms |
| Amount/Currency | O(n) index scan | 5-10ms |
| Date Window | O(n) index scan | 5-10ms |
| Counterparty | O(n) with similarity | 10-50ms |
| Fuzzy Reference | O(n) with similarity | 10-50ms |

### 7.2 Optimization

- **Indexes**: On `external_reference_normalized`, `obligation_number_normalized`, `amount`, `currency`, `transaction_date`, `counterparty_name`
- **Partitioning**: By `organization_id` (tenant isolation)
- **Caching**: Candidate sets cached per session
- **Batch processing**: 1000 transactions/second typical

---

## 8. Testing

### 8.1 Determinism Tests

- Same inputs → Same outputs (100% deterministic)
- Seed-based randomization for tie-breaking
- Property-based testing with Hypothesis

### 8.2 Edge Cases

- Zero-amount transactions (rejected)
- Duplicate references (exception)
- Currency mismatch (FX path)
- Missing dates (date weight = 0)
- Anonymous counterparties (counterparty weight = 0)

### 8.3 Regression Tests

- Golden master test cases (100+ scenarios)
- Performance benchmarks (< 100ms per transaction)
- Concurrency tests (100 parallel matches)

---

## 9. API Reference

### 9.1 Core Classes

```python
# Main matching engine
engine = MatchingEngine(session, organization_id, config)
result = engine.match_transaction(transaction)

# Multi-invoice allocation
matcher = MultiInvoiceMatcher(session, organization_id, config)
plans = matcher.find_allocation_plan(transaction)

# Decision engine
decision_engine = ReconciliationDecisionEngine(session, organization_id, config)
decision_engine.confirm_match(match_id, user_id)
decision_engine.reject_match(match_id, user_id)

# Batch reconciliation
session = run_reconciliation(
    session, org_id, account_id,
    period_start, period_end, user_id
)
```

### 9.2 Result Types

```python
@dataclass
class MatchResult:
    transaction_id: UUID
    candidates: List[MatchCandidate]
    best_candidate: MatchCandidate | None
    status: ReconciliationStatus
    requires_review: bool

@dataclass
class MatchCandidate:
    match_type: ReconciliationMatchType
    entity_type: str  # 'payment_record' | 'payment_obligation'
    entity_id: UUID
    confidence: Decimal
    score_breakdown: dict[str, Decimal]
    explanation: List[str]
    metadata: dict
```

---

## 10. Extensibility

### 10.1 Custom Algorithms

```python
class CustomMatchingAlgorithm:
    def match(self, transaction, candidates) -> List[MatchCandidate]:
        # Custom logic
        pass

# Register in config
config.custom_algorithms = [CustomMatchingAlgorithm()]
```

### 10.2 Custom Scoring

```python
def custom_score(transaction, candidate, config) -> Decimal:
    # Custom scoring logic
    pass

config.custom_scorer = custom_score
```

---

*Document Version: 1.0*
*Last Updated: 2024-12-10*
*Status: **MATCHING ENGINE FINAL***
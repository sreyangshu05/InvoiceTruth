# EntityLink Matching Engine

## Overview

The EntityLink matching engine implements a multi-signal composite matching approach for entity resolution. It combines exact identifier matching, fuzzy name similarity, address/contact similarity, and historical evidence into a single composite score with explainable categories.

## Matching Pipeline

```
Identity Candidate
        │
        ▼
┌───────────────────┐
│ Candidate Generator│──► Exact ID Match (tax_id, registration, external_id)
│  (tenant-scoped)  │       │
└───────────────────┘       ▼
        │           ┌──────────────────┐
        │           │  No Exact Match? │
        │           └────────┬─────────┘
        │                    ▼
        │           ┌──────────────────┐
        ▼           │  Name Matching   │
┌─────────────────┐  │  (Jaccard,      │
│ Matching Engine │  │   Jaro-Winkler,  │
│  (composite)    │  │   Abbreviations) │
└────────┬────────┘  └────────┬─────────┘
         │                    ▼
         │           ┌──────────────────┐
         │           │  Address/Contact │
         │           │  Matching        │
         │           └────────┬─────────┘
         │                    ▼
         ▼           ┌──────────────────┐
┌────────────────────►│ Composite Scoring│
│ Composite Scorer    │  (weighted sum)  │
└────────┬────────────└────────┬────────┘
         │                    ▼
         │           ┌──────────────────┐
         │           │  Categorization  │
         │           │  HIGH/MEDIUM/    │
         │           │  LOW/CONFLICT/   │
         │           │  NO_MATCH        │
         │           └────────┬─────────┘
         │                    ▼
         ▼           ┌──────────────────┐
┌────────────────────►│ Action Decision  │
│ Action Decision     │  AUTO_MATCH/     │
│                     │  REVIEW/REJECT/  │
└─────────────────────┘  CREATE_NEW      │
```

## Signal Weights

| Signal | Weight | Rationale |
|--------|--------|-----------|
| Identifier | 0.40 | Exact validated IDs are strongest evidence |
| Name | 0.25 | Strong but not definitive (common names) |
| Address | 0.20 | Supports but shared offices common |
| Contact | 0.15 | Contacts often shared (accountants, shared offices) |

## Signal Details

### 1. Exact Identifier Matching
**Priority: Highest**

Checks exact matches on verified identifiers:
- Validated tax IDs (GSTIN, VAT, EIN, PAN, etc.)
- Registration numbers
- External system IDs (DUNS, LEI, GLN)

**Match Types:**
| Type | Description | Score |
|------|-------------|-------|
| `exact_validated` | Verified identifier match | 1.0 |
| `exact_unvalidated` | Format-valid but not verified | 0.9 |
| `conflict` | Same ID → multiple entities | 0.0 (conflict) |

**Conflict Detection:**
- Same identifier → multiple entities = CONFLICT
- Candidate has multiple IDs pointing to different entities = CONFLICT

### 2. Name Similarity Matching
**Signals Combined:**
| Metric | Weight | Description |
|--------|--------|-------------|
| Token Jaccard | 0.30 | Set overlap of normalized tokens |
| Token Overlap | 0.20 | Overlap coefficient |
| Jaro-Winkler | 0.30 | Character-level similarity (prefix emphasis) |
| Token Set Ratio | 0.20 | Fuzzy token set comparison |

**Legal Suffix Handling:**
- Extract suffixes: LLC, Inc, Corp, Ltd, GmbH, Pty Ltd, etc.
- Match suffixes separately from core name
- Suffix match adds +0.1 to score

**Abbreviation Expansion:**
```python
ABBREVIATIONS = {
    "intl": "international", "corp": "corporation", "inc": "incorporated",
    "ltd": "limited", "co": "company", "mfg": "manufacturing",
    "svcs": "services", "tech": "technology", "sys": "systems",
    "grp": "group", "assoc": "associates", "ent": "enterprises",
    # ... 50+ common business abbreviations
}
```

**Categories:**
| Category | Score Range | Description |
|----------|-------------|-------------|
| `exact` | ≥ 0.95 | Identical after normalization |
| `strong` | 0.85-0.94 | Very high similarity |
| `partial` | 0.70-0.84 | Significant overlap |
| `weak` | 0.50-0.69 | Some similarity |
| `none` | < 0.50 | No meaningful similarity |

### 3. Address Matching
**Component-Level Comparison:**
| Component | Method | Match Types |
|-----------|--------|-------------|
| Line 1 | Fuzzy ratio | exact/strong/partial/none |
| Line 2 | Fuzzy ratio | exact/strong/partial/none |
| City | Fuzzy ratio | exact/partial/none |
| State | Exact | match/conflict |
| Postal Code | Exact | match/conflict |
| Country | Exact | match/conflict |

**Shared Building Detection:**
- Detects suite/floor/unit numbers
- Identifies shared building names
- `shared_building` match type for same building, different units

**Categories:**
| Category | Criteria |
|----------|----------|
| `exact` | All 6 components match |
| `strong` | 5/6 match, no conflicts |
| `partial` | 4/6 match, no conflicts |
| `shared_building` | Shared building indicators, no conflicts |
| `weak` | 3/6 match |
| `none` | ≥2 conflicts or <3 matches |

### 4. Contact Matching
| Type | Exact | Domain Match | Partial |
|------|-------|--------------|---------|
| Email | Local+domain | Domain only | Local part similarity ≥0.8 |
| Phone | E.164 format | Last 7 digits | - |
| Other | Exact string | - | Fuzzy ratio ≥0.8 |

**Match Types:**
| Type | Score | Description |
|------|-------|-------------|
| `exact` | 1.0 | Identical |
| `domain` | 0.6-0.85 | Same domain |
| `partial` | 0.5-0.7 | High similarity |
| `none` | 0.0 | No match |

## Composite Scoring

```
composite = 0.40 × identifier_score +
            0.25 × name_score +
            0.20 × address_score +
            0.15 × contact_score
```

### Category Thresholds
| Category | Composite Score | Action |
|----------|-----------------|--------|
| `high_confidence` | ≥ 0.85 | `auto_match` |
| `medium_confidence` | 0.65 - 0.84 | `review` |
| `low_confidence` | 0.40 - 0.64 | `review` |
| `no_match` | < 0.40 | `create_new` |
| `conflicting` | Any (conflict) | `review` |

### Conflict Handling
- Conflicts **always** force `review` action
- `exact_validated` identifier conflict = immediate conflict
- Conflicting identifiers on same candidate = conflict
- Multiple entities matched via different signals = conflict

## Confidence Calibration

### Signal Reliability
| Signal | Reliability | Calibration |
|--------|-------------|-------------|
| Identifier | 0.99 | Near-certain when validated |
| Name | 0.85 | Strong but not definitive |
| Address | 0.75 | Shared offices common |
| Contact | 0.80 | Shared contacts common |

### Calibration Formula
```
calibrated = raw_score × signal_reliability
```

### Decision Framework
```python
def determine_action(composite_score, has_conflicts, thresholds):
    if has_conflicts and thresholds.conflict_overrides_auto_match:
        return "review"
    if composite_score >= thresholds.auto_match_threshold:
        return "auto_match"
    elif composite_score >= thresholds.review_threshold:
        return "review"
    elif composite_score >= thresholds.create_new_threshold:
        return "review"
    else:
        return "create_new"
```

## Match Explanation

Every match produces a detailed explanation:

```json
{
  "candidate_id": "uuid",
  "decision": "review",
  "composite_score": 0.72,
  "match_category": "medium_confidence",
  "signal_breakdown": {
    "identifier": {"score": 0.9, "type": "exact_unvalidated"},
    "name": {"score": 0.78, "type": "strong", "details": {"token_jaccard": 0.8, "jaro_winkler": 0.88}},
    "address": {"score": 0.65, "type": "partial"},
    "contact": {"score": 0.6, "type": "domain"}
  },
  "matched_fields": [
    {"field": "identifier:tax_id", "candidate_value": "29ABCDE1234F1Z5", "entity_value": "29ABCDE1234F1Z5", "score": 0.9}
  ],
  "conflicting_fields": [],
  "matching_rules": ["exact_identifier_match:exact_unvalidated", "name_similarity:strong"],
  "negative_evidence": [],
  "suggested_action": "review",
  "suggested_action_reason": "Medium confidence match (calibrated: 0.72). Signals: identifier=0.90, name=0.78, address=0.65, contact=0.60. Requires human verification."
}
```

## Match Decision Actions

| Action | When | Effect |
|--------|------|--------|
| `auto_match` | High confidence, no conflicts | Link candidate → entity automatically |
| `review` | Medium confidence OR conflicts | Human must confirm/reject |
| `reject` | Low confidence or explicit rejection | Candidate marked no_match |
| `create_new` | No suitable match | New entity created from candidate |
| `link_existing` | Reviewer selects different entity | Link to reviewer's choice |

## Quality Evaluation

### Metrics Tracked
| Metric | Target |
|--------|--------|
| Precision (auto_match) | > 99% |
| Recall (auto_match + review) | > 95% |
| False Positive Rate | < 1% |
| False Negative Rate | < 5% |
| Conflict Rate | < 2% |

### Evaluation Dataset
- 1000+ labeled document pairs
- Ground truth from human review
- Stratified by document type, jurisdiction, quality

### Evaluation Metrics
| Metric | Formula |
|--------|---------|
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| F1 | 2 × P × R / (P + R) |
| FPR | FP / (FP + TN) |
| FNR | FN / (FN + TP) |

### Per-Field Evaluation
| Field Type | Precision Target | Recall Target |
|------------|------------------|---------------|
| Tax ID | 99.9% | 95% |
| Legal Name | 95% | 90% |
| Address | 90% | 85% |
| Contact | 95% | 90% |
| Line Items | 90% | 85% |

## Configuration

### MatchThresholds (configurable per organization)
```python
MatchThresholds(
    auto_match_threshold=0.85,
    review_threshold=0.65,
    create_new_threshold=0.40,
    weight_identifier=0.40,
    weight_name=0.25,
    weight_address=0.20,
    weight_contact=0.15,
    conflict_overrides_auto_match=True
)
```

### Per-Signal Minimum Thresholds
```python
min_identifier_score = 0.90  # Must be exact
min_name_score = 0.70        # Strong similarity
min_address_score = 0.60     # Partial acceptable
min_contact_score = 0.80     # High bar for contacts
```

## Performance

### Benchmarks (Rule-based providers)
| Operation | Latency (p50) | Latency (p99) |
|-----------|---------------|---------------|
| Candidate generation | 15ms | 45ms |
| Exact ID match | 5ms | 15ms |
| Name similarity | 20ms | 50ms |
| Address matching | 10ms | 25ms |
| Contact matching | 5ms | 15ms |
| Composite scoring | 5ms | 10ms |
| **Total (end-to-end)** | **55ms** | **155ms** |

### Scalability
| Scale | Candidates/sec | Notes |
|-------|----------------|-------|
| 1K entities | 500 | Single-threaded |
| 10K entities | 200 | Index lookups dominate |
| 100K entities | 50 | Consider ElasticSearch for name search |

## Limitations & Known Issues

1. **Name matching**: struggles with heavily abbreviated names (e.g., "Intl Biz Mach" vs "International Business Machines")
2. **Address matching**: international address formats vary significantly
3. **Contact matching**: phone number formats vary by country
4. **Cross-jurisdiction**: tax ID formats differ by country
5. **OCR quality**: poor OCR → poor extraction → poor matching

## Future Improvements

1. **ML-based matching**: Train embedding model for name similarity
2. **Active learning**: Human feedback → model improvement
3. **Graph-based resolution**: Use relationship graph for collective resolution
4. **Incremental learning**: Update embeddings from confirmed matches
5. **Multi-lingual**: Unicode normalization, transliteration support
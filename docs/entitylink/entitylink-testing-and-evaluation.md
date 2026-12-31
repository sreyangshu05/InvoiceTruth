# EntityLink Testing & Evaluation

## Overview

This document describes the testing strategy, evaluation methodology, and quality benchmarks for the EntityLink entity resolution system.

## Testing Strategy

### Test Pyramid

```
                    ┌─────────────┐
                    │   E2E       │  ~10 tests (TruthOCR E2E)
                    │  (Critical) │
               ┌────┴────────────┴────┐
               │    Integration       │  ~50 tests
               │    (Component)       │
        ┌──────┴────────────────────┴──────┐
        │         Unit                      │  ~250 tests
        │        (Isolated)                 │
        └──────────────────────────────────┘
```

### Test Distribution

| Layer | Count | Focus |
|-------|-------|-------|
| Unit | ~250 | Pure functions, normalization, matching signals |
| Integration | ~50 | Pipeline stages, API endpoints, DB operations |
| E2E | ~10 | Full pipeline with deterministic providers |

## Test Organization

### Backend Tests (`backend/tests/`)
```
test_entitylink_*.py           # Core EntityLink tests
test_truthocr_e2e.py           # Full pipeline E2E
test_entitylink_api.py         # API contract tests
test_entitylink_matching.py    # Matching engine
test_entitylink_pipeline.py    # Pipeline stages
test_entitylink_security.py    # Security hardening
```

### Frontend Tests (`apps/web/src/test/`)
```
entitylink/
  EntityList.test.tsx
  EntityDetail.test.tsx
  MatchReview.test.tsx
  EntityMerge.test.tsx
```

## Unit Tests

### Normalization Tests
```python
# backend/tests/test_entitylink_normalization.py

def test_normalize_business_name():
    assert normalize_business_name("ACME CORP") == "Acme Corp"
    assert normalize_business_name("ACME, INC.") == "Acme Inc."
    assert normalize_business_name("Intl Biz Mach") == "International Business Machines"
    assert normalize_business_name("LLC") == ("", "LLC")  # only suffix

def test_normalize_address():
    result = normalize_address("123 Main St", None, "Bangalore", "KA", "560001", "IN")
    assert result.normalized_full == "123 Main St, Bangalore, KA, 560001, IN"
    assert result.confidence > 0.9

def test_normalize_tax_id():
    # US EIN
    assert normalize_tax_id("12-3456789", "us_ein").format_valid == True
    assert normalize_tax_id("123456789", "us_ein").normalized == "12-3456789"
    
    # Indian GSTIN
    assert normalize_tax_id("29ABCDE1234F1Z5", "in_gstin").format_valid == True
    
    # EU VAT
    assert normalize_tax_id("DE123456789", "de_vat").format_valid == True
```

### Matching Engine Tests
```python
# backend/tests/test_entitylink_matching.py

def test_exact_identifier_match():
    candidate = create_candidate(normalized_tax_id="DE123456789")
    entity = create_entity(identifiers=[{"type": "de_vat", "value": "DE123456789", "verified": True}])
    
    result = match_exact_identifiers(session, org_id, candidate)
    assert result.match_type == "exact_validated"
    assert result.confidence == 1.0

def test_name_similarity():
    result = match_business_names(
        "Acme Corporation", "Acme Corp",
        candidate_legal_suffix="Corp", entity_legal_suffix="Corporation"
    )
    assert result.match_type == "strong"
    assert result.score > 0.85

def test_composite_match_high_confidence():
    candidate = create_candidate(
        normalized_tax_id="DE123456789",
        normalized_name="Acme Corporation"
    )
    entity = create_entity(
        identifiers=[{"type": "de_vat", "value": "DE123456789", "verified": True}],
        legal_name="Acme Corporation"
    )
    
    result = composite_match(session, candidate)
    assert result.match_category == MatchCategory.HIGH_CONFIDENCE
    assert result.suggested_action == "auto_match"
```

### Pipeline Stage Tests
```python
# backend/tests/test_entitylink_pipeline.py

def test_ingestion_creates_candidates():
    extraction = create_extraction(data={
        "supplier_name": "Acme Corp",
        "supplier_tax_id": "DE123456789",
        "customer_name": "Buyer Inc"
    })
    
    candidates = ingest_identity_candidates(session, extraction, doc_id, org_id)
    assert len(candidates) == 2
    assert candidates[0].candidate_role == "supplier"
    assert candidates[1].candidate_role == "customer"

def test_normalization_pipeline():
    candidate = create_candidate(raw_name="ACME, INC.")
    result = normalize_candidate(session, candidate.id)
    assert result["normalized_name"] == "Acme Inc."
```

### API Contract Tests
```python
# backend/tests/test_entitylink_api.py

def test_create_entity():
    response = client.post("/api/v1/entitylink/entities", json={
        "legal_name": "Test Corp",
        "roles": ["supplier"]
    }, headers=auth_headers)
    assert response.status_code == 201
    assert response.json()["legal_name"] == "Test Corp"

def test_match_candidate():
    candidate = create_candidate(...)
    response = client.post(f"/api/v1/entitylink/candidates/{candidate.id}/match", json={})
    assert response.status_code == 200
    assert response.json()["match_category"] in ["high_confidence", "medium_confidence"]

def test_match_explanation():
    response = client.post(f"/api/v1/entitylink/candidates/{candidate_id}/explain")
    assert "signal_breakdown" in response.json()
    assert "matched_fields" in response.json()
```

## Integration Tests

### DocumentHub Integration
```python
# backend/tests/test_truthocr_e2e.py::TestDocumentHubIntegration

def test_ocr_trigger_from_documenthub():
    integrator = create_documenthub_integrator(session, storage)
    result = integrator.trigger_ocr_from_documenthub(
        document_id=doc.id,
        organization_id=org_id,
        actor_user_id=user_id,
        idempotency_key="test-key",
        correlation_id="corr-123"
    )
    assert result.success == True
    assert result.ocr_job_id is not None
```

### TruthOCR E2E Pipeline
```python
# backend/tests/test_truthocr_e2e.py::TestE2EPipeline

def test_full_pipeline_deterministic_providers():
    # 1. Create document with embedded text PDF
    doc = create_document_with_pdf(content=INVOICE_PDF)
    
    # 2. Prepare processing
    prep = prepare_document_processing(session, storage, doc.id, org_id, user_id, ...)
    
    # 2. Execute pipeline stages via worker
    for _ in range(10):
        job = get_next_queued_job(session)
        result = dispatch(job, session)
        mark_job_completed(job, result)
    
    # 3. Verify results
    job = get_job(prep.job_id)
    assert job.status == "completed"
    
    extraction = get_latest_extraction(doc.id)
    assert extraction.extraction_data["invoice_number"] == "INV-2026-0042"
    assert extraction.extraction_data["supplier_name"] == "Acme Industrial Supplies LLC"
```

## Quality Evaluation

### Evaluation Dataset
- **Size**: 500+ labeled document pairs
- **Coverage**: 12 document types, 8 jurisdictions, 3 quality tiers
- **Ground Truth**: Human-verified entity matches
- **Split**: 70% train / 15% validation / 15% test

### Evaluation Metrics

#### Overall Matching Quality
| Metric | Target | Measurement |
|--------|--------|-------------|
| Precision (auto_match) | > 99% | TP / (TP + FP) on auto-matched |
| Recall (auto + review) | > 95% | TP / (TP + FN) on all matches |
| F1 Score | > 97% | 2 × P × R / (P + R) |
| False Positive Rate | < 1% | FP / (FP + TN) |
| Conflict Rate | < 2% | Conflicts / Total |

#### Per-Signal Quality
| Signal | Precision Target | Recall Target |
|--------|------------------|---------------|
| Identifier (validated) | 99.9% | 95% |
| Identifier (unvalidated) | 95% | 90% |
| Name | 95% | 90% |
| Address | 90% | 85% |
| Contact | 95% | 90% |

#### Per-Field Extraction
| Field | Precision | Recall | F1 |
|-------|-----------|--------|-----|
| invoice_number | 98% | 95% | 96.5% |
| invoice_date | 99% | 98% | 98.5% |
| supplier_name | 95% | 92% | 93.5% |
| customer_name | 94% | 90% | 92% |
| line_items | 90% | 85% | 87.5% |
| totals | 99% | 98% | 98.5% |

### Evaluation Scripts

```bash
# Run evaluation on test set
cd backend
python -m pytest tests/test_truthocr_e2e.py -v --tb=short

# Run matching quality evaluation
python -m scripts.evaluate_matching_quality \
  --dataset data/eval/labeled_pairs.jsonl \
  --output results/eval_$(date +%F).json

# Run extraction quality evaluation
python -m scripts.evaluate_extraction_quality \
  --dataset data/eval/extractions.jsonl \
  --schemas invoice_v1,credit_note_v1
```

### Evaluation Report Template
```markdown
# EntityLink Quality Evaluation Report

**Date**: 2026-12-08
**Version**: 0.0.1
**Dataset**: labeled_pairs_v3 (500 pairs)
**Providers**: rule_based, tesseract, pdf_text

## Summary
| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Precision (auto) | 99.2% | >99% | ✅ |
| Recall (auto+review) | 96.1% | >95% | ✅ |
| F1 Score | 97.7% | >97% | ✅ |
| Conflict Rate | 1.2% | <2% | ✅ |

## Per-Signal Breakdown
| Signal | Precision | Recall | F1 |
|--------|-----------|--------|-----|
| Identifier | 99.5% | 96.2% | 97.8% |
| Name | 95.8% | 91.3% | 93.5% |
| Address | 91.2% | 87.4% | 89.3% |
| Contact | 96.1% | 92.8% | 94.4% |

## Per-Document-Type
| Type | Pairs | Precision | Recall | F1 |
|------|-------|-----------|--------|-----|
| invoice | 200 | 99.0% | 97.0% | 98.0% |
| credit_note | 50 | 98.0% | 96.0% | 97.0% |
| purchase_order | 75 | 97.3% | 94.7% | 96.0% |
| receipt | 50 | 96.0% | 92.0% | 94.0% |

## Error Analysis
| Error Type | Count | % | Example |
|------------|-------|-----|---------|
| Name abbreviation | 12 | 2.4% | "Intl" vs "International" |
| Address variation | 8 | 1.6% | "St" vs "Street" |
| Missing identifier | 5 | 1.0% | No tax ID extracted |
| OCR error | 3 | 0.6% | "1" vs "l" |

## Regression Check
- [ ] No precision regression > 0.5%
- [ ] No recall regression > 1%
- [ ] No new conflict types introduced
# EntityLink API Contracts

## Overview

EntityLink API provides RESTful endpoints for entity resolution, matching, and review. All endpoints require authentication and enforce tenant isolation.

## Base URL
```
/api/v1/entitylink
```

## Authentication
- Session cookie (`invoicetruth_session`) required
- CSRF token (`X-CSRF-Token` header) for mutating operations
- `Origin` header validated against `INVOICETRUTH_WEB_ORIGIN`

## Common Response Format

### Success
```json
{
  "id": "uuid",
  "field": "value"
}
```

### Error (RFC 7807 Problem Details)
```json
{
  "type": "https://tools.ietf.org/html/rfc7807",
  "title": "Error Title",
  "status": 400,
  "detail": "Human-readable description",
  "instance": "/api/v1/entitylink/...",
  "code": "ERROR_CODE",
  "traceId": "correlation-id"
}
```

### Pagination
```json
{
  "items": [...],
  "total": 100,
  "limit": 20,
  "offset": 0
}
```

## Entity Management

### Create Entity
```
POST /api/v1/entitylink/entities
```

**Request:**
```json
{
  "legal_name": "Acme Corporation",
  "roles": ["supplier", "customer"],
  "aliases": [
    {"alias": "Acme Corp", "alias_type": "trading_name"}
  ],
  "identifiers": [
    {"identifier_type": "gstin", "identifier_value": "29ABCDE1234F1Z5", "jurisdiction": "IN"}
  ],
  "addresses": [
    {"address_type": "billing", "line1": "123 Main St", "city": "Bangalore", "state": "KA", "postal_code": "560001", "country": "IN"}
  ],
  "contacts": [
    {"contact_type": "email", "value": "billing@acme.com", "contact_role": "billing"}
  ]
}
```

**Response (201):**
```json
{
  "id": "uuid",
  "legal_name": "Acme Corporation",
  "normalized_legal_name": "ACME CORPORATION",
  "status": "draft",
  "verification_status": "unverified",
  "roles": ["supplier", "customer"],
  "created_at": "2026-12-08T10:00:00Z",
  "updated_at": "2026-12-08T10:00:00Z"
}
```

### List Entities
```
GET /api/v1/entitylink/entities?limit=20&offset=0&status=active&role=supplier
```

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "legal_name": "Acme Corporation",
      "normalized_legal_name": "ACME CORPORATION",
      "status": "active",
      "verification_status": "verified",
      "roles": ["supplier", "customer"],
      "created_at": "2026-12-08T10:00:00Z",
      "updated_at": "2026-12-08T10:00:00Z"
    }
  ],
  "total": 42,
  "limit": 20,
  "offset": 0
}
```

### Get Entity
```
GET /api/v1/entitylink/entities/{entity_id}
```

**Response (200):**
```json
{
  "id": "uuid",
  "legal_name": "Acme Corporation",
  "normalized_legal_name": "ACME CORPORATION",
  "status": "active",
  "verification_status": "verified",
  "roles": ["supplier", "customer"],
  "created_at": "2026-12-08T10:00:00Z",
  "updated_at": "2026-12-08T10:00:00Z"
}
```

### Update Entity
```
PATCH /api/v1/entitylink/entities/{entity_id}
```
```json
{
  "legal_name": "Acme Corp",
  "status": "active"
}
```

### Search Entities
```
POST /api/v1/entitylink/search
```
```json
{
  "query": "Acme",
  "limit": 20,
  "offset": 0
}
```

## Alias Management

### Add Aliases
```
POST /api/v1/entitylink/entities/{entity_id}/aliases
```
```json
[
  {"alias": "Acme Corp", "alias_type": "trading_name", "confirmation_status": "unconfirmed"},
  {"alias": "ACME Inc", "alias_type": "former_name", "confirmation_status": "unconfirmed"}
]
```

**Response:**
```json
{
  "entity_id": "uuid",
  "added": [{"alias": "Acme Corp", "normalized": "ACME CORP", "type": "trading_name", "action": "added"}],
  "updated": [],
  "skipped": []
}
```

### Confirm Alias
```
POST /api/v1/entitylink/aliases/{alias_id}/confirm
```

### Reject Alias
```
POST /api/v1/entitylink/aliases/{alias_id}/reject
```

## Identifier Management

### Add Identifiers
```
POST /api/v1/entitylink/entities/{entity_id}/identifiers
```
```json
[
  {"identifier_type": "gstin", "identifier_value": "29ABCDE1234F1Z5", "jurisdiction": "IN", "is_primary": true},
  {"identifier_type": "pan", "identifier_value": "ABCDE1234F", "jurisdiction": "IN"}
]
```

### Verify Identifier
```
POST /api/v1/entitylink/identifiers/{identifier_id}/verify
```
```json
{
  "verification_status": "verified",
  "verification_source": "government_registry"
}
```

## Address & Contact Management

### Add Addresses
```
POST /api/v1/entitylink/entities/{entity_id}/addresses
```
```json
[
  {
    "address_type": "billing",
    "line1": "123 Main St",
    "line2": "Suite 100",
    "city": "Bangalore",
    "state": "KA",
    "postal_code": "560001",
    "country": "IN",
    "is_primary": true
  }
]
```

### Add Contacts
```
POST /api/v1/entitylink/entities/{entity_id}/contacts
```
```json
[
  {
    "contact_type": "email",
    "value": "billing@acme.com",
    "contact_role": "billing",
    "is_primary": true
  },
  {
    "contact_type": "phone",
    "value": "+91-80-1234-5678",
    "contact_role": "billing"
  }
]
```

### Verify Address/Contact
```
POST /api/v1/entitylink/addresses/{address_id}/verify
POST /api/v1/entitylink/contacts/{contact_id}/verify
```

## Identity Candidate & Matching

### Match Candidate
```
POST /api/v1/entitylink/candidates/{candidate_id}/match
```
```json
{
  "weights": {"identifier": 0.4, "name": 0.25, "address": 0.2, "contact": 0.15},
  "thresholds": {"high": 0.85, "medium": 0.65, "low": 0.4}
}
```

**Response:**
```json
{
  "candidate_id": "uuid",
  "match_category": "high_confidence",
  "composite_score": 0.92,
  "identifier_score": 1.0,
  "name_score": 0.85,
  "address_score": 0.9,
  "contact_score": 0.8,
  "best_entity_id": "uuid",
  "best_entity_name": "Acme Corporation",
  "match_category": "high_confidence",
  "suggested_action": "auto_match",
  "explanation": "Identifier match: exact_validated\nName similarity: strong (0.85)\nAddress: exact"
}
```

### Get Match Explanation
```
POST /api/v1/entitylink/candidates/{candidate_id}/explain
```

**Response:**
```json
{
  "candidate_id": "uuid",
  "candidate_role": "supplier",
  "proposed_entity_id": "uuid",
  "proposed_entity_name": "Acme Corporation",
  "decision": "auto_match",
  "composite_score": 0.92,
  "match_category": "high_confidence",
  "signal_breakdown": {
    "identifier": {"score": 1.0, "type": "exact_validated", "details": {"matched_count": 1, "conflicts": 0}},
    "name": {"score": 0.85, "type": "strong", "details": {"token_jaccard": 0.9, "jaro_winkler": 0.95}},
    "address": {"score": 0.9, "type": "exact", "details": {"city_similarity": 1.0, "state_match": true}}
  },
  "matched_fields": [
    {"field": "identifier:tax_id", "candidate_value": "29ABCDE1234F1Z5", "entity_value": "29ABCDE1234F1Z5", "score": 1.0, "verified": true}
  ],
  "conflicting_fields": [],
  "matching_rules": ["exact_identifier_match:exact_validated", "name_similarity:strong"],
  "negative_evidence": [],
  "suggested_action": "auto_match",
  "suggested_action_reason": "High confidence match (calibrated: 0.92). All signals align: identifier=1.00, name=0.85, address=0.90, contact=0.80. No conflicts detected."
}
```

### Record Match Decision
```
POST /api/v1/entitylink/match-decisions
```
```json
{
  "match_candidate_id": "uuid",
  "action": "confirm",
  "target_entity_id": "uuid",
  "note": "Confirmed by accounting team"
}
```

**Actions:**
- `confirm` - Confirm proposed match
- `reject` - Reject proposed match
- `mark_uncertain` - Flag for further review
- `link_existing` - Link to different existing entity (requires `target_entity_id`)
- `create_new` - Create new entity (requires `new_entity_data`)

## DocumentHub Integration

### Trigger OCR from DocumentHub
```
POST /api/v1/entitylink/documents/{document_id}/process
```

**Response:**
```json
{
  "job_id": "uuid",
  "status": "queued",
  "message": "Document queued for EntityLink processing"
}
```

### Get OCR Status
```
GET /api/v1/entitylink/documents/{document_id}/ocr/status
```

### Get Extraction Results
```
GET /api/v1/entitylink/documents/{document_id}/ocr/extraction
```

## Entity Relationships

### Add Relationship
```
POST /api/v1/entitylink/entities/{entity_id}/relationships
```
```json
{
  "to_entity_id": "uuid",
  "relationship_type": "supplier_customer",
  "direction_context": "from_supplier_to_customer"
}
```

## Merge & Split

### Merge Entities
```
POST /api/v1/entitylink/entities/merge
```
```json
{
  "source_entity_id": "uuid",
  "surviving_entity_id": "uuid",
  "reason": "Duplicate entities from different data sources"
}
```

**Response:**
```json
{
  "merge_id": "uuid",
  "status": "merged"
}
```

### Split Entity
```
POST /api/v1/entitylink/entities/split
```
```json
{
  "original_entity_id": "uuid",
  "split_entity_id": "uuid",
  "merge_history_id": "uuid",
  "moved_records": {
    "aliases": ["alias1", "alias2"],
    "identifiers": ["gstin:29ABCDE1234F1Z5"]
  },
  "reason": "Incorrect merge - different legal entities"
}
```

## Audit History

### Get Entity Audit
```
GET /api/v1/entitylink/entities/{entity_id}/audit?limit=50&offset=0
```

**Response:**
```json
{
  "items": [
    {
      "id": "uuid",
      "event_type": "extraction.field.corrected",
      "outcome": "success",
      "actor_user_id": "uuid",
      "previous_values": {"field": "total", "value": "100.00"},
      "new_values": {"field": "total", "value": "150.00"},
      "reason_code": "field_corrected",
      "occurred_at": "2026-12-08T10:00:00Z",
      "correlation_id": "corr-123"
    }
  ],
  "total": 15,
  "limit": 50,
  "offset": 0
}
```

## Entity Search

### Search Entities
```
POST /api/v1/entitylink/search
```
```json
{
  "query": "Acme",
  "limit": 20,
  "offset": 0
}
```

## Entity Relationships

### Add Relationship
```
POST /api/v1/entitylink/entities/{entity_id}/relationships
```
```json
{
  "to_entity_id": "uuid",
  "relationship_type": "supplier_customer",
  "direction_context": "from_supplier_to_customer",
  "source_document_id": "uuid"
}
```

## Entity Merge & Split

### Merge Entities
```
POST /api/v1/entitylink/entities/merge
```

### Split Entity
```
POST /api/v1/entitylink/entities/split
```

## DocumentHub Integration

### Trigger OCR Processing
```
POST /api/v1/entitylink/documents/{document_id}/process
```

### Get OCR Status
```
GET /api/v1/entitylink/documents/{document_id}/ocr/status
```

### Get Extraction
```
GET /api/v1/entitylink/documents/{document_id}/ocr/extraction
```

### Get Classification
```
GET /api/v1/entitylink/documents/{document_id}/ocr/classification
```

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `entity_not_found` | 404 | Entity not found or not accessible |
| `entity_not_eligible` | 409 | Document not eligible for processing |
| `job_already_exists` | 409 | Idempotency key already used |
| `job_not_found` | 404 | OCR job not found |
| `invalid_job_state` | 409 | Invalid state transition |
| `permission_denied` | 403 | Missing capability |
| `organization_context_required` | 403 | No active organization |
| `authentication_required` | 401 | No valid session |
| `csrf_validation_failed` | 403 | Invalid CSRF token |
| `cross_tenant_access_denied` | 403 | Cross-tenant access attempted |
| `idempotency_conflict` | 409 | Idempotency key reused |

## Rate Limiting
- 100 requests/minute per user for matching operations
- 50 requests/minute for entity creation
- 200 requests/minute for read operations

## Versioning
- API version in URL: `/api/v1/entitylink`
- Schema version in response: `schema_version: "1"`
- Breaking changes require new version path
# EntityLink Data Model

## Overview

The EntityLink data model implements a comprehensive entity resolution system with strict tenant isolation, full provenance tracking, and human-in-the-loop review workflows.

## Entity Relationship Diagram

```
┌─────────────────────┐
│    Organization     │
└──────────┬──────────┘
           │
    ┌──────┼──────┬─────────┬───────────┐
    ▼      ▼      ▼         ▼           ▼
┌─────────┐ ┌───────┐ ┌──────────┐ ┌────────┐ ┌─────────┐
│ Entity  │ │ Alias │ │Identifier│ │ Address │ │ Contact │
└────┬────┘ └───────┘ └──────────┘ └────────┘ └─────────┘
     │
     │    ┌─────────────────┐
     └───►│ IdentityCandidate◄── Document
          └────────┬────────┘
                   │
                   ▼
            ┌─────────────┐
            │MatchCandidate│
            └──────┬──────┘
                   │
          ┌────────┼────────┐
          ▼        ▼        ▼
      ┌────────┐ ┌────────┐ ┌────────┐
      │ Match  │ │ Field  │ │Classification│
      │Decision│ │Review  │ │  Review    │
      └────────┘ └────────┘ └────────┘
```

## Core Tables

### entities
Master business entity record. One entity = one real-world business.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| organization_id | UUID | Tenant (FK → organizations) |
| legal_name | String(255) | Legal registered name |
| normalized_legal_name | String(255) | Uppercase, no punctuation for matching |
| status | String(24) | draft \| active \| inactive \| pending_verification \| under_review \| restricted \| archived |
| verification_status | String(24) | unverified \| partially_verified \| verified \| disputed |
| created_by_user_id | UUID | User who created |
| verified_by_user_id | UUID | User who verified |
| verified_at | DateTime | Verification timestamp |
| data_quality_score | Float | 0.0-1.0 completeness score |
| notes | Text | Internal notes |
| is_deleted | Boolean | Soft delete |
| created_at/updated_at | DateTime | Timestamps |

### entity_roles
Role assignments (supplier, customer, both) per organization.

| Column | Type | Description |
|--------|------|-------------|
| entity_id | UUID | FK → entities |
| organization_id | UUID | Tenant |
| role | String(32) | supplier \| customer \| both |
| status | String(20) | active \| inactive \| suspended |
| supplier_since / customer_since | DateTime | Role start dates |
| credit_limit | String(32) | Decimal string |
| payment_terms | String(64) | e.g., "Net 30" |

### entity_aliases
Trading names, former names, brand names, abbreviations, transliterations, OCR variations.

| Column | Type | Description |
|--------|------|-------------|
| entity_id | UUID | FK → entities |
| alias | String(255) | Raw alias |
| normalized_alias | String(255) | Normalized for matching |
| alias_type | String(32) | trading_name \| former_name \| brand_name \| abbreviation \| transliteration \| ocr_variation \| user_confirmed |
| source | String(64) | manual \| truthocr_extraction \| external_import \| user_confirmed |
| confirmation_status | String(24) | unconfirmed \| confirmed \| rejected |
| confirmed_by_user_id / confirmed_at | - | Confirmation audit |

### entity_identifiers
Tax IDs, registration numbers, external system IDs with format validation per jurisdiction.

| Column | Type | Description |
|--------|------|-------------|
| entity_id | UUID | FK → entities |
| identifier_type | String(64) | gstin \| pan \| cin \| vat \| company_registration \| ein \| siren \| kvk \| bizfile \| external_system_id \| custom |
| identifier_value | String(128) | Raw value |
| normalized_value | String(128) | Uppercase, no separators |
| jurisdiction | String(2) | ISO 3166-1 alpha-2 |
| format_valid | Boolean | Format validation passed |
| verification_status | String(24) | unverified \| format_valid \| verified \| invalid \| expired |
| is_primary | Boolean | Primary for type/jurisdiction |
| expires_at | DateTime | Expiry if applicable |

### entity_addresses
Billing, shipping, registered, branch, operational addresses.

| Column | Type | Description |
|--------|------|-------------|
| entity_id | UUID | FK → entities |
| address_type | String(32) | billing \| shipping \| registered \| branch \| operational \| other |
| line1/line2 | String | Street address |
| city/state_province/postal_code/country | - | Structured components |
| normalized_full | String(512) | Full normalized address for matching |
| is_primary | Boolean | Primary address |
| verified | Boolean | Human-verified |

### entity_contacts
Phone, email, fax, website, contact persons.

| Column | Type | Description |
|--------|------|-------------|
| entity_id | UUID | FK → entities |
| contact_type | String(32) | email \| phone \| fax \| website \| contact_person |
| value/normalized_value | String | Raw and normalized |
| contact_role | String(64) | billing \| shipping \| accounts_payable \| accounts_receivable \| general \| authorized_rep |
| person_name/person_title | String | For contact_person type |
| verified | Boolean | Human-verified |

### entity_relationships
Explicit business relationships. Does NOT auto-merge entities.

| Column | Type | Description |
|--------|------|-------------|
| from_entity_id / to_entity_id | UUID | Directional relationship |
| relationship_type | String(32) | supplier_customer \| parent_subsidiary \| branch \| trading_name \| authorized_rep \| external_system |
| direction_context | String(64) | from_supplier_to_customer \| from_parent_to_subsidiary \| etc. |
| effective_from / effective_to | DateTime | Temporal validity |

## Processing Tables

### identity_candidates
Extracted from TruthOCR extractions. One per role per document.

| Column | Type | Description |
|--------|------|-------------|
| document_id | UUID | Source document |
| structured_extraction_id | UUID | Source extraction |
| extraction_revision | Integer | Revision when generated |
| candidate_role | String(32) | supplier \| customer \| sender \| receiver \| payer \| payee \| party_a \| party_b \| other |
| raw_name / normalized_name | - | Name fields |
| raw_address / normalized_address | - | Address fields |
| raw_tax_id / normalized_tax_id | - | Tax ID fields |
| raw_registration_number | String | Registration number |
| raw_email / raw_phone | - | Contact fields |
| source_page / source_bbox / source_snippet | - | Provenance |
| extraction_confidence | Float | 0.0-1.0 |
| match_status | String(24) | pending \| matched \| no_match \| conflict \| resolved |
| matched_entity_id | UUID | When matched |

### match_candidates
Proposed matches between identity candidates and existing entities.

| Column | Type | Description |
|--------|------|-------------|
| identity_candidate_id | UUID | Source candidate |
| proposed_entity_id | UUID | Target entity |
| match_category | String(24) | high_confidence \| medium_confidence \| low_confidence \| conflicting \| no_match |
| composite_score | Float | 0.0-1.0 (NOT a probability) |
| identifier/name/address/contact_score | Float | Per-signal scores |
| match_type fields | String | exact_validated \| strong \| partial \| conflicting \| etc. |
| conflicting_identifiers/fields | JSONB | Conflicts detected |
| status | String(24) | proposed \| confirmed \| rejected \| uncertain \| superseded |

### match_decisions
Immutable audit record of human review decisions.

| Column | Type | Description |
|--------|------|-------------|
| match_candidate_id | UUID | FK → match_candidates |
| action | String(24) | confirm \| reject \| mark_uncertain \| link_existing \| create_new |
| target_entity_id | UUID | For link_existing |
| new_entity_data | JSONB | For create_new |
| previous_value / corrected_value | Text | Before/after |
| reviewer_user_id | UUID | Who decided |
| note | Text | Reason |

## Lifecycle Tables

### merge_history
Auditable entity merges (source retained, not deleted).

| Column | Type | Description |
|--------|------|-------------|
| source_entity_id / surviving_entity_id | UUID | Merge direction |
| affected_records | JSONB | Snapshot of affected records |
| conflicts | JSONB | Conflicts detected |
| merged_by_user_id / confirmed_by_user_id | UUID | Authorization |
| reversed_at / reversed_by_user_id | - | Reversal tracking |

### split_history
Entity split recovery from incorrect merges.

| Column | Type | Description |
|--------|------|-------------|
| original_entity_id / split_entity_id | UUID | Split entities |
| merge_history_id | UUID | Reference to reversed merge |
| moved_records | JSONB | Records reassigned |
| split_by_user_id / reason | - | Authorization |

### entity_audit_events
Immutable audit trail for all consequential entity operations.

| Column | Type | Description |
|--------|------|-------------|
| entity_id | UUID | Subject entity |
| event_type | String(64) | creation \| field_change \| alias_added \| identifier_verified \| role_changed \| match_confirmed \| merge \| split \| etc. |
| outcome | String(16) | success \| denied \| failure |
| previous_values / new_values | JSONB | Change details |
| reason_code | String(64) | Categorization |

## Job Orchestration

### entitylink_jobs
Orchestration jobs for entity resolution processing.

| Column | Type | Description |
|--------|------|-------------|
| document_id | UUID | Source document |
| organization_id | UUID | Tenant |
| idempotency_key | String(128) | Client retry key |
| status | String(32) | queued \| preparing \| running \| completed \| failed \| cancelled |
| current_stage | String(32) | preparing \| ingestion \| normalization \| matching \| review \| completed |
| error_class / error_detail | - | Failure details |

## Indexing Strategy

### Primary Indexes
- All PKs: UUID with `gen_random_uuid()`
- FK indexes on all foreign keys

### Search Indexes
- `entities`: `(organization_id, normalized_legal_name)` - name search
- `entity_aliases`: `(organization_id, normalized_alias)` - alias search
- `entity_identifiers`: `(organization_id, normalized_value)` - ID search
- `entity_addresses`: `(organization_id, normalized_full)` - address search
- `entity_contacts`: `(organization_id, normalized_value)` - contact search

### RLS Policies (Migration 0018)
All tables enforce tenant isolation via `app.tenant_id` session variable:
```sql
CREATE POLICY "it_tenant_isolation_entities" ON "entities"
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

Child tables inherit authorization from parent:
```sql
CREATE POLICY "it_tenant_isolation_aliases" ON "entity_aliases"
    USING (EXISTS (SELECT 1 FROM entities e WHERE e.id = entity_aliases.entity_id));
```

## Constraints & Validation

### Check Constraints
- Status enums enforced at DB level
- `format_valid` boolean for identifiers
- `verification_status` enums
- `is_primary` uniqueness per entity/type/jurisdiction
- No self-referential relationships (`from_entity_id != to_entity_id`)

### Unique Constraints
- Entity: `(organization_id, document_id, idempotency_key)` for jobs
- EntityRole: `(entity_id, organization_id, role)` where active
- EntityIdentifier: `(entity_id, identifier_type, jurisdiction, normalized_value)`
- EntityContact: `(entity_id, contact_type, normalized_value)`
- EntityRelationship: `(from_entity_id, to_entity_id, relationship_type)`

## Data Quality Scoring

`data_quality_score` (0.0-1.0) computed from:
- Legal name present: 0.15
- At least one role: 0.10
- At least one verified identifier: 0.25
- At least one verified address: 0.15
- At least one verified contact: 0.10
- At least one alias: 0.05
- At least one relationship: 0.05
- No conflicting identifiers: 0.15

## Provenance Tracking

Every entity attribute maintains:
- `source`: manual \| truthocr_extraction \| external_import \| user_confirmed
- `source_document_id`: Link to source document
- `source_extraction_revision`: Extraction revision
- `created_by_user_id` / `verified_by_user_id`: Human attribution
- `extraction_confidence`: 0.0-1.0 from TruthOCR

This enables full traceability from entity attribute → extraction → document → original file.
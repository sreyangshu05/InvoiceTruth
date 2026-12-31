# Phase 14 — EvidenceVault: Repository Audit & Implementation Blueprint

## 1. Repository Audit

### 1.1 Authentication & Authorization Infrastructure
**Current State:**
- **User Model**: `User` (id, email, account_status, verification_state, external_identity_issuer/subject)
- **Organization Model**: `Organization` (id, name, slug, status, timezone, default_currency)
- **Membership Model**: `Membership` (user_id, organization_id, role, status)
- **Role Model**: `Role` (name, organization_id, description, is_system)
- **RolePermission Model**: `RolePermission` (role_id, permission)
- **Permissions**: 58+ organization-level permissions defined in `ORGANIZATION_PERMISSIONS`
- **Authorization Service**: `AuthorizationService.has_capability(user_id, organization_id, capability)` checks role permissions via SQL joins
- **Session Management**: `BrowserSession` with CSRF protection, `OidcLoginTransaction`
- **Tenant Context**: `TenantContext` resolves organization membership for requests

### 1.2 Multi-Tenant Organization Architecture
**Current State:**
- Organizations are independent security boundaries
- Membership mediates user-organization access
- Roles are organization-scoped (or system-wide)
- Soft-delete pattern on all mutable tables
- RLS-ready schema with organization_id on all tenant tables

### 1.3 Database Architecture
**Current State:**
- SQLAlchemy 2.0 with async/sync support
- PostgreSQL production / SQLite testing
- Custom types: `JSONBType` (cross-database JSON), `UUIDType` (cross-database UUID)
- Base model with `id` (UUID), `created_at`, `updated_at`, `is_deleted`, `deleted_at`
- Soft-delete pattern with partial unique indexes
- Check constraints for enum-like fields
- Comprehensive indexing strategy

### 1.4 Existing Modules & Integration Points

| Module | Key Entities | Evidence/Provenance Integration |
|--------|--------------|----------------------------------|
| **DocumentHub** | `Document` | Original file storage, SHA-256 checksums, lifecycle states, audit events (`DocumentAuditEvent`) |
| **TruthOCR** | `StructuredExtraction`, `FieldExtraction`, `ReviewDecision` | Field-level provenance (`FieldProvenance`), extraction provenance summary, review decisions |
| **EntityLink** | `Entity`, `EntityAuditEvent` | Entity audit trail with field changes, identifier changes, relationship changes |
| **PurchaseVerify** | `PurchaseOrder`, `PurchaseInvoice`, `VerificationFinding`, `VerificationDecision` | Invoice-PO matches, verification findings with evidence references |
| **DeliveryProof** | `Shipment`, `GoodsReceipt`, `AcceptanceRecord` | Delivery evidence, receipt acceptance, discrepancy tracking |
| **PayMatch** | `PaymentObligation`, `PaymentRecord`, `PaymentAllocation`, `BankTransaction`, `PaymentAuditEvent` | Payment evidence, allocation audit trail, settlement verification |
| **DiscrepancyIQ** | `DetectionRule`, `DetectionRun`, `DiscrepancyFinding`, `InvestigationCase`, `DiscrepancyAuditEvent` | Detection runs with snapshots, findings with evidence references, investigation audit trail |
| **WorkflowFlow** | `WorkflowExecution`, `ApprovalRequest`, `WorkflowAuditEvent` | Workflow execution audit, approval decisions with evidence |

### 1.5 Background Job Processing
**Current State:**
- `Job` table with idempotency keys, payload/result JSONB, retry logic
- `OutboxMessage` / `InboxMessage` for event-driven patterns
- `DeadLetterJob` for failed jobs
- Worker with polling, concurrency control, visibility timeout
- Transactional outbox pattern supported

### 1.6 Existing Audit Infrastructure

| Audit Table | Scope | Key Features |
|-------------|-------|--------------|
| `DocumentAuditEvent` | Document operations | `event_type` (18 types), `outcome`, `correlation_id`, `reason_code` |
| `IdentityAuditEvent` | Identity operations | 14 event types, no credential/contact payload |
| `EntityAuditEvent` | EntityLink operations | Previous/new values, field/identifier/alias/relationship changes |
| `PaymentAuditEvent` | PayMatch operations | 28 event types, entity_type/entity_id, before/after values |
| `DiscrepancyAuditEvent` | DiscrepancyIQ operations | Entity type/entity_id, previous/new values, actor_role |
| `WorkflowAuditEvent` | WorkflowFlow operations | 30 action types, definition/version/execution/task/approval references |
| `PaymentAuditEvent` | PayMatch | Entity-level audit with before/after values |

### 1.7 Existing Evidence References

| Module | Evidence Reference Pattern |
|--------|----------------------------|
| **TruthOCR** | `FieldProvenance` with `source_page`, `source_bbox`, `source_snippet`, `extraction_method`, `provider`, `confidence` |
| **EntityLink** | `EntityAuditEvent` with `previous_values`, `new_values` |
| **PurchaseVerify** | `VerificationFinding` with `evidence_references` |
| **DeliveryProof** | Evidence linked to `GoodsReceipt`, `AcceptanceRecord` |
| **PayMatch** | `PaymentEvidence` with `document_id`, `evidence_type`, `extracted_amount` |
| **DiscrepancyIQ** | `EvidenceReference` linked to `DiscrepancyFinding` |
| **WorkflowFlow** | `WorkflowTaskEvidence` linked to tasks |

### 1.8 Missing Evidence Management Capabilities

1. **No centralized evidence registry** - Evidence references scattered across modules
2. **No unified provenance chain** - Cannot trace from financial decision back to original document
3. **No cryptographic integrity verification** - Checksums exist but not verified systematically
4. **No tamper-evident audit chain** - Audit events are append-only but not cryptographically chained
5. **No evidence versioning** - Original vs derivative not distinguished systematically
6. **No legal hold/preservation** - No mechanism to prevent deletion during disputes
7. **No evidence bundles/exports** - Cannot export complete evidence packages for audits
8. **No retention policies** - No configurable retention with legal hold overrides
9. **No cross-module evidence graph** - Cannot navigate from payment → invoice → PO → delivery
9. **No evidence access monitoring** - No access logging for sensitive evidence
10. **No verification framework** - No framework for byte-level integrity, source auth, signature verification

---

## 2. Evidence Dependency Map

```
┌─────────────────────────────────────────────────────────────────┐
│                      EVIDENCEVAULT CORE                          │
├─────────────────────────────────────────────────────────────────┤
│  EvidenceRecord ← EvidenceReference ← EvidenceVersion           │
│         │                │                   │                   │
│         ▼                ▼                   ▼                   │
│  EvidenceDerivative ← EvidenceRelationship ← EvidenceCollection │
│         │                │                   │                   │
│         ▼                ▼                   ▼                   │
│  EvidenceBundle ← EvidenceVerification ← EvidenceAccessEvent    │
│                                                      │          │
│  IntegrityCheckpoint ← AuditChain ← AuditEvent ←────────────────┘
│         │                                                     │
│  RetentionPolicy ← LegalHold ← EvidenceExport                │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CROSS-MODULE INTEGRATIONS                     │
├─────────────────────────────────────────────────────────────────┤
│  DocumentHub  ──→ Original documents, versions, checksums       │
│  TruthOCR     ──→ Field provenance, extraction versions         │
│  EntityLink   ──→ Entity audit trail                            │
│  PurchaseVerify ──→ PO/Invoice matches, verification decisions  │
│  DeliveryProof ──→ Receipts, acceptances, discrepancies         │
│  PayMatch     ──→ Payment evidence, allocations, settlements    │
│  DiscrepancyIQ ──→ Detection runs, findings, investigations     │
│  WorkflowFlow ──→ Workflow executions, approval decisions       │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. EvidenceVault Architecture

### 3.1 Domain Boundaries

| Domain | Responsibility | Key Models |
|--------|---------------|------------|
| **Registration** | Central evidence registration | EvidenceRecord, EvidenceReference |
| **Versioning** | Original vs derivatives | EvidenceVersion, EvidenceDerivative |
| **Provenance** | Chain of custody | EvidenceRelationship, Provenance metadata |
| **Integrity** | Cryptographic verification | EvidenceVerification, IntegrityCheckpoint |
| **Audit** | Tamper-evident trail | AuditEvent, AuditChain, IntegrityCheckpoint |
| **Governance** | Retention, legal hold | RetentionPolicy, LegalHold, EvidenceExport |
| **Access** | Permissions, monitoring | EvidenceAccessEvent |

### 3.2 Architectural Principles

1. **Single Source of Truth** - DocumentHub owns original binaries; EvidenceVault registers references
2. **Provenance First** - Every evidence record traces to original source
3. **Version Integrity** - Originals never modified; derivatives track parent
4. **Cryptographic Integrity** - SHA-256 for content, hash chains for audit
5. **Append-Only Audit** - Immutable events, hash-chained for tamper evidence
6. **Tenant Isolation** - All records scoped to organization_id with RLS
7. **Governance by Default** - Retention, legal hold, access controls built-in
8. **Export Verifiability** - Manifests with checksums for every export

---

## 4. Database Implementation Plan

### 4.1 Core Tables (in dependency order)

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `evidence_records` | Central evidence registry | id, organization_id, source_module, source_entity_type, source_entity_id, document_id, evidence_type, category, status, registered_by_user_id, registered_at |
| `evidence_references` | Links to source modules | id, evidence_record_id, source_module, source_entity_type, source_entity_id, reference_key, reference_metadata |
| `evidence_versions` | Version history | id, evidence_record_id, version_number, parent_version_id, version_type, document_id, checksum_sha256, registered_by_user_id |
| `evidence_derivatives` | Derivative tracking | id, evidence_record_id, parent_version_id, derivative_type, document_id, transformation_metadata |
| `evidence_relationships` | Evidence graph | id, source_evidence_id, target_evidence_id, relationship_type, created_by_user_id, metadata |
| `evidence_collections` | Evidence groupings | id, organization_id, name, description, created_by_user_id |
| `evidence_collection_items` | Collection membership | id, collection_id, evidence_record_id, added_by_user_id, annotation |
| `evidence_verifications` | Integrity checks | id, evidence_record_id, verification_type, status, checksum_sha256, verified_by_user_id, verified_at |
| `evidence_access_events` | Access logging | id, evidence_record_id, actor_user_id, access_type, outcome, correlation_id, occurred_at |
| `audit_events` | Centralized audit | id, organization_id, actor_user_id, actor_type, action, resource_type, resource_id, outcome, correlation_id, details, occurred_at |
| `audit_chain` | Hash chain | id, audit_event_id, chain_id, previous_hash, current_hash, sequence_number, occurred_at |
| `integrity_checkpoints` | Verification points | id, chain_id, checkpoint_hash, sequence_number, anchored_at, external_reference |
| `retention_policies` | Retention rules | id, organization_id, evidence_category, retention_days, legal_hold_exempt, created_by_user_id |
| `legal_holds` | Preservation orders | id, organization_id, name, reason, scope_definition, requested_by_user_id, approved_by_user_id, starts_at, ends_at, status |
| `evidence_exports` | Export packages | id, organization_id, export_type, status, manifest_checksum, requested_by_user_id, completed_at |
| `evidence_export_items` | Export contents | id, export_id, evidence_record_id, evidence_version_id, manifest_sequence, checksum_sha256 |

### 4.2 Index Strategy
- Tenant-scoped: `organization_id` + status/date composites
- Evidence lookup: `evidence_record_id` + `version_number`
- Provenance: `source_module` + `source_entity_type` + `source_entity_id`
- Audit: `correlation_id`, `actor_user_id`, `occurred_at`
- Chain: `chain_id` + `sequence_number`
- Access: `actor_user_id` + `occurred_at`

### 4.3 Constraints
- Check constraints for all enum-like fields
- Unique constraints for idempotency keys
- Foreign keys with appropriate CASCADE/RESTRICT/SET NULL
- Partial unique indexes for soft-delete patterns

---

## 5. API Implementation Plan

### 5.1 Route Structure
```
/api/v1/evidencevault/
├── records/
│   ├── POST   /                          # Register evidence
│   ├── GET    /                          # List evidence
│   ├── GET    /{record_id}               # Get evidence detail
│   ├── PATCH  /{record_id}               # Update metadata
│   ├── POST   /{record_id}/versions      # Create new version
│   ├── GET    /{record_id}/versions      # List versions
│   ├── GET    /{record_id}/provenance    # Get provenance chain
│   ├── GET    /{record_id}/relationships # Get relationships
│   ├── POST   /{record_id}/verify        # Trigger verification
│   └── GET    /{record_id}/access-log    # Access history
├── references/
│   ├── POST   /                          # Register reference
│   └── GET    /{record_id}               # Get references
├── versions/
│   ├── GET    /{version_id}              # Get version
│   ├── GET    /{version_id}/derivatives  # List derivatives
├── relationships/
│   ├── POST   /                          # Create relationship
│   ├── GET    /{record_id}               # Get relationships
│   └── DELETE /{relationship_id}         # Remove relationship
├── collections/
│   ├── POST   /                          # Create collection
│   ├── GET    /                          # List collections
│   ├── GET    /{collection_id}           # Get collection
│   ├── POST   /{collection_id}/items     # Add evidence
│   └── DELETE /{collection_id}/items/{item_id}
├── verification/
│   ├── POST   /check                     # Verify integrity
│   ├── GET    /{verification_id}         # Get result
│   └── GET    /{record_id}/history       # Verification history
├── audit/
│   ├── GET    /events                    # Query audit events
│   ├── GET    /chain/{chain_id}          # Get chain
│   ├── GET    /checkpoints               # List checkpoints
│   └── POST   /verify-chain              # Verify chain
├── retention/
│   ├── POST   /policies                  # Create policy
│   ├── GET    /policies                  # List policies
│   ├── PATCH  /policies/{policy_id}      # Update policy
│   ├── POST   /holds                     # Create legal hold
│   ├── GET    /holds                     # List holds
│   └── PATCH  /holds/{hold_id}           # Update hold
├── exports/
│   ├── POST   /                          # Create export
│   ├── GET    /                          # List exports
│   ├── GET    /{export_id}               # Get export
│   ├── GET    /{export_id}/download      # Download package
│   └── POST   /{export_id}/verify        # Verify manifest
└── dashboard/
    ├── GET    /overview                  # Dashboard stats
    ├── GET    /integrity                 # Integrity status
    ├── GET    /access                    # Access monitoring
    └── GET    /retention                 # Retention status
```

---

## 6. Security Requirements

### 6.1 Authorization Matrix

| Resource | Read | Create | Update | Delete | Export |
|----------|------|--------|--------|--------|--------|
| EvidenceRecord | evidence.read | evidence.register | evidence.manage | evidence.manage | evidence.export |
| EvidenceVersion | evidence.read | evidence.register | - | - | evidence.export |
| EvidenceReference | evidence.read | evidence.register | - | evidence.manage | - |
| EvidenceRelationship | evidence.read | evidence.manage | - | evidence.manage | - |
| AuditEvent | audit.read | - | - | - | audit.export |
| IntegrityCheckpoint | audit.read | - | - | - | - |
| RetentionPolicy | retention.read | retention.manage | retention.manage | retention.manage | - |
| LegalHold | legal_hold.read | legal_hold.manage | legal_hold.manage | - | - |
| EvidenceExport | evidence.export | evidence.export | - | - | evidence.export |

### 6.2 Audit Requirements
- All registration changes audited
- All integrity verifications audited
- All access to restricted evidence audited
- All legal hold actions audited
- All export actions audited with manifest
- All privileged operations (deletion, retention changes) audited

### 6.3 Cryptographic Requirements
- SHA-256 for content checksums
- HMAC-SHA256 for audit chain (or approved alternative)
- Deterministic serialization for hash chain
- Approved key management for any signatures
- External checkpoint anchoring capability

---

## 7. Testing Strategy

### 7.1 Unit Tests
- Evidence registration idempotency
- Version creation and parent linking
- Derivative-to-original relationship integrity
- Checksum calculation and mismatch detection
- Provenance chain reconstruction
- Relationship graph traversal
- Verification type coverage (integrity, source, signature, consistency)
- Retention policy evaluation with legal hold
- Legal hold enforcement (blocks deletion)
- Export manifest generation and verification
- Audit chain hash calculation and verification
- Broken chain detection
- Checkpoint creation and verification
- Concurrent audit event insertion safety

### 7.2 Integration Tests
- Evidence registration → version → derivative → relationship
- DocumentHub → EvidenceRecord → EvidenceVersion chain
- TruthOCR → EvidenceReference → EvidenceRecord
- PurchaseVerify → EvidenceRecord → EvidenceBundle
- PayMatch → EvidenceRecord → EvidenceExport
- DiscrepancyIQ → EvidenceRecord → EvidenceExport
- WorkflowFlow → EvidenceRecord → AuditEvent
- Cross-module trace: Payment → Invoice → PO → Delivery
- Legal hold creation → blocks deletion → release → allows deletion
- Retention expiry → archives evidence → preserves audit
- Export generation → manifest verification → download
- Audit chain verification → broken chain detection
- Concurrent audit event insertion → chain integrity
- Checkpoint generation → external verification

### 7.3 Security Tests
- Unauthorized evidence access attempts
- Cross-tenant data access attempts
- Audit event tampering attempts
- Chain rewriting attempts
- Legal hold bypass attempts
- Retention policy bypass attempts
- Export without permission
- Evidence access after permission revocation

---

## 8. Sequential Implementation Roadmap

### Phase 1: Foundation (P14-002 to P14-004)
1. **P14-002** - Evidence domain model design
2. **P14-003** - Database schema & migrations
3. **P14-004** - Evidence lifecycle & state engine

### Phase 2: Registration & Preservation (P14-005 to P14-011)
4. **P14-005** - Centralized registration service
5. **P14-006** - Original evidence preservation
6. **P14-007** - Evidence versioning & derivatives
7. **P14-008** - Checksum & integrity engine
8. **P14-009** - Provenance & chain-of-custody
9. **P14-010** - Authenticity indicators & verification

### Phase 3: Relationships & Traceability (P14-012 to P14-018)
10. **P14-011** - Evidence relationship graph
11. **P14-012** - Invoice/procurement traceability
11. **P14-013** - Delivery/service traceability
12. **P14-014** - Payment/bank traceability
13. **P14-015** - Discrepancy/investigation traceability
14. **P14-016** - Workflow/approval traceability
15. **P14-017** - Cross-module financial timeline

### Phase 4: Audit & Tamper Evidence (P14-019 to P14-024)
16. **P14-018** - Centralized audit architecture
17. **P14-019** - Append-only audit engine
18. **P14-020** - Cryptographic hash chain
19. **P14-021** - Integrity checkpoints
20. **P14-022** - Audit governance
21. **P14-023** - System/integration activity audit

### Phase 5: Access, Retention & Governance (P14-025 to P14-029)
22. **P14-024** - Access control & permissions
23. **P14-025** - Access monitoring & data protection
24. **P14-026** - Retention policy engine
25. **P14-027** - Legal hold management
26. **P14-028** - Archival & disposal

### Phase 6: Bundles, Exports & Reports (P14-030 to P14-033)
27. **P14-029** - Evidence collections & bundles
28. **P14-030** - Export package generator
29. **P14-031** - Export manifest & verification
30. **P14-032** - Investigation/audit report generator

### Phase 7: User Experience (P14-034 to P14-038)
31. **P14-033** - EvidenceVault dashboard
32. **P14-034** - Central evidence library
33. **P14-035** - Evidence detail & provenance workspace
34. **P14-036** - Audit explorer & integrity dashboard
35. **P14-037** - Financial evidence graph

### Phase 8: Integration & Validation (P14-039 to P14-042)
36. **P14-038** - Cross-module integration
37. **P14-039** - Security, privacy & key management
38. **P14-040** - Automated testing & validation
39. **P14-041** - Final validation, documentation & handoff

---

## 9. Key Implementation Decisions

1. **No Duplicate Storage** - EvidenceVault references DocumentHub documents; never duplicates binaries
2. **DocumentHub Owns Storage** - All binary content, versions, checksums in DocumentHub
3. **EvidenceVault Owns Relationships** - Provenance, versions, derivatives, audit, governance
4. **Event Sourcing for Audit** - All audit events append-only, hash-chained
5. **Deterministic Hash Chain** - Canonical serialization, previous hash inclusion
6. **External Checkpoint Anchoring** - Support for external storage of checkpoints
7. **Legal Hold Blocks Deletion** - Checked at every deletion path
8. **Retention Evaluated at Access** - Not just at scheduled jobs
9. **Export Manifests Always** - Every export includes verifiable manifest
9. **Cross-Module References via EvidenceRecord** - Single integration point

---

*Document Version: 1.1*  
*Status: Implemented (10 routers wired in `api/app.py`, migrations `0023_evidencevault.py`, `0039_evidence_version_parent_column.py`, `0052_evidence_governance_permissions.py`, verified by `test_evidencevault.py` & `test_evidence_governance_controls.py`)*  
*Updated: 2026-12-29*
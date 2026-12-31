# DeliveryProof Security Documentation

## Overview

Security architecture for the DeliveryProof module implementing defense-in-depth: Row-Level Security (RLS), Role-Based Access Control (RBAC), audit trails, evidence integrity, and secure integration patterns.

---

## Threat Model

### Assets

| Asset | Classification | Impact if Compromised |
|-------|----------------|----------------------|
| Shipment Records | Confidential | Supply chain exposure, supplier relationships |
| GRN Records | Confidential | Inventory accuracy, financial liability |
| Inspection Records | Confidential | Quality compliance, liability |
| Acceptance Decisions | Critical | Payment authorization, legal liability |
| Service Work Records | Confidential | Service provider contracts, billing |
| Evidence Documents | Critical | Legal evidence, audit compliance |
| Verification Findings | Internal | Process integrity, audit compliance |
| Audit Trail | Critical | Regulatory compliance, forensic capability |

### Threat Actors

| Actor | Motivation | Capability |
|-------|------------|------------|
| External Attacker | Financial gain, data theft | Network, application exploits |
| Malicious Insider | Fraud, sabotage | Legitimate access, elevated privileges |
| Compromised Service Account | Lateral movement | Service-to-service auth |
| Supplier | Invoice/delivery fraud | Document upload, portal access |
| Carrier | Delivery fraud | Tracking system access |

### Attack Vectors

1. **Tenant Isolation Bypass** - Access other org's delivery data
2. **Privilege Escalation** - Approve own GRNs, bypass inspection/acceptance
3. **Delivery Fraud** - Fake GRNs, duplicate receipts, false acceptances
4. **Evidence Tampering** - Modify OCR extractions, forge signatures
5. **Data Exfiltration** - Bulk download supplier/delivery data
6. **Audit Trail Tampering** - Hide fraudulent activity
7. **Carrier Impersonation** - Submit fake delivery events
8. **Supplier Impersonation** - Submit fake shipments/work records

---

## Row-Level Security (RLS)

### Policy Model

All delivery tables enforce tenant isolation via `organization_id`:

```sql
-- Base policy (applied to all delivery tables)
CREATE POLICY tenant_isolation ON {table}
    USING (organization_id = current_tenant_id())
    WITH CHECK (organization_id = current_tenant_id());

-- Helper function
CREATE OR REPLACE FUNCTION current_tenant_id() RETURNS uuid AS $$
    SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid;
$$ LANGUAGE sql STABLE;
```

### Tables with RLS

| Table | RLS Policy | Notes |
|-------|------------|-------|
| `shipments` | ✅ | Org-scoped |
| `shipment_items` | ✅ | Via shipment FK |
| `shipment_events` | ✅ | Via shipment FK |
| `delivery_events` | ✅ | Org-scoped |
| `delivery_event_sources` | ✅ | Via delivery_event FK |
| `inspection_records` | ✅ | Via GRN FK |
| `acceptance_records` | ✅ | Via GRN FK |
| `service_agreements` | ✅ | Org-scoped |
| `service_milestones` | ✅ | Via agreement FK |
| `service_work_records` | ✅ | Org-scoped |
| `service_acceptances` | ✅ | Via work/milestone FK |
| `delivery_evidence` | ✅ | Org-scoped |
| `evidence_mappings` | ✅ | Org-scoped |
| `evidence_provenance` | ✅ | Via evidence FK |
| `delivery_timeline_events` | ✅ | Org-scoped |
| `event_source_reliability` | ✅ | Org-scoped |
| `delivery_verification_jobs` | ✅ | Org-scoped |
| `delivery_match_results` | ✅ | Org-scoped |
| `fulfilment_reconciliation` | ✅ | Org-scoped |
| `delivery_discrepancies` | ✅ | Org-scoped |
| `delivery_verification_decisions` | ✅ | Org-scoped |
| `delivery_audit_events` | ✅ | Org-scoped |
| `delivery_status_history` | ✅ | Org-scoped |

### RLS Enforcement Points

```python
# Middleware sets tenant context per request
@app.middleware("http")
async def set_tenant_context(request: Request, call_next):
    tenant_id = get_tenant_from_token(request.auth)
    # Set PostgreSQL session variable
    await db.execute(text("SET LOCAL app.tenant_id = :tid"), {"tid": str(tenant_id)})
    response = await call_next(request)
    await db.execute(text("RESET app.tenant_id"))
    return response

# All queries automatically filtered
# No need for explicit WHERE organization_id = :org_id
```

### RLS Testing

```python
def test_rls_isolation():
    # User from org_a
    with tenant_context(org_a):
        shipment_a = create_shipment(organization_id=org_a)
    
    # User from org_b tries to access
    with tenant_context(org_b):
        shipment = db.query(Shipment).filter_by(id=shipment_a.id).first()
        assert shipment is None  # RLS blocks access
    
    # Admin bypass (if implemented)
    with tenant_context(admin, bypass_rls=True):
        shipment = db.query(Shipment).filter_by(id=shipment_a.id).first()
        assert shipment is not None
```

---

## Role-Based Access Control (RBAC)

### Capability Model

Capabilities follow pattern: `delivery.{resource}.{action}`

### Capabilities

| Capability | Description | Default Roles |
|------------|-------------|---------------|
| `delivery.shipment.create` | Create shipment records | Procurement Officer |
| `delivery.shipment.read` | View shipments | Member |
| `delivery.shipment.update` | Edit shipments | Procurement Officer |
| `delivery.shipment.cancel` | Cancel shipments | Procurement Officer |
| `delivery.carrier_event.record` | Record carrier events | System / Carrier Portal |
| `delivery.grn.create` | Create GRNs | Warehouse Staff |
| `delivery.grn.read` | View GRNs | Member |
| `delivery.grn.update` | Update GRN status | Warehouse Staff |
| `delivery.receipt.record` | Record receipt quantities | Warehouse Staff |
| `delivery.inspection.perform` | Perform inspections | Quality Inspector |
| `delivery.inspection.read` | View inspections | Member |
| `delivery.acceptance.decide` | Accept/reject goods | Authorized Reviewer |
| `delivery.acceptance.read` | View acceptances | Member |
| `delivery.service_agreement.create` | Create service agreements | Procurement Officer |
| `delivery.service_agreement.read` | View service agreements | Member |
| `delivery.service_work.submit` | Submit service work | Service Provider |
| `delivery.service_work.read` | View service work | Member |
| `delivery.service.accept` | Accept/reject service | Authorized Reviewer |
| `delivery.verification.run` | Run verification jobs | Verification Engineer |
| `delivery.verification.read` | View verification results | Member |
| `delivery.evidence.classify` | Classify/review evidence | Evidence Analyst |
| `delivery.evidence.map` | Map evidence to records | Evidence Analyst |
| `delivery.discrepancy.read` | View discrepancies | Member |
| `delivery.discrepancy.resolve` | Resolve discrepancies | Procurement Manager |
| `delivery.discrepancy.escalate` | Escalate discrepancies | Procurement Director |
| `delivery.timeline.read` | View delivery timelines | Member |
| `delivery.dashboard.view` | View dashboard | Manager |
| `delivery.audit.view` | View audit trail | Auditor, Admin |
| `delivery.config.manage` | Manage verification config | Admin |

### Role Definitions

```python
ROLE_CAPABILITIES = {
    "Warehouse Staff": [
        "delivery.grn.create",
        "delivery.grn.read",
        "delivery.grn.update",
        "delivery.receipt.record",
        "delivery.inspection.read",
        "delivery.shipment.read",
    ],
    "Quality Inspector": [
        "delivery.inspection.perform",
        "delivery.inspection.read",
        "delivery.grn.read",
        "delivery.acceptance.read",
    ],
    "Procurement Officer": [
        "delivery.shipment.create",
        "delivery.shipment.read",
        "delivery.shipment.update",
        "delivery.shipment.cancel",
        "delivery.grn.read",
        "delivery.grn.update",
        "delivery.service_agreement.create",
        "delivery.service_agreement.read",
        "delivery.verification.run",
    ],
    "Authorized Reviewer": [
        "delivery.acceptance.decide",
        "delivery.acceptance.read",
        "delivery.inspection.read",
        "delivery.grn.read",
        "delivery.service.accept",
        "delivery.discrepancy.read",
    ],
    "Procurement Manager": [
        "delivery.discrepancy.read",
        "delivery.discrepancy.resolve",
        "delivery.dashboard.view",
        "delivery.audit.view",
    ],
    "Procurement Director": [
        "delivery.discrepancy.escalate",
        "delivery.dashboard.view",
        "delivery.audit.view",
    ],
    "Verification Engineer": [
        "delivery.verification.run",
        "delivery.verification.read",
        "delivery.evidence.classify",
        "delivery.evidence.map",
    ],
    "Evidence Analyst": [
        "delivery.evidence.classify",
        "delivery.evidence.map",
        "delivery.evidence.read",
    ],
    "Auditor": [
        "delivery.audit.view",
        "delivery.dashboard.view",
        "delivery.*.read",
    ],
    "Admin": [
        "delivery.*",
    ],
}
```

### Permission Enforcement

```python
# FastAPI dependency
async def require_capability(capability: str):
    def dependency(current_user: User = Depends(get_current_user)):
        user_caps = get_user_capabilities(current_user, current_org)
        if capability not in user_caps and "delivery.*" not in user_caps:
            raise HTTPException(403, f"Requires capability: {capability}")
        return current_user
    return dependency

# Usage
@router.post("/grns", dependencies=[Depends(require_capability("delivery.grn.create"))])
async def create_grn(...):
    ...
```

---

## Approval Workflow Security

### Segregation of Duties

```python
# Enforced at workflow level
class AcceptanceRules:
    @staticmethod
    def validate_acceptance_authority(grn: GoodsReceiptNote, reviewer: User) -> bool:
        # Creator cannot accept
        if grn.received_by_user_id == reviewer.id:
            return False
        
        # Inspector cannot accept their own inspection
        inspections = get_inspections_for_grn(grn.id)
        if any(i.inspector_user_id == reviewer.id for i in inspections):
            return False
        
        # Check capability
        return has_capability(reviewer, "delivery.acceptance.decide")
    
    @staticmethod
    def validate_inspection_authority(grn: GoodsReceiptNote, inspector: User) -> bool:
        # Receiver cannot inspect their own receipt
        if grn.received_by_user_id == inspector.id:
            return False
        
        return has_capability(inspector, "delivery.inspection.perform")
```

---

## Audit Trail

### Immutable Audit Events

```python
class DeliveryAuditEvent(Base):
    __tablename__ = "delivery_audit_events"
    
    id = Column(UUID, primary_key=True, default=gen_random_uuid())
    event_type = Column(String(64), nullable=False, index=True)
    actor_user_id = Column(UUID, ForeignKey("users.id"), nullable=True)
    organization_id = Column(UUID, ForeignKey("organizations.id"), nullable=False)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(UUID, nullable=False)
    correlation_id = Column(String(64), nullable=True, index=True)
    reason_code = Column(String(64))
    previous_values = Column(JSONB)
    new_values = Column(JSONB)
    outcome = Column(String(16), nullable=False)  # success | denied | failure
    occurred_at = Column(DateTime(timezone=True), default=func.now())
```

### Events Logged

| Event Type | Trigger | Data Captured |
|------------|---------|---------------|
| `shipment_created` | POST /shipments | Full shipment snapshot |
| `shipment_dispatched` | PATCH status=dispatched | Carrier, tracking, dispatch date |
| `carrier_event_recorded` | POST /shipments/{id}/events | Event details, source |
| `delivery_event_recorded` | POST /delivery-events | Carrier claim details |
| `grn_created` | POST /grns | Full GRN snapshot |
| `receipt_recorded` | PATCH /grns/{id}/items | Quantities, conditions |
| `inspection_performed` | POST /grns/{id}/inspections | Results, defects, photos |
| `acceptance_decided` | POST /grns/{id}/accept | Decision, quantities, reviewer |
| `service_work_submitted` | POST /service-work | Work details, evidence |
| `service_accepted` | POST /service-work/{id}/accept | Decision, value, reviewer |
| `evidence_ingested` | POST /evidence (via OCR) | Document, classification |
| `evidence_mapped` | POST /evidence/{id}/mappings | Mapping details |
| `verification_run` | POST /verification/run | Job config, results |
| `discrepancy_created` | Verification engine | Finding details |
| `decision_made` | POST /discrepancies/{id}/resolve | Resolution, amount |
| `timeline_reconstructed` | Timeline engine | Event count, conflicts |

---

## Evidence Integrity

### Checksums

```python
# DocumentHub: Original file SHA-256 stored
document.checksum_sha256 = calculate_sha256(file_bytes)

# Evidence: Extracted JSON SHA-256 stored
evidence.evidence_checksum_sha256 = calculate_sha256(serialize_evidence(evidence))

# Provenance: Tracks both
provenance.document_checksum_sha256 = document.checksum_sha256
provenance.evidence_checksum_sha256 = evidence.evidence_checksum_sha256
```

### Integrity Verification

```python
def verify_evidence_integrity(evidence_id: UUID) -> IntegrityResult:
    provenance = get_evidence_provenance(evidence_id)
    evidence = get_delivery_evidence(evidence_id)
    
    # 1. Verify document checksum
    document = document_repository.get(provenance.original_document_id)
    current_doc_checksum = calculate_sha256(document.get_bytes())
    doc_verified = current_doc_checksum == provenance.document_checksum_sha256
    
    # 2. Verify evidence checksum
    evidence_json = serialize_evidence(evidence)
    current_evidence_checksum = calculate_sha256(evidence_json.encode())
    evidence_verified = current_evidence_checksum == provenance.evidence_checksum_sha256
    
    # 3. Determine result
    if not doc_verified:
        result = "corrupted"
    elif not evidence_verified:
        result = "modified"
    else:
        result = "verified"
    
    # Update provenance
    provenance.last_integrity_check_at = datetime.now(timezone.utc)
    provenance.integrity_check_result = result
    provenance.evidence_modified = not (doc_verified and evidence_verified)
    
    return IntegrityResult(...)
```

### Authenticity Indicators (NOT Truth Verification)

```json
{
  "has_original_document": true,
  "checksum_verified": true,
  "signature_detected": false,
  "known_supplier_template": false,
  "source_system_verified": false,
  "extraction_consistent": true,
  "no_tampering_detected": true,
  "timestamp_consistent": true
}
```

**Required UI Disclosure:**
```
⚠️ AUTHENTICITY NOTICE
This evidence has an authenticity score of 0.65/1.00 based on:
✅ Original document verified
✅ Checksum verified
⚠️ Signature NOT detected
⚠️ Supplier template NOT recognized
⚠️ Source system NOT verified

This score indicates evidence integrity, NOT factual truth.
A high score means the document hasn't been tampered with;
it does NOT prove the delivery actually occurred.
```

---

## Data Protection

### Encryption

| Data | At Rest | In Transit |
|------|---------|------------|
| Database | PostgreSQL TDE / Volume encryption | TLS 1.3 |
| Document storage | S3 SSE-S3 / SSE-KMS | HTTPS |
| API payloads | N/A | TLS 1.3 |
| Audit logs | Append-only, WAL | TLS 1.3 |

### PII Handling

```python
# Delivery PII fields
DELIVERY_PII_FIELDS = {
    "entities": ["legal_name", "tax_id", "registration_number"],
    "entity_addresses": ["line1", "line2", "city", "postal_code", "country"],
    "entity_contacts": ["email", "phone", "contact_person_name"],
    "delivery_events": ["recipient_name", "recipient_role"],
    "inspection_records": ["inspector_user_id"],
    "acceptance_records": ["reviewer_user_id"],
    "service_work_records": ["personnel"],
}

# Access logging for PII
@event.listens_for(Entity, "select")
def log_pii_access(mapper, connection, target):
    if is_pii_field_accessed():
        audit_log("pii_accessed", {
            "entity_id": target.id,
            "user_id": current_user_id(),
            "fields": accessed_fields
        })
```

### Data Retention

| Data Type | Retention | Disposal |
|-----------|-----------|----------|
| Delivery documents | 10 years | Secure delete |
| Evidence records | 7 years | Anonymize |
| Audit events | 10 years | Archive to cold storage |
| Verification findings | 7 years | Anonymize |
| Discrepancy resolutions | 7 years | Anonymize |
| Timeline events | 5 years | Archive |

---

## Integration Security

### DocumentHub Integration

```python
class DocumentHubIntegrator:
    async def trigger_evidence_ingestion(self, document_id: UUID) -> OCRJob:
        # Verify document belongs to current tenant
        doc = await self.get_document(document_id)
        if doc.organization_id != current_tenant_id():
            raise Forbidden("Cross-tenant document access")
        
        # Create OCR job with tenant context
        job = OCRJob(
            document_id=document_id,
            organization_id=current_tenant_id(),
            created_by=current_user_id()
        )
        return await self.ocr_service.enqueue(job)
```

### TruthOCR Integration

```python
# Extraction results validated before persistence
def validate_extraction_result(result: StructuredExtraction) -> bool:
    # Confidence threshold
    if result.extraction_confidence < 0.7:
        return False
    
    # Schema validation
    if not validate_delivery_schema(result.data):
        return False
    
    # Supplier validation
    supplier = resolve_supplier(result.data.supplier_tax_id)
    if not supplier or supplier.organization_id != current_tenant_id():
        return False
    
    return True
```

### EntityLink Integration

```python
class SupplierResolver:
    async def resolve(self, invoice_data: InvoiceExtraction) -> Entity:
        # Search by tax ID (exact)
        if invoice_data.supplier_tax_id:
            entity = await self.find_by_tax_id(invoice_data.supplier_tax_id)
            if entity:
                return entity
        
        # Search by name + address (fuzzy)
        candidates = await self.find_by_name_address(
            invoice_data.supplier_name,
            invoice_data.supplier_address
        )
        
        # Require human review for fuzzy matches
        if candidates:
            return await self.create_identity_candidate(candidates)
        
        # Create new supplier (requires approval)
        return await self.create_pending_entity(invoice_data)
```

---

## API Security

### Rate Limiting

```python
# Per-endpoint limits
RATE_LIMITS = {
    "/delivery/shipments": "30/minute",
    "/delivery/grns": "30/minute",
    "/delivery/grns/{id}/accept": "20/minute",
    "/delivery/verification/run": "10/minute",
    "/delivery/evidence": "20/minute",
    "/delivery/dashboard/*": "60/minute",
    "/delivery/audit": "30/minute",
}

# Per-user burst allowance
BURST_ALLOWANCE = 2x rate limit
```

### Input Validation

```python
class ShipmentCreate(BaseModel):
    purchase_order_id: UUID
    supplier_entity_id: UUID
    carrier_entity_id: UUID = None
    shipment_number: str = Field(pattern=r"^[A-Z0-9\-]{1,64}$")
    dispatch_date: datetime
    expected_delivery_date: datetime = None
    items: List[ShipmentItemCreate] = Field(min_length=1, max_length=500)
    
    @field_validator("items")
    @classmethod
    def validate_items(cls, v):
        line_numbers = [item.line_number for item in v]
        if len(line_numbers) != len(set(line_numbers)):
            raise ValueError("Duplicate line numbers")
        if min(line_numbers) != 1 or max(line_numbers) != len(v):
            raise ValueError("Line numbers must be sequential from 1")
        return v

class GRNCreate(BaseModel):
    purchase_order_id: UUID
    shipment_id: UUID = None
    gr_number: str = Field(pattern=r"^[A-Z0-9\-]{1,64}$")
    gr_date: datetime = Field(le=datetime.now(timezone.utc))  # No future dates
    received_by_user_id: UUID
    items: List[GRNItemCreate] = Field(min_length=1)
```

### SQL Injection Prevention

- All queries via SQLAlchemy ORM / parameterized queries
- No raw SQL with string interpolation
- Regular security scanning (bandit, semgrep)

---

## Vulnerability Management

### Dependency Scanning

```bash
# CI/CD pipeline
pip-audit --desc --format=json
npm audit --audit-level=high
```

### Security Headers

```python
# FastAPI middleware
app.add_middleware(
    SecurityHeadersMiddleware,
    hsts=True,
    csp="default-src 'self'; script-src 'self'",
    frame_options="DENY",
    content_type_options="nosniff",
)
```

### Penetration Testing

- Annual third-party pen test
- Quarterly automated scans
- Bug bounty program for delivery module

---

## Incident Response

### Delivery-Specific Playbooks

| Scenario | Detection | Response |
|----------|-----------|----------|
| Fake GRN created | Verification finding `RECV-005` | Freeze supplier payments, investigate access |
| Unauthorized acceptance | Audit event `acceptance_decided` by non-reviewer | Revoke acceptance, investigate access |
| Evidence tampering | Integrity check `corrupted`/`modified` | Freeze evidence, forensic analysis |
| Fake carrier delivery | Finding `TIME-001` + `EVID-004` | Block carrier, forensic analysis |

### Forensic Queries

```sql
-- Find all actions by compromised user
SELECT * FROM delivery_audit_events 
WHERE actor_user_id = 'compromised-user-id'
AND occurred_at > '2026-01-01'
ORDER BY occurred_at;

-- Find suspicious GRN patterns
SELECT supplier_entity_id, COUNT(*) as grn_count
FROM goods_receipts
WHERE gr_date > NOW() - INTERVAL '30 days'
GROUP BY supplier_entity_id
HAVING COUNT(*) > 50;
```

---

## Compliance

### Standards Alignment

| Standard | Coverage |
|----------|----------|
| SOX | Audit trail, segregation of duties, acceptance authority |
| GDPR | PII handling, data retention, right to erasure |
| ISO 27001 | Access control, audit logging, incident response |

### Audit Evidence

```python
# Generate compliance report
def generate_sox_report(org_id: UUID, period_start: date, period_end: date):
    return {
        "acceptance_authority_integrity": verify_acceptance_authority(org_id, period_start, period_end),
        "segregation_of_duties": verify_sod_violations(org_id, period_start, period_end),
        "audit_trail_completeness": verify_audit_completeness(org_id, period_start, period_end),
        "unauthorized_changes": detect_unauthorized_changes(org_id, period_start, period_end),
    }
```

---

## Security Checklist (Pre-Deploy)

- [ ] All tables have RLS policies enabled
- [ ] RLS policies tested with multi-tenant scenarios
- [ ] RBAC capabilities mapped to all endpoints
- [ ] Approval workflow enforces segregation of duties
- [ ] Audit events logged for all state transitions
- [ ] PII fields identified and access logged
- [ ] Evidence checksums verified on ingest
- [ ] Authenticity indicators displayed with disclaimers
- [ ] Input validation on all API endpoints
- [ ] Rate limiting configured
- [ ] Security headers enabled
- [ ] Dependency scan clean
- [ ] Penetration test completed
- [ ] Incident response playbooks documented
- [ ] Compliance reports validated
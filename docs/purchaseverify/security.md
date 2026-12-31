# PurchaseVerify Security Documentation

## Overview

Security architecture for the PurchaseVerify module implementing defense-in-depth: Row-Level Security (RLS), Role-Based Access Control (RBAC), audit trails, and secure integration patterns.

---

## Threat Model

### Assets

| Asset | Classification | Impact if Compromised |
|-------|----------------|----------------------|
| Purchase Orders | Confidential | Financial exposure, supplier relationships |
| Invoices | Confidential | Payment fraud, tax compliance |
| Supplier Data | Confidential | PII, banking details, commercial terms |
| Verification Findings | Internal | Process integrity, audit compliance |
| Audit Trail | Critical | Regulatory compliance, forensic capability |

### Threat Actors

| Actor | Motivation | Capability |
|-------|------------|------------|
| External Attacker | Financial gain, data theft | Network, application exploits |
| Malicious Insider | Fraud, sabotage | Legitimate access, elevated privileges |
| Compromised Service Account | Lateral movement | Service-to-service auth |
| Supplier | Invoice fraud | Document upload, portal access |

### Attack Vectors

1. **Tenant Isolation Bypass** - Access other org's procurement data
2. **Privilege Escalation** - Approve own POs, bypass approval chains
3. **Invoice Fraud** - Submit fake invoices, duplicate billing
4. **Data Exfiltration** - Bulk download supplier/invoice data
5. **Audit Trail Tampering** - Hide fraudulent activity
6. **Supplier Impersonation** - Submit invoices as another entity

---

## Row-Level Security (RLS)

### Policy Model

All procurement tables enforce tenant isolation via `organization_id`:

```sql
-- Base policy (applied to all procurement tables)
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
| `purchase_requisitions` | ✅ | Org-scoped |
| `purchase_requisition_items` | ✅ | Via requisition FK |
| `purchase_orders` | ✅ | Org-scoped |
| `purchase_order_items` | ✅ | Via PO FK |
| `purchase_order_revisions` | ✅ | Via PO FK |
| `supplier_quotations` | ✅ | Org-scoped |
| `supplier_quotation_items` | ✅ | Via quotation FK |
| `purchase_invoices` | ✅ | Org-scoped |
| `purchase_invoice_items` | ✅ | Via invoice FK |
| `invoice_po_matches` | ✅ | Via invoice/PO FK |
| `po_invoice_matches` | ✅ | Via PO/invoice FK |
| `goods_receipts` | ✅ | Org-scoped |
| `goods_receipt_items` | ✅ | Via receipt/PO item FK |
| `three_way_matches` | ✅ | Via PO/invoice/receipt FK |
| `verification_findings` | ✅ | Org-scoped |
| `verification_decisions` | ✅ | Via finding FK |
| `discrepancies` | ✅ | Org-scoped |
| `discrepancy_resolutions` | ✅ | Via discrepancy FK |
| `procurement_audit_events` | ✅ | Org-scoped |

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
        po_a = create_po(organization_id=org_a)
    
    # User from org_b tries to access
    with tenant_context(org_b):
        po = db.query(PurchaseOrder).filter_by(id=po_a.id).first()
        assert po is None  # RLS blocks access
    
    # Admin bypass (if implemented)
    with tenant_context(admin, bypass_rls=True):
        po = db.query(PurchaseOrder).filter_by(id=po_a.id).first()
        assert po is not None
```

---

## Role-Based Access Control (RBAC)

### Capability Model

Capabilities follow pattern: `procurement.{resource}.{action}`

### Capabilities

| Capability | Description | Default Roles |
|------------|-------------|---------------|
| `procurement.requisition.create` | Create purchase requisitions | Requester |
| `procurement.requisition.read` | View requisitions | Member |
| `procurement.requisition.update` | Edit draft requisitions | Requester |
| `procurement.requisition.submit` | Submit for approval | Requester |
| `procurement.requisition.approve` | Approve/reject requisitions | Approver |
| `procurement.requisition.delete` | Soft delete requisitions | Requester, Admin |
| `procurement.purchase_order.create` | Create POs | Buyer |
| `procurement.purchase_order.read` | View POs | Member |
| `procurement.purchase_order.update` | Edit draft/pending POs | Buyer |
| `procurement.purchase_order.approve` | Approve POs | Approver |
| `procurement.purchase_order.send` | Send PO to supplier | Buyer |
| `procurement.purchase_order.revise` | Create PO revisions | Buyer, Approver |
| `procurement.purchase_order.close` | Close completed POs | Buyer, Approver |
| `procurement.purchase_order.cancel` | Cancel POs | Buyer, Approver |
| `procurement.quotation.create` | Create supplier quotations | Buyer |
| `procurement.quotation.read` | View quotations | Buyer, Approver |
| `procurement.quotation.decide` | Accept/reject quotations | Buyer, Approver |
| `procurement.invoice.upload` | Upload invoices | AP Clerk |
| `procurement.invoice.read` | View invoices | AP Clerk, Approver |
| `procurement.invoice.match` | Match invoices to POs | AP Clerk |
| `procurement.invoice.verify` | Run verification | AP Clerk, AP Manager |
| `procurement.verification.decide` | Decide on findings | AP Manager |
| `procurement.verification.approve` | Final verification approval | AP Manager |
| `procurement.discrepancy.read` | View discrepancies | AP Clerk, AP Manager |
| `procurement.discrepancy.resolve` | Resolve discrepancies | AP Manager |
| `procurement.discrepancy.approve` | Approve resolutions | AP Manager, Finance |
| `procurement.receipt.create` | Create goods receipts | Warehouse |
| `procurement.receipt.read` | View receipts | Member |
| `procurement.receipt.post` | Post receipts | Warehouse, Buyer |
| `procurement.matching.read` | View match results | AP Clerk, Buyer |
| `procurement.matching.decide` | Confirm/reject matches | AP Clerk, Buyer |
| `procurement.dashboard.view` | View procurement dashboard | Manager, Approver |
| `procurement.audit.view` | View audit trail | Auditor, Admin |
| `procurement.config.manage` | Manage verification config | Admin |
| `procurement.supplier.manage` | Manage supplier master data | Admin, Procurement Lead |

### Role Definitions

```python
ROLE_CAPABILITIES = {
    "Requester": [
        "procurement.requisition.create",
        "procurement.requisition.read",
        "procurement.requisition.update",
        "procurement.requisition.submit",
        "procurement.requisition.delete",
        "procurement.purchase_order.read",
    ],
    "Buyer": [
        "procurement.requisition.read",
        "procurement.purchase_order.create",
        "procurement.purchase_order.read",
        "procurement.purchase_order.update",
        "procurement.purchase_order.send",
        "procurement.purchase_order.revise",
        "procurement.purchase_order.close",
        "procurement.purchase_order.cancel",
        "procurement.quotation.create",
        "procurement.quotation.read",
        "procurement.quotation.decide",
        "procurement.receipt.read",
    ],
    "Approver": [
        "procurement.requisition.read",
        "procurement.requisition.approve",
        "procurement.purchase_order.read",
        "procurement.purchase_order.approve",
        "procurement.purchase_order.revise",
        "procurement.purchase_order.close",
        "procurement.purchase_order.cancel",
        "procurement.quotation.read",
        "procurement.quotation.decide",
    ],
    "AP Clerk": [
        "procurement.invoice.upload",
        "procurement.invoice.read",
        "procurement.invoice.match",
        "procurement.invoice.verify",
        "procurement.matching.read",
        "procurement.matching.decide",
        "procurement.discrepancy.read",
        "procurement.receipt.read",
    ],
    "AP Manager": [
        "procurement.invoice.read",
        "procurement.invoice.verify",
        "procurement.verification.decide",
        "procurement.verification.approve",
        "procurement.discrepancy.read",
        "procurement.discrepancy.resolve",
        "procurement.discrepancy.approve",
        "procurement.matching.read",
        "procurement.dashboard.view",
    ],
    "Warehouse": [
        "procurement.receipt.create",
        "procurement.receipt.read",
        "procurement.receipt.post",
        "procurement.purchase_order.read",
    ],
    "Auditor": [
        "procurement.audit.view",
        "procurement.purchase_order.read",
        "procurement.invoice.read",
        "procurement.dashboard.view",
    ],
    "Admin": [
        "procurement.*",  # All capabilities
    ],
}
```

### Permission Enforcement

```python
# FastAPI dependency
async def require_capability(capability: str):
    def dependency(current_user: User = Depends(get_current_user)):
        user_caps = get_user_capabilities(current_user, current_org)
        if capability not in user_caps and "procurement.*" not in user_caps:
            raise HTTPException(403, f"Requires capability: {capability}")
        return current_user
    return dependency

# Usage
@router.post("/purchase-orders", dependencies=[Depends(require_capability("procurement.purchase_order.create"))])
async def create_po(...):
    ...
```

---

## Approval Workflow Security

### Segregation of Duties

```python
# Enforced at workflow level
class ApprovalRules:
    @staticmethod
    def validate_approval_chain(po: PurchaseOrder, approver: User) -> bool:
        # Creator cannot approve
        if po.created_by_user_id == approver.id:
            return False
        
        # Requester cannot approve their own requisition conversion
        if po.converted_from_requisition_id:
            req = get_requisition(po.converted_from_requisition_id)
            if req.requested_by_user_id == approver.id:
                return False
        
        # Amount-based approval thresholds
        required_approvers = get_required_approvers(po.total_amount)
        current_approvals = get_approval_count(po.id)
        
        if current_approvals >= required_approvers:
            return False  # Already fully approved
        
        return True
```

### Approval Thresholds

```python
APPROVAL_THRESHOLDS = {
    Decimal("0"): 1,           # $0-$1K: 1 approver
    Decimal("1000"): 1,        # $1K-$10K: 1 approver
    Decimal("10000"): 2,       # $10K-$100K: 2 approvers
    Decimal("100000"): 3,      # $100K+: 3 approvers
}
```

---

## Audit Trail

### Immutable Audit Events

```python
class ProcurementAuditEvent(Base):
    __tablename__ = "procurement_audit_events"
    
    id = Column(UUID, primary_key=True, default=gen_random_uuid())
    event_type = Column(String(64), nullable=False, index=True)
    actor_user_id = Column(UUID, ForeignKey("users.id"), nullable=True)
    organization_id = Column(UUID, ForeignKey("organizations.id"), nullable=False)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(UUID, nullable=False)
    correlation_id = Column(String(64), nullable=False, index=True)
    reason_code = Column(String(64))
    previous_values = Column(JSONB)
    new_values = Column(JSONB)
    outcome = Column(String(16), nullable=False)  # success | denied | failure
    occurred_at = Column(DateTime(timezone=True), default=func.now())
```

### Events Logged

| Event Type | Trigger | Data Captured |
|------------|---------|---------------|
| `po_created` | POST /purchase-orders | Full PO snapshot |
| `po_approved` | POST /purchase-orders/{id}/approve | Approver, amount, threshold |
| `po_revised` | POST /purchase-orders/{id}/revise | Changed fields, before/after |
| `po_sent` | POST /purchase-orders/{id}/send | Recipient, method |
| `invoice_uploaded` | POST /invoices | Document ID, supplier, amount |
| `invoice_matched` | POST /invoices/{id}/match | PO IDs, match scores |
| `invoice_verified` | Verification engine run | Findings summary |
| `finding_decided` | POST /verification/findings/{id}/decide | Decision, corrected value |
| `discrepancy_resolved` | POST /discrepancies/{id}/resolve | Resolution type, amount |
| `receipt_posted` | POST /goods-receipts/{id}/post | Quantities, batch info |
| `three_way_matched` | Three-way match completed | Match status, variances |

### Audit Query API

```http
GET /api/v1/procurement/audit?entity_type=purchase_order&entity_id={uuid}&page=1
```

**Response:**
```json
{
  "data": [
    {
      "id": "uuid",
      "event_type": "po_approved",
      "actor_user_id": "uuid",
      "actor_name": "John Doe",
      "organization_id": "uuid",
      "entity_type": "purchase_order",
      "entity_id": "uuid",
      "correlation_id": "corr-123",
      "reason_code": "threshold_10k",
      "previous_values": {"status": "pending_approval"},
      "new_values": {"status": "approved", "approved_by": "uuid", "approved_at": "..."},
      "outcome": "success",
      "occurred_at": "2026-12-08T12:00:00.000Z"
    }
  ]
}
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
# Supplier data classification
SUPPLIER_PII_FIELDS = {
    "entities": ["legal_name", "tax_id", "registration_number"],
    "entity_addresses": ["line1", "line2", "city", "postal_code", "country"],
    "entity_contacts": ["email", "phone", "contact_person_name"],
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
| Procurement documents | 7 years | Secure delete |
| Audit events | 10 years | Archive to cold storage |
| Verification findings | 7 years | Anonymize |
| Supplier master data | Active + 3 years | Anonymize |
| OCR extracted data | 2 years | Delete |

---

## Integration Security

### DocumentHub Integration

```python
class DocumentHubIntegrator:
    async def trigger_ocr(self, document_id: UUID) -> OCRJob:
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
    if not validate_invoice_schema(result.data):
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
    "/procurement/requisitions": "30/minute",
    "/procurement/purchase-orders": "30/minute",
    "/procurement/invoices": "20/minute",
    "/procurement/verification/run": "10/minute",
    "/procurement/dashboard/*": "60/minute",
    "/procurement/audit": "30/minute",
}

# Per-user burst allowance
BURST_ALLOWANCE = 2x rate limit
```

### Input Validation

```python
class PurchaseOrderCreate(BaseModel):
    document_number: str = Field(pattern=r"^[A-Z0-9\-]{1,64}$")
    supplier_entity_id: UUID
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    payment_terms: str = Field(max_length=128)
    items: List[POItemCreate] = Field(min_length=1, max_length=500)
    
    @field_validator("items")
    @classmethod
    def validate_items(cls, v):
        line_numbers = [item.line_number for item in v]
        if len(line_numbers) != len(set(line_numbers)):
            raise ValueError("Duplicate line numbers")
        if min(line_numbers) != 1 or max(line_numbers) != len(v):
            raise ValueError("Line numbers must be sequential from 1")
        return v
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
- Bug bounty program for procurement module

---

## Incident Response

### Procurement-Specific Playbooks

| Scenario | Detection | Response |
|----------|-----------|----------|
| Duplicate invoice paid | Verification finding `DOC-001` | Freeze supplier payments, recover funds |
| Unauthorized PO approval | Audit event `po_approved` by non-approver | Revoke approval, investigate access |
| Supplier data breach | PII access logs anomaly | Notify supplier, rotate credentials |
| Invoice amount manipulation | Finding `TOT-002` + `PRC-002` | Block payment, forensic analysis |

### Forensic Queries

```sql
-- Find all actions by compromised user
SELECT * FROM procurement_audit_events 
WHERE actor_user_id = 'compromised-user-id'
AND occurred_at > '2026-01-01'
ORDER BY occurred_at;

-- Find suspicious invoice patterns
SELECT supplier_entity_id, COUNT(*) as invoice_count,
       SUM(total_amount) as total_amount
FROM purchase_invoices
WHERE invoice_date > NOW() - INTERVAL '30 days'
GROUP BY supplier_entity_id
HAVING COUNT(*) > 50;
```

---

## Compliance

### Standards Alignment

| Standard | Coverage |
|----------|----------|
| SOX | Audit trail, segregation of duties, approval thresholds |
| GDPR | PII handling, data retention, right to erasure |
| PCI DSS | No card data in procurement, but supplier banking protected |
| ISO 27001 | Access control, audit logging, incident response |

### Audit Evidence

```python
# Generate compliance report
def generate_sox_report(org_id: UUID, period_start: date, period_end: date):
    return {
        "approval_chain_integrity": verify_approval_chains(org_id, period_start, period_end),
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
- [ ] Input validation on all API endpoints
- [ ] Rate limiting configured
- [ ] Security headers enabled
- [ ] Dependency scan clean
- [ ] Penetration test completed
- [ ] Incident response playbooks documented
- [ ] Compliance reports validated
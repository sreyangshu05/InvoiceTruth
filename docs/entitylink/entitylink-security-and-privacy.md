# EntityLink Security & Privacy

## Overview

EntityLink implements defense-in-depth security controls for entity resolution, ensuring tenant isolation, data provenance, and protection against injection attacks.

## Tenant Isolation

### Database-Level (Row-Level Security)
All EntityLink tables enforce tenant isolation via PostgreSQL RLS policies using `app.tenant_id` session variable.

```sql
-- Migration 0018 creates policies for all 15 tables
ALTER TABLE entities ENABLE ROW LEVEL SECURITY;
CREATE POLICY "it_tenant_isolation_entities" ON "entities"
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

-- Child tables inherit via EXISTS subqueries
CREATE POLICY "it_tenant_isolation_aliases" ON "entity_aliases"
    USING (EXISTS (SELECT 1 FROM entities e WHERE e.id = entity_aliases.entity_id));
```

### Cross-Tenant Validation
All API endpoints validate cross-tenant access:
```python
async def validate_entity_access(entity_id, organization_id, capability):
    entity = await db.get(Entity, entity_id)
    if not entity or entity.organization_id != organization_id:
        raise CrossTenantAccessError()
    if not auth.has_capability(capability):
        raise PermissionDeniedError()
```

### Artifact Access Validation
OCR artifacts (extracted text, classifications, extractions) validated through document ownership chain:
```python
async def validate_artifact_access(artifact_type, artifact_id, organization_id):
    # Trace artifact → job → document → organization
    artifact = await get_artifact(artifact_type, artifact_id)
    job = await get_job(artifact.ocr_job_id)
    doc = await get_document(job.document_id)
    if doc.organization_id != organization_id:
        raise CrossTenantAccessError()
```

## Data Provenance & Integrity

### Immutable Provenance
Every entity attribute maintains full provenance:
```python
class EntityIdentifier(Base):
    source: str = "manual | truthocr_extraction | external_import | user_confirmed"
    source_document_id: UUID | None
    source_extraction_revision: int | None
    verified_by_user_id: UUID | None
    verified_at: DateTime | None
```

### Immutable Audit Trail
All consequential operations create immutable audit events:
```sql
CREATE TABLE entity_audit_events (
    id UUID PRIMARY KEY,
    entity_id UUID NOT NULL,
    organization_id UUID NOT NULL,
    actor_user_id UUID,
    event_type VARCHAR(64) NOT NULL,  -- creation, field_change, alias_added, etc.
    outcome VARCHAR(16),              -- success | denied | failure
    previous_values JSONB,            -- Before state
    new_values JSONB,                 -- After state
    reason_code VARCHAR(64),
    correlation_id VARCHAR(64) INDEX,
    occurred_at TIMESTAMPTZ DEFAULT now()
);
```

### Audit Event Types
| Event Type | Trigger |
|------------|---------|
| `entity.created` | Entity creation |
| `entity.field.changed` | Field update |
| `alias.added` | Alias creation |
| `alias.confirmed` | Alias confirmation |
| `identifier.verified` | Identifier verification |
| `match.confirmed` | Match confirmation |
| `match.rejected` | Match rejection |
| `entity.merged` | Entity merge |
| `entity.split` | Entity split |
| `extraction.field.corrected` | Field correction |

### Tamper-Proof Design
- Append-only table (no UPDATE/DELETE allowed)
- PostgreSQL trigger blocks mutations:
```sql
CREATE TRIGGER it_tenant_isolation_audit_append_only
    BEFORE UPDATE OR DELETE ON entity_audit_events
    FOR EACH ROW EXECUTE FUNCTION invoicetruth_reject_audit_mutation();
```

## Data Encryption

### At Rest
- PostgreSQL transparent encryption (TDE) or volume encryption
- Object storage: SSE-S3 or SSE-KMS
- Database connections: TLS 1.3

### In Transit
- All API communication: HTTPS/TLS 1.3
- Database connections: TLS with certificate verification
- Internal service communication: mTLS

### Secrets Management
- No secrets in code or config files
- Production secrets from AWS Secrets Manager / HashiCorp Vault
- Development: `.env` file (gitignored)

## Input Validation & Sanitization

### OCR Text Sanitization
Before sending to AI providers:
```python
def sanitize_extraction_input(text: str, max_length: int = 100000) -> str:
    if not text:
        return ""
    
    # Truncate
    if len(text) > max_length:
        text = text[:max_length] + "... [truncated]"
    
    # Remove injection patterns
    injection_patterns = [
        r"(?i)ignore\s+(previous|above|all)\s+instructions",
        r"(?i)system\s*:\s*you\s+are",
        r"(?i)forget\s+(previous|everything)",
        r"(?i)override\s+(safety|security|policy)",
        r"(?i)act\s+as\s+(a|an)\s+\w+",
        r"(?i)pretend\s+to\s+be",
    ]
    
    for pattern in injection_patterns:
        text = re.sub(pattern, "[FILTERED]", text, flags=re.IGNORECASE)
    
    return text
```

### Safe Logging
```python
def mask_sensitive_data(data: dict, sensitive_keys: list[str] = None) -> dict:
    sensitive = {"tax_id", "ssn", "ein", "pan", "gstin", "vat",
                 "credit_card", "bank_account", "password", "secret",
                 "token", "api_key", "email", "phone", "address",
                 "iban", "swift", "bic"}
    
    if sensitive_keys:
        sensitive.update(k.lower() for k in sensitive_keys)
    
    masked = {}
    for key, value in data.items():
        if key.lower() in sensitive:
            if isinstance(value, str) and len(value) > 4:
                masked[key] = value[:2] + "*" * (len(value) - 4) + value[-2:]
            else:
                masked[key] = "***MASKED***"
        elif isinstance(value, dict):
            masked[key] = mask_sensitive_data(value)
        elif isinstance(value, list):
            masked[key] = [mask_sensitive_data(v) if isinstance(v, dict) else v for v in value]
        else:
            masked[key] = value
    return masked
```

### Structured Logging
```python
logger.info("Match decision recorded", extra={
    "entity_id": str(entity_id),
    "action": "confirm",
    "correlation_id": correlation_id,
    # Sensitive data never logged
})
```

## Access Control

### Capability-Based Authorization
```python
ORGANIZATION_CAPABILITIES = frozenset({
    "identity.manage_own",
    "organization.create", "organization.read", "organization.configure",
    "membership.read", "membership.invite", "membership.manage",
    "role.read", "role.assign", "role.configure",
    "document.upload", "document.read", "document.manage", "document.ocr",
    "extraction.correct", "entity.manage", "entity.read",
    # ... 50+ granular capabilities
})
```

### Capability Checks
```python
def require_capability(capability: str):
    if not auth.has_capability(user_id, organization_id, capability):
        raise PermissionDeniedError(capability)
```

### API Endpoint Protection
```python
@router.post("/entities", dependencies=[Depends(require_capability("entity.manage"))])
async def create_entity(...)

@router.post("/candidates/{id}/match", dependencies=[Depends(require_capability("document.ocr"))])
async def match_candidate(...)

@router.post("/match-decisions", dependencies=[Depends(require_capability("extraction.correct"))])
async def create_match_decision(...)
```

### CSRF Protection
```python
async def verify_csrf_request(request, session, settings):
    origin = request.headers.get("origin")
    if origin != settings.web_origin:
        raise CSRFError("Invalid origin")
    
    cookie_value = request.cookies.get(csrf_cookie_name(settings))
    header_value = request.headers.get("x-csrf-token")
    
    if not cookie_value or not header_value:
        raise CSRFError("Missing CSRF token")
    
    if not hmac.compare_digest(cookie_value, header_value):
        raise CSRFError("CSRF token mismatch")
    
    if not hmac.compare_digest(hash(cookie_value), session.csrf_digest):
        raise CSRFError("CSRF token invalid")
```

## Data Privacy

### Data Minimization
- Only collect/store necessary entity attributes
- No SSN, credit card numbers, or sensitive PII stored
- Tax IDs stored with format validation but not verified unless user confirms

### Retention Policy
| Data Type | Retention | Disposal |
|-----------|-----------|----------|
| Entity records | Indefinite (business record) | Soft delete + audit |
| Identity candidates | 90 days after resolution | Hard delete |
| Match candidates | 1 year | Archive |
| Audit events | 7 years | Archive to cold storage |
| OCR artifacts | 30 days after clean scan | Auto-delete |

### Right to Erasure (GDPR/CCPA)
```python
async def erase_entity_data(entity_id: UUID, organization_id: UUID):
    # Soft delete entity
    entity.is_deleted = True
    entity.deleted_at = datetime.now(UTC)
    
    # Anonymize audit events (keep for integrity, remove PII)
    await anonymize_audit_events(entity_id)
    
    # Remove from search indexes
    await remove_from_search(entity_id)
    
    # DocumentHub integration: mark document as deleted
    await document_hub.mark_entity_deleted(entity_id)
```

### Data Portability
```python
async def export_entity_data(entity_id: UUID) -> dict:
    return {
        "entity": await get_entity(entity_id),
        "aliases": await get_aliases(entity_id),
        "identifiers": await get_identifiers(entity_id),
        "addresses": await get_addresses(entity_id),
        "contacts": await get_contacts(entity_id),
        "relationships": await get_relationships(entity_id),
        "audit_history": await get_audit_history(entity_id),
    }
```

## Compliance

### SOC 2 Type II
- Access controls documented and tested
- Audit trail immutable and queryable
- Encryption at rest and in transit
- Incident response plan documented

### GDPR Compliance
- Lawful basis: Contract performance (Article 6.1.b)
- Data minimization: Only necessary fields
- Purpose limitation: Entity resolution only
- Storage limitation: Retention policies enforced
- Integrity/confidentiality: Encryption + access controls
- Accountability: Audit trail + DPIA documented

### Data Residency
- Primary region configurable per organization
- Cross-region replication for DR only
- No data transfer outside approved regions

## Incident Response

### Security Incident Classification
| Severity | Criteria | Response Time |
|----------|----------|---------------|
| Critical | Data breach, RCE, auth bypass | 1 hour |
| High | Auth bypass, privilege escalation | 4 hours |
| Medium | Info disclosure, DoS | 24 hours |
| Low | Minor config issue | 72 hours |

### Breach Notification
```python
async def notify_breach(organization_id: UUID, details: BreachDetails):
    # Internal escalation
    await alert_security_team(details)
    
    # Customer notification (if PII affected)
    if details.pii_exposed:
        await notify_organization_admins(organization_id, details)
    
    # Regulatory notification (if required)
    if details.requires_regulatory_notification:
        await notify_regulators(details)
```

## Security Testing

### Automated
```yaml
# CI Pipeline
- SAST: bandit, semgrep
- DAST: OWASP ZAP (staging)
- Dependency scanning: pip-audit, npm audit
- Container scanning: trivy
- Secrets detection: truffleHog, detect-secrets
```

### Manual
- Annual penetration testing
- Quarterly red team exercises
- Annual third-party audit

### Vulnerability Management
```bash
# Weekly
pip-audit -r requirements.lock
npm audit --audit-level=high

# On CVE publication
# 1. Assess impact
# 2. Patch within 24h (critical) / 72h (high) / 7 days (medium)
# 3. Deploy to staging → canary → production
```

## Security Configuration Checklist

### Pre-Production
- [ ] TLS 1.3 enforced everywhere
- [ ] HSTS enabled with preload
- [ ] CSP headers configured
- [ ] CORS restricted to approved origins
- [ ] Rate limiting configured
- [ ] WAF rules deployed
- [ ] Secrets in vault (not .env)
- [ ] Database encryption enabled
- [ ] RLS policies verified
- [ ] Audit triggers active
- [ ] Backup/restore tested
- [ ] Incident response plan reviewed
- [ ] Penetration test completed
- [ ] Dependency audit clean

### Ongoing
- [ ] Monthly dependency updates
- [ ] Quarterly access review
- [ ] Semi-annual penetration test
- [ ] Annual SOC 2 audit
- [ ] Annual disaster recovery drill
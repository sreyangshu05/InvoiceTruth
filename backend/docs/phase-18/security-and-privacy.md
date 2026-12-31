# Phase 18 — Security & Privacy

**Version:** 1.0  
**Date:** December 17, 2026

---

## Security Overview

The Notifications & Communication system implements defense-in-depth security across all layers: network, application, data, and operational.

---

## Threat Model

### Assets Protected

| Asset | Classification | Protection |
|-------|----------------|------------|
| User PII (email, name) | Confidential | Encryption at rest, access control |
| Notification content | Confidential | Tenant isolation, encryption |
| Provider credentials | Secret | AES-256-GCM encryption |
| Deep link tokens | Secret | JWT HS256, short TTL |
| Webhook secrets | Secret | Encrypted storage |
| Audit logs | Confidential | Append-only, tamper-evident |

### Threat Actors

| Actor | Capability | Mitigation |
|-------|------------|------------|
| External attacker | Network access, credential stuffing | MFA, rate limiting, WAF |
| Malicious insider | Internal access, DB access | RBAC, audit logs, least privilege |
| Compromised service | Lateral movement | Network segmentation, mTLS |
| Third-party provider | Data exposure | Data minimization, encryption |

---

## Data Protection

### Encryption

| Data | At Rest | In Transit |
|------|---------|------------|
| Provider credentials | AES-256-GCM | TLS 1.3 |
| Notification content | Application-level (optional) | TLS 1.3 |
| Deep link tokens | JWT signed | TLS 1.3 |
| Database | TDE (PostgreSQL) | TLS 1.3 |

### Key Management

- Encryption keys derived from `ENCRYPTION_KEY` env var via HKDF
- Separate keys per purpose (credentials, tokens, PII)
- Key rotation via environment variable update
- No keys in code, logs, or config files

---

## Tenant Isolation

### Database Level

- All notification tables have `organization_id` FK
- Row Level Security (RLS) policies available
- Cross-tenant queries blocked at service layer
- `SET ROLE` + `SET LOCAL` for query context

### Service Layer

```python
# Every query includes tenant filter
query = query.where(Notification.organization_id == tenant_context.organization_id)

# Service methods validate tenant ownership
def get_notification(user_id, notification_id):
    notification = session.get(Notification, notification_id)
    if notification.organization_id != tenant_context.organization_id:
        raise NotFound()
```

### API Level

- `_tenant_context` middleware extracts tenant from JWT
- All endpoints validate tenant ownership
- Cross-tenant access returns 404 (not 403)

---

## Authentication & Authorization

### JWT Deep Links

```python
# Token payload
{
  "nid": "notification_uuid",
  "rid": "recipient_uuid",
  "uid": "user_uuid",
  "org": "organization_uuid",
  "target": "document",
  "target_id": "uuid",
  "exp": timestamp,
  "iat": timestamp
}

# Signed with HS256 using NOTIFICATION_SECRET
# TTL: 24 hours (configurable)
# Single-use option available
```

### Capability-Based Access

```python
# Admin capabilities
notification.admin.dashboard
notification.admin.delivery_logs
notification.admin.analytics
notification.admin.suppressions
notification.provider.read
notification.provider.create
notification.provider.update
notification.provider.delete
notification.provider.test
notification.template.read
notification.template.create
notification.template.update
notification.template.delete

# User capabilities (scoped to org)
notification.read
notification.write
notification.preferences.read
notification.preferences.write
notification.subscriptions.read
notification.subscriptions.write
```

### Permission Matrix

| Action | Platform Admin | Org Admin | User |
|--------|---------------|-----------|------|
| Read own notifications | ✅ | ✅ | ✅ |
| Read all notifications | ✅ | ✅ (own org) | ❌ |
| Mark read/unread | ✅ | ✅ | ✅ (own) |
| Dismiss | ✅ | ✅ | ✅ (own) |
| Manage preferences | ✅ | ✅ | ✅ (own) |
| Manage org policies | ✅ | ✅ | ❌ |
| Manage templates | ✅ | ✅ (limited) | ❌ |
| Manage providers | ✅ | ❌ | ❌ |
| View delivery logs | ✅ | ✅ (own org) | ❌ |
| View analytics | ✅ | ✅ (own org) | ❌ |
| Manage suppressions | ✅ | ❌ | ❌ |

---

## Email Security

### Provider Credentials

- Stored encrypted with AES-256-GCM
- Decrypted only at send time
- Never logged, never in memory longer than needed
- Separate encryption key from other secrets

### Webhook Verification

| Provider | Method |
|----------|--------|
| Resend | Svix HMAC-SHA256 |
| Postmark | Token header |
| SendGrid | HMAC-SHA256 + timestamp |
| SES | SNS signature verification |
| SMTP | N/A |

### Replay Protection

- Timestamp tolerance: 5 minutes
- Event ID tracking for idempotency
- Provider-specific event IDs stored

### Rate Limiting

- Per-provider: configurable (default 10/sec)
- Per-user: 50 notifications/minute
- Burst allowance: 2x rate limit

---

## Template Security

### Sandboxed Rendering

```python
env = SandboxedEnvironment(
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined,
)
```

**Protections:**
- No `__import__`, `eval`, `exec`, `compile`
- No access to `__builtins__`, `__globals__`, `__locals__`
- No file system access
- No network access
- No subprocess execution
- Attribute access restricted

### Variable Validation

- Required variables checked before render
- Unknown variables raise error (StrictUndefined)
- Max 50 variables per template
- Template size limit: 100KB

### Auto-Escaping

```jinja2
<!-- Auto-escaped by default -->
{{ user_input }}  <!-- &lt;script&gt;alert(1)&lt;/script&gt; -->

<!-- Explicit safe (trusted only!) -->
{{ trusted_html | safe }}  <!-- Only for admin-controlled content -->
```

---

## Deep Link Security

### Token Structure

```json
{
  "nid": "notification_uuid",
  "rid": "recipient_uuid",
  "uid": "user_uuid",
  "org": "organization_uuid",
  "target": "document",
  "target_id": "uuid",
  "exp": 1734480000,
  "iat": 1734393600
}
```

### Validation Flow

1. Verify JWT signature (HS256)
2. Check expiration (`exp`)
3. Verify notification exists and not expired
4. Verify recipient matches current user
5. Verify user has access to target resource:
   - Tenant membership
   - Role permissions
   - Resource ownership/access
6. Mark notification as READ
7. Redirect to target

### Token Security

- HS256 with 256-bit secret
- 24-hour TTL (configurable)
- Single-use option available
- Rotated periodically via secret rotation

---

## Webhook Security

### Signature Verification

Each provider implements verified webhook processing:

```python
def verify_webhook(payload: bytes, headers: dict, secret: str) -> tuple[bool, dict]:
    # Provider-specific verification
    # Returns (is_valid, parsed_event)
```

### Idempotency

- Provider event IDs tracked
- Duplicate events ignored
- In-memory + persistent tracking

### Timestamp Validation

- Reject events older than 5 minutes
- Reject events from future (> 1 minute)
- Clock skew tolerance: ±1 minute

---

## Data Minimization

### Email Content

- No financial amounts in subject/body
- No PII in subject lines
- Deep links only for sensitive data
- Tokens never in URLs

### Notification Content

- Title: Generic, no sensitive data
- Body: Summary only, no financial details
- Deep link: Authorization required

### Audit Logs

- No sensitive data in audit events
- Correlation IDs for traceability
- Actor, action, resource, outcome only

---

## Retention & Deletion

### Retention Policies

| Data Type | Retention | Archive Strategy |
|-----------|-----------|------------------|
| Notifications (delivered/read) | 90 days | Cold storage |
| Notifications (failed/suppressed) | 180 days | Keep for investigation |
| Delivery attempts | 180 days | Aggregate metrics, purge details |
| Email suppressions | Indefinite | Never auto-delete |
| Template versions | Indefinite | Keep all versions |
| Preferences/policies | Indefinite | Current only |
| Digests | 30 days | Aggregate metrics |
| Event processed records | 365 days | Compliance archive |

### Deletion Rights

- User deletion cascades to notifications (soft delete)
- Admin can purge per retention policy
- Suppression records never auto-deleted
- Audit logs immutable

---

## Compliance

### GDPR

- Data subject access: Export notifications via API
- Right to erasure: Soft delete + anonymization
- Data portability: JSON export available
- Consent: Explicit opt-in for marketing/analytics

### SOC 2

- Encryption at rest and in transit
- Access controls and audit logging
- Availability monitoring
- Confidentiality via encryption
- Processing integrity via idempotency

---

## Incident Response

### Breach Notification

1. Detect via monitoring (unusual access, failed auth)
2. Contain: Revoke tokens, rotate secrets
3. Assess: Determine scope, data exposed
4. Notify: Legal, affected users, regulators (72h)
5. Remediate: Patch, rotate, monitor

### Key Rotation

- `ENCRYPTION_KEY`: Annual or on compromise
- `JWT_SECRET`: Quarterly or on compromise
- Provider API keys: Per provider policy
- VAPID keys: Regenerate on compromise

---

## Penetration Testing

### Scope

- API endpoints (auth, rate limits, injection)
- Webhook endpoints (signature bypass)
- Template rendering (SSTI, XSS)
- Deep links (token forgery, auth bypass)
- SSE (connection hijacking)
- Push subscriptions (endpoint spoofing)

### Remediation

- All findings tracked in JIRA
- Critical: 24h, High: 7d, Medium: 30d
- Retest after fix

---

## Security Checklist

### Pre-Deployment

- [ ] All secrets in environment variables
- [ ] TLS 1.3 enforced
- [ ] CSP headers configured
- [ ] CORS restricted to known origins
- [ ] Rate limits configured
- [ ] Webhook secrets configured
- [ ] Encryption keys set
- [ ] VAPID keys generated
- [ ] Provider credentials verified
- [ ] Suppression sync tested

### Ongoing

- [ ] Weekly security scan
- [ ] Monthly key rotation review
- [ ] Quarterly penetration test
- [ ] Annual threat model review
- [ ] Provider security bulletins monitored

---

*End of Security & Privacy Guide*
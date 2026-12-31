# PayMatch Security Documentation

## P11-037 — Security, Privacy & Financial Data Protection

---

## 1. Threat Model

### 1.1 Asset Classification

| Asset | Classification | Protection Level |
|-------|----------------|------------------|
| Bank statements | **Confidential - Financial** | Encryption at rest + in transit |
| Payment records | **Confidential - Financial** | Encryption at rest + in transit |
| Settlement evidence | **Confidential - Financial** | Encryption at rest + in transit |
| Counterparty data | **Confidential - PII** | Encryption at rest + in transit |
| Audit logs | **Confidential - Audit** | Immutable, append-only |
| Configuration | **Internal** | RBAC protected |

### 1.2 Threat Actors

| Actor | Capability | Motivation |
|-------|------------|------------|
| External attacker | Network access, credential theft | Financial fraud, data theft |
| Malicious insider | Legitimate access, elevated privileges | Embezzlement, data exfiltration |
| Compromised service account | Automated access | Lateral movement, data manipulation |
| Supply chain | Third-party library compromise | Code execution, data access |

---

## 2. Data Protection

### 2.1 Encryption

| State | Algorithm | Key Management |
|-------|-----------|----------------|
| **At Rest** | AES-256-GCM | AWS KMS / HashiCorp Vault |
| **In Transit** | TLS 1.3 | mTLS between services |
| **Database** | TDE (Transparent Data Encryption) | Cloud provider managed |
| **Backups** | AES-256 | Separate KMS key |

### 2.2 Field-Level Encryption

Sensitive fields encrypted at application layer before storage:

| Field | Table | Encryption |
|-------|-------|------------|
| `account_number_masked` | `financial_accounts` | AES-256 |
| `counterparty_account` | `bank_transactions` | AES-256 |
| `extracted_data` | `payment_evidence` | AES-256 |
| `mapped_fields` | `evidence_mappings` | AES-256 |

### 2.3 Key Rotation

- Master keys: Annual rotation
- Data encryption keys: 90-day rotation
- Automatic re-encryption on key rotation
- Key versioning for decryption of historical data

---

## 3. Access Control

### 3.1 Authentication

- **Primary**: Session-based with secure cookies (HttpOnly, Secure, SameSite=Strict)
- **Secondary**: mTLS for service-to-service
- **MFA**: Required for elevated privileges (approve payment, execute payment)
- **Session**: 30 min idle, 12 hour absolute timeout

### 3.2 Authorization

- **RBAC**: Role-based with capability granularity (50+ capabilities)
- **ABAC**: Attribute-based for cross-tenant isolation
- **RLS**: Row-level security on all tables via `organization_id`
- **Capability checks**: Every API endpoint validates capabilities

### 3.3 Privilege Escalation Prevention

- No direct database access from application
- All mutations through service layer with capability checks
- Audit trail on all privilege changes
- Just-in-time access for emergency operations

---

## 4. Financial Data Protection

### 4.1 Payment Card Industry (PCI) Considerations

- **No PAN storage**: Only masked account numbers (`****1234`)
- **Tokenization**: External payment gateways handle card data
- **Scope reduction**: Card data never touches InvoiceTruth infrastructure

### 4.2 Bank Account Protection

- Account numbers stored masked (`****1234`)
- Full account numbers never logged or displayed
- Verification via micro-deposits or instant verification APIs
- Account ownership verified before payment execution

### 4.3 Settlement Evidence

- Evidence files stored in DocumentHub with malware scanning
- SHA-256 checksums verified on upload and download
- Evidence immutability: Write-once, read-many
- Chain of custody: Document → Extraction → Evidence → Mapping

---

## 5. Audit & Compliance

### 5.1 Audit Trail

All financial operations generate immutable audit events:

```json
{
  "event_type": "payment_executed",
  "actor_user_id": "uuid",
  "organization_id": "uuid",
  "entity_type": "payment_record",
  "entity_id": "uuid",
  "correlation_id": "req-123",
  "reason_code": "payment_executed",
  "previous_values": {"status": "approved"},
  "new_values": {"status": "initiated"},
  "created_at": "2024-01-15T10:30:00Z"
}
```

### 5.2 Audit Log Integrity

- **Append-only**: No UPDATE/DELETE on audit tables
- **Cryptographic chaining**: Each event references previous hash
- **Tamper evidence**: Merkle tree root published periodically
- **Retention**: Permanent (regulatory requirement)

### 5.3 Compliance Frameworks

| Framework | Coverage | Evidence |
|-----------|----------|----------|
| **SOX** | Financial controls, audit trail | Audit events, RLS, approval workflows |
| **PCI DSS** | No PAN storage, tokenization | Scope reduction, third-party gateways |
| **GDPR** | Data minimization, right to erasure | Soft delete, data export, retention policies |
| **Basel III** | Financial risk management | Settlement verification, exposure limits |

---

## 6. Secure Development

### 6.1 Code Security

- **SAST**: Bandit, Semgrep on every PR
- **DAST**: OWASP ZAP in CI/CD
- **Dependency scanning**: Dependabot, Safety
- **Container scanning**: Trivy on build

### 6.2 Input Validation

- **Pydantic v2**: All API inputs validated
- **SQL Injection**: Parameterized queries only (SQLAlchemy ORM)
- **XSS Prevention**: Content-Type validation, CSP headers
- **Path Traversal**: Secure file upload validation

### 6.3 Secrets Management

- **No secrets in code**: All via environment variables
- **Vault integration**: HashiCorp Vault for dynamic secrets
- **Rotation**: Automated via Vault lease renewal
- **Audit**: All secret access logged

---

## 7. Incident Response

### 7.1 Detection

- **Anomaly detection**: Unusual payment patterns, velocity checks
- **Log analysis**: Failed auth, privilege escalation, data access
- **File integrity**: Tripwire on critical binaries

### 7.2 Response Procedures

| Severity | Response Time | Actions |
|----------|---------------|---------|
| **Critical** (active fraud) | < 15 min | Freeze accounts, notify bank, preserve evidence |
| **High** (data breach) | < 1 hour | Contain, assess scope, notify regulators |
| **Medium** (attempted access) | < 4 hours | Block IP, review logs, update rules |
| **Low** (policy violation) | < 24 hours | Remediate, update training |

### 7.3 Forensics

- **Evidence preservation**: Immutable audit logs, database snapshots
- **Chain of custody**: Documented evidence handling
- **Legal coordination**: Legal team notification within 1 hour

---

## 8. Privacy

### 8.1 Data Minimization

- Collect only required fields for payment processing
- No unnecessary PII in payment records
- Counterparty data sourced from EntityLink (single source)

### 8.2 Data Subject Rights

| Right | Implementation |
|-------|----------------|
| **Access** | `/api/v1/payments/audit` with entity filter |
| **Rectification** | Soft update with audit trail |
| **Erasure** | Soft delete (`is_deleted=true`), retain audit |
| **Portability** | JSON export via `/api/v1/payments/export` |
| **Restriction** | `is_deleted` flag prevents processing |

### 8.3 Retention Schedule

| Data Type | Retention | Disposal |
|-----------|-----------|----------|
| Payment records | 10 years | Secure deletion |
| Bank statements | 7 years | Secure deletion |
| Audit logs | Permanent | Archive (immutable) |
| Reconciliation sessions | 3 years | Secure deletion |
| Evidence files | 10 years | Secure deletion |

---

## 9. Vendor Security

### 9.1 Third-Party Integrations

| Vendor | Purpose | Security Requirements |
|--------|---------|----------------------|
| Payment gateways (Stripe, etc.) | Payment execution | PCI DSS Level 1, SOC 2 Type II |
| Banks (API) | Bank statement fetch | OAuth 2.0, mTLS, IP allowlist |
| OCR providers (AWS, Azure) | Document extraction | Data processing agreement, encryption |
| EntityLink | Counterparty resolution | Internal, same trust boundary |

### 9.2 Vendor Assessment

- Annual security questionnaires
- Penetration test reports reviewed
- Contractual security clauses (DPA, BAA)
- Incident notification SLAs (4 hours)

---

## 10. Security Testing

### 10.1 Automated Testing

| Test Type | Frequency | Tool |
|-----------|-----------|------|
| **SAST** | Every PR | Bandit, Semgrep |
| **DAST** | Weekly | OWASP ZAP |
| **Dependency** | Daily | Dependabot, Safety |
| **Container** | Every build | Trivy |
| **Secrets** | Every PR | TruffleHog |

### 10.2 Penetration Testing

- **Annual**: External pentest by certified firm
- **Quarterly**: Internal red team exercise
- **Ad-hoc**: After major architecture changes
- **Scope**: Full PayMatch attack surface

### 10.3 Bug Bounty

- Public program via HackerOne/Intigriti
- Scope: PayMatch API endpoints
- Rewards: $500-$10,000 based on severity

---

## 11. Security Configuration Checklist

### 11.1 Deployment Hardening

- [ ] TLS 1.3 only, HSTS enabled
- [ ] CSP headers configured
- [ ] Secure cookies (HttpOnly, Secure, SameSite=Strict)
- [ ] Rate limiting on all endpoints
- [ ] WAF rules for financial endpoints
- [ ] Database TDE enabled
- [ ] Backup encryption verified
- [ ] Key rotation scheduled
- [ ] Audit logging enabled
- [ ] RLS policies active on all tables

### 11.2 Runtime Monitoring

- [ ] Failed authentication alerts
- [ ] Privilege escalation alerts
- [ ] Unusual payment amount alerts
- [ ] Reconciliation exception rate alerts
- [ ] Settlement pending > 24h alerts
- [ ] Fee detection anomaly alerts
- [ ] Database connection pool exhaustion
- [ ] Disk space / CPU / memory alerts

---

*Document Version: 1.0*
*Last Updated: 2024-12-10*
*Status: **SECURITY FINAL***
*Classification: **CONFIDENTIAL - INTERNAL***
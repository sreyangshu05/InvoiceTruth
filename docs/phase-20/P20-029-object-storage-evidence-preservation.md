# P20-029 — Object Storage & Evidence Preservation Reliability

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-029  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth uses an object storage adapter pattern supporting filesystem (development), MinIO, and S3 (production). Documents and invoices are stored privately with organization-scoped paths. However, no production object storage configuration exists: no versioning, encryption, lifecycle policies, or access logging.

**Overall object storage readiness: 4/10 — Storage adapter implemented; missing versioning, encryption, lifecycle, and access logging.**

---

## 2. Current Storage Architecture

| Component | Implementation | Status | Production Gap |
|-----------|---------------|--------|----------------|
| Storage adapter | `storage/adapter.py` | ✅ Implemented | — |
| Storage backends | Filesystem, MinIO, S3 | ✅ Implemented | Filesystem not for production |
| Storage paths | `{organization_id}/{document_id}/` | ✅ Implemented | — |
| SHA-256 checksum | Computed on upload | ✅ Implemented | — |
| Private buckets | Not publicly accessible | ✅ Implemented | — |
| Object versioning | Not configured | ❌ Missing | Required for WORM |
| Object encryption | Not configured | ❌ Missing | Required for production |
| Access logging | Not configured | ❌ Missing | Required for production |
| Lifecycle rules | Not configured | ❌ Missing | Required for retention |
| Signed URLs | Not implemented | ❌ Missing | Required for secure downloads |

---

## 3. Storage Backend Comparison

| Backend | Development | Staging | Production |
|---------|-------------|---------|------------|
| Filesystem | ✅ Default | ❌ Not recommended | ❌ Rejected by config |
| MinIO | ✅ Docker Compose | ⚠️ Possible | ⚠️ Self-managed |
| S3 | ❌ Not configured | ✅ Recommended | ✅ Recommended |

### 3.1 Storage Configuration by Environment

| Setting | Development | Staging | Production |
|---------|-------------|---------|------------|
| `object_storage_backend` | filesystem | minio | s3 |
| `object_storage_endpoint` | http://127.0.0.1:9000 | minio staging | s3.amazonaws.com |
| `object_storage_bucket` | invoicetruth-dev | invoicetruth-staging | invoicetruth-prod |
| `object_storage_use_ssl` | false | true | true |
| `object_storage_access_key` | invoicetruth | Secret Manager | Secret Manager |
| `object_storage_secret_key` | invoicetruth_dev_only | Secret Manager | Secret Manager |

---

## 4. Document Storage Model

| Component | Implementation | Status |
|-----------|---------------|--------|
| Storage path | `{organization_id}/{document_id}/{filename}` | ✅ Implemented |
| SHA-256 checksum | Computed on upload | ✅ Implemented |
| Private bucket access | Not publicly accessible | ✅ Implemented |
| Tenant isolation | Organization-scoped paths | ✅ Implemented |
| Object versioning | Not configured | ❌ Missing |
| Object encryption | Not configured | ❌ Missing |
| Access logging | Not configured | ❌ Missing |
| Lifecycle rules | Not configured | ❌ Missing |

---

## 5. Evidence Preservation Requirements

| Evidence Type | Retention Period | Immutability | Storage |
|---------------|-----------------|--------------|---------|
| Original documents | 7-10 years (tax) | WORM (Write Once Read Many) | Object storage with versioning |
| Invoices | 7-10 years (tax) | WORM | Object storage with versioning |
| Credit notes | 7-10 years (tax) | WORM | Object storage with versioning |
| Reconciliation records | 7 years | WORM | Object storage with versioning |
| Audit logs | 7 years | Append-only | Database (append-only tables) |
| Billing ledger | 7-10 years | Append-only | Database (append-only table) |

---

## 6. Object Storage Security

| Control | Implementation | Status | Production Gap |
|---------|---------------|--------|----------------|
| Private bucket | Not publicly accessible | ✅ Implemented | — |
| Object versioning | Not configured | ❌ Missing | Required for WORM |
| Object encryption | Not configured | ❌ Missing | Required for production |
| Access logging | Not configured | ❌ Missing | Required for production |
| Lifecycle rules | Not configured | ❌ Missing | Required for retention |
| Signed URLs | Not implemented | ❌ Missing | Required for secure downloads |
| Integrity verification | SHA-256 on upload | ✅ Implemented | Verification on download missing |

---

## 7. Lifecycle Policy Example

| Object Type | Transition to Cold Storage | Expiration | Status |
|-------------|---------------------------|------------|--------|
| Original documents | After 1 year | After 7 years | ❌ Not configured |
| Invoices | After 1 year | After 7 years | ❌ Not configured |
| Credit notes | After 1 year | After 7 years | ❌ Not configured |
| Reconciliation records | After 1 year | After 7 years | ❌ Not configured |
| Temporary files | After 7 days | After 30 days | ❌ Not configured |
| Failed uploads | After 1 day | After 7 days | ❌ Not configured |

---

## 8. Access Control Model

| Access Pattern | Implementation | Status | Production Gap |
|----------------|---------------|--------|----------------|
| Direct object access | Not implemented | ❌ Missing | Signed URLs required |
| Tenant-scoped access | Organization-scoped paths | ✅ Implemented | — |
| Download logging | Not implemented | ❌ Missing | Required for audit |
| Download rate limiting | Not implemented | ❌ Missing | Required for abuse prevention |
| Cross-tenant access prevention | Path-based isolation | ✅ Implemented | — |

---

## 9. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Enable object versioning | WORM protection for invoices and evidence | Low |
| P0 | Enable object storage encryption | SSE-S3 or SSE-KMS for all production buckets | Medium |
| P0 | Implement signed URL downloads | Short-lived, tenant-scoped URLs for document access | Medium |
| P1 | Configure object lifecycle rules | Retention-based deletion/archival | Low |
| P1 | Add object storage access logging | Audit all object access | Low |
| P1 | Implement download access control | Tenant-scoped, secure downloads | Medium |
| P2 | Add object integrity verification | Verify SHA-256 on download | Low |
| P2 | Implement cold storage transition | Move old documents to cheaper storage | Low |
| P3 | Implement signed upload URLs | Prevent direct upload without authorization | Medium |
| P3 | Add download rate limiting | Prevent abuse and bandwidth exhaustion | Medium |

---

## 10. Deliverables

1. ✅ **Storage architecture inventory** — All components with implementation status
2. ✅ **Storage backend comparison** — Development/staging/production mapping
3. ✅ **Document storage model** — Path structure, SHA-256 checksums, tenant isolation
4. ✅ **Evidence preservation requirements** — Retention periods, immutability requirements
5. ✅ **Object storage security audit** — Private buckets, versioning gap, encryption gap
6. ✅ **Document download security audit** — Authorized downloads, signed URLs missing
7. ✅ **Lifecycle policy example** — Retention periods for different object types
8. ✅ **Access control model** — Authorized downloads, signed URLs missing, download logging missing
9. ✅ **Remediation tasks** — 10 tasks with priority and effort estimates

**Assessment: InvoiceTruth's storage architecture is well-designed (private buckets, tenant-scoped paths, SHA-256 checksums). Production readiness requires: object versioning, encryption, lifecycle rules, access logging, and signed URL downloads.**

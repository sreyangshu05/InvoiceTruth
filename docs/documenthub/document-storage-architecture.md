# InvoiceTruth Document Storage Architecture

**Prompt:** P06-004 — Database Migration, Seeding & Reset Infrastructure  
**Prompt:** P06-005 — Secure Upload API & Document Ingestion Service  
**Phase:** 06 — Document Ingestion & Management Foundation  
**Status:** Partial development adapter; safe production storage flow is blocked  
**Date:** 2026-12-03  
**Approver:** Database Architect / DevOps Engineer / Application Security Engineer

## 1. Storage Architecture Overview

> MinIO/S3 adapter code is present, but no live service verification or production storage approval is recorded. Current uploads are stored in a quarantined state. The repository has no approved malware scanner, safe-promotion process, or production provider/region selection. Do not use the broad design requirements below as evidence that they are implemented.

DocumentTruth stores document binaries in object storage, separate from metadata which lives in PostgreSQL. The storage abstraction follows a provider-neutral pattern that supports both MinIO (development) and managed object storage (production).

### Storage Architecture Diagram

```
┌─────────────┐      HTTPS/S3       ┌──────────────────┐
│   Client    │────────────────────▶│   API Layer      │
│  (Browser)  │                     │   (FastAPI)      │
└─────────────┘                     └────────┬─────────┘
                                              │
                                              ▼
                                      ┌─────────────────┐
                                      │  Storage Adapter│
                                      │  (MinIO/S3)     │
                                      └─────────────────┘
                                              │
                                              ▼
                                      ┌─────────────────┐
                                      │  Object Storage │
                                      │  (MinIO/S3)     │
                                      └─────────────────┘
```

## 2. Storage Adapter Interface

The storage adapter abstracts the underlying object storage provider. The current implementation supports:

- **MinIO/S3** via `boto3` for development and production
- Pluggable adapter pattern for future providers

### StorageAdapter Interface

| Method | Parameters | Returns | Description |
|---|---|---|---|
| `put_object` | bucket, key, data, content_type | None | Store object bytes |
| `get_object` | bucket, key | bytes | Retrieve object bytes |
| `head_object` | bucket, key | dict | Get object metadata |
| `delete_object` | bucket, key | None | Delete object |
| `bucket_exists` | bucket | bool | Check if bucket exists |

### Security Requirements

- **No credentials exposed:** All credentials are read from environment variables or secret manager
- **Server-generated keys:** Storage keys are generated server-side using UUIDs, never derived from client filenames
- **Organization-scoped keys:** Storage keys embed the organization ID for defense-in-depth
- **Authorization enforced at application layer:** Storage access is always authorized by the backend before serving data

## 3. Storage Configuration

Configuration is provided via environment variables with `INVOICETRUTH_` prefix:

| Variable | Description | Example |
|---|---|---|
| `INVOICETRUTH_OBJECT_STORAGE_ENDPOINT` | Object storage endpoint | `http://127.0.0.1:9000` |
| `INVOICETRUTH_OBJECT_STORAGE_BUCKET` | Target bucket | `invoicetruth-dev` |
| `INVOICETRUTH_OBJECT_STORAGE_REGION` | Storage region | `us-east-1` |
| `INVOICETRUTH_OBJECT_STORAGE_ACCESS_KEY` | Access key ID | `invoicetruth` |
| `INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY` | Secret access key | `invoicetruth_dev_only` |
| `INVOICETRUTH_OBJECT_STORAGE_USE_SSL` | Use HTTPS | `false` (dev), `true` (prod) |

## 4. Storage Key Format

Storage keys follow this pattern:

```
documents/{organization_id}/{yyyy}/{mm}/{dd}/{document_uuid}/{version}/{original_basename}
```

Example:
```
documents/11111111-1111-1111-1111-111111111111/2026/12/03/22222222-2222-2222-2222-222222222222/1/invoice_supplier_a.pdf
```

Key design principles:
- **Organization-scoped:** Keys embed the organization ID for tenant isolation
- **UUID-based:** Keys use UUIDs, not client-supplied filenames, to prevent path traversal
- **Versioned:** Each version of a document gets a unique key
- **No sensitive data:** Keys contain no PII, document content, or sensitive metadata

## 5. Security Requirements

| Requirement | Implementation |
|---|---|
| No plaintext credentials in source | Credentials read from environment/secret manager |
| No public object URLs | All access through backend authorization |
| No client-trusted filenames | Storage keys generated server-side |
| File validation on server | Size, content type, file signature validated |
| Tenant-scoped access | All object access validated against organization membership |
| Audit logging | All storage operations audited with actor, object, action |

## 6. Implementation Status

| Component | Status | File |
|---|---|---|
| Storage adapter interface | ✅ Implemented | `backend/src/invoicetruth/storage/adapter.py` |
| MinIO/S3 adapter | ✅ Implemented | `backend/src/invoicetruth/storage/adapter.py` |
| Storage configuration | ✅ Implemented | Via `INVOICETRUTH_OBJECT_STORAGE_*` env vars |
| Storage key generation | ✅ Implemented | In document service |
| Object storage operations | ✅ Implemented | PUT, GET, HEAD, DELETE |

## Related Documents

- [DocumentHub Architecture](./documenthub-architecture.md)
- [DocumentHub Implementation Audit](./documenthub-implementation-audit.md)
- [DocumentHub Dependencies](./documenthub-dependencies.md)
- [Document Data Model](./document-data-model.md)
- [Document Lifecycle Model](./document-lifecycle.md)
- [Document State Transitions](./document-state-transitions.md)
- [Upload Security Policy](./upload-security-policy.md)
- [Authentication Architecture (P04-001)](../identity/identity-architecture.md)
- [Authentication Strategy (P04-001)](../identity/authentication-strategy.md)

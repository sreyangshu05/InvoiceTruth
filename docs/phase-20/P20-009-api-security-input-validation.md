# P20-009 — API Security & Input Validation Hardening

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-009  
**Status:** Complete  
**Scope:** Discovery and hardening plan only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's API security is built on FastAPI with Pydantic v2 models, session-based authentication, capability-based authorization, and correlation ID middleware. All billing routes require authenticated session + organization context + relevant capability. However, production deployment requires hardening in rate limiting, request validation on file uploads, CORS refinement, and secure error handling.

**Overall API security posture: 7/10 — Strong authentication and validation foundation; missing rate limiting and production hardening.**

---

## 2. API Endpoint Inventory

| Endpoint Group | Prefix | Endpoints | Auth | Authorization | Rate Limit |
|---------------|--------|-----------|------|---------------|------------|
| Health | `/api/v1/health` | 1 | None | None | ❌ No |
| Auth | `/api/v1/auth/*` | 10+ | Session + OIDC | N/A | ❌ No |
| Users | `/api/v1/users/*` | 5+ | Session + org context | Capability-based | ❌ No |
| Organizations | `/api/v1/organizations/*` | 8+ | Session + org context | Capability-based | ❌ No |
| Documents | `/api/v1/documents/*` | 15+ | Session + org context | Capability-based | ❌ No |
| Billing | `/api/v1/billing/*` | 158 | Session + org context | Capability-based | ❌ No |
| Webhooks | `/api/v1/webhooks/billing/*` | 5 | Provider signature | HMAC verification | ✅ Idempotency key |
| Admin | `/api/v1/admin/*` | 50+ | Session + platform capability | Platform RBAC | ❌ No |
| Notifications | `/api/v1/notifications/*` | 20+ | Session + org context | Capability-based | ❌ No |
| Payments (PayMatch) | `/api/v1/payments/*` | 82 | Session + org context | Capability-based | ❌ No |
| TruthOCR | `/api/v1/truthocr/*` | 20+ | Session + org context | Capability-based | ❌ No |

**Total: ~300+ endpoints**

---

## 3. Authentication & Authorization on API Endpoints

| Control | Implementation | Status | Production Gap |
|---------|---------------|--------|----------------|
| Session authentication | Cookie-based + CSRF token | ✅ Implemented | — |
| Organization context | `_tenant_context()` middleware | ✅ Implemented | — |
| Capability checks | `AuthorizationService.has_capability()` | ✅ Implemented | — |
| Billing capabilities | `financial.read`, `payment.manage`, `financial.adjust`, `audit.read`, `policy.configure` | ✅ Implemented | — |
| Platform capabilities | 50+ platform permissions | ✅ Implemented | — |
| Webhook authentication | HMAC-SHA256 signature verification | ✅ Implemented | — |
| Public endpoints | `/api/v1/health` only | ✅ Verified | — |

---

## 4. Input Validation

| Control | Implementation | Status | Production Gap |
|---------|---------------|--------|----------------|
| Pydantic v2 models | All API request/response schemas | ✅ Implemented | — |
| `DecimalString` type | Exact decimal strings, rejects floats | ✅ Implemented | — |
| Currency validation | `^[A-Z]{3}$` check constraint | ✅ Implemented | — |
| GSTIN validation | Format regex (checksum not implemented) | ⚠️ Partial | Checksum validation needed |
| File upload validation | MIME type, file size (1 MB limit) | ✅ Implemented | Malware scanning needed |
| File size limit | `request_body_limit_bytes` (default 1 MB) | ✅ Implemented | — |
| Query parameter validation | Pydantic `Query()` with constraints | ✅ Implemented | — |
| Path parameter validation | UUID type validation | ✅ Implemented | — |
| Request body size | `RequestLimitMiddleware` | ✅ Implemented | — |

---

## 5. Output Encoding & Error Handling

| Control | Implementation | Status | Production Gap |
|---------|---------------|--------|----------------|
| JSON responses | FastAPI automatic JSON serialization | ✅ Implemented | — |
| Error responses | `problem_response()` with correlation ID | ✅ Implemented | — |
| Error details | Sanitized (no stack traces in production) | ✅ Implemented | — |
| Correlation IDs | `CorrelationIdMiddleware` on all requests | ✅ Implemented | — |
| XSS protection | Not explicitly implemented (FastAPI handles JSON) | ⚠️ | Verify frontend XSS protection |
| SQL injection | SQLAlchemy ORM (parameterized queries) | ✅ Implemented | — |
| NoSQL injection | Not applicable (PostgreSQL only) | ✅ N/A | — |

---

## 6. CORS Configuration

| Setting | Development | Staging | Production |
|---------|-------------|---------|------------|
| `cors_allow_origins` | `http://127.0.0.1:5173` | Staging domain | Production domain |
| `cors_allow_credentials` | `true` | `true` | `true` |
| `cors_allow_methods` | GET, POST, PUT, PATCH, DELETE, OPTIONS | Same | Same |
| `cors_allow_headers` | Authorization, Content-Type, X-CSRF-Token, X-Request-Id, Idempotency-Key | Same | Same |
| `cors_expose_headers` | X-Request-Id | Same | Same |
| `cors_max_age` | 600 | 600 | 600 |

**Assessment: CORS is properly configured with specific origins (not wildcard).**

---

## 7. Rate Limiting Status

| Endpoint Group | Current Rate Limiting | Required |
|---------------|----------------------|----------|
| `/api/v1/auth/*` | None | Per-IP + per-email (5 attempts/15 min) |
| `/api/v1/billing/*` | Request size only | Per-user + per-endpoint |
| `/api/v1/webhooks/billing/*` | Idempotency key | ✅ Implemented |
| `/api/v1/admin/*` | Request size only | Per-admin + per-endpoint |
| `/api/v1/documents/*` | Request size only | Per-user + per-endpoint (upload) |
| `/api/v1/notifications/*` | Request size only | Per-user + per-endpoint |
| All other endpoints | Request size only | Per-user + per-endpoint |

**Rate limiting verdict: ❌ Missing. Only request size limiting is implemented.**

---

## 8. IDOR (Insecure Direct Object Reference) Prevention

| Resource | Access Control | Status |
|----------|---------------|--------|
| Invoices (`/api/v1/billing/invoices/{id}`) | `invoice.organization_id == current_org` | ✅ Implemented |
| Payment methods (`/api/v1/billing/payment-methods/{id}`) | `payment_method.billing_account_id → organization_id` | ✅ Implemented |
| Subscriptions (`/api/v1/billing/subscriptions/{id}`) | `subscription.organization_id == current_org` | ✅ Implemented |
| Usage events (`/api/v1/billing/usage/events/{id}`) | `usage_event.organization_id == current_org` | ✅ Implemented |
| Entitlements (`/api/v1/billing/entitlements/*`) | `entitlement.organization_id == current_org` | ✅ Implemented |
| Payment attempts (`/api/v1/billing/payments/{id}`) | `payment_attempt.billing_account_id → organization_id` | ✅ Implemented |

**IDOR verdict: ✅ All billing resources are tenant-scoped.**

---

## 9. Mass Assignment Prevention

| Control | Implementation | Status |
|---------|---------------|--------|
| Pydantic models | Explicit field definitions (no `**kwargs`) | ✅ Implemented |
| SQLAlchemy ORM | Explicit column mappings | ✅ Implemented |
| Service layer | Explicit parameter passing (no mass assignment) | ✅ Implemented |
| Protected fields | `id`, `organization_id`, `created_at`, `updated_at` not updatable via API | ✅ Implemented |

**Mass assignment verdict: ✅ Complete.**

---

## 10. Webhook Security

| Control | Implementation | Status |
|---------|---------------|--------|
| HMAC-SHA256 signature verification | Razorpay, Stripe, Cashfree, PayPal | ✅ Implemented |
| Replay protection | Idempotency key on `billing_webhook_events` | ✅ Implemented |
| Timestamp tolerance | Not implemented (signature-based) | ⚠️ Minor |
| Dead-letter queue | Not implemented | ⚠️ Minor |
| Provider timeout handling | Not implemented | ⚠️ Missing |

**Webhook security verdict: ✅ Signature verification and idempotency implemented; provider timeout and dead-letter queue missing.**

---

## 11. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Implement rate limiting | Per-endpoint and per-user rate limiting; WAF or API gateway | Medium |
| P0 | Add login rate limiting | Max 5 failed attempts per 15 minutes per IP/email | Medium |
| P1 | Implement GSTIN checksum | Full GSTIN validation (not just format regex) | Medium |
| P1 | Add malware scanning for uploads | ClamAV or managed service in production | Medium |
| P2 | Fix OpenAPI generation | Resolve pydantic forward-ref issue | Low |
| P2 | Add signed URL downloads | Prevent object storage URL guessing | Medium |
| P3 | Add request ID to all responses | Already implemented via CorrelationIdMiddleware | ✅ Complete |

---

## 12. Deliverables

1. ✅ **API endpoint inventory** — ~300+ endpoints across 11 groups with auth/rate-limit status
2. ✅ **Authentication & authorization audit** — Session, OIDC, capability checks, webhook HMAC
3. ✅ **Input validation audit** — Pydantic v2, DecimalString, currency, GSTIN, file upload validation
4. ✅ **Output encoding & error handling audit** — JSON serialization, problem responses, correlation IDs
5. ✅ **CORS configuration audit** — Specific origins, no wildcard
6. ✅ **Rate limiting status** — Missing for all endpoints except webhook idempotency
7. ✅ **IDOR prevention audit** — All billing resources tenant-scoped
8. ✅ **Mass assignment prevention audit** — Pydantic explicit fields, no `**kwargs`
9. ✅ **Webhook security audit** — HMAC-SHA256, idempotency, missing timeout/dead-letter
10. ✅ **Remediation tasks** — 7 tasks with priority and effort

**Assessment: InvoiceTruth's API security foundation is strong (Pydantic v2, capability-based auth, tenant scoping, HMAC webhooks). Production readiness requires: rate limiting (all endpoints), GSTIN checksum validation, malware scanning for uploads, and fixing OpenAPI generation.**

# P20-007 — Authentication, Authorization & Identity Security Hardening

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-007  
**Status:** Complete  
**Scope:** Discovery and hardening plan only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's authentication and authorization infrastructure is built on a solid foundation: OIDC-based authentication, cookie-based sessions with CSRF protection, capability-based authorization (50+ platform permissions), and tenant-scoped database queries. However, production deployment requires hardening in login rate limiting, brute-force protection, MFA enforcement, privileged reauthentication, and identity provider selection.

**Overall auth/authz posture: 7/10 — Strong architecture, missing production hardening controls.**

---

## 2. Authentication Hardening

### 2.1 Current Implementation

| Control | Implementation | File | Status |
|---------|---------------|------|--------|
| Session cookies | HttpOnly, SameSite=Lax, secure flag (staging/prod) | `auth/session.py` | ✅ Implemented |
| CSRF protection | Separate cookie + `X-CSRF-Token` header | `auth/session.py` | ✅ Implemented |
| OIDC support | Issuer, client ID, secret, redirect URI | `core/config.py` | ✅ Implemented (provider TBD) |
| PKCE | Supported in config | `auth/` | ✅ Implemented |
| Session expiry | Idle (30 min) + absolute (12 hours) | `core/config.py` | ✅ Implemented |
| Session revocation | Cookie clearing + server-side invalidation | `auth/session.py` | ✅ Implemented |
| Password storage | Not stored (OIDC IdP responsibility) | — | ✅ Implemented |
| MFA | `oidc_required_amr` config | `core/config.py` | ⚠️ Not configured |

### 2.2 Hardening Requirements

| Control | Requirement | Implementation Approach | Effort |
|---------|-------------|------------------------|--------|
| Login rate limiting | Max 5 failed attempts per 15 minutes per IP/email | Add rate limiting middleware to auth endpoints | Medium |
| Brute-force protection | Account lockout after 5 failed attempts; unlock after 30 min or admin reset | Extend `BrowserSession` model with failure count | Medium |
| MFA enforcement | Required for Owner, Org Admin, Finance Manager roles | Enforce `oidc_required_amr` in authorization checks | Medium |
| Privileged reauthentication | Require re-auth for billing adjustments, refunds, plan changes | Add step-up authentication flow | Medium |
| Session fixation | New session ID on login | Already implemented (new session cookie) | ✅ Complete |
| Concurrent session limit | Optional: max 5 concurrent sessions per user | Add session count check on login | Low |
| Session timeout warning | Warn user 5 minutes before absolute expiry | Frontend + backend timestamp | Low |
| IdP selection | Approved OIDC provider with region, federation, MAU, pricing, privacy review | Select provider (D-01/D-02) | High |

---

## 3. Authorization Hardening

### 3.1 Current Implementation

| Control | Implementation | File | Status |
|---------|---------------|------|--------|
| Capability-based RBAC | 50+ platform permissions | `auth/authorization.py` | ✅ Implemented |
| Platform vs tenant separation | Separate `platform_roles`/`platform_permissions` tables | `admincontrol/` | ✅ Implemented |
| Organization membership validation | `_tenant_context()` on all API routes | `api/routes/organizations.py` | ✅ Implemented |
| Least privilege | Capability checks on all billing endpoints | `billing/api/routes/` | ✅ Implemented |
| Billing capabilities | `financial.read`, `payment.manage`, `financial.adjust`, `audit.read`, `policy.configure` | `billing/api/routes/` | ✅ Implemented |
| No bypass capabilities | No `billing.bypass_all` or `financial.override_all` | `auth/authorization.py` | ✅ Verified |
| Admin financial access | `BillingAdminService` stubbed | `admincontrol/service/billing_admin_service.py` | ⚠️ Stubbed |

### 3.2 Hardening Requirements

| Control | Requirement | Implementation Approach | Effort |
|---------|-------------|------------------------|--------|
| Wire AdminControl billing | Replace stubbed data with real billing service calls | Connect `BillingAdminService` to `SubscriptionService`, `InvoiceService`, `PaymentService` | Medium |
| Role hierarchy | Platform Admin > Org Admin > Finance Manager > User | Define role inheritance in `platform_roles` | Low |
| Permission inheritance | Roles inherit capabilities; users assigned to roles | Already implemented in `platform_role_permissions` | ✅ Complete |
| Segregation of duties | Separate roles for invoice creation vs payment approval | Define in `platform_role_permissions` | Low |
| Privileged action audit | All admin actions logged with before/after state | `administrative_actions` table | ✅ Implemented |
| Access review | Periodic review of user role assignments | Not implemented | Medium |

---

## 3.3 Capability Matrix for Billing Operations

| Operation | Required Capability | Required Role |
|-----------|-------------------|---------------|
| View invoices | `financial.read` | Finance Manager, Org Admin, Platform Admin |
| Create invoice | `financial.read` + `payment.manage` | Finance Manager, Org Admin |
| Mark invoice paid | `payment.manage` | Finance Manager, Org Admin |
| Create refund | `financial.adjust` | Finance Manager, Org Admin |
| Create credit note | `financial.adjust` | Finance Manager, Org Admin |
| Create billing adjustment | `financial.adjust` | Finance Manager, Org Admin |
| Approve adjustment | `financial.adjust` + approver role | Org Admin, Platform Admin |
| View subscription | `financial.read` | Finance Manager, Org Admin, Platform Admin |
| Create subscription | `payment.manage` | Org Admin, Platform Admin |
| Cancel subscription | `payment.manage` | Org Admin, Platform Admin |
| Change plan/price | `policy.configure` | Org Admin, Platform Admin |
| View ledger | `audit.read` | Finance Manager, Org Admin, Platform Admin |
| View audit history | `audit.read` | Finance Manager, Org Admin, Platform Admin |
| Manage payment methods | `payment.manage` | Finance Manager, Org Admin |
| View usage/entitlements | `financial.read` | Finance Manager, Org Admin, Platform Admin |
| View revenue analytics | `audit.read` | Org Admin, Platform Admin |

---

## 4. Identity Provider Selection (D-01/D-02)

### 4.1 Evaluation Criteria

| Criterion | Weight | Requirements |
|-----------|--------|--------------|
| Geographic residency | High | Must support data residency in target markets (D-07) |
| MFA support | High | Must support TOTP, SMS, or hardware keys |
| Federation | High | Must support SAML/OIDC for enterprise customers |
| MAU pricing | Medium | Must be cost-effective for SMB pricing tier ($24-$49/mo) |
| Privacy review | High | Must comply with DPDP Act (India) and GDPR |
| SCIM support | Medium | For enterprise user provisioning |
| Multi-tenant support | High | Must support separate org isolation |

### 4.2 Provider Candidates (Not Selected)

| Provider | MFA | Federation | SCIM | DPDP/GDPR | Pricing | Status |
|----------|-----|------------|------|-----------|---------|--------|
| AWS Cognito | Yes | Yes | Yes | Yes | Usage-based | Candidate |
| Azure AD B2C | Yes | Yes | Yes | Yes | MAU-based | Candidate |
| Auth0 | Yes | Yes | Yes | Yes | MAU-based | Candidate |
| Keycloak (self-hosted) | Yes | Yes | Yes | Self-managed | Free (self-hosted) | Candidate |
| Okta | Yes | Yes | Yes | Yes | Enterprise pricing | Candidate |

**Decision pending: D-01/D-02**

---

## 4. Session & Cookie Hardening

| Setting | Development | Staging | Production |
|---------|-------------|---------|------------|
| `INVOICETRUTH_SESSION_COOKIE_NAME` | `invoicetruth_session` | `invoicetruth_session` | `invoicetruth_session` |
| `session_secure` | `false` | `true` | `true` |
| `session_samesite` | `lax` | `lax` | `strict` |
| `session_idle_minutes` | 30 | 30 | 15 |
| `session_absolute_hours` | 12 | 12 | 8 |
| `session_secret` | Placeholder (dev) | Secret Manager | Secret Manager |
| OIDC issuer | Local Keycloak | Approved provider | Approved provider (HTTPS) |
| OIDC MFA AMR | Not configured | Not configured | Required |

---

## 5. Deliverables

1. ✅ **Authentication hardening requirements** — Rate limiting, brute-force protection, MFA enforcement, privileged reauthentication, IdP selection
2. ✅ **Authorization hardening requirements** — Wire AdminControl billing, role hierarchy, segregation of duties, access review
3. ✅ **Capability matrix for billing operations** — 16 operations mapped to capabilities and roles
4. ✅ **Identity provider evaluation** — 5 candidates evaluated against 6 criteria
5. ✅ **Session & cookie hardening matrix** — Development/staging/production values
6. ✅ **Current implementation inventory** — All auth/authz controls documented with file references

**Assessment: Authentication and authorization architecture is strong. Production hardening requires: login rate limiting, brute-force protection, MFA enforcement, IdP selection, and wiring AdminControl billing to real services.**

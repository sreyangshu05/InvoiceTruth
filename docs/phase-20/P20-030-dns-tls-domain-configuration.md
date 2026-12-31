# P20-030 — Production DNS, TLS & Domain Configuration

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-030  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's configuration validates HTTPS usage in production (API public base URL, web origin, OIDC issuer/redirect URIs must use HTTPS). However, no DNS records, TLS certificates, or domain configuration has been provisioned for production.

**Overall DNS/TLS readiness: 3/10 — Configuration validation exists; no production DNS/TLS infrastructure provisioned.**

---

## 2. Current DNS/TLS Configuration

| Setting | Development | Staging | Production |
|---------|-------------|---------|------------|
| `api_public_base_url` | `http://127.0.0.1:8000` | `https://staging.invoicetruth.com` | `https://api.invoicetruth.com` |
| `web_origin` | `http://127.0.0.1:5173` | `https://staging.invoicetruth.com` | `https://app.invoicetruth.com` |
| `oidc_issuer` | Local Keycloak | Staging IdP | Production IdP (HTTPS) |
| `oidc_redirect_uri` | `http://127.0.0.1:8000/...` | `https://staging.invoicetruth.com/...` | `https://api.invoicetruth.com/...` |
| Config validation | Not enforced | HTTPS required | HTTPS required |

---

## 3. DNS Architecture

| Record | Type | Value | Purpose | Status |
|--------|------|-------|---------|--------|
| `api.invoicetruth.com` | A/AAAA | Load balancer IP | API endpoint | ❌ Not configured |
| `app.invoicetruth.com` | A/AAAA | Frontend CDN | Frontend application | ❌ Not configured |
| `invoicetruth.com` | A/AAAA | Load balancer/Web server | Root domain | ❌ Not configured |
| `www.invoicetruth.com` | CNAME | `invoicetruth.com` | WWW redirect | ❌ Not configured |
| `api.staging.invoicetruth.com` | A/AAAA | Staging load balancer | Staging API | ❌ Not configured |
| `_acme-challenge.invoicetruth.com` | TXT | ACME validation | Certificate issuance | ❌ Not configured |
| `_dmarc.invoicetruth.com` | TXT | DMARC policy | Email authentication | ❌ Not configured |
| `spf.invoicetruth.com` | TXT | SPF record | Email authentication | ❌ Not configured |
| `*.invoicetruth.com` | CNAME | `invoicetruth.com` | Wildcard subdomain | ❌ Not configured |

---

## 4. TLS Certificate Strategy

| Certificate | Domain | Type | Authority | Status |
|-------------|--------|------|-----------|--------|
| API certificate | `api.invoicetruth.com` | Public | Let's Encrypt/ACM | ❌ Not provisioned |
| Frontend certificate | `app.invoicetruth.com` | Public | Let's Encrypt/ACM | ❌ Not provisioned |
| Root domain certificate | `invoicetruth.com` | Public | Let's Encrypt/ACM | ❌ Not provisioned |
| Wildcard certificate | `*.invoicetruth.com` | Public | Let's Encrypt/ACM | ❌ Not provisioned |
| Staging certificate | `staging.invoicetruth.com` | Public | Let's Encrypt/ACM | ❌ Not provisioned |

### 4.1 Certificate Renewal

| Component | Implementation | Status | Automation |
|-----------|---------------|--------|------------|
| Certificate issuance | Not implemented | ❌ Missing | ACME/ACM auto-renewal |
| Certificate renewal | Not implemented | ❌ Missing | Automatic before expiry |
| Certificate monitoring | Not implemented | ❌ Missing | Alert before expiry |
| Certificate backup | Not implemented | ❌ Missing | Secure key storage |

---

## 4. TLS Configuration

| Setting | Development | Staging | Production |
|---------|-------------|---------|------------|
| TLS version | TLS 1.2 | TLS 1.2+ | TLS 1.2+ (prefer 1.3) |
| HTTP to HTTPS redirect | No | Yes | Yes (301 redirect) |
| HSTS header | Not configured | Not configured | `max-age=31536000; includeSubDomains` |
| Certificate transparency | Not configured | Not configured | Required |
| OCSP stapling | Not configured | Not configured | Recommended |

---

## 5. Email Authentication (SPF/DKIM/DMARC)

| Record | Type | Value | Purpose | Status |
|--------|------|-------|---------|--------|
| SPF | TXT | `v=spf1 include:_spf.provider.com ~all` | Email authentication | ❌ Not configured |
| DKIM | TXT | `v=DKIM1; k=rsa; p=<public_key>` | Email authentication | ❌ Not configured |
| DMARC | TXT | `v=DMARC1; p=reject; rua=...` | Email authentication | ❌ Not configured |

---

## 6. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Register production domain | Purchase and configure invoicetruth.com | Low |
| P0 | Provision TLS certificates | ACME/ACM certificates for all production domains | Medium |
| P0 | Configure DNS records | A/AAAA records for API, frontend, root domain | Medium |
| P0 | Implement HTTPS redirect | HTTP to HTTPS redirect at load balancer | Low |
| P1 | Configure SPF/DKIM/DMARC | Email authentication records | Low |
| P1 | Implement certificate renewal | Automated renewal before expiry | Low |
| P2 | Implement certificate monitoring | Alert before certificate expiry | Low |
| P2 | Configure HSTS | `max-age=31536000; includeSubDomains` | Low |
| P3 | Implement OCSP stapling | Improve TLS handshake performance | Low |
| P3 | Implement certificate transparency | Certificate transparency logging | Low |

---

## 10. Deliverables

1. ✅ **DNS architecture** — Record types, values, purposes for all production domains
2. ✅ **TLS certificate strategy** — Certificate types, authorities, renewal automation
3. ✅ **TLS configuration** — TLS version, HTTP to HTTPS redirect, HSTS, OCSP stapling
4. ✅ **Email authentication** — SPF, DKIM, DMARC records
5. ✅ **Remediation tasks** — 10 tasks with priority and effort estimates

**Assessment: InvoiceTruth's configuration validates HTTPS usage in production, but no DNS records, TLS certificates, or domain configuration has been provisioned. Production readiness requires: domain registration, TLS certificate provisioning, DNS configuration, HTTPS redirect, and email authentication (SPF/DKIM/DMARC).**
